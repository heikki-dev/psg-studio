"""Editable, versioned user projects. No default note content."""
from dataclasses import dataclass, field, asdict
from pathlib import Path
import copy
import json
from voice import MAX_CURVE_TICKS, PERIOD_MAX
from timing import Grid, STEPS, decimal_value
from typing import Union

TRACKS = ("A", "B", "C")
PIANO_LOW, PIANO_HIGH = 21, 108
PIANO_KEYS = PIANO_HIGH-PIANO_LOW+1
# Descriptive instrument settings, not note sequences. Volume values are
# user-adjustable 0..15 software attenuation; noise is a shared PSG source.
PRESETS = {
    "Tone": {"tone": True, "noise": False, "noise_period": 1, "decay": 0, "sustain": 15},
    "Organ": {"tone": True, "noise": False, "noise_period": 1, "decay": 2, "sustain": 12},
    "Pluck": {"tone": True, "noise": False, "noise_period": 1, "decay": 2, "sustain": 0},
    "Bass": {"tone": True, "noise": False, "noise_period": 1, "decay": 1, "sustain": 10},
    "Noise hat": {"tone": False, "noise": True, "noise_period": 3, "decay": 2, "sustain": 0},
    "Noise drum": {"tone": True, "noise": True, "noise_period": 13, "decay": 1, "sustain": 0},
    "PSG Kick": {"tone": True, "noise": True, "noise_period": 24, "decay": 3, "sustain": 0},
    "PSG Snare": {"tone": False, "noise": True, "noise_period": 11, "decay": 3, "sustain": 0},
    "PSG Hat": {"tone": False, "noise": True, "noise_period": 3, "decay": 5, "sustain": 0},
}

def validate_instrument(instrument):
    """Check the same supported tone/noise/volume shape for edits and audition."""
    if not isinstance(instrument,dict):
        raise ValueError("Invalid instrument")
    if (type(instrument.get("tone")) is not bool or
            type(instrument.get("noise")) is not bool or
            not (instrument["tone"] or instrument["noise"])):
        raise ValueError("Enable Tone or Noise")
    for field, lo, hi in (("noise_period", 1, 31), ("decay", 0, 15), ("sustain", 0, 15)):
        val=instrument.get(field)
        if type(val) is not int or not lo <= val <= hi:
            raise ValueError(f"{field}: expected {lo}–{hi}")
    if "period_offset" in instrument and (type(instrument["period_offset"]) is not int
            or not -128 <= instrument["period_offset"] <= 128):
        raise ValueError("period_offset: expected -128–128")
    # Optional extension: old instruments are kept exactly as supplied.
    # Loops are independent, zero-based indices into their respective curves.
    for key, lo, hi in (("volume", 0, 15), ("period", 1-PERIOD_MAX, PERIOD_MAX-1)):
        curve_key, loop_key = key + "_curve", key + "_loop_start"
        values = instrument.get(curve_key)
        if curve_key in instrument:
            if (not isinstance(values, list) or not 1 <= len(values) <= MAX_CURVE_TICKS
                    or any(type(v) is not int or not lo <= v <= hi for v in values)):
                raise ValueError(f"{curve_key}: expected 1–{MAX_CURVE_TICKS} integer values ({lo}–{hi})")
        loop = instrument.get(loop_key)
        if loop is not None and (values is None or type(loop) is not int or not 0 <= loop < len(values)):
            raise ValueError(f"{loop_key}: expected a valid curve index or null")
    if "provenance" in instrument and (not isinstance(instrument["provenance"],str)
            or len(instrument["provenance"])>500):
        raise ValueError("provenance: expected text up to 500 characters")
    if "preview_pitch" in instrument and (type(instrument["preview_pitch"]) is not int
            or not PIANO_LOW<=instrument["preview_pitch"]<=PIANO_HIGH):
        raise ValueError("preview_pitch: expected MIDI pitch 21–108")
    return copy.deepcopy(instrument)


@dataclass
class Note:
    step: int
    length: int
    pitch: int
    instrument: str = "Tone"
    volume: int = 12

@dataclass
class Clip:
    channel: int
    bar: int
    bars: int = 1
    name: str = "Clip"
    notes: list = field(default_factory=list)

