"""One-channel SFX export and audition using the common AY compiler.

A standalone lVGM plays a finite sound once then loops muted, or repeats
the authored ambient loop. The small
channel-relative table is for a game's own SFX mixer, not a whole-chip
player or an AYFX format.
"""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import io
import json
from pathlib import Path
from typing import Optional
import re

from audio import pcm_wav, render, SAMPLE_RATE
from instrument_library import Preset, load_preset
from note_editor import audition_instrument
from timeline import Timeline, encode, RATE


@dataclass(frozen=True)
class Effect:
    preset: Preset
    timeline: Timeline
    curve_ticks: int
    # period low, period high, volume, packed tone/noise flags+noise period
    rows: tuple
    loop_start: Optional[int] = None

    @property
    def looping(self):
        return self.loop_start is not None

    def preview_timeline(self):
        """Bounded three-cycle ambient audition; finite effects unchanged."""
        if not self.looping:
            return self.timeline
        frames=self.timeline.repeat(3)
        muted=[0]*14
        muted[7]=63
        return Timeline(frames+[(0,tuple(muted))]*4,len(frames),self.preset.name).validate()

    @property
    def description(self):
        if self.looping:
            return f"{self.timeline.loop_ticks*20} ms loop (3-cycle preview)"
        return f"{self.curve_ticks*20} ms"


def compile_effect(preset, channel=0):
    entry=preset.validated()
    inst=entry.instrument
    curve=inst.get("volume_curve")
    if not entry.is_effect:
        raise ValueError("Select or name an SFX: preset first.")
    if not curve or not any(curve):
        raise ValueError("SFX needs a nonempty audible volume curve.")
    loop=inst.get("volume_loop_start")
    if loop is None:
        if curve[-1]!=0:
            raise ValueError("One-shot SFX needs a zero final volume (Hold last).")
    else:
        if not any(curve[loop:]):
            raise ValueError("Ambient SFX needs audible volume in its loop.")
        # One table must reproduce both independent envelopes exactly.
        # A pitch curve can settle before the loop or repeat in phase with
        # the volume cycle. Noise-only patches do not request tone periods.
        pitch=inst.get("period_curve")
        pitch_loop=inst.get("period_loop_start")
        if inst["tone"] and pitch:
            if pitch_loop is None:
                if loop < len(pitch)-1 and len(set(pitch[loop:]))>1:
                    raise ValueError("Pitch must settle by the ambient loop start.")
            elif pitch_loop>loop or (len(curve)-loop)%(len(pitch)-pitch_loop):
                raise ValueError("Pitch loop must align with the volume loop.")
    ticks=len(curve)
    audition=audition_instrument(inst,channel,entry.pitch,15,ticks)
    # Finite: quiet final tick plus four mute frames. Ambient: preserve
    # only authored frames; loop back without a mute gap or AY reset.
    timeline=(Timeline(audition.frames,ticks-1,entry.name) if loop is None
              else Timeline(audition.frames[:ticks],loop,entry.name)).validate()
    rows=[]
    for _,r in timeline.frames[:ticks]:
        tone=not bool(r[7]&(1<<channel))
        noise=not bool(r[7]&(1<<(channel+3)))
        flags=int(tone)|(int(noise)<<1)|((r[6] if noise else 0)<<2)
        rows.append((r[2*channel],r[2*channel+1],r[8+channel],flags))
    return Effect(entry,timeline,ticks,tuple(rows),loop)


def preview_effect(preset, transport, stop_audio, channel=0):
    effect=compile_effect(preset,channel)
    # Do not stop a monitor if the effect draft is invalid. The same
    # transport plays the complete effect without a separate synth stream.
    stop_audio()
    transport.start(effect.preview_timeline(),False)
    return effect


def _json(data):
    return (json.dumps(data,indent=2,ensure_ascii=False)+"\n").encode("utf-8")


def _basename(name):
    clean=re.sub(r"[^a-z0-9]+","_",name.lower()).strip("_")
    return clean[:60] or "sfx"


