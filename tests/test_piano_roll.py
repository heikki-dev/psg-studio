"""Combined view transactions use the real three-channel arrangement model."""
import sys
import unittest
from pathlib import Path
from copy import deepcopy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from piano_roll import edit_piano_note, piano_notes
from project import Project, Clip, Note
from timeline import compile_project


class PianoRollModel(unittest.TestCase):
    def edit(self, p, **kw):
        return edit_piano_note(p, **kw)[0]

    def test_create_three_voices_in_blank_project_and_reject_fourth(self):
        p = Project(bars=4, loop_end=4)
        blank = deepcopy(p)
        for pitch in (60, 64, 67):
            p = self.edit(p, step=4, length=8, pitch=pitch, instrument="Organ")
        self.assertEqual(len(blank.clips), 0)
        self.assertEqual([(n.channel, n.pitch) for n in piano_notes(p)], [(0,60),(1,64),(2,67)])
        before = p.json_data()
        with self.assertRaisesRegex(ValueError, "All three"):
            self.edit(p, step=5, length=2, pitch=71)
        self.assertEqual(before, p.json_data())
        # Exact adjacent onset after a note's exclusive end is valid.
        p = self.edit(p, step=12, length=4, pitch=71)
        self.assertEqual(piano_notes(p)[-1].channel, 0)

    def test_explicit_voice_rejects_overlap_even_when_other_voice_free(self):
        p = self.edit(Project(), step=0, length=8, pitch=60, channel=2)
        with self.assertRaisesRegex(ValueError, "PSG C is occupied"):
            self.edit(p, step=4, length=8, pitch=64, channel=2)
        c, n = p.clips[0], p.clips[0].notes[0]
        moved, ci, ni = edit_piano_note(p, c, n, step=8, length=12, pitch=61)
        self.assertEqual(moved.clips[ci].channel, 2)
        self.assertEqual(moved.clips[ci].notes[ni].pitch, 61)

    def test_auto_move_reallocates_only_selected_note(self):
        p = Project()
        p.add_clip(Clip(0, 0, 2, "Bass", [Note(0,4,48,"Bass",10), Note(8,4,52,"Bass",13)]))
        p.add_clip(Clip(1, 0, 2, "Lead", [Note(0,8,69,"Organ",12)]))
        old = p.json_data()
        moved, ci, ni = edit_piano_note(p, p.clips[0], p.clips[0].notes[1], step=2)
        selected = moved.clips[ci].notes[ni]
        self.assertEqual((moved.clips[ci].channel, selected.pitch, selected.length,
                          selected.instrument, selected.volume), (2,52,4,"Bass",13))
        self.assertEqual(p.json_data(), old)
        self.assertIn((0,48),( (n.channel,n.pitch) for n in piano_notes(moved)))
        self.assertIn((1,69),( (n.channel,n.pitch) for n in piano_notes(moved)))

    def test_cross_clip_note_merges_only_touched_ranges(self):
        p = Project(bars=4, loop_end=4)
        p.add_clip(Clip(0,0,1,"First",[Note(0,4,48)]))
        p.add_clip(Clip(0,1,1,"Second",[Note(8,4,50)]))
        p.add_clip(Clip(0,2,1,"Third",[Note(0,4,52)]))
        p.add_clip(Clip(1,1,1,"Other",[Note(0,4,72)]))
        q = self.edit(p,channel=0,step=14,length=6,pitch=60)
        self.assertEqual([(n.channel,n.step,n.pitch,n.length) for n in piano_notes(q)],
                         [(0,0,48,4),(0,14,60,6),(1,16,72,4),(0,24,50,4),(0,32,52,4)])
        self.assertEqual(q.clips[-2:],p.clips[-2:])
        self.assertEqual(len(q.clips),3)
        self.assertEqual(len(p.clips),4)
        reopened=Project.from_data(q.json_data())
        self.assertEqual(piano_notes(reopened),piano_notes(q))
        self.assertEqual(compile_project(reopened).frames,compile_project(q).frames)

    def test_unison_chord_stays_independently_addressable(self):
        p=Project()
        for ch in range(3):
            p=self.edit(p,step=0,length=4,pitch=60,channel=ch)
        refs=piano_notes(p)
        self.assertEqual([r.channel for r in refs],[0,1,2])
        r=refs[1]; c=p.clips[r.clip_index]
        q,ci,ni=edit_piano_note(p,c,c.notes[r.note_index],pitch=62)
        self.assertEqual(q.clips[ci].channel,1)
        self.assertEqual([n.pitch for n in piano_notes(q)],[60,60,62])

    def test_shared_noise_and_invalid_ranges_are_atomic(self):
        p=self.edit(Project(),step=0,length=4,pitch=60,channel=0,instrument="Noise hat")
        before=p.json_data()
        with self.assertRaisesRegex(ValueError,"Shared noise"):
            self.edit(p,step=0,length=4,pitch=60,channel=1,instrument="Noise drum")
        for kw in (dict(step=-1,length=1,pitch=60),
                   dict(step=127,length=2,pitch=60),
                   dict(step=1,length=1,pitch=109)):
            with self.assertRaises(ValueError):
                self.edit(p,**kw)
        self.assertEqual(p.json_data(),before)


if __name__ == "__main__":
    unittest.main()
