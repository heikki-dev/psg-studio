"""One real PSG channel, one drum hit per sixteenth-note step.

Instrument settings are ordinary editable presets; hits serialize as ordinary
notes. No hidden voices, implicit polyphony or destructive replacement of a
melodic note in a clip.
"""
import copy
from project import Note, Clip, Project, PRESETS, STEPS
from timeline import compile_region

# Preset names and fixed pitch for the tone portion of each hit.
HITS = {"Kick": ("PSG Kick", 36), "Snare": ("PSG Snare", 60), "Hat": ("PSG Hat", 72)}
HIT_BY_PRESET = {name: kind for kind, (name, _) in HITS.items()}


def step_hit(clip, step):
    """Return a known hit, None for empty, or 'Note' for occupied non-drum."""
    n = next((n for n in clip.notes if n.step <= step < n.step+n.length), None)
    if n is None:
        return None
    if n.step == step and n.length == 1:
        kind=HIT_BY_PRESET.get(n.instrument)
        if kind and n.pitch==HITS[kind][1]:
            return kind
    return "Note"


def edit_hit(project, clip, step, kind, volume):
    """Return a validated candidate project and selected clip index.

    A click on a hit toggles it off; a different hit replaces it, not layers
    on a second voice. Existing melodic/long notes must be edited in the
    piano roll. Validate actual shared noise usage before committing.
    """
    if kind not in HITS:
        raise ValueError("Choose Kick, Snare or Hat")
    if type(step) is not int or not 0 <= step < clip.bars*STEPS:
        raise ValueError("Step outside selected clip")
    if type(volume) is not int or not 0 <= volume <= 15:
        raise ValueError("Volume must be 0–15")
    index = next((i for i,c in enumerate(project.clips) if c is clip), None)
    if index is None:
        raise ValueError("Select an editable clip")
    occupied = step_hit(clip, step)
    if occupied == "Note":
        raise ValueError("Step contains a melodic or longer note; edit it in the piano roll")
    candidate = copy.deepcopy(project)
    target = candidate.clips[index]
    target.notes = [n for n in target.notes if n.step != step]
    if occupied != kind:
        name,pitch = HITS[kind]
        # Old projects may not include the new defaults. Never overwrite an
        # instrument the user has already tuned under that name.
        candidate.instruments.setdefault(name,copy.deepcopy(PRESETS[name]))
        target.notes.append(Note(step,1,pitch,name,volume))
    target.notes.sort(key=lambda n:n.step)
    candidate.validate()
    bar = clip.bar + step//STEPS
    compile_region(candidate,bar,bar+1)  # checks the real mixed noise register
    return candidate,index


def audition_hit(project, channel, kind, volume):
    """A short isolated PSG diagnostic hit; no changes to project data."""
    name,pitch = HITS[kind]
    p = Project(bpm=project.bpm,bars=1,loop_end=1,swing=project.swing)
    p.instruments[name] = copy.deepcopy(project.instruments.get(name,PRESETS[name]))
    p.add_clip(Clip(channel,0,notes=[Note(0,1,pitch,name,volume)]))
    t = compile_region(p,0,1)
    # A hit plus a little silence, so Play is not a full bar of silence.
    end = min(len(t.frames),max(15,p.grid()[1]+4))
    return t.region(0,0,end)
