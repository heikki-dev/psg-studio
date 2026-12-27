"""Verify the bundled owner-approved original music, never rewrite it."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from library import discover_tracks, PRISONER_TRACKS, EDITABLE_EXAMPLES, BUNDLED_TRACKS
from timeline import import_lvgm, import_pt3, encode, codec
from audio import render, SAMPLES_PER_TICK

class Examples(unittest.TestCase):
    def test_bundled_and_local_library(self):
        with tempfile.TemporaryDirectory() as d:
            own=Path(d)/"own.pt3"
            own.touch()
            with patch.dict("os.environ",{"PSG_STUDIO_TRACKS":d}):
                self.assertEqual(discover_tracks(),BUNDLED_TRACKS+((own.name,own),))

    def test_exact_import_and_loop_export(self):
        for (label,path),(intro,loop) in zip(PRISONER_TRACKS,((21,1707),(0,1707),(16,2048))):
            with self.subTest(label=label):
                t=import_lvgm(path) if path.suffix==".lvgm" else import_pt3(path)
                self.assertEqual((t.intro,t.loop_ticks),(intro,loop))
                stream=encode(t)
                self.assertEqual(codec.decode(stream,len(t.repeat(3))),t.repeat(3))
                pcm=render(t,2)
                self.assertEqual(len(pcm),len(t.repeat(2))*SAMPLES_PER_TICK*2)

    def test_select_original_in_real_gui(self):
        import tkinter as tk
        from main import Studio
        try:
            root=tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        try:
            app=Studio(root)
            root.update()
            for i,(_,path) in enumerate(PRISONER_TRACKS):
                app.library_box.current(i)
                app.library_box.event_generate("<<ComboboxSelected>>")
                root.update()
                expected=import_lvgm(path) if path.suffix==".lvgm" else import_pt3(path)
                self.assertEqual(app.reference,expected)
                self.assertEqual(app.library_path,path)
            from project import Project
            import json
            path=EDITABLE_EXAMPLES[0][1]
            app.library_box.current(len(PRISONER_TRACKS))
            app.library_box.event_generate("<<ComboboxSelected>>")
            root.update()
            self.assertIsNone(app.reference)
            self.assertIsNone(app.path)  # bundled template cannot be overwritten by ordinary Save
            self.assertEqual(app.project,Project.from_data(json.loads(path.read_text(encoding="utf-8"))))
            self.assertEqual(app.library_path,path)
            self.assertEqual(app.bpm.get(),"112.5")
            self.assertEqual(app.swing.get(),"56.25")
        finally:
            app.stop()
            root.destroy()
