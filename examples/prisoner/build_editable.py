"""Convert the owner-supplied original Below the Surface score, not PT3 inference.

Run from any directory: python examples/prisoner/build_editable.py
The original score, PT3 and lVGM are read-only; only the separate example
arrangement is generated.
"""
from pathlib import Path
import json
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from project import Project, Clip, Note
from instrument_library import load_preset
from timeline import compile_project

FIELDS=("bass","lead","drum")
PRESET_DIR=HERE.parent/"instruments"
DEST=HERE/"below_the_surface.editable.psgproj.json"


def build():
    source=json.loads((HERE/"below_the_surface.score.json").read_text(encoding="utf-8"))
    samples={}
    project=Project(title="Below the Surface (editable)",bpm=112.5,swing=56.25,
                    bars=16,loop_start=0,loop_end=16)
    for path in sorted(PRESET_DIR.glob("below_*.psginst.json")):
        i=int(path.name.split("_")[1]);entry=load_preset(path)
        samples[i]=entry.name
        project.instruments[entry.name]=entry.instrument
    if len(source)!=256 or set(samples)!=set(range(1,7)):
        raise ValueError("Unexpected original score or sample library")
    for ch,field in enumerate(FIELDS):
        clip=Clip(ch,0,bars=16,name=("Bass","Pluck / reply","PSG drums")[ch])
        for bar in range(16):
            rows=source[bar*16:bar*16+16]
            if any(row["bar"]!=bar+1 or row["step"]!=s+1 for s,row in enumerate(rows)):
                raise ValueError("Unexpected score positions")
            events=[(s,row[field]) for s,row in enumerate(rows) if row[field] is not None]
            for i,(step,event) in enumerate(events):
                sample,note,volume,*_=event
                stop=events[i+1][0] if i+1<len(events) else 16
                # The supplied tracker rows retain the preceding sample until
                # the next onset or bar entry. The software curve has its
                # original silent tail. Note 0 is C1 (MIDI 24).
                clip.notes.append(Note(bar*16+step,stop-step,note+24,samples[sample],volume))
        project.add_clip(clip)
    if compile_project(project).loop_ticks!=1707:
        raise ValueError("Unexpected editable loop timing")
    return project


def data_bytes():
    return (json.dumps(build().json_data(),ensure_ascii=False,indent=2)+"\n").encode("utf-8")


if __name__=="__main__":
    data=data_bytes()
    if "--check" in sys.argv:
        if DEST.read_bytes()!=data:
            raise SystemExit("Editable example out of date")
    else:
        DEST.write_bytes(data)
    print(f"{DEST.name}: 1707 ticks, 112.5 BPM, 56.25% swing")
