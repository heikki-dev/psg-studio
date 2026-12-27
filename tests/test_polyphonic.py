"""Diagnostic keyboard notes, exact register/PCM, and atomic polyphonic take."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from poly_voice import PolyVoice
from live_audio import LiveVoice, LiveMonitor, LiveBacking, NativeChip
from project import Project, Clip, Note, PRESETS, PIANO_LOW, PIANO_HIGH
from recording import PolyTake
from timeline import compile_project, compile_region, encode, codec
from voice import period
from audio import render


class PolyTests(unittest.TestCase):
    def test_allocation_steal_retrigger_pedal_and_range(self):
        for count in (2,3):
            v=PolyVoice(count)
            v.configure(0,PRESETS["Tone"],15)
            for i in range(count):
                self.assertTrue(v.note_on(60+i,127))
            self.assertEqual([n.channel for n in v.held.values()],list(range(count)))
            v.frame();v.frame()
            v.note_on(60,85)
            self.assertEqual(v.held[60].channel,0)
            self.assertEqual(v.held[60].age,0)
            self.assertEqual(v.held[61].age,2)
            v.sustain(True);v.note_off(60)
            self.assertIn(60,v.sustained)
            v.note_on(70,127)
            self.assertNotIn(60,v.held)  # prefer pedal-held to physically held
            self.assertEqual(v.held[70].channel,0)
            v.note_off(61);v.sustain(False)
            self.assertNotIn(61,v.held);self.assertIn(70,v.held)
            v.note_on(71,127)
            self.assertEqual(v.held[71].channel,1)
            oldest=next(iter(v.held))
            channel=v.held[oldest].channel
            v.note_on(72,127)
            self.assertNotIn(oldest,v.held)
            self.assertEqual(v.held[72].channel,channel)
            v.note_off(oldest)
            self.assertIn(72,v.held)
            self.assertFalse(v.note_on(PIANO_LOW-1,127))
            self.assertFalse(v.note_on(PIANO_HIGH+1,127))
            v.clear()
            for pitch in range(PIANO_LOW,PIANO_HIGH+1):
                self.assertTrue(v.note_on(pitch,127))
                r=v.frame()[1]
                self.assertEqual(r[0]|r[1]<<8,period(pitch))
                v.note_off(pitch)
            v.note_on(60,127);v.note_on(60,0)
            self.assertEqual(v.frame()[1][8:11],(0,0,0))
            v.note_on(60,127);v.sustain(True);v.clear()
            self.assertFalse(v.pedal)
            self.assertEqual(v.frame()[1][8:11],(0,0,0))

    def test_poly_exact_registers_pcm_and_independent_envelopes(self):
        p=Project(bpm=112.5,swing=56.25,bars=1,loop_end=1)
        p.instruments["Soft"]={**PRESETS["Tone"],"volume_curve":[15,9,0,7],
                               "volume_loop_start":1,"period_curve":[4,-2,0]}
        for ch,note in enumerate((Note(0,8,21,"Soft",15),Note(1,4,60,"Soft",15),
                                   Note(2,7,108,"Soft",15))):
            p.add_clip(Clip(ch,0,notes=[note]))
        v=PolyVoice(3);v.configure(0,p.instruments["Soft"],15)
        grid=p.grid()
        actual=[]
        for i in range(grid[-1]):
            for clip in p.clips:
                n=clip.notes[0]
                if i==grid[n.step]:v.note_on(n.pitch,127)
                if i==grid[n.step+n.length]:v.note_off(n.pitch)
            actual.append(v.frame())
        t=compile_project(p)
        self.assertEqual(actual,t.frames)
        with NativeChip() as chip:
            pcm=b"".join(chip.render(f) for f in actual)
        self.assertEqual(pcm,render(t,1))
        self.assertEqual(codec.decode(encode(t),len(t.repeat(3))),t.repeat(3))

    def test_shared_noise_and_draft_snapshot(self):
        v=PolyVoice(3)
        v.configure(0,PRESETS["Noise drum"],15);v.note_on(40,127)
        v.configure(0,PRESETS["Noise hat"],15);v.note_on(60,127)
        v.configure(0,{**PRESETS["Noise drum"],"noise_period":3},15);v.note_on(64,127)
        r=v.frame()[1]
        self.assertTrue(v.noise_conflict)
        self.assertEqual(r[6],13)
        self.assertEqual(r[8:11],(15,0,15))
        self.assertTrue(r[7]&(1<<5))  # C tone survives but no conflicting noise
        v.note_off(40)
        r=v.frame()[1]
        self.assertFalse(v.noise_conflict)
        self.assertEqual(r[6],3)
        self.assertGreater(r[9],0);self.assertGreater(r[10],0)
        v.clear()
        self.assertFalse(v.noise_conflict)

    def test_monitor_requires_solo_and_mode_change_after_stop(self):
        p=Project(bars=1,loop_end=1)
        m=LiveMonitor()
        m.configure(0,PRESETS["Tone"],15,3)
        with self.assertRaises(ValueError):m.start(LiveBacking(p,0,0,1))
        m.running=True
        with self.assertRaises(ValueError):m.configure(0,PRESETS["Tone"],15,1)
        m.running=False
        m.configure(2,PRESETS["Tone"],15)
        self.assertIsInstance(m.voice,LiveVoice)
        self.assertEqual(m.voice.channel,2)


class PolyRecordingTests(unittest.TestCase):
    def test_atomic_two_voice_recording_exact_grid_and_unchanged_other_content(self):
        p=Project(bpm=112.5,swing=56.25,bars=4,loop_end=4)
        p.add_clip(Clip(0,0,notes=[Note(0,1,55)]))
        a=p.add_clip(Clip(0,1,notes=[Note(0,1,50)]))
        c=p.add_clip(Clip(2,1,notes=[Note(0,4,48,"Bass",10)]))
        p.add_clip(Clip(1,3,notes=[Note(3,1,70)]))
        before=p.json_data()
        take=PolyTake(p,a,"Tone",2,True)
        v=PolyVoice(2);v.configure(0,PRESETS["Tone"],15)
        g=take.grid
        frames=[]
        for i in range(take.count_in+take.ticks):
            tick=i-take.count_in
            if tick==0:v.note_on(60,127);v.note_on(64,127)
            if tick==g[3]:v.note_off(60)
            if tick==g[6]:v.note_off(64)
            if tick==g[7]:v.note_on(62,127)
            if tick==g[9]:v.note_off(62)
            take.capture(i,v.capture_state(reset=tick==0))
            frame=v.frame()
            if tick>=0:frames.append(frame)
        self.assertTrue(take.complete)
        candidate,index=take.candidate(p)
        self.assertEqual(p.json_data(),before)
        self.assertEqual(candidate.clips[index].notes,[Note(0,3,60,"Tone",15),Note(7,2,62,"Tone",15)])
        b=next(c for c in candidate.clips if c.channel==1 and c.bar==1)
        self.assertEqual(b.notes,[Note(0,6,64,"Tone",15)])
        self.assertEqual(candidate.clips[2],c)
        self.assertEqual(candidate.clips[0],p.clips[0])
        self.assertEqual(candidate.clips[3],p.clips[3])
        self.assertEqual(compile_region(candidate,1,2,exclude=(2,)).frames,frames)
        t=compile_project(Project.from_data(candidate.json_data()))
        self.assertEqual(codec.decode(encode(t),len(t.repeat(2))),t.repeat(2))

    def test_reject_partial_overlap_empty_dropout_changed_or_conflict(self):
        p=Project(bpm=120,bars=4,loop_end=4)
        target=p.add_clip(Clip(0,1,bars=2,notes=[Note(0,2,48)]))
        p.add_clip(Clip(1,0,bars=2))
        with self.assertRaisesRegex(ValueError,"aligned"):
            PolyTake(p,target,"Tone",2)
        p.clips.pop()
        p.add_clip(Clip(2,1,bars=2,notes=[Note(0,4,48,"PSG Hat")]))
        before=p.json_data()
        t=PolyTake(p,target,"Tone",3)
        with self.assertRaisesRegex(ValueError,"Incomplete"):t.candidate(p)
        for i in range(t.ticks):t.capture(i,(None,None,None))
        with self.assertRaisesRegex(ValueError,"Empty"):t.candidate(p)
        t=PolyTake(p,target,"Tone",3)
        t.capture(0,((60,15,True),None,None),True)
        self.assertFalse(t.complete)
        with self.assertRaisesRegex(ValueError,"underrun"):t.candidate(p)
        t=PolyTake(p,target,"PSG Snare",2)
        for i in range(t.ticks):
            t.capture(i,((60,15,i==0),None,None) if i<t.grid[4] else (None,None,None))
        with self.assertRaisesRegex(ValueError,"Shared noise"):t.candidate(p)
        self.assertEqual(p.json_data(),before)
        p.title="Changed"
        with self.assertRaisesRegex(ValueError,"changed"):t.candidate(p)

    def test_three_lanes_can_replace_empty_captured_lane(self):
        p=Project(bars=1,loop_end=1)
        a=p.add_clip(Clip(0,0,notes=[Note(0,1,60)]))
        p.add_clip(Clip(1,0,notes=[Note(0,1,62)]))
        p.add_clip(Clip(2,0,notes=[Note(0,1,64)]))
        t=PolyTake(p,a,"Tone",3)
        for i in range(t.ticks):
            t.capture(i,((21,15,i==0),None,(108,15,i==0)) if i<t.grid[1] else (None,None,None))
        c,_=t.candidate(p)
        self.assertEqual([x.notes for x in c.clips],[[Note(0,1,21,"Tone",15)],[],[Note(0,1,108,"Tone",15)]])
        self.assertTrue(all(x.notes for x in p.clips))