@dataclass
class Project:
    title: str = "Untitled"
    bpm: Union[int,float] = 100
    bars: int = 8
    loop_start: int = 0
    loop_end: int = 8
    clips: list = field(default_factory=list)
    instruments: dict = field(default_factory=lambda: copy.deepcopy(PRESETS))
    swing: Union[int,float] = 50

    def validate(self):
        def integer(v, low, high, label):
            if type(v) is not int or not low <= v <= high:
                raise ValueError(f"{label}: expected {low}–{high}")
        decimal_value(self.bpm,30,240,"BPM")
        decimal_value(self.swing,50,75,"Swing %")
        integer(self.bars, 1, 128, "Bars")
        integer(self.loop_start, 0, self.bars-1, "Loop start")
        integer(self.loop_end, self.loop_start+1, self.bars, "Loop end")
        if not isinstance(self.title,str) or not isinstance(self.instruments,dict):
            raise ValueError("Invalid project title or instruments")
        for name, inst in self.instruments.items():
            if not isinstance(name,str) or not isinstance(inst,dict):
                raise ValueError("Invalid instrument")
            validate_instrument(inst)
        for c in self.clips:
            integer(c.channel,0,2,"Channel")
            integer(c.bar,0,self.bars-1,"Clip start")
            integer(c.bars,1,self.bars-c.bar,"Clip length")
            if not isinstance(c.name,str): raise ValueError("Invalid clip name")
            for n in c.notes:
                integer(n.step,0,c.bars*STEPS-1,"Note start")
                integer(n.length,1,c.bars*STEPS-n.step,"Note length")
                integer(n.pitch,PIANO_LOW,PIANO_HIGH,"MIDI pitch")
                integer(n.volume,0,15,"PSG volume")
                if n.instrument not in self.instruments:
                    raise ValueError(f"Unknown instrument: {n.instrument}")
            notes=sorted(c.notes,key=lambda n:n.step)
            if any(a.step+a.length>b.step for a,b in zip(notes,notes[1:])):
                raise ValueError("Overlapping notes: one tone per hardware channel")
        for ch in range(3):
            clips=sorted((c for c in self.clips if c.channel==ch),key=lambda c:c.bar)
            if any(a.bar+a.bars>b.bar for a,b in zip(clips,clips[1:])):
                raise ValueError("Overlapping clips on the same PSG channel")
        return self

    def grid(self):
        return Grid(self.bpm,self.swing).boundaries(self.bars*STEPS)

    def add_clip(self, clip):
        self.clips.append(clip)
        try: self.validate()
        except (ValueError,TypeError):
            self.clips.pop()
            raise
        return clip

    def edit_clip(self, clip, **changes):
        previous={k:getattr(clip,k) for k in changes}
        for k,v in changes.items(): setattr(clip,k,v)
        try: self.validate()
        except (ValueError,TypeError):
            for k,v in previous.items(): setattr(clip,k,v)
            raise

    def clone_clip(self, clip, bar, channel=None):
        new=copy.deepcopy(clip)
        new.bar=bar
        if channel is not None: new.channel=channel
        return self.add_clip(new)

    def json_data(self):
        self.validate()
        data=asdict(self)
        if self.swing==50:
            data.pop("swing")  # preserve the legacy straight-grid JSON
        return {"version":1,"kind":"arrangement",**data}

    @classmethod
    def from_data(cls,data):
        if data.get("version")!=1 or data.get("kind")!="arrangement":
            raise ValueError("Unsupported arrangement format")
        try:
            clips=[Clip(**{**c,"notes":[Note(**n) for n in c["notes"]]}) for c in data["clips"]]
            return cls(data["title"],data["bpm"],data["bars"],data["loop_start"],
                       data["loop_end"],clips,copy.deepcopy(data["instruments"]),data.get("swing",50)).validate()
        except (KeyError,TypeError) as e:
            raise ValueError(f"Invalid project: {e}") from e

def write_json(path, data):
    path=Path(path)
    tmp=path.with_name(path.name+".tmp")
    tmp.write_bytes((json.dumps(data,indent=2,ensure_ascii=False)+"\n").encode("utf-8"))
    tmp.replace(path)

def pitch_name(pitch):
    return ("C","C#","D","D#","E","F","F#","G","G#","A","A#","B")[pitch%12]+str(pitch//12-1)
