import unittest
from starter import midi_starter
from project import Project
from timeline import compile_project, encode, codec
from audio import render

class StarterTests(unittest.TestCase):
    def test_original_diagnostic_starter_is_editable_valid_and_independent(self):
        p=midi_starter()
        self.assertEqual(p.bpm,100)
        self.assertEqual(p.loop_end,2)
        self.assertEqual([c.channel for c in p.clips],[0,1,2])
        self.assertEqual(p.clips[1].notes,[])
        tl=compile_project(p)
        self.assertTrue(all(r[9]==0 for _,r in tl.frames))
        self.assertTrue(any(r[8] for _,r in tl.frames))
        self.assertTrue(any(r[10] for _,r in tl.frames))
        self.assertEqual(codec.decode(encode(tl),len(tl.repeat(2))),tl.repeat(2))
        self.assertTrue(any(render(tl,2)))
        q=Project.from_data(p.json_data())
        self.assertEqual(p,q)
        q.clips[0].notes.clear()
        self.assertEqual(midi_starter(),p)
