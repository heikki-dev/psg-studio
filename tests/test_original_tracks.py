"""Reproducible, editable, original three-channel genre studies."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audio import render, SAMPLES_PER_TICK
from examples.originals.build_tracks import TRACKS, generated, HERE
from library import ORIGINAL_TRACKS, discover_tracks, is_bundled_track
from project import Project
from timeline import compile_project, import_lvgm, codec


class OriginalTracks(unittest.TestCase):
    def test_exact_files_and_register_loop(self):
        for slug in TRACKS:
            with self.subTest(slug=slug):
                files, meta = generated(slug)
                for name, data in files.items():
                    self.assertEqual((HERE/name).read_bytes(),data)
                project=Project.from_data(json.loads(files[slug+".psgproj.json"]))
                timeline=compile_project(project)
                exported=import_lvgm(HERE/(slug+".lvgm"))
                self.assertEqual(exported.frames,timeline.frames)
                self.assertEqual(exported.intro,0)
                self.assertEqual(timeline.loop_ticks,meta["loop_ticks"])
                binary=files[slug+".lvgm"]
                self.assertLessEqual(len(binary),8173)
                self.assertEqual(hashlib.sha256(binary).hexdigest(),meta["lvgm_sha256"])
                self.assertEqual(codec.decode(binary,len(timeline.repeat(3))),timeline.repeat(3))
                self.assertTrue(all(not trig and all(v<=15 for v in r[8:11]) for trig,r in timeline.frames))
                # All lanes independently audible, but noise always belongs to C.
                for ch in range(3):
                    self.assertGreater(sum(r[8+ch]>0 and (r[7]&(9<<ch))!=(9<<ch)
                                           for _,r in timeline.frames),timeline.loop_ticks//10)
                self.assertTrue(all(r[7]&0x18==0x18 for _,r in timeline.frames if r[8] or r[9]))
                self.assertLessEqual(sum(not any(r[8:11]) for _,r in timeline.frames[-10:]),9)

    def test_native_pcm_and_distinct_melodies(self):
        signatures=set()
        for slug in TRACKS:
            project=TRACKS[slug][0]()
            t=compile_project(project)
            notes=tuple((c.bar*16+n.step,n.pitch,n.length)
                        for c in project.clips if c.channel==1 for n in c.notes)
            signatures.add(notes)
            pcm=render(t,2)
            self.assertEqual(len(pcm),len(t.repeat(2))*SAMPLES_PER_TICK*2)
            # Check audible samples before and after the loop seam.
            seam=len(t.frames)*SAMPLES_PER_TICK*2
            for offset in (0,seam-44100*2,seam):
                samples=list(struct.iter_unpack("<h",pcm[offset:offset+44100*2]))
                self.assertGreater(max(x[0] for x in samples)-min(x[0] for x in samples),100)
                self.assertLess(sum(abs(x[0])>=32767 for x in samples),len(samples)//100)
        self.assertEqual(len(signatures),len(TRACKS))

    def test_swing_refrain_and_voice_sharing(self):
        p=TRACKS["last_train_hop"][0]()
        self.assertEqual((p.bpm,p.bars,p.loop_start,p.loop_end),(144,24,0,24))
        leads=[c for c in p.clips if c.channel==1]
        self.assertEqual([(c.bar,c.bars) for c in leads],[(0,4),(4,8),(12,4),(16,8)])
        def motif(clip,steps=16):
            return [(n.step,n.length,n.pitch) for n in clip.notes if n.step<steps]
        self.assertEqual(motif(leads[1]),motif(leads[3]))
        self.assertNotEqual(motif(leads[1],128),motif(leads[3],128))
        self.assertNotEqual(leads[1].notes[0].instrument,leads[2].notes[0].instrument)
        comp=[n for c in p.clips if c.channel==2 for n in c.notes]
        self.assertTrue(any(p.instruments[n.instrument]["noise"] for n in comp))
        self.assertTrue(any(not p.instruments[n.instrument]["noise"] for n in comp))
        t=compile_project(p)
        self.assertEqual(t.loop_ticks,2000)

    def test_retro_hook_return_and_arrangements(self):
        for slug,bpm,bars,hook_start,reprise in (
                ("keys_after_curfew",104,24,4,16),("pixel_skylines",132,24,0,16)):
            with self.subTest(slug=slug):
                p=TRACKS[slug][0]()
                self.assertEqual((p.bpm,p.bars,p.loop_start,p.loop_end),(bpm,bars,0,bars))
                clips={c.bar:c for c in p.clips if c.channel==1}
                def motif(c):
                    return [(n.step,n.length,n.pitch) for n in c.notes if n.step<64]
                self.assertEqual(motif(clips[hook_start]),motif(clips[reprise]))
                bridge=clips[12 if hook_start==4 else 8]
                self.assertNotEqual(bridge.notes[0].instrument,clips[hook_start].notes[0].instrument)
                drums=[n for c in p.clips if c.channel==2 for n in c.notes]
                self.assertTrue(any(p.instruments[n.instrument]["noise"] for n in drums))
                self.assertTrue(any(not p.instruments[n.instrument]["noise"] for n in drums))

    def test_dream_series_preserves_exact_owner_sound_and_two_hands(self):
        from instrument_library import load_preset
        patch=load_preset(HERE.parent/"instruments"/"organ_xyz.psginst.json")
        for slug,bpm,bass_length in (
                ("moon_through_bars",58,16),("quiet_blue_morning",66,16),
                ("weightless_corridor",54,32)):
            with self.subTest(slug=slug):
                p=TRACKS[slug][0]()
                self.assertEqual(p.instruments,{patch.name:patch.instrument})
                self.assertEqual((p.bpm,p.bars,p.swing,p.loop_start,p.loop_end),
                                 (bpm,16,50,0,16))
                bass=[n for c in p.clips if c.channel==0 for n in c.notes]
                self.assertEqual(len(bass),256//bass_length)
                self.assertTrue(all(n.length==bass_length for n in bass))
                self.assertTrue(all(n.pitch<52 for n in bass))
                right=[n for c in p.clips if c.channel in (1,2) for n in c.notes]
                self.assertTrue(all(n.pitch>=55 and n.length>=3 for n in right))
                self.assertTrue(all(n.instrument==patch.name for c in p.clips for n in c.notes))
                self.assertTrue(all("hand" in c.name for c in p.clips))
                t=compile_project(p)
                self.assertTrue(all(r[6]==0 and r[7]&0x38==0x38 for _,r in t.frames))
                # Both the single- and two-note right-hand textures occur.
                self.assertTrue(any(bool(r[9])!=bool(r[10]) for _,r in t.frames))
                self.assertTrue(any(r[9] and r[10] for _,r in t.frames))
                # The supplied curve's held tail remains audible after 600 ms.
                self.assertGreater(t.frames[35][1][8],0)
                self.assertEqual(t.frames[35][1][8],t.frames[40][1][8])

    def test_real_gui_selects_editable_template(self):
        import tkinter as tk
        from main import Studio
        try:
            root=tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        try:
            app=Studio(root)
            root.update()
            self.assertEqual(len(ORIGINAL_TRACKS),len(TRACKS))
            for item in ORIGINAL_TRACKS:
                label,path=item
                self.assertIn(item,discover_tracks())
                self.assertTrue(is_bundled_track(path))
                app.library_box.current(app.library.index(item))
                app.library_box.event_generate("<<ComboboxSelected>>")
                root.update()
                expected=Project.from_data(json.loads(path.read_text(encoding="utf-8")))
                self.assertIsNone(app.reference)
                self.assertIsNone(app.path)
                self.assertEqual(app.project,expected)
                self.assertEqual(app.library_path,path)
        finally:
            app.stop()
            root.destroy()
