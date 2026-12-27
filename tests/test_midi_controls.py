"""CC source isolation, bounded values, persistence and exact PSG offsets."""
import sys
import tempfile
import unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from midi_controls import Binding, ControllerMap, PARAMETERS, ACTIONS, map_velocity
from project import PRESETS, Project, Clip, Note, validate_instrument
from voice import period
from live_audio import LiveVoice
from timeline import compile_project
from instrument_library import Preset, save_preset, load_preset


class ControllerTests(unittest.TestCase):
    def test_velocity_response_linear_fixed_and_three_levels(self):
        self.assertEqual([map_velocity(v) for v in range(128)],list(range(128)))
        self.assertEqual([map_velocity(v,True) for v in (0,1,42,84,127)],[0,127,127,127,127])
        self.assertEqual([map_velocity(v,False,"3 levels") for v in (0,1,42,43,84,85,127)],
                         [0,42,42,84,84,127,127])
        with self.assertRaises(ValueError):map_velocity(128)
        with self.assertRaises(ValueError):map_velocity(64,False,"unknown")

    def test_absolute_relative_endpoints_and_clamp(self):
        for target,(_,lo,hi) in PARAMETERS.items():
            binding=Binding("Test",1,7,target)
            self.assertEqual(binding.value(0,hi),lo)
            self.assertEqual(binding.value(127,lo),hi)
            rel=Binding("Test",1,7,target,"Relative ±")
            self.assertEqual(rel.value(1,lo),min(hi,lo+1))
            self.assertEqual(rel.value(127,hi),max(lo,hi-1))
            self.assertEqual(rel.value(63,hi),hi)
            self.assertEqual(rel.value(65,lo),lo)
            self.assertEqual(rel.value(64,lo),lo)
            self.assertEqual(rel.value(0,hi),hi)
        self.assertEqual(Binding("Test",1,7,"period_offset").value(64,5),0)
        for action in ACTIONS:
            b=Binding("Test",1,20,action)
            self.assertFalse(b.value(0,0))
            self.assertTrue(b.value(127,0))

    def test_conflicts_reserved_and_persistence(self):
        a=Binding("Test",1,7,"limit")
        b=Binding("Other",1,7,"decay","Relative ±")
        c=Binding("Test",2,7,"sustain")
        m=ControllerMap().assign(a).assign(b).assign(c)
        with self.assertRaises(ValueError):
            m.assign(Binding("Test",1,7,"noise"))
        for cc in (64,120,121,123,127,-1,True):
            with self.assertRaises(ValueError):
                Binding("Test",1,cc,"limit")
        with self.assertRaises(ValueError):
            Binding("Test",1,20,"start","Relative ±")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"local.json"
            self.assertEqual(ControllerMap.load(p).bindings,())
            m.save(p)
            saved=ControllerMap.load(p)
            self.assertEqual(saved.bindings,m.bindings)
            self.assertEqual(saved.get("Test",1,7),a)
            self.assertIsNone(saved.get("Test",3,7))
            self.assertEqual(saved.target("Other",1,"decay"),b)
            changed=saved.assign(Binding("Test",1,10,"limit"))
            self.assertIsNone(changed.get("Test",1,7))
            changed=changed.remove("Test",1)
            changed.save(p)
            self.assertEqual(ControllerMap.load(p).bindings,(b,c))
            p.write_text('{"version":1,"bindings":[{}]}')
            with self.assertRaises(ValueError):
                ControllerMap.load(p)
            p.write_bytes(b" "*33000)
            with self.assertRaises(ValueError):
                ControllerMap.load(p)

    def test_period_offset_presets_and_same_live_export(self):
        inst={**deepcopy(PRESETS["Tone"]),"period_offset":-16,
              "period_curve":[4,-6],"period_loop_start":0}
        p=Project(bars=1,loop_end=1,bpm=120,instruments={"Offset":inst})
        p.add_clip(Clip(0,0,notes=[Note(0,4,60,"Offset",15)]))
        v=LiveVoice()
        v.configure(0,inst,15);v.note_on(60,127)
        for tick, frame in enumerate(compile_project(p).frames[:20]):
            self.assertEqual(v.frame(),frame)
            r=frame[1]
            self.assertEqual(r[0]+256*r[1],period(60)-16+[4,-6][tick%2])
        for bad in (129,-129,True,1.5):
            with self.assertRaises(ValueError):
                validate_instrument({**inst,"period_offset":bad})
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"test.psginst.json"
            save_preset(path,Preset("offset",inst))
            self.assertEqual(load_preset(path).instrument,inst)
