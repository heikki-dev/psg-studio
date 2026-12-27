"""Exact shared straight/swing timing and the original editable source example."""
from fractions import Fraction
from pathlib import Path
import json
import subprocess
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from audio import render, SAMPLES_PER_TICK
from drums import audition_hit
from live_audio import LiveBacking, LiveVoice
from project import Project, Clip, Note
from recording import Take
from timeline import compile_project, compile_region, import_pt3, encode, codec
from timing import Grid, parse_decimal, step_tick, step_position
ROOT=Path(__file__).resolve().parents[1]


class TimingTests(unittest.TestCase):
    def test_integer_legacy_and_fractional_validation(self):
        for bpm in (30,65,100,112,113,137,200,240):
            boundaries=Grid(bpm).boundaries(256)
            self.assertEqual(boundaries,tuple(round(Fraction(s*60*50,bpm*4)) for s in range(257)))
        p=Project()
        self.assertNotIn("swing",p.json_data())
        self.assertEqual(Project.from_data(p.json_data()),p)
        self.assertEqual(parse_decimal("112.50",30,240,"BPM"),112.5)
        self.assertEqual(parse_decimal("120.00",30,240,"BPM"),120)
        for val in (True,"112.5",112.555,29.99,240.01,float("nan"),float("inf")):
            with self.assertRaises(ValueError):Project(bpm=val).validate()
        for val in (False,49.99,75.01,"56.25",50.001):
            with self.assertRaises(ValueError):Project(swing=val).validate()
        for bpm in (30,65.25,112.5,137.01,240):
            for swing in (50,56.25,66.67,75):
                p=Project(bpm=bpm,swing=swing,bars=128)
                grid=p.grid()
                self.assertEqual(grid[::2],Grid(bpm).boundaries(128*16)[::2])
                self.assertTrue(all(b>a for a,b in zip(grid,grid[1:])))
                self.assertEqual(Project.from_data(p.json_data()),p)

    def test_swing_exact_source_grid_and_inverse(self):
        p=Project(bpm=112.5,swing=56.25,bars=16,loop_end=16)
        grid=p.grid()
        # Original 60Hz 9:7 step pair converted cumulatively to 50Hz.
        source=tuple(((s//2*16+s%2*9)*5+3)//6 for s in range(257))
        self.assertEqual(grid,source)
        self.assertEqual(grid[-1],1707)
        for index,tick in enumerate(grid):
            self.assertEqual(step_position(tick,grid),index)
        self.assertAlmostEqual(step_position(4,grid),.5)
        self.assertAlmostEqual(step_position(10,grid),1+2/5)

    def test_compile_preview_backing_recording_at_absolute_phase(self):
        p=Project(bpm=112.5,swing=56.25,bars=5,loop_start=2,loop_end=5)
        p.add_clip(Clip(0,0,bars=5,notes=[Note(30,8,36,"Bass",12),Note(47,1,40,"Bass",9)]))
        c=p.add_clip(Clip(1,2,bars=2,notes=[]))
        p.add_clip(Clip(2,2,bars=2,notes=[Note(1,2,48,"PSG Hat",11)]))
        grid=p.grid()
        full=compile_project(p)
        self.assertEqual(full.intro,grid[32])
        clip=compile_region(p,2,4)
        self.assertEqual(clip.frames,full.frames[grid[32]:grid[64]])
        backing=LiveBacking(p,1,2,4)
        take=Take(p,c,"Tone",True)
        self.assertEqual(backing.start_tick,grid[32])
        self.assertEqual(take.grid,[t-grid[32] for t in grid[32:65]])
        self.assertEqual(take.ticks,backing.ticks)
        live=LiveVoice();live.configure(1,p.instruments["Tone"],15)
        rendered=[]
        for i in range(take.count_in+take.ticks):
            tick=i-take.count_in
            if tick==take.grid[1]:live.note_on(60,127)
            if tick==take.grid[3]:live.note_off(60)
            if tick==take.grid[15]:live.note_on(64,127)
            if tick==take.grid[18]:live.note_off(64)
            active=live._active()
            take.capture(i,None if active is None else (active,live.held[active][0],live.age==0))
            frame,conflict=backing.mix(live.frame(),i%backing.ticks)
            self.assertFalse(conflict)
            if tick>=0:rendered.append(frame)
        self.assertEqual(take.notes(),[Note(1,2,60,"Tone",15),Note(15,3,64,"Tone",15)])
        candidate,_=take.candidate(p)
        self.assertEqual(compile_region(candidate,2,4).frames,rendered)
        expected=compile_project(candidate)
        self.assertEqual(codec.decode(encode(expected),len(expected.repeat(3))),expected.repeat(3))
        hit=audition_hit(p,2,"Hat",15)
        self.assertTrue(all(r[8+2]==0 for _,r in hit.frames[p.grid()[1]:]))

    def test_original_editable_example_matches_onset_amplitude_and_audible_mix(self):
        base=ROOT/"examples/prisoner"
        subprocess.run([sys.executable,str(base/"build_editable.py"),"--check"],check=True,capture_output=True)
        p=Project.from_data(json.loads((base/"below_the_surface.editable.psgproj.json").read_text(encoding="utf-8")))
        score=json.loads((base/"below_the_surface.score.json").read_text(encoding="utf-8"))
        self.assertEqual((p.bpm,p.swing,p.bars),(112.5,56.25,16))
        original=import_pt3(base/"below_the_surface.pt3")
        editable=compile_project(p)
        self.assertEqual((original.loop_ticks,editable.loop_ticks),(1707,1707))
        self.assertEqual(editable.intro,0)
        # Exact supplied note events (all three lanes). The note duration is
        # the supplied tracker hold until another onset or the next bar.
        for ch,field in enumerate(("bass","lead","drum")):
            expected=[(k,event[1]+24,event[2]) for k,row in enumerate(score)
                      if (event:=row[field]) is not None]
            actual=[(n.step,n.pitch,n.volume) for n in p.clips[ch].notes]
            self.assertEqual(actual,expected)
        active=tones=0
        for (_,a),(_,b) in zip(original.frames,editable.frames):
            self.assertEqual(a[8:11],b[8:11])  # every PSG amplitude tick
            for ch in range(3):
                if not a[8+ch]:continue
                active+=1
                mask=(1<<ch)|(1<<(ch+3))
                self.assertEqual(a[7]&mask,b[7]&mask)
                if not a[7]&(1<<(ch+3)):self.assertEqual(a[6],b[6])
                if not a[7]&(1<<ch):
                    tones+=1
                    # The PT3 note table is not the Studio's A440 period
                    # formula. Audible periods intentionally differ.
                    self.assertNotEqual(a[2*ch] | a[2*ch+1]<<8,b[2*ch] | b[2*ch+1]<<8)
        self.assertEqual((active,tones),(1845,1467))
        stream=encode(editable)
        self.assertEqual(codec.decode(stream,len(editable.repeat(3))),editable.repeat(3))
        self.assertEqual(len(stream),1705)
        pa,pb=render(original,2),render(editable,2)
        self.assertEqual(len(pa),len(pb))
        self.assertEqual(len(pb),3414*SAMPLES_PER_TICK*2)
        self.assertNotEqual(pa,pb)  # no claim of bit-identical audio
