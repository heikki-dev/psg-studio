"""A short, original diagnostic exercise for testing live PSG recording.

No imported music, no files overwritten. The open melody clip is ready to
record; all three real channels are ordinary editable arrangement clips.
"""
from project import Project, Clip, Note


def midi_starter():
    p=Project(title="MIDI starter",bpm=100,bars=2,loop_end=2)
    bass=Clip(0,0,bars=2,name="Bass")
    drums=Clip(2,0,bars=2,name="Drums")
    for bar in range(2):
        for beat in range(4):
            step=bar*16+beat*4
            # Repeated root diagnostic pulses, not a song arrangement.
            bass.notes.append(Note(step,2,45,"Bass",11))
            drums.notes.append(Note(step,1,36 if beat%2==0 else 60,
                                    "PSG Kick" if beat%2==0 else "PSG Snare",11))
            drums.notes.append(Note(step+2,1,72,"PSG Hat",8))
    p.add_clip(bass)
    p.add_clip(Clip(1,0,bars=2,name="Record melody"))
    p.add_clip(drums)
    return p.validate()
