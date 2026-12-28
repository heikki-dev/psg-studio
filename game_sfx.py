"""One-channel finite SFX export and audition using the common AY compiler.

A standalone lVGM plays the sound once, then loops muted. The small
channel-relative table is for a game's own SFX mixer, not a whole-chip
player or an AYFX format.
"""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import io
import json
from pathlib import Path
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


def compile_effect(preset, channel=0):
    entry=preset.validated()
    inst=entry.instrument
    curve=inst.get("volume_curve")
    if not entry.is_effect:
        raise ValueError("Select or name an SFX: preset first.")
    if not curve or not any(curve) or curve[-1]!=0 or inst.get("volume_loop_start") is not None:
        raise ValueError("SFX needs a nonempty audible volume curve ending in zero, with Hold last.")
    ticks=len(curve)
    audition=audition_instrument(inst,channel,entry.pitch,15,ticks)
    # A finite effect, not a music loop: four mute frames give the
    # native filter a little time to settle, then lVGM repeats silence.
    timeline=Timeline(audition.frames,ticks-1,entry.name).validate()
    rows=[]
    for _,r in timeline.frames[:ticks]:
        tone=not bool(r[7]&(1<<channel))
        noise=not bool(r[7]&(1<<(channel+3)))
        flags=int(tone)|(int(noise)<<1)|((r[6] if noise else 0)<<2)
        rows.append((r[2*channel],r[2*channel+1],r[8+channel],flags))
    return Effect(entry,timeline,ticks,tuple(rows))


def preview_effect(preset, transport, stop_audio, channel=0):
    effect=compile_effect(preset,channel)
    # Do not stop a monitor if the effect draft is invalid. The same
    # transport plays the complete effect without a separate synth stream.
    stop_audio()
    transport.start(effect.timeline,False)
    return effect


def _json(data):
    return (json.dumps(data,indent=2,ensure_ascii=False)+"\n").encode("utf-8")


def _basename(name):
    clean=re.sub(r"[^a-z0-9]+","_",name.lower()).strip("_")
    return clean[:60] or "sfx"


def effect_header(effect, basename):
    symbol=basename
    guard=symbol.upper()+"_SFX_H"
    return (f"#ifndef {guard}\n#define {guard}\n"
            "/* PSG Studio finite 50 Hz SFX. One row per tick.\n"
            " * period_lo, period_hi, volume, flags: bit0 tone enable, bit1 noise enable,\n"
            " * bits2-6 noise period. Apply only to the assigned channel; arbitrate shared noise.\n"
            " * Last tick is mute. Stop after TICKS; do not loop. */\n"
            f"#define {symbol.upper()}_TICKS {effect.curve_ticks}\n"
            f"static const unsigned char {symbol}[{symbol.upper()}_TICKS][4] = {{\n"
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
    pcm_wav(wav,render(effect.timeline,1))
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
        "wav_ticks":len(effect.timeline.frames),"sample_rate":SAMPLE_RATE,
        "files":{name:sha256(data).hexdigest() for name,data in files.items()},
    }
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
