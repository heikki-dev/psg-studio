"""Reproducible, original three-voice PSG compositions for Studio.

Run from any directory. --check compares generated files without writing.
The editable project includes a snapshot of every instrument used.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from instrument_library import load_preset
from project import Project, Clip, Note
from timeline import compile_project, encode


def preset(name):
    return load_preset(HERE.parent / "instruments" / (name + ".psginst.json"))


def compose(title, bpm, swing, sections, sounds):
    """Allocate one monophonic lane per hardware channel in each section."""
    entries = {key: preset(filename) for key, filename in sounds.items()}
    bars = sum(n for _, n in sections)
    project = Project(title=title, bpm=bpm, swing=swing, bars=bars,
                      loop_start=0, loop_end=bars,
                      instruments={e.name: e.instrument for e in entries.values()})
    return project, {key: e.name for key, e in entries.items()}


def add_section(project, instruments, name, start, lanes,
                lane_titles=("Bass", "Lead", "Comp & percussion")):
    """A lane is a list of bars; each event is (step, length, MIDI, patch, level)."""
    length = len(lanes[0])
    for channel, bars in enumerate(lanes):
        if len(bars) != length:
            raise ValueError("Mismatched section lengths")
        notes = [Note(i*16+s, n, p, instruments[patch], v)
                 for i, events in enumerate(bars) for s, n, p, patch, v in events]
        project.add_clip(Clip(channel, start, length,
                              name + " / " + lane_titles[channel],
                              notes))


def phrase(events, patch, level=13):
    return [(s, n, p, patch, level if i == 0 else level-1)
            for i, (s,n,p) in enumerate(events)]


def walking(pitches, patch="bass", volume=12):
    return [(i*4, 4, p, patch, volume if i % 2 == 0 else volume-1)
            for i,p in enumerate(pitches)]


def dream_piece(title, bpm, sections, bass, lower, upper):
    """Sparse two-hand score: exact owner's Organ on all three PSG voices.

    Each bass row is one (pitch, duration in sixteenth steps) or None for
    a continuation. Right-hand rows are independently timed single notes;
    lower and upper may overlap as a two-note chord. No drums or arpeggio
    pretending to be extra hardware. The original held-tail curve is kept.
    """
    p,inst=compose(title,bpm,50,sections,{"organ":"organ_xyz"})
    start=0
    for name,length in sections:
        end=start+length
        bass_lane=[[] if row is None else [(0,row[1],row[0],"organ",12)]
                   for row in bass[start:end]]
        lower_lane=[[(s,n,pitch,"organ",vol) for s,n,pitch,vol in row]
                    for row in lower[start:end]]
        upper_lane=[[(s,n,pitch,"organ",vol) for s,n,pitch,vol in row]
                    for row in upper[start:end]]
        add_section(p,inst,name,start,[bass_lane,lower_lane,upper_lane],
                    lane_titles=("Left hand","Right hand lower","Right hand melody"))
        start=end
    return p


# Add only current approved audition projects here. Retired compositions
# remain in Git history, not in the active builder.
TRACKS = {}


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2)+"\n").encode("utf-8")


def generated(slug):
    builder, style, description = TRACKS[slug]
    project = builder().validate()
    timeline = compile_project(project)
    binary = encode(timeline)
    if len(binary) > 8173:
        raise ValueError(f"{slug} exceeds one 8 KiB music bank")
    src = json_bytes(project.json_data())
    meta = {"title":project.title, "style":style, "description":description,
            "source_type":"psg_studio_original", "provenance":"Original composition created for PSG Studio; no imported recording or melody.",
            "source_file":slug+".psgproj.json", "source_sha256":sha256(src).hexdigest(),
            "lvgm_sha256":sha256(binary).hexdigest(), "bpm":project.bpm,
            "intro_ticks":timeline.intro, "loop_ticks":timeline.loop_ticks,
            "bytes":len(binary), "sample_rate":44100}
    return {slug+".psgproj.json":src,slug+".lvgm":binary,slug+".lvgm.json":json_bytes(meta)},meta


def checked_bytes(path):
    """JSON source hashes are canonical LF even in a Windows CRLF checkout."""
    raw=Path(path).read_bytes()
    return raw.replace(b"\r\n",b"\n") if Path(path).suffix==".json" else raw


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("tracks", nargs="*", choices=None, metavar="SLUG")
    args=parser.parse_args()
    for slug in args.tracks or TRACKS:
        files,meta=generated(slug)
        for name,data in files.items():
            dest=HERE/name
            if args.check:
                if not dest.is_file() or checked_bytes(dest)!=data:
                    raise SystemExit(f"Out of date: {name}")
            else:
                dest.write_bytes(data)
        print(f"{meta['title']}: {meta['loop_ticks']/50:.2f} s, {meta['bytes']} B")


if __name__=="__main__":
    main()
