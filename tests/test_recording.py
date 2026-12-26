"""Frame-clock recording and exact editable export, with isolated test notes."""
import unittest
from copy import deepcopy
from project import Project, Clip, Note
from recording import Take
from timeline import compile_project, encode, codec


def fill(take, spans):
    """Supply synthetic audio-frame observations, including silence."""
    for i in range(take.count_in+take.ticks):
        tick=i-take.count_in
        hit=next(((pitch,vol,tick==start) for start,end,pitch,vol in spans if start<=tick<end),None)
        take.capture(i,hit)


class RecordingTests(unittest.TestCase):
    def test_fractional_grid_same_pitch_retrigger_and_boundary(self):
        p=Project(bpm=137,bars=3,loop_end=3)
        clip=p.add_clip(Clip(1,1,notes=[Note(0,1,48)]))
        take=Take(p,clip,"Tone",True)
        g=take.grid
        fill(take,[(g[0],g[3]-1,60,8),(g[3]-1,g[5],60,8),
                   (g[5],g[6],64,9),(g[-1]-1,g[-1],62,7)])
        self.assertTrue(take.complete)
        self.assertEqual([(n.step,n.length,n.pitch,n.volume) for n in take.notes()],
                         [(0,3,60,8),(3,2,60,8),(5,1,64,9),(15,1,62,7)])
        candidate,index=take.candidate(p)
        self.assertEqual(index,0)
        self.assertEqual(p.clips[0].notes,[Note(0,1,48)])
        self.assertEqual(candidate.clips[0].notes,take.notes())

    def test_sequential_replacement_all_channels_and_export(self):
        p=Project(bpm=120,bars=1,loop_end=1)
        for ch in range(3):
            p.add_clip(Clip(ch,0,notes=[Note(0,1,48+ch)]))
        for ch in range(3):
            before=deepcopy(p)
            t=Take(p,p.clips[ch],"Tone")
            fill(t,[(t.grid[0],t.grid[4],60+ch,9),(t.grid[8],t.grid[10],65+ch,11)])
            p,index=t.candidate(p)
            self.assertEqual(index,ch)
            self.assertEqual([x for x in p.clips if x.channel!=ch],
                             [x for x in before.clips if x.channel!=ch])
        p=Project.from_data(p.json_data())
        tl=compile_project(p)
        self.assertEqual(codec.decode(encode(tl),len(tl.repeat(2))),tl.repeat(2))
        self.assertEqual(tl.frames[0][1][8:11],(9,9,9))

    def test_reject_empty_incomplete_underflow_changed_and_conflicting(self):
        p=Project(bpm=120,bars=1,loop_end=1)
        clip=p.add_clip(Clip(1,0,notes=[Note(0,1,48)]))
        p.add_clip(Clip(2,0,notes=[Note(0,4,48,"PSG Hat",15)]))
        original=p.json_data()
        t=Take(p,clip,"Tone")
        with self.assertRaisesRegex(ValueError,"Incomplete"):
            t.candidate(p)
        fill(t,[])
        with self.assertRaisesRegex(ValueError,"Empty"):
            t.candidate(p)
        t=Take(p,clip,"PSG Snare")
        fill(t,[(0,t.grid[4],60,15)])
        with self.assertRaisesRegex(ValueError,"Shared noise"):
            t.candidate(p)
        self.assertEqual(p.json_data(),original)
        t=Take(p,clip,"Tone")
        t.capture(0,(60,10,True),True)
        with self.assertRaisesRegex(ValueError,"underrun"):
            t.candidate(p)
        p.title="Changed"
        with self.assertRaisesRegex(ValueError,"changed"):
            t.candidate(p)
