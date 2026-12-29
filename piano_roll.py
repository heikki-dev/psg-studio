"""A combined three-voice view over ordinary Project clips and notes.

All positions in this module are absolute sixteenth-note steps. The existing
version-1 arrangement remains the source of truth; no parallel MIDI score or
extra PSG voices are introduced. Edits return a validated private candidate.
"""
from copy import deepcopy
from dataclasses import dataclass

from note_editor import clip_index
from project import Clip, Note, PIANO_HIGH, PIANO_LOW, STEPS, TRACKS
from timeline import compile_region


@dataclass(frozen=True)
class PianoNote:
    clip_index: int
    note_index: int
    channel: int
    step: int
    length: int
    pitch: int
    instrument: str
    volume: int


def piano_notes(project):
    """Render all three lanes in one absolute ruler, including unison notes."""
    notes = [
        PianoNote(ci, ni, clip.channel, clip.bar * STEPS + note.step,
                  note.length, note.pitch, note.instrument, note.volume)
        for ci, clip in enumerate(project.clips)
        for ni, note in enumerate(clip.notes)
    ]
    return sorted(notes, key=lambda n: (n.step, n.pitch, n.channel, n.clip_index, n.note_index))


def _free_channels(project, start, end):
    occupied = {
        n.channel for n in piano_notes(project)
        if n.step < end and start < n.step + n.length
    }
    return tuple(c for c in range(len(TRACKS)) if c not in occupied)


def _target_clip(project, channel, start, end):
    """Find/create the minimum bar range. Join only overlapping clip ranges.

    The note may extend across clip boundaries. Preserve every existing
    absolute note onset, pitch, duration, volume and instrument; other
    channels/ranges remain untouched. Unrelated adjacent clips are not merged.
    """
    first = start // STEPS
    last = (end + STEPS - 1) // STEPS
    overlaps = [
        (i, c) for i, c in enumerate(project.clips)
        if c.channel == channel and c.bar < last and first < c.bar + c.bars
    ]
    if len(overlaps) == 1:
        _, c = overlaps[0]
        if c.bar <= first and last <= c.bar + c.bars:
            return c
    if not overlaps:
        c = Clip(channel, first, last-first, f"Piano {TRACKS[channel]}")
        project.clips.append(c)
        return c
    merged_first = min([first] + [c.bar for _, c in overlaps])
    merged_last = max([last] + [c.bar + c.bars for _, c in overlaps])
    name = overlaps[0][1].name if len(overlaps) == 1 else f"Piano {TRACKS[channel]}"
    merged = Clip(channel, merged_first, merged_last-merged_first, name)
    for _, c in overlaps:
        for note in c.notes:
            n = deepcopy(note)
            n.step += (c.bar - merged_first) * STEPS
            merged.notes.append(n)
    indices = {i for i, _ in overlaps}
    at = min(indices)
    project.clips = [c for i, c in enumerate(project.clips) if i not in indices]
    project.clips.insert(at, merged)
    return merged


def edit_piano_note(project, clip=None, note=None, *, channel=None, step=None,
                    length=None, pitch=None, instrument=None, volume=None):
    """Place or edit an absolute note, returning (candidate, clip index, note index).

    Automatic allocation prefers the edited note's existing physical voice,
    then the lowest free voice. An explicit A/B/C selection never moves
    another note out of its way. A fourth simultaneous voice fails without
    changing the original, even if an existing note overlaps only partially.
    """
    project.validate()
    candidate = deepcopy(project)
    prefer = None
    if note is not None:
        ci = clip_index(project, clip)
        ni = next((i for i, n in enumerate(clip.notes) if n is note), None)
        if ni is None:
            raise ValueError("Select a note from the current project")
        prefer = clip.channel
        step = clip.bar * STEPS + note.step if step is None else step
        length = note.length if length is None else length
        pitch = note.pitch if pitch is None else pitch
        instrument = note.instrument if instrument is None else instrument
        volume = note.volume if volume is None else volume
        candidate.clips[ci].notes.pop(ni)
    else:
        length = 1 if length is None else length
        volume = 12 if volume is None else volume
        instrument = "Tone" if instrument is None else instrument
    if type(step) is not int or type(length) is not int or not 0 <= step < step+length <= project.bars * STEPS:
        raise ValueError("Note must fit within the project timeline")
    if type(pitch) is not int or not PIANO_LOW <= pitch <= PIANO_HIGH:
        raise ValueError("MIDI pitch is outside the piano range")
    if type(volume) is not int or not 0 <= volume <= 15:
        raise ValueError("PSG volume must be 0–15")
    if not isinstance(instrument, str) or instrument not in candidate.instruments:
        raise ValueError("Choose a saved instrument")
    free = _free_channels(candidate, step, step+length)
    if channel is not None:
        if type(channel) is not int or channel not in range(len(TRACKS)):
            raise ValueError("Voice must be Auto or PSG A/B/C")
        if channel not in free:
            raise ValueError(f"PSG {TRACKS[channel]} is occupied for this interval")
    elif not free:
        raise ValueError("All three PSG voices are occupied; move or shorten a note")
    elif prefer in free:
        channel = prefer
    else:
        channel = free[0]
    target = _target_clip(candidate, channel, step, step+length)
    selected = Note(step-target.bar*STEPS, length, pitch, instrument, volume)
    target.notes.append(selected)
    target.notes.sort(key=lambda n: n.step)
    candidate.validate()
    # Shared PSG noise conflicts are checked by the production compiler.
    first, end = step // STEPS, (step+length+STEPS-1) // STEPS
    compile_region(candidate, first, end)
    ci = next(i for i, c in enumerate(candidate.clips) if c is target)
    ni = next(i for i, n in enumerate(target.notes) if n is selected)
    return candidate, ci, ni
