import unittest
from note_editor import edit_note, remove_note, audition_pitch
from project import Project, Clip, Note
from timeline import compile_region, period
from audio import render

class NoteEditTests(unittest.TestCase):
    def test_create_move_resize_copy_remove_and_exact_preview(self):
        p=Project(bpm=120,bars=2,loop_end=2)
        c=p.add_clip(Clip(0,1,notes=[]))
        p.add_clip(Clip(2,1,notes=[Note(0,1,60,"PSG Hat")]))
        before=p.json_data()
        nextp,ci,ni=edit_note(p,c,step=0,length=4,pitch=36,instrument="Bass",volume=12)
        self.assertEqual(p.json_data(),before)
        c=nextp.clips[ci]; n=c.notes[ni]
        changed,ci,ni=edit_note(nextp,c,n,step=2,length=3,pitch=38)
        self.assertEqual(changed.clips[ci].notes,[Note(2,3,38,"Bass",12)])
        self.assertEqual(nextp.clips[0].notes,[Note(0,4,36,"Bass",12)])
        c=changed.clips[ci]
        copied,ci,ni=edit_note(changed,c,step=5,length=3,pitch=38,instrument="Bass",volume=12)
        self.assertEqual(len(copied.clips[ci].notes),2)
        self.assertEqual(copied.clips[1],p.clips[1])
        deleted,ci,_=remove_note(copied,copied.clips[ci],copied.clips[ci].notes[ni])
        self.assertEqual(deleted,changed)
        preview=audition_pitch(changed,0,38,"Bass",12)
        # Match the first 15 ticks of the same single-voice arrangement.
        reference=Project(bpm=120,bars=1,loop_end=1)
        reference.add_clip(Clip(0,0,notes=[Note(0,4,38,"Bass",12)]))
        self.assertEqual(preview.frames[:15],compile_region(reference,0,1).frames[:15])
        self.assertTrue(all(r[8:11]==(0,0,0) for _,r in preview.frames[15:]))
        self.assertTrue(any(render(preview,1)))

    def test_bad_edits_preserve_original(self):
        p=Project(bars=1,loop_end=1)
        c=p.add_clip(Clip(1,0,notes=[Note(0,2,60),Note(4,2,64)]))
        p.add_clip(Clip(2,0,notes=[Note(0,2,60,"PSG Hat",15)]))
        before=p.json_data()
        for change in (dict(step=3),dict(length=5),dict(pitch=108),
                       dict(instrument="PSG Snare")):
            with self.assertRaises(ValueError):
                edit_note(p,c,c.notes[0],**change)
            self.assertEqual(p.json_data(),before)
