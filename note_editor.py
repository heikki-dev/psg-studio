"""Transactional piano-roll note edits and exact isolated pitch preview."""
from copy import deepcopy
from project import Note, STEPS, validate_instrument
from timeline import Timeline, compile_region
from voice import apply_voice


def clip_index(project, clip):
    for i,c in enumerate(project.clips):
        if c is clip:
            return i
    raise ValueError("Select an editable clip")


def edit_note(project, clip, note=None, **changes):
    """Create or update one note; return a validated candidate and selections.

    A bad overlap, range or shared-noise edit never mutates the current score.
    """
    ci=clip_index(project,clip)
    candidate=deepcopy(project)
    target=candidate.clips[ci]
    if note is None:
        selected=Note(**changes)
        target.notes.append(selected)
    else:
        ni=next((i for i,n in enumerate(clip.notes) if n is note),None)
        if ni is None:
            raise ValueError("Select a note")
        selected=target.notes[ni]
        for k,v in changes.items():
            if k not in ("step","length","pitch","instrument","volume"):
                raise ValueError("Unknown note field: "+k)
            setattr(selected,k,v)
    candidate.validate()
    first=clip.bar+selected.step//STEPS
    end=clip.bar+(selected.step+selected.length+STEPS-1)//STEPS
    compile_region(candidate,first,end)
    target.notes.sort(key=lambda n:n.step)
    return candidate,ci,next(i for i,n in enumerate(target.notes) if n is selected)


def remove_note(project,clip,note):
    ci=clip_index(project,clip)
    ni=next((i for i,n in enumerate(clip.notes) if n is note),None)
    if ni is None:
        raise ValueError("Select a note")
    candidate=deepcopy(project)
    candidate.clips[ci].notes.pop(ni)
    candidate.validate()
    return candidate,ci,None


def audition_pitch(project,channel,pitch,instrument,volume):
    """300 ms isolated voice plus 80 ms release silence, no score mutation."""
    if channel not in range(3) or not 24<=pitch<=107 or not 0<=volume<=15:
        raise ValueError("Invalid pitch audition")
    inst=validate_instrument(project.instruments[instrument])
    frames=[]
    for i in range(19):
        regs=[0]*14
        regs[7]=63
        if i<15:
            regs[6]=apply_voice(regs,channel,pitch,volume,inst,i) or 0
        frames.append((0,tuple(regs)))
    return Timeline(frames,0,"Pitch audition").validate()
