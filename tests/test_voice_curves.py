"""Diagnostic single pitches and isolated noise tests for shared PSG curves."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from audio import render
from live_audio import LiveBacking, LiveVoice, NativeChip, velocity_volume
from note_editor import audition_pitch
from project import Clip, Note, PRESETS, Project, validate_instrument, write_json
from recording import Take
from timeline import Timeline, compile_project, compile_region, codec, encode, raw_dump, step_tick
from voice import MAX_CURVE_TICKS, apply_voice, curve_value, period, voice_period, voice_volume


def curved(**extra):
    return {**PRESETS["Tone"], "volume_curve":[15,9,0,6],
            "volume_loop_start":1, "period_curve":[90,-30,10], **extra}


def regs_for(inst,age,volume=15,pitch=60,ch=0):
    regs=[0]*14
    regs[7]=63
    regs[6]=apply_voice(regs,ch,pitch,volume,inst,age) or 0
    return tuple(regs)


class Curves(unittest.TestCase):
    def test_old_presets_and_project_bit_exact(self):
        # Recorded on the previous released main, a diagnostic for every
        # default preset; not a new composition.
        p=Project(bpm=137,bars=4,loop_start=1,loop_end=4)
        p.add_clip(Clip(0,0,bars=4,notes=[Note(4*i,4,36+3*i,name,5+i)
                                          for i,name in enumerate(PRESETS)]))
        p.add_clip(Clip(1,1,bars=2,notes=[Note(0,7,60,"Organ",12),Note(12,4,67,"Pluck",9)]))
        p.add_clip(Clip(2,0,bars=4,notes=[Note(0,16,43,"Bass",15),Note(24,16,36,"Tone",8)]))
        t=compile_project(p)
        self.assertEqual((len(t.frames),t.intro),(350,88))
        self.assertEqual(sha256(raw_dump(t.repeat(3))).hexdigest(),
                         "cd0a3afe67e416723977bf0448901b1bb2824c28899a6e12307b4a0035695426")
        self.assertEqual(p.json_data(), Project.from_data(p.json_data()).json_data())
        self.assertNotIn("volume_curve",p.instruments["Tone"])

    def test_schema_bounds_and_loop_indices(self):
        self.assertEqual(validate_instrument(curved()),curved())
        for fields in ({"volume_curve":[]},{"volume_curve":[1]*(MAX_CURVE_TICKS+1)},
                       {"volume_curve":[True]},{"volume_curve":None},
                       {"volume_curve":[-1]},{"volume_curve":[16]},
                       {"period_curve":[4095]},{"period_curve":[-4095]},
                       {"period_curve":[0.5]},{"period_curve":"0"},
                       {"period_curve":[0],"period_loop_start":1},
                       {"volume_loop_start":-1},{"volume_loop_start":True},
                       {"volume_loop_start":4}):
            with self.subTest(fields=fields),self.assertRaises(ValueError):
                validate_instrument(curved(**fields))
        with self.assertRaises(ValueError):
            validate_instrument({**PRESETS["Tone"],"period_loop_start":0})
        self.assertEqual(validate_instrument(curved(volume_loop_start=None))["volume_loop_start"],None)
        self.assertEqual(len(validate_instrument(curved(volume_curve=[15]*MAX_CURVE_TICKS,
            volume_loop_start=MAX_CURVE_TICKS-1))["volume_curve"]),MAX_CURVE_TICKS)

    def test_independent_curve_repeat_hold_and_register_clamp(self):
        inst=curved()
        self.assertEqual([curve_value(inst,"volume",i) for i in range(9)],
                         [15,9,0,6,9,0,6,9,0])
        self.assertEqual([curve_value(inst,"period",i) for i in range(7)],
                         [90,-30,10,10,10,10,10])
        self.assertEqual(curve_value(inst,"volume",1000000),9)
        self.assertEqual([voice_volume(10,inst,i) for i in range(7)],[10,6,0,4,6,0,4])
        self.assertEqual(voice_volume(0,inst,0),0)
        self.assertEqual(voice_period(60,inst,0),period(60)+90)
        self.assertEqual(voice_period(60,inst,1),period(60)-30)
        self.assertEqual(voice_period(107,curved(period_curve=[-4094]),0),1)
        self.assertEqual(voice_period(24,curved(period_curve=[4094]),0),4095)
        self.assertEqual(regs_for(inst,2),(0,0,0,0,0,0,0,63,0,0,0,0,0,0))
        v=curved(period_curve=[-2,2],period_loop_start=0)
        self.assertEqual([voice_period(60,v,i) for i in range(6)],
                         [period(60)-2,period(60)+2]*3)

    def test_roundtrip_full_range_preview_live_and_native_pcm(self):
        for ch in range(3):
            inst=curved(period_loop_start=0)
            p=Project(bpm=120,bars=2,loop_start=0,loop_end=2)
            p.instruments["Curve"]=inst
            # One held test pitch crosses the bar boundary.
            note=Note(12,12,60,"Curve",velocity_volume(85,12))
            p.add_clip(Clip(ch,0,bars=2,notes=[note]))
            t=compile_project(p)
            start,stop=step_tick(12,p.bpm),step_tick(24,p.bpm)
            v=LiveVoice();v.configure(ch,inst,12);v.note_on(60,85)
            live=[v.frame() for _ in range(stop-start)]
            self.assertEqual(live,t.frames[start:stop])
            v.note_off(60)
            self.assertEqual(v.frame(),t.frames[stop])
            self.assertEqual(compile_region(p,1,2).frames,t.frames[step_tick(16,120):])
            preview=audition_pitch(p,ch,60,"Curve",note.volume)
            self.assertEqual(preview.frames[:15],live[:15])
            self.assertEqual(preview.frames[15:],[(0,(0,0,0,0,0,0,0,63,0,0,0,0,0,0))]*4)
            self.assertEqual(codec.decode(encode(t),len(t.repeat(3))),t.repeat(3))
            with NativeChip() as chip:
                actual=b"".join(chip.render(f) for f in live)
            expected=render(Timeline(t.frames[start:stop],0,"Isolated diagnostic"),1)
            self.assertEqual(actual,expected)
            self.assertTrue(any(actual))
            with tempfile.TemporaryDirectory() as d:
                import json
                path=Path(d)/"curve.psgproj.json"
                write_json(path,p.json_data())
                restored=Project.from_data(json.loads(path.read_text(encoding="utf-8")))
                self.assertEqual(restored.json_data(),p.json_data())
                self.assertEqual(compile_project(restored).frames,t.frames)

    def test_retrigger_release_sustain_and_snapshot(self):
        original=curved()
        v=LiveVoice();v.configure(1,original,15)
        original["volume_curve"][0]=1  # input dict cannot change monitor
        v.note_on(60,127)
        self.assertEqual(v.frame()[1],regs_for(curved(),0,ch=1))
        v.instrument["period_curve"][0]=999  # current draft cannot change held note
        self.assertEqual(v.frame()[1],regs_for(curved(),1,ch=1))
        v.configure(1,curved(volume_curve=[4],volume_loop_start=None),15)
        v.note_on(62,127)
        self.assertEqual(v.frame()[1][9],4)
        v.sustain(True);v.note_off(62)
        self.assertEqual(v.frame()[1][9],4)
        v.sustain(False)  # previous held note retriggers from its own snapshot
        self.assertEqual(v.frame()[1],regs_for(curved(),0,ch=1))
        v.note_on(60,127)
        self.assertEqual(v.frame()[1][9],4)
        v.note_off(60)
        self.assertEqual(v.frame()[1][8:11],(0,0,0))
        v.note_on(64,127);v.clear()
        self.assertEqual(v.frame()[1][8:11],(0,0,0))

    def test_shared_noise_only_when_audible(self):
        p=Project(bpm=120,bars=1,loop_end=1)
        p.instruments["Noise A"]={**PRESETS["Noise hat"],"volume_curve":[15,0],"volume_loop_start":0}
        p.instruments["Noise B"]={**PRESETS["Noise drum"],"volume_curve":[0,15],"volume_loop_start":0}
        p.add_clip(Clip(0,0,notes=[Note(0,16,60,"Noise A",15)]))
        p.add_clip(Clip(1,0,notes=[Note(0,16,60,"Noise B",15)]))
        t=compile_project(p)
        self.assertEqual([regs[6] for _,regs in t.frames[:4]],[3,13,3,13])
        backing=LiveBacking(p,1,0,1)
        v=LiveVoice();v.configure(1,p.instruments["Noise B"],15);v.note_on(60,127)
        actual=[backing.mix(v.frame(),tick) for tick in range(backing.ticks)]
        self.assertEqual([f for f,_ in actual],t.frames)
        self.assertFalse(any(c for _,c in actual))
        p.instruments["Noise B"]["volume_curve"]=[15,0]
        with self.assertRaisesRegex(ValueError,"Shared noise period conflict"):
            compile_project(p)
        v.configure(1,p.instruments["Noise B"],15);v.note_on(60,127)
        frame,conflict=backing.mix(v.frame(),0)
        self.assertTrue(conflict)
        self.assertEqual(frame[1][6],3)
        self.assertEqual(frame[1][8],15)
        self.assertEqual(frame[1][9],15)  # tone portion survives
        self.assertTrue(frame[1][7]&(1<<4))
        frame,conflict=backing.mix(v.frame(),1)
        self.assertFalse(conflict)
        self.assertEqual(frame[1][9],0)

    def test_recording_retains_note_during_silent_curve_ticks(self):
        p=Project(bpm=120,bars=1,loop_end=1)
        p.instruments["Curve"]=curved()
        clip=p.add_clip(Clip(2,0))
        take=Take(p,clip,"Curve")
        v=LiveVoice();v.configure(2,p.instruments["Curve"],15);v.note_on(60,127)
        actual=[]
        length=step_tick(4,120)
        for i in range(take.ticks):
            if i==length:
                v.note_off(60)
            active=v._active()
            take.capture(i,None if active is None else (active,v.held[active][0],v.age==0))
            actual.append(v.frame())
        candidate,_=take.candidate(p)
        self.assertEqual(candidate.clips[0].notes,[Note(0,4,60,"Curve",15)])
        self.assertEqual(compile_project(candidate).frames,actual)
        self.assertEqual(p.clips[0].notes,[])