def effect_header(effect, basename):
    symbol=basename
    guard=symbol.upper()+"_SFX_H"
    mode=("looping ambient" if effect.looping else "finite")
    instruction=(
        " * After TICKS, wrap to LOOP_START until the room/game stops the effect.\n"
        " * On stop, mute/release the channel and restore music ownership. */\n"
        if effect.looping else
        " * Last tick is mute. Stop after TICKS; do not loop. */\n"
    )
    loop_define=(f"#define {symbol.upper()}_LOOP_START {effect.loop_start}\n"
                 if effect.looping else "")
    return (f"#ifndef {guard}\n#define {guard}\n"
            f"/* PSG Studio {mode} 50 Hz SFX. One row per tick.\n"
            " * period_lo, period_hi, volume, flags: bit0 tone enable, bit1 noise enable,\n"
            " * bits2-6 noise period. Apply only to the assigned channel; arbitrate shared noise.\n"
            + instruction
            + f"#define {symbol.upper()}_TICKS {effect.curve_ticks}\n"
            + loop_define
            + f"static const unsigned char {symbol}[{symbol.upper()}_TICKS][4] = {{\n"
            + "".join("    {"+", ".join(f"0x{value:02X}" for value in row)+"},\n"
                      for row in effect.rows)
            + "};\n#endif\n").encode("ascii")


def export_effect(directory,preset):
    """Write a fresh bundle in a new child directory; never overwrite.

    Source preset stays editable; lVGM is isolated full-chip data (not safe
    to mix alongside a music stream). The C table is channel-relative and
    deliberately leaves the game's mixer/noise conflict policy to it.
    """
    effect=compile_effect(preset)
    base=_basename(effect.preset.name)
    target=Path(directory)/base
    if target.exists():
        raise ValueError("Effect folder already exists; choose a different folder.")
    wav=io.BytesIO()
    preview=effect.preview_timeline()
    pcm_wav(wav,render(preview,1))
    files={
        base+".psginst.json":_json(effect.preset.data()),
        base+".lvgm":encode(effect.timeline),
        base+".wav":wav.getvalue(),
        base+"_sfx.h":effect_header(effect,base),
    }
    meta={
        "version":1,"kind":"psg_studio_sfx","title":effect.preset.name,
        "rate_hz":RATE,"preview_pitch":effect.preset.pitch,"curve_ticks":effect.curve_ticks,
        "table_row_bytes":4,"table_bytes":4*effect.curve_ticks,
        "lvgm_intro_ticks":effect.timeline.intro,"lvgm_silent_loop_ticks":effect.timeline.loop_ticks,
        "wav_ticks":len(preview.frames),"sample_rate":SAMPLE_RATE,
        "files":{name:sha256(data).hexdigest() for name,data in files.items()},
    }
    if effect.looping:
        meta.pop("lvgm_silent_loop_ticks")
        meta.update(version=2,mode="ambient_loop",table_loop_start=effect.loop_start,
                    lvgm_loop_ticks=effect.timeline.loop_ticks,wav_loop_periods=3)
    files[base+".sfx.json"]=_json(meta)
    # Reserve the destination atomically; clean only the folder we created
    # if writing fails. No existing game/project path is modified.
    target.mkdir()
    created=[]
    try:
        for name,data in files.items():
            path=target/name
            with path.open("xb") as stream:
                created.append(path)
                stream.write(data)
    except Exception:
        for path in created:
            path.unlink()
        try:
            target.rmdir()
        except OSError:
            pass
        raise
    return target

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("preset",type=Path,help="Editable SFX: .psginst.json file")
    parser.add_argument("--output",type=Path,required=True,help="Existing directory for new effect subfolder")
    args=parser.parse_args(argv)
    try:
        path=export_effect(args.output,load_preset(args.preset))
    except (OSError,ValueError,RuntimeError) as exc:
        parser.exit(2,"SFX export: {}\n".format(exc))
    print("Exported",path)


if __name__=="__main__":
    main()
