"""Original one-channel game effects: real AY PCM, editable and exact export."""
from array import array
from hashlib import sha256
from pathlib import Path
import math
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audio import render
from instrument_library import (Preset, discover_presets, filter_presets,
                                load_preset, save_preset)
from live_audio import LiveVoice
from note_editor import audition_instrument
from project import Clip, Note, Project
from timeline import codec, compile_region, encode
from voice import voice_volume, voice_period

EXPECTED = {"Alarm pulse", "Confirm", "Damage", "Denied", "Door mechanism",
            "Explosion", "Jump", "Landing", "Laser pulse", "Menu tick",
            "Pickup", "Splash", "Switch click", "Pipe travel", "Checkpoint",
            "Crate scrape", "Fish breach"}
AMBIENT = {"Waterfall gentle", "Waterfall heavy", "Waterfall turbulent"}


class GameEffectsTests(unittest.TestCase):
    def setUp(self):
        entries, errors = discover_presets("/nonexistent")
        self.assertFalse(errors)
        self.entries = entries
        self.effects = [e for e in filter_presets(entries,"Game SFX")
                        if e.instrument.get("volume_loop_start") is None]

    def test_catalog_groups_portable_names_and_finite_curves(self):
        self.assertEqual({e.name[5:] for e in self.effects}, EXPECTED)
        self.assertIn("Organ", {e.name for e in filter_presets(self.entries,"Instruments")})
        self.assertEqual(filter_presets(self.entries,"All sounds"),self.entries)
        for e in self.effects:
            with self.subTest(name=e.name):
                inst=e.instrument
                self.assertTrue(e.is_effect)
                self.assertEqual(inst["volume_curve"][-1],0)
                self.assertLessEqual(len(inst["volume_curve"]),25)
                self.assertNotIn("volume_loop_start",inst)
                self.assertGreater(max(inst["volume_curve"]),0)
                self.assertEqual(voice_volume(15,inst,500),0)
                self.assertIn("Original Studio game effect",e.source)
                for i in range(len(inst["volume_curve"])):
                    self.assertTrue(1<voice_period(e.pitch,inst,i)<4095)
                with tempfile.TemporaryDirectory() as d:
                    copy=Path(d)/"effect.psginst.json"
                    save_preset(copy,e)
                    self.assertEqual(load_preset(copy),e)
        # Custom copies can be categorized without a schema migration.
        custom=Preset("sfx: My door",self.effects[0].instrument)
        self.assertEqual(filter_presets([custom],"Game SFX"),[custom])
        self.assertFalse(filter_presets([custom],"Instruments"))
        with self.assertRaises(ValueError):
            filter_presets(self.entries,"Unknown")

    def test_each_effect_has_distinct_audible_native_pcm_and_register_export(self):
        pcm_signatures=set()
        register_signatures=set()
        for e in self.effects:
            inst=e.instrument
            ticks=len(inst["volume_curve"])+5
            for channel in range(3):
                with self.subTest(name=e.name,channel=channel):
                    timeline=audition_instrument(inst,channel,e.pitch,15,ticks)
                    v=LiveVoice();v.configure(channel,inst,15);v.note_on(e.pitch,127)
                    frames=[v.frame() for _ in range(ticks)]
                    v.note_off(e.pitch)
                    frames += [v.frame() for _ in range(4)]
                    self.assertEqual(frames,timeline.frames)
                    self.assertTrue(all(r[8+channel]==0 for _,r in frames[-5:]))
                    self.assertTrue(all(r[8+j]==0 for _,r in frames for j in range(3) if j!=channel))
                    self.assertEqual(codec.decode(encode(timeline),len(timeline.repeat(2))),
                                     timeline.repeat(2))
                    # Exactly 5 ticks/sixteenth, long enough to finish the effect.
                    steps=(ticks+4)//5
                    p=Project(bpm=150,bars=1,loop_end=1,
                              instruments={e.name:inst},
                              clips=[Clip(channel,0,notes=[Note(0,steps,e.pitch,e.name,15)])])
                    song=compile_region(p,0,1)
                    self.assertEqual(song.frames[:ticks],frames[:ticks])
                    if channel==0:
                        pcm=render(timeline,1)
                        values=array("h");values.frombytes(pcm)
                        self.assertGreater(max(abs(v) for v in values),500)
                        self.assertLess(max(abs(v) for v in values),32767)
                        rms=math.sqrt(sum(v*v for v in values)/len(values))
                        self.assertGreater(rms,200)
                        pcm_signatures.add(sha256(pcm).digest())
                        register_signatures.add(tuple(timeline.frames))
        self.assertEqual(len(pcm_signatures),len(EXPECTED))
        self.assertEqual(len(register_signatures),len(EXPECTED))

    def test_waterfall_loops_distinct_and_continuously_audible(self):
        from game_sfx import compile_effect
        found = [e for e in filter_presets(self.entries,"Game SFX")
                 if e.instrument.get("volume_loop_start") is not None]
        self.assertEqual({e.name[5:] for e in found}, AMBIENT)
        self.assertEqual(len({e.instrument["noise_period"] for e in found}),3)
        for e in found:
            inst=e.instrument
            effect=compile_effect(e)
            start=effect.loop_start
            self.assertTrue(effect.looping)
            self.assertFalse(inst["tone"])
            self.assertTrue(inst["noise"])
            self.assertEqual(inst["volume_curve"][-1],inst["volume_curve"][start])
            self.assertGreater(min(inst["volume_curve"][start:]),0)
            for ch in range(3):
                compiled=compile_effect(e,ch)
                v=LiveVoice();v.configure(ch,inst,15);v.note_on(e.pitch,127)
                want=compiled.timeline.repeat(3)
                actual=[v.frame() for _ in want]
                self.assertEqual(actual,want)
                self.assertTrue(all(r[8+ch]>0 and r[6]==inst["noise_period"]
                                    for _,r in actual[start:]))
                v.note_off(e.pitch)
                self.assertTrue(all(v.frame()[1][8+ch]==0 for _ in range(4)))
            pcm=array("h");pcm.frombytes(render(effect.preview_timeline(),1))
            self.assertGreater(max(abs(v) for v in pcm),500)
            self.assertEqual(codec.decode(encode(effect.timeline),len(effect.timeline.repeat(5))),
                             effect.timeline.repeat(5))

    def test_effect_types_and_directions(self):
        entries={e.name:e for e in self.effects}
        jump=entries["SFX: Jump"]
        laser=entries["SFX: Laser pulse"]
        self.assertGreater(voice_period(jump.pitch,jump.instrument,0),
                           voice_period(jump.pitch,jump.instrument,8))
        self.assertLess(voice_period(laser.pitch,laser.instrument,0),
                        voice_period(laser.pitch,laser.instrument,7))
        self.assertTrue(entries["SFX: Explosion"].instrument["noise"])
        self.assertFalse(entries["SFX: Explosion"].instrument["tone"])
        self.assertNotEqual(entries["SFX: Explosion"].instrument["noise_period"],
                            entries["SFX: Splash"].instrument["noise_period"])
        self.assertTrue(entries["SFX: Door mechanism"].instrument["tone"])
        self.assertTrue(entries["SFX: Door mechanism"].instrument["noise"])
        self.assertIn(0,entries["SFX: Alarm pulse"].instrument["volume_curve"][:-1])


if __name__=="__main__":
    unittest.main()
