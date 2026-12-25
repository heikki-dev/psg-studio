"""Actual Tk widget/event checks; skipped when a display is unavailable."""
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from main import Studio
from library import discover_tracks
from unittest.mock import patch
from project import Project, Clip, Note
from timeline import import_lvgm, compile_project, encode

class Gui(unittest.TestCase):
    def setUp(self):
        try: self.root=tk.Tk()
        except tk.TclError as e: self.skipTest(str(e))
        temp=tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.paths=[]
        for i in range(2):
            project=Project(bpm=120,bars=1,loop_end=1)
            project.add_clip(Clip(i,0,notes=[Note(0,2,69)]))
            path=Path(temp.name)/f"diagnostic_{i}.lvgm"
            path.write_bytes(encode(compile_project(project))); self.paths.append(path)
        with patch("main.discover_tracks",return_value=discover_tracks(temp.name)):
            self.app=Studio(self.root)
        self.root.update()
    def tearDown(self):
        if hasattr(self,"app"):
            self.app.stop(); self.root.destroy()
    def test_arrangement_widgets(self):
        app=self.app
        app.arr.event_generate("<Button-1>",x=15,y=35)
        app.arr.event_generate("<ButtonRelease-1>",x=15,y=35)
        self.root.update()
        app.add_clip()
        self.assertEqual(len(app.project.clips),1)
        app.piano.yview_moveto(0)
        # One isolated note at the top of the keyboard.
        app.piano.event_generate("<Button-1>",x=56,y=28)
        app.piano.event_generate("<ButtonRelease-1>",x=56,y=28)
        self.root.update()
        self.assertEqual(len(app.clip.notes),1)
        app.duplicate_clip(); self.assertEqual(len(app.project.clips),2)
        app.undo(); self.assertEqual(len(app.project.clips),1)
    def test_real_tracks_display_exact(self):
        app=self.app
        for path in self.paths:
            app.load_path(path,False); self.root.update()
            self.assertEqual(app.reference.frames,import_lvgm(path).frames)
            for ch in range(3):
                app.arr.event_generate("<Button-1>",x=20,y=30+ch*53)
                self.root.update()
                self.assertEqual(app.channel,ch)
                self.assertIn(f"Channel {'ABC'[ch]}",app.detail.get())
            self.assertGreater(len(app.arr.find_all()),10)
            self.assertGreater(len(app.piano.find_all()),100)
    def test_local_library_selection(self):
        app=self.app
        path=self.paths[1]
        i=next(i for i,(_,p) in enumerate(app.library) if p==path)
        app.library_box.current(i); app.library_box.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assertEqual(app.reference,import_lvgm(path))
        self.assertIn("diagnostic_1",app.header.cget("text"))
        self.assertIn("2.00 s loop",app.header.cget("text"))
        for ch in range(3):
            app.arr.event_generate("<Button-1>",x=20,y=30+ch*53)
            self.root.update()
            self.assertEqual(app.channel,ch)
            self.assertIn(f"Channel {'ABC'[ch]}",app.detail.get())
            self.assertGreater(len(app.piano.find_all()),100)
        # Cancel a switch to another track: the selector must match the track
        # still displayed. Check actual event path, not merely load_path.
        app.dirty=True
        with patch.object(app,"confirm_discard",return_value=False):
            app.library_box.current(0); app.library_box.event_generate("<<ComboboxSelected>>")
            self.root.update()
        self.assertEqual(app.library_box.current(),i)
        self.assertEqual(app.reference,import_lvgm(path))
        app.dirty=False; app.new()
        self.assertEqual(app.library_box.get(),"")
if __name__=="__main__": unittest.main()
