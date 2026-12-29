"""Finite and looping SFX standalone export and channel-relative table contract."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import subprocess
import tempfile
import unittest
import wave

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audio import render, SAMPLE_RATE
from game_sfx import compile_effect, export_effect, preview_effect
from instrument_library import Preset, discover_presets, load_preset
from timeline import codec, encode, import_lvgm
from unittest.mock import Mock


class GameSfxExportTests(unittest.TestCase):
    def setUp(self):
        self.effects=[e for e in discover_presets("/nonexistent")[0] if e.is_effect]

    def test_all_exports_play_authored_loop_and_table_matches_each_channel(self):
        with tempfile.TemporaryDirectory() as d:
            for entry in self.effects:
                with self.subTest(effect=entry.name):
                    effect=compile_effect(entry)
                    path=export_effect(d,entry)
                    root=path.name
                    files={p.name:p.read_bytes() for p in path.iterdir()}
                    meta=json.loads(files[root+".sfx.json"])
                    self.assertEqual(meta["curve_ticks"],effect.curve_ticks)
                    self.assertEqual(meta["table_bytes"],4*effect.curve_ticks)
                    self.assertEqual(meta["files"],{n:sha256(v).hexdigest() for n,v in files.items()
                                                     if n!=root+".sfx.json"})
                    self.assertEqual(load_preset(path/(root+".psginst.json")),entry)
                    encoded=import_lvgm(path/(root+".lvgm"))
                    self.assertEqual(encoded.frames,effect.timeline.frames)
                    if effect.looping:
                        self.assertEqual(encoded.intro,effect.loop_start)
                        self.assertEqual(encoded.loop_ticks,effect.curve_ticks-effect.loop_start)
                        self.assertEqual(meta["version"],2)
                        self.assertEqual(meta["mode"],"ambient_loop")
                        self.assertEqual(meta["table_loop_start"],effect.loop_start)
                        self.assertEqual(meta["lvgm_loop_ticks"],encoded.loop_ticks)
                    else:
                        self.assertEqual(meta["version"],1)
                        self.assertEqual(encoded.intro,effect.curve_ticks-1)
                        self.assertEqual(encoded.loop_ticks,5)
                    repeat=codec.decode(files[root+".lvgm"],len(encoded.repeat(3)))
                    self.assertEqual(repeat,encoded.repeat(3))
                    if effect.looping:
                        self.assertTrue(any(r[8] for _,r in repeat[encoded.intro:]))
                    else:
                        self.assertTrue(all(r[8:11]==(0,0,0) for _,r in repeat[encoded.intro:]))
                    with wave.open(str(path/(root+".wav")),"rb") as wav:
                        self.assertEqual(wav.getframerate(),SAMPLE_RATE)
                        self.assertEqual(wav.getnframes(),len(effect.preview_timeline().frames)*SAMPLE_RATE//50)
                        self.assertEqual(wav.readframes(wav.getnframes()),render(effect.preview_timeline(),1))
                    header=files[root+"_sfx.h"].decode("ascii")
                    raw=bytes(int(v,16) for v in re.findall(r"0x([0-9A-F]{2})\b",header))
                    self.assertEqual(len(raw),4*effect.curve_ticks)
                    # Independently unpack the exported C representation into
                    # the chosen physical PSG channel; other mixer bits are
                    # untouched. This proves channel-relative, not whole-chip.
                    for ch in range(3):
                        expected=compile_effect(entry,ch)
                        self.assertEqual(expected.rows,effect.rows)
                        result=[]
                        for i in range(0,len(raw),4):
                            lo,hi,volume,flags=raw[i:i+4]
                            r=[0]*14;r[7]=63
                            r[2*ch]=lo;r[2*ch+1]=hi;r[8+ch]=volume
                            if flags&1:r[7]&=~(1<<ch)
                            if flags&2:r[7]&=~(1<<(ch+3));r[6]=(flags>>2)&31
                            result.append((0,tuple(r)))
                        self.assertEqual(result,expected.timeline.frames[:effect.curve_ticks])
                    if effect.looping:
                        self.assertIn(f"_LOOP_START {effect.loop_start}",header)
                        self.assertNotEqual(raw[-4:],bytes(4))
                    else:
                        self.assertEqual(raw[-4:],bytes(4))
                        self.assertNotIn("_LOOP_START",header)
                    with self.assertRaisesRegex(ValueError,"already exists"):
                        export_effect(d,entry)
                    self.assertEqual({p.name:p.read_bytes() for p in path.iterdir()},files)

    def test_deterministic_export(self):
        with tempfile.TemporaryDirectory() as a,tempfile.TemporaryDirectory() as b:
            x=export_effect(a,self.effects[0]);y=export_effect(b,self.effects[0])
            self.assertEqual({p.name:p.read_bytes() for p in x.iterdir()},
                             {p.name:p.read_bytes() for p in y.iterdir()})

    def test_invalid_finite_effect_never_starts_preview_or_creates_files(self):
        e=self.effects[0]
        for name, changes in (("SFX: Bad",{"volume_curve":[15,9]}),
                             ("SFX: Bad",{"volume_curve":[0,0]}),
                             ("SFX: Bad",{"volume_curve":[15,0], "volume_loop_start":1}),
                             ("Not a sound effect",{})):
            candidate=Preset(name,{**e.instrument,**changes})
            stop=Mock();transport=Mock()
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    preview_effect(candidate,transport,stop)
                stop.assert_not_called();transport.start.assert_not_called()
                with tempfile.TemporaryDirectory() as d:
                    with self.assertRaises(ValueError):
                        export_effect(d,candidate)
                    self.assertFalse(list(Path(d).iterdir()))

    def test_cli_reproducible_without_replacing_existing_output(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as d:
            command=[sys.executable,str(root/"game_sfx.py"),
                     str(root/"examples/instruments/sfx_jump.psginst.json"),"--output",d]
            result=subprocess.run(command,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            path=Path(d)/"sfx_jump"
            before={p.name:p.read_bytes() for p in path.iterdir()}
            failed=subprocess.run(command,capture_output=True,text=True)
            self.assertEqual(failed.returncode,2)
            self.assertEqual({p.name:p.read_bytes() for p in path.iterdir()},before)

    def test_independent_emulator_new_sound_inputs_include_all_effects_and_fit(self):
        from check_openmsx import new_sound_streams
        timelines,streams=new_sound_streams()
        n=len(self.effects)
        self.assertEqual(len(timelines),n+2)
        self.assertEqual(len(streams),n+2)
        self.assertEqual({t.title for t in timelines[:n]},{e.name for e in self.effects})
        self.assertEqual([t.title for t in timelines[n:]],
                         ["WAV fit single note","WAV fit three held notes"])
        for t,stream in zip(timelines,streams):
            self.assertEqual(codec.decode(stream,len(t.repeat(2))),t.repeat(2))
        self.assertTrue(any(all(r[8+ch] for ch in range(3)) for _,r in timelines[-1].frames))

    def test_ambient_preview_bounded_and_invalid_pitch_loop(self):
        e=next(e for e in self.effects if e.instrument.get("volume_loop_start") is not None)
        manager=Mock()
        compiled=preview_effect(e,manager.transport,manager.stop,2)
        preview=compiled.preview_timeline()
        self.assertEqual(preview.frames[:-4],compiled.timeline.repeat(3))
        self.assertTrue(all(r[8:11]==(0,0,0) for _,r in preview.frames[-4:]))
        self.assertEqual(manager.mock_calls,[unittest.mock.call.stop(),
                                             unittest.mock.call.transport.start(preview,False)])
        # Reject a second unsynchronized pitch envelope rather than
        # silently producing a different repeating hardware sound.
        base={**e.instrument,"tone":True,"volume_curve":[3,4,5,4],
              "volume_loop_start":1,"period_curve":[0,1,2,3,4]}
        for changes in ({},{"period_loop_start":0}):
            with self.assertRaises(ValueError):
                compile_effect(Preset("SFX: Broken loop",{**base,**changes}))
        aligned=Preset("SFX: Aligned loop",{**base,"period_curve":[0,1,2,3],
                                             "period_loop_start":1})
        compiled=compile_effect(aligned)
        self.assertEqual(compiled.timeline.loop_ticks,3)

    def test_preview_plays_exact_finite_timeline_and_calls_stop_first(self):
        e=self.effects[0]
        manager=Mock()
        compiled=preview_effect(e,manager.transport,manager.stop,2)
        self.assertEqual(manager.mock_calls,[unittest.mock.call.stop(),
                                             unittest.mock.call.transport.start(compiled.timeline,False)])
        self.assertEqual(compiled,compile_effect(e,2))


if __name__=="__main__":
    unittest.main()
