#!/usr/bin/env python3
"""Convert a 50 Hz, music-only PT3 audio_trace.csv to one bank of PSG lVGM."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path


MASKS = (255, 15, 255, 15, 255, 15, 31, 63, 31, 31, 31, 255, 255, 15)
SHORT = {1: 0x10, 3: 0x20, 5: 0x30, 6: 0x40, 8: 0x60,
         9: 0x80, 10: 0xA0, 13: 0xC0}
HEADER = b"lVGM\x13"  # v1, internal PSG, 50 Hz, loop, 8 KiB segment.


def read_trace(path):
    frames = []
    with path.open(newline="") as stream:
        for i, row in enumerate(csv.DictReader(stream)):
            if int(row["frame"]) != i or int(row["decode"]) != 1:
                raise ValueError(f"Expected contiguous 50 Hz decode frames (frame {i})")
            env = int(row["envelope"])
            regs = tuple(int(row[f"r{n}"]) for n in range(14))
            if env not in (0, 1) or any(v < 0 or v & ~m for v, m in zip(regs, MASKS)):
                raise ValueError(f"Invalid PSG values at frame {i}")
            frames.append((env, regs))
    return frames


def read_psg_dump(path):
    """Read consecutive 14-byte PT3 register frames (0xff = no R13 write)."""
    data = path.read_bytes()
    if not data or len(data) % 14:
        raise ValueError("Expected complete 14-byte, 50 Hz PSG frames")
    frames = []
    envelope = 0
    for i in range(0, len(data), 14):
        raw = data[i:i+14]
        regs = [value & mask for value, mask in zip(raw, MASKS)]
        trigger = raw[13] != 255
        if trigger:
            envelope = regs[13]
        regs[13] = envelope
        # The dormant tone registers can inherit values from the previous
        # loop on a cold intro. Zero them only when their channel is silent.
        for channel in range(3):
            if regs[8+channel] == 0:
                regs[channel*2:channel*2+2] = [0, 0]
        frames.append((int(trigger), tuple(regs)))
    return frames


def compress_replay(data):
    """Use MSXgl FB replay of literal, complete commands within this bank."""
    commands = []
    pos = 6
    while pos < len(data):
        width = 2 if data[pos] < 0x10 else 1
        commands.append(bytes(data[pos:pos+width]))
        pos += width
    out = bytearray(data[:6])
    matches = defaultdict(list)
    i = run = 0
    while i < len(commands):
        key = tuple(commands[i:i+5])
        best = size = source = 0
        if len(key) == 5 and all(c[0] < 0xfe for c in key):
            for start in reversed(matches[key]):
                count = length = 0
                while i + count < len(commands):
                    c = commands[i+count]
                    if (c[0] >= 0xfe or length + len(c) > 260 or
                            out[start+length:start+length+len(c)] != c):
                        break
                    count += 1
                    length += len(c)
                if length > size:
                    best, size, source = count, length, start
                if length >= 259:
                    break
        if size >= 8:
            distance = len(out) - source
            out.extend((0xfb, size-5, distance & 255, distance >> 8))
            i += best
            run = 0
        else:
            c = commands[i]
            run = run + 1 if c[0] < 0xfe else 0
            if run >= 5:
                previous = commands[i-4:i]
                matches[tuple(previous + [c])].append(len(out) - sum(map(len, previous)))
            out.extend(c)
            i += 1
    return bytes(out)


def encode(frames, period, replay=False):
    # PT3 can have a transient on cold start. Keep it once and loop where
    # the first pass has joined the steady-state register (and trigger) trace.
    if period <= 0 or len(frames) < 3 * period:
        raise ValueError("Capture at least three song periods")
    if any(f != frames[i - period] for i, f in enumerate(frames) if i >= 2 * period):
        raise ValueError("The chosen period is not stable (wrong song length or SFX enabled)")
    intro = max((i + 1 for i in range(period) if frames[i] != frames[i + period]), default=0)
    if not any(any(regs[8:11]) for _, regs in frames[:period]):
        raise ValueError("The capture contains no audible music")
    return encode_range(frames, intro, period, replay), intro


def encode_range(frames, intro, period, replay=False):
    """Encode an explicitly designated intro + periodic region.

    Callers must round-trip against their intended register timeline.
    The existing PT3 capture route still derives intro and period above.
    """
    count = intro + period
    if not 0 <= intro < count <= len(frames):
        raise ValueError("Invalid explicit loop range")
    if not any(any(regs[8:11]) for _, regs in frames[:count]):
        raise ValueError("The capture contains no audible music")
    changes = []
    common_values = Counter()
    for i, (trigger, regs) in enumerate(frames[:count]):
        prev = frames[i-1][1]
        entries = [(k, regs[k]) for k in range(13)
                   if i == 0 or regs[k] != prev[k]
                   or (i == intro and regs[k] != frames[count-1][1][k])]
        if trigger:
            entries.append((13, regs[13]))
        changes.append(entries)
        common_values.update(v for k, v in entries if k not in SHORT)
    common = common_values.most_common(1)[0][0]
    out = bytearray(HEADER + bytes((common,)))
    wait = 0

    def flush_wait():
        nonlocal wait
        while wait:
            n = min(16, wait)
            out.append(0xE0 + n - 1)
            wait -= n

    for i, entries in enumerate(changes):
        if entries or i == intro:
            flush_wait()
            if i == intro:
                out.append(0xFE)  # Marker precedes *all* writes in the loop frame.
            for k, v in entries:
                if v == common:
                    out.append(0xD0 + k)
                elif k in SHORT:
                    out.append(SHORT[k] + v)
                else:
                    out.extend((k, v))
        wait += 1
    flush_wait()
    out.append(0xFF)
    if replay:
        out = compress_replay(out)
    if len(out) > 8192 - 19:  # Two-byte pointer and 17-byte jump stream.
        raise ValueError(f"lVGM is {len(out)} bytes, too large for the current bank")
    return bytes(out)


def decode(data, ticks):
    """Round-trip the generated subset, including every envelope retrigger."""
    table = (0, 1, 3, 5, 6, 6, 8, 8, 9, 9, 10, 10, 13)
    regs = [0] * 14
    p, delay, loop = 6, 0, None
    replay_end = replay_return = None
    frames = []
    while len(frames) < ticks:
        trigger = 0
        if delay:
            delay -= 1
        else:
            while True:
                if p == replay_end:
                    p = replay_return
                    replay_end = None
                byte = data[p]
                p += 1
                if 0xE0 <= byte <= 0xEF:
                    delay = byte & 15
                    break
                if byte == 0xFC:
                    delay = data[p]
                    p += 1
                    break
                if byte == 0xFB:
                    if replay_end is not None:
                        raise ValueError("Nested replay")
                    count = data[p] + 5
                    offset = int.from_bytes(data[p+1:p+3], "little")
                    replay_return = p + 3
                    p = p - 1 - offset
                    replay_end = p + count
                    if p < 6 or replay_end > replay_return - 4:
                        raise ValueError("Replay range is outside preceding commands")
                    continue
                if byte == 0xFE:
                    loop = p
                    continue
                if byte == 0xFF and loop is not None:
                    p = loop
                    continue
                if byte < 0x10:
                    k, value = byte, data[p]
                    p += 1
                elif byte < 0xD0:
                    k, value = table[byte >> 4], byte & 31
                elif byte <= 0xDD:
                    k, value = byte & 15, data[5]
                else:
                    raise ValueError(f"Unsupported command: 0x{byte:02X}")
                regs[k] = value & MASKS[k]
                trigger |= k == 13
        frames.append((trigger, tuple(regs)))
    return frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--loop-ticks", required=True, type=int)
    parser.add_argument("--psg-dump", action="store_true")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    frames = read_psg_dump(args.trace) if args.psg_dump else read_trace(args.trace)
    data, intro = encode(frames, args.loop_ticks, args.replay)
    if decode(data, len(frames)) != frames:
        raise ValueError("Register round-trip mismatch")
    with args.output.open("xb") as out:
        out.write(data)
    print(f"Verified {len(data)} bytes; intro {intro}, loop {args.loop_ticks} ticks")

if __name__ == "__main__":
    main()
