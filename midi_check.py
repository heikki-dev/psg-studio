"""Standalone connection check for USB and OS-visible MIDI input devices."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
import logging
from pathlib import Path
import platform
import sys
import time

from midi_input import MidiInput, MidiUnavailable, real_backend


def package_version(name):
    try:
        return version(name)
    except PackageNotFoundError:
        return "not installed"


def make_log(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.Logger("midi_check", logging.INFO)
    formatter = logging.Formatter("%(asctime)sZ %(levelname)s %(message)s", "%Y-%m-%dT%H:%M:%S")
    formatter.converter = time.gmtime
    for handler in (logging.StreamHandler(sys.stdout), logging.FileHandler(path, mode="x", encoding="utf-8")):
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger


def select_port(names, requested):
    if not names:
        raise ValueError("No MIDI input devices found; connect the piano and power it on.")
    if requested is None:
        casio = [name for name in names if "casio" in name.casefold()]
        if len(casio) == 1:
            return casio[0]
        if len(names) == 1:
            return names[0]
        raise ValueError("Multiple inputs: repeat with --port NUMBER (see list above).")
    # Prefer the exact device string to a shorthand selector.
    if requested in names:
        return requested
    if requested.isdecimal():
        if 1 <= int(requested) <= len(names):
            return names[int(requested)-1]
        raise ValueError("MIDI input number is out of range.")
    matches = [name for name in names if requested.casefold() in name.casefold()]
    if len(matches) == 1:
        return matches[0]
    raise ValueError("MIDI port selector matched " + str(len(matches)) + " devices; use an exact name or number.")


def pitch_name(note):
    return ("C","C#","D","D#","E","F","F#","G","G#","A","A#","B")[note % 12] + str(note // 12 - 1)


class Monitor:
    """Summarize key presses/releases without altering any MIDI data."""
    def __init__(self, logger, start_ns):
        self.logger = logger
        self.start_ns = start_ns
        self.counts = Counter()
        self.active = set()
        self.released = 0
        self.unmatched_off = 0

    def handle(self, event):
        m = event.message
        kind = event.kind
        self.counts[kind] += 1
        fields = []
        for field in ("channel","note","velocity","control","value","pitch","program","song","pos"):
            if hasattr(m,field):
                value = getattr(m,field)
                if field == "channel":
                    value += 1
                fields.append(f"{field}={value}")
        if hasattr(m,"note"):
            fields.append("key=" + pitch_name(m.note))
        if m.type != kind:
            fields.append("raw=" + m.type)
        if kind in ("note_on","note_off"):
            key = (m.channel,m.note)
            if kind == "note_on":
                self.active.add(key)
            elif key in self.active:
                self.active.remove(key)
                self.released += 1
            else:
                self.unmatched_off += 1
        if kind == "control_change" and m.control in (120,123):
            # All sound/notes off: avoid falsely flagging cleared keys.
            self.active = {key for key in self.active if key[0] != m.channel}
        # Never dump arbitrary SysEx payloads; a key-event test does not need them.
        self.logger.info("elapsed_ms=%.3f %s %s",
                         (event.received_ns-self.start_ns)/1_000_000, kind, " ".join(fields))

    def summary(self, dropped):
        self.logger.info("SUMMARY counts=%s paired_releases=%d unmatched_off=%d held_keys=%d dropped=%d",
                         dict(self.counts), self.released, self.unmatched_off, len(self.active), dropped)
        if self.active:
            self.logger.warning("Keys still held: %s", sorted((ch+1,note) for ch,note in self.active))
        if dropped:
            self.logger.error("Queue overflow: input was lost.")
            return 3
        if not self.released:
            self.logger.warning("No complete key press/release pair detected.")
            return 2
        if self.active or self.unmatched_off:
            self.logger.warning("Some note events were unpaired; repeat with all keys released at start/end.")
            return 3
        self.logger.info("PASS: MIDI note-on and matching note-off received.")
        return 0


def run(args, logger, backend_factory=real_backend, clock=time.monotonic, sleep=time.sleep):
    logger.info("PSG Studio MIDI check | Python %s | %s %s",
                platform.python_version(), platform.system(), platform.machine())
    logger.info("Mido=%s python-rtmidi=%s backend=mido.backends.rtmidi",
                package_version("mido"), package_version("python-rtmidi"))
    try:
        with MidiInput(backend_factory()) as midi:
            names = midi.names()
            logger.info("Found %d MIDI input(s)", len(names))
            for i, name in enumerate(names, 1):
                logger.info("  %d: %s", i, name)
            if args.list:
                return 0 if names else 2
            name = select_port(names, args.port)
            start_ns = time.monotonic_ns()
            monitor = Monitor(logger,start_ns)
            midi.open(name)
            logger.info("Opened %r; play and release several keys and try the sustain pedal.",name)
            logger.info("Monitoring %s; Ctrl+C stops.", f"{args.seconds:g} seconds" if args.seconds else "until stopped")
            start = clock()
            last_scan = start
            disappeared = False
            try:
                while not args.seconds or clock()-start < args.seconds:
                    for event in midi.drain():
                        monitor.handle(event)
                    now = clock()
                    if now-last_scan >= 2:
                        last_scan = now
                        if name not in midi.names():
                            logger.error("Selected input disappeared: %r. Reconnect and rerun.",name)
                            disappeared = True
                            break
                    sleep(.01)
            except KeyboardInterrupt:
                logger.info("Stopped by user.")
            finally:
                # Close first, then drain messages queued before close.
                midi.close()
                for event in midi.drain():
                    monitor.handle(event)
            status = monitor.summary(midi.dropped)
            return 3 if disappeared else status
    except (MidiUnavailable, ValueError):
        logger.exception("MIDI check could not start or continue.")
        return 1
    except Exception:
        logger.exception("Unexpected MIDI error.")
        return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List inputs without opening one")
    parser.add_argument("--port", help="Input number, exact name, or unique substring")
    parser.add_argument("--seconds", type=float, default=30, help="Monitoring duration; 0 = until Ctrl+C")
    parser.add_argument("--log", type=Path, help="Path for a new log (never overwrites)")
    args = parser.parse_args(argv)
    import math
    if not math.isfinite(args.seconds) or args.seconds < 0:
        parser.error("--seconds must be a non-negative finite value")
    path = args.log or Path(__file__).resolve().parent / "logs" / (
        "midi_check-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f") + ".log")
    try:
        logger = make_log(path)
    except OSError as exc:
        print("Can't create log: " + str(exc), file=sys.stderr)
        return 1
    try:
        logger.info("Log: %s",path.resolve())
        result = run(args, logger)
        logger.info("Finished, exit=%d | Log: %s",result,path.resolve())
        return result
    finally:
        for handler in logger.handlers:
            handler.close()


if __name__ == "__main__":
    sys.exit(main())
