"""Portable sound shapes, with source checks against the authorized original PT3."""
import json
from pathlib import Path
import re
import struct
import tempfile
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from instrument_library import Preset, save_preset, load_preset, discover_presets, available_name
from project import PRESETS, Project, Clip, Note
from timeline import import_pt3, compile_project
from voice import voice_volume, voice_period, curve_value, period
from note_editor import audition_instrument
from live_audio import LiveVoice
from audio import render

ROOT=Path(__file__).resolve().parents[1]


class InstrumentLibraryTests(unittest.TestCase):
    def test_roundtrip_isolated_preset_and_no_overwrite(self):
        inst={**PRESETS["Tone"],"volume_curve":[15,9,0],"period_curve":[10,-3],
              "period_loop_start":0,"provenance":"Own test sound","preview_pitch":40}
        entry=Preset("Own sound",inst)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"own.psginst.json"
            save_preset(path,entry);raw=path.read_bytes()
            new=load_preset(path)
            self.assertEqual(new,entry)
            self.assertEqual(new.pitch,40)
            self.assertEqual(new.source,"Own test sound")
            new.instrument["volume_curve"][0]=2
            self.assertEqual(entry.instrument["volume_curve"][0],15)
            with self.assertRaises(FileExistsError):
                save_preset(path,new)
            self.assertEqual(path.read_bytes(),raw)
            self.assertNotIn("notes",json.loads(raw))
            self.assertEqual(available_name(entry,{"Own sound":inst}),"Own sound")
            self.assertEqual(available_name(new,{"Own sound":inst}),"Own sound (2)")
            self.assertEqual(available_name(new,{"Own sound":inst,"Own sound (2)":new.instrument}),"Own sound (2)")
            project=Project(bars=1,loop_end=1)
            project.instruments[entry.name]=entry.instrument
            project.add_clip(Clip(0,0,notes=[Note(0,2,40,entry.name,15)]))
            restored=Project.from_data(project.json_data())
            self.assertEqual(compile_project(project).frames,compile_project(restored).frames)
            self.assertEqual(restored.instruments[entry.name],entry.instrument)

    def test_bad_file_is_rejected_with_discovery_error(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.psginst.json"
            for data in ({},{"kind":"instrument","version":True,"instrument":PRESETS["Tone"]},
                         {"kind":"instrument","version":1,"name":"Br","instrument":{**PRESETS["Tone"],"preview_pitch":200}},
                         {"kind":"instrument","version":1,"name":"Br","instrument":{**PRESETS["Tone"],"volume_curve":[16]}},
                         {"kind":"instrument","version":1,"name":"Br","instrument":{**PRESETS["Tone"],"notes":[]}}):
                p.write_text(json.dumps(data))
                with self.assertRaises(ValueError):load_preset(p)
            p.write_bytes(b"x"*(64*1024+1))
            with self.assertRaises(ValueError):load_preset(p)
            found,errors=discover_presets(d)
            self.assertEqual(len(found),len(list((ROOT/"examples/instruments").glob("*.psginst.json"))))
            self.assertEqual(len(errors),1)
            self.assertIn("bad.psginst.json",errors[0])

    def test_below_original_sound_shapes_and_volume_table(self):
        # The owner-authorized original module is already bundled; read only its
        # six sample definitions. Compare its original PT3.5 amplitude table
        # with the Studio's normal relative-volume law (all 256 combinations).
        base=ROOT/"examples/prisoner"
        raw=(base/"below_the_surface.pt3").read_bytes()
        table=(ROOT/"vendor/pt3player/pt3player.c").read_text().split("PT3VolumeTable_35[16][16] = {")[1].split("};")[0]
        rows=[list(map(int,re.findall(r"\d+",r))) for r in re.findall(r"\{([^}]+)\}",table)]
        for volume in range(16):
            for level in range(16):
                self.assertEqual(voice_volume(volume,{**PRESETS["Tone"],"volume_curve":[level]},0),rows[volume][level])
        entries=[e for e in discover_presets("/nonexistent")[0] if e.name.startswith("Below:")]
        self.assertEqual(len(entries),6)
        for i,entry in enumerate(entries,1):
            p=int.from_bytes(raw[105+i*2:107+i*2],"little")
            loop,n=raw[p:p+2]
            samples=[struct.unpack("<BBh",raw[p+2+j*4:p+6+j*4]) for j in range(n)]
            inst=entry.instrument
            self.assertTrue(all(b0==1 for b0,_,_ in samples))
            self.assertEqual(inst["volume_curve"],[b&15 for _,b,_ in samples])
            self.assertEqual(inst["volume_loop_start"],loop)
            self.assertEqual(inst["tone"],not bool(samples[0][1]&16))
            self.assertEqual(inst["noise"],not bool(samples[0][1]&128))
            self.assertEqual([curve_value(inst,"period",j) or 0 for j in range(n)],[v for _,_,v in samples])
            self.assertEqual(voice_volume(15,inst,300),0)
            self.assertEqual(inst["noise_period"],{4:3,5:14}.get(i,1))
            # Preview and live audition are exactly the same software sound.
            timeline=audition_instrument(inst,1,entry.pitch,15,20)
            voice=LiveVoice();voice.configure(1,inst,15);voice.note_on(entry.pitch,127)
            self.assertEqual([voice.frame() for _ in range(20)],timeline.frames[:20])
            self.assertTrue(any(render(timeline,1)))
        # Independently inspect the first few sounding ticks of each sample
        # in the actual supplied original. PT3 period table and mixer differ
        # from Studio, so compare amplitudes and relative offsets, not music.
        source=import_pt3(base/"below_the_surface.pt3")
        score=json.loads((base/"below_the_surface.score.json").read_text())
        seen=set()
        for k,row in enumerate(score):
            tick=((k//2*16+(k%2)*9)*5+3)//6
            for ch,field in enumerate(("bass","lead","drum")):
                event=row[field]
                if not event or event[0] in seen:continue
                i,n,volume,*_=event;seen.add(i)
                inst=entries[i-1].instrument
                frames=[r for _,r in source.frames[tick:tick+4]]
                self.assertEqual([r[8+ch] for r in frames],[voice_volume(volume,inst,j) for j in range(4)])
                if inst["tone"]:
                    pt=[r[2*ch]+256*r[2*ch+1] for r in frames]
                    st=[voice_period(n+24,inst,j) for j in range(4)]
                    self.assertEqual([p-pt[0] for p in pt],[p-st[0] for p in st])
                    self.assertNotEqual(pt[0],st[0])  # different tuning table
                if inst["noise"]:
                    self.assertTrue(all(r[6]==inst["noise_period"] for r in frames))
        self.assertEqual(seen,set(range(1,7)))
