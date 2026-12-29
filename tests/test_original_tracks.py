"""Reproducible, editable, original three-channel genre studies."""
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audio import render, SAMPLES_PER_TICK
from examples.originals.build_tracks import TRACKS, generated, HERE, checked_bytes
from library import ORIGINAL_TRACKS, discover_tracks, is_bundled_track
from project import Project
from timeline import compile_project, import_lvgm, codec


class OriginalTracks(unittest.TestCase):
    def test_exact_files_and_register_loop(self):
        if not TRACKS:
            self.skipTest("No current original auditions; synthetic builder coverage retained")
        for slug in TRACKS:
            with self.subTest(slug=slug):
                files, meta = generated(slug)
                for name, data in files.items():
                    self.assertEqual(checked_bytes(HERE/name),data)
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
        if not TRACKS:
            self.skipTest("No current original auditions; synthetic builder coverage retained")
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

    def test_registry_matches_active_source_and_exports(self):
        # No stale tracks in the selector or builder. The registry may
        # intentionally be empty while new auditions are being composed.
        self.assertEqual({p.name[:-len(".psgproj.json")] for _,p in ORIGINAL_TRACKS}, set(TRACKS))
        for suffix in (".psgproj.json", ".lvgm", ".lvgm.json"):
            self.assertEqual({p.name[:-len(suffix)] for p in HERE.glob("*"+suffix)}, set(TRACKS))

    def test_synthetic_builder_keeps_round_trip_coverage(self):
        # A tiny test-only score, never added to the library.
        from unittest.mock import patch
        from examples.originals.build_tracks import compose, add_section
        def fixture():
            p, inst = compose("Test-only score", 100, 50, [("Fixture", 2)],
                              {"keys": "organ_xyz"})
            add_section(p, inst, "Fixture", 0, [
                [[(0, 16, 48, "keys", 10)], [(0, 16, 50, "keys", 10)]],
                [[(0, 8, 60, "keys", 12)], [(0, 8, 62, "keys", 12)]],
                [[(4, 8, 64, "keys", 11)], [(4, 8, 65, "keys", 11)]],
            ])
            return p
        with patch.dict(TRACKS, {"synthetic_fixture": (fixture, "Test", "Synthetic")}, clear=True):
            files, meta = generated("synthetic_fixture")
        p = Project.from_data(json.loads(files["synthetic_fixture.psgproj.json"]))
        t = compile_project(p)
        stream = files["synthetic_fixture.lvgm"]
        self.assertEqual(codec.decode(stream, len(t.repeat(3))), t.repeat(3))
        self.assertEqual(meta["loop_ticks"], t.loop_ticks)
        self.assertTrue(all(any(r[8+ch] for _,r in t.frames) for ch in range(3)))
        self.assertEqual(len(render(t, 2)), len(t.repeat(2))*SAMPLES_PER_TICK*2)
        from audio import export_project
        from verify_export import verify
        with tempfile.TemporaryDirectory() as folder:
            name, size = export_project(Path(folder)/"fixture", t, p.json_data(), basename="fixture")
            self.assertEqual((name,size),("fixture",len(stream)))
            verified = verify(Path(folder)/"fixture"/"fixture.lvgm.json")
            self.assertEqual(verified.frames, t.frames)


    def test_canonical_json_checks_windows_line_endings_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"score.psgproj.json"
            path.write_bytes(b'{\r\n  "version":1\r\n}\r\n')
            self.assertEqual(checked_bytes(path),b'{\n  "version":1\n}\n')
            binary=path.with_suffix(".lvgm")
            binary.write_bytes(b"\r\n")
            self.assertEqual(checked_bytes(binary),b"\r\n")

    def test_emulator_batches_match_all_editable_scores(self):
        from check_openmsx import original_stream_batches, diagnostic_timelines
        if not TRACKS:
            with self.assertRaisesRegex(ValueError, "No original projects registered"):
                list(original_stream_batches())
            return
        diagnostics=len(diagnostic_timelines())
        titles=[]
        for timelines,streams in original_stream_batches():
            self.assertLessEqual(sum(map(len,streams)),24576)
            self.assertLessEqual(len(streams),32)
            for t,stream in zip(timelines[diagnostics:],streams[diagnostics:]):
                titles.append(t.title)
                self.assertEqual(codec.decode(stream,len(t.repeat(2))),t.repeat(2))
        self.assertEqual(titles,[builder().title for builder,*_ in TRACKS.values()])

    def test_normal_export_bundle_each_original(self):
        if not TRACKS:
            self.skipTest("No current original auditions; synthetic builder coverage retained")
        from audio import export_project
        from verify_export import verify
        with tempfile.TemporaryDirectory() as folder:
            for slug,(builder,*_) in TRACKS.items():
                with self.subTest(slug=slug):
                    p=builder()
                    t=compile_project(p)
                    directory=Path(folder)/slug
                    name,size=export_project(directory,t,p.json_data(),basename=slug)
                    self.assertEqual(name,slug)
                    self.assertEqual(size,(HERE/(slug+".lvgm")).stat().st_size)
                    self.assertEqual((directory/(name+".lvgm")).read_bytes(),
                                     (HERE/(slug+".lvgm")).read_bytes())
                    verified=verify(directory/(name+".lvgm.json"))
                    self.assertEqual(verified.frames,t.frames)
                    self.assertEqual(verified.intro,t.intro)

    def test_real_gui_selects_editable_template(self):
        if not TRACKS:
            self.skipTest("No current original auditions; synthetic builder coverage retained")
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
