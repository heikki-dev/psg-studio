"""Actual Tk events in the shared three-voice roll; synthetic score only."""
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from main import Studio
from piano_roll import piano_notes
from project import PIANO_HIGH, Project, Clip, Note
from timeline import compile_project, encode, import_lvgm


class PianoGui(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        with patch("main.discover_tracks", return_value=[]):
            self.app = Studio(self.root)
        self.root.update()
        self.app.mode_buttons[1].invoke()
        self.root.update()
        self.errors = patch("main.messagebox.showerror")
        self.showerror = self.errors.start()
        self.addCleanup(self.errors.stop)

    def tearDown(self):
        if hasattr(self, "app"):
            self.app.stop()
            self.root.destroy()

    def coords(self, step, pitch, dx=8, dy=7):
        a = self.app
        return (round(52+step*a.px+dx-a.piano.canvasx(0)),
                round(24+(PIANO_HIGH-pitch)*14+dy-a.piano.canvasy(0)))

    def event(self, event, step, pitch, dx=8, dy=7):
        x,y = self.coords(step,pitch,dx,dy)
        self.assertGreaterEqual(x,52)
        self.assertGreaterEqual(y,24)
        self.assertLess(x,self.app.piano.winfo_width())
        self.assertLess(y,self.app.piano.winfo_height())
        self.app.piano.event_generate(event,x=x,y=y)
        self.root.update()

    def drag(self, start, pitch, end=None, end_pitch=None, dx=8, dy=7):
        self.event("<Button-1>",start,pitch,dx,dy)
        self.event("<ButtonRelease-1>",start if end is None else end,
                   pitch if end_pitch is None else end_pitch,dx,dy)

    def test_blank_chord_actual_canvas_overflow_move_resize_delete_undo(self):
        a=self.app
        self.assertTrue(a.combined_piano())
        self.assertFalse(a.arr_body.winfo_ismapped())
        self.assertTrue(a.piano_tools.winfo_ismapped())
        self.assertIsNone(a.clip)
        before=a.data()
        for pitch in (60,64,67):
            a.nlen.set("4")
            self.drag(0,pitch)
        self.assertEqual([(n.channel,n.step,n.length,n.pitch) for n in piano_notes(a.project)],
                         [(0,0,4,60),(1,0,4,64),(2,0,4,67)])
        self.assertEqual(len(a.piano_items),3)
        score=a.data()
        a.nlen.set("4")
        self.drag(0,69)
        self.showerror.assert_called_once()
        self.assertIn("All three PSG voices",a.status.get())
        self.assertEqual(a.data(),score)
        self.drag(0,67,4,69)
        self.assertEqual((a.note.step,a.note.pitch),(4,69))
        self.drag(7,69,9,69,dx=21)
        self.assertEqual(a.note.length,6)
        self.event("<Button-3>",4,69)
        self.assertEqual(len(piano_notes(a.project)),2)
        a.undo(); self.root.update()
        self.assertEqual(len(piano_notes(a.project)),3)
        # Mode changes are not edits; legacy clip selection remains usable.
        a.mode_buttons[0].invoke(); self.root.update()
        self.assertTrue(a.arr_body.winfo_ismapped())
        self.assertFalse(a.piano_tools.winfo_ismapped())
        self.assertIsNone(a.note)
        a.mode_buttons[1].invoke(); self.root.update()
        self.assertTrue(a.combined_piano())
        self.assertNotEqual(a.data(),before)

    def test_unison_explicit_voice_selection_copy_save_and_reference(self):
        a=self.app
        for voice in "ABC":
            a.voice_choice.set(voice); a.nlen.set("2")
            self.drag(0,60)
        self.assertEqual([n.channel for n in piano_notes(a.project)],[0,1,2])
        self.assertEqual(len(a.piano_items),3)
        a.voice_choice.set("Auto")
        # Each overlapping note has a distinct selectable stripe.
        for ch,dy in enumerate((3,7,11)):
            self.drag(0,60,dy=dy)
            self.assertEqual(a.clip.channel,ch)
        a.copy_note()
        self.assertEqual(len(piano_notes(a.project)),4)
        after=a.data(); regs=compile_project(a.project).frames
        with tempfile.TemporaryDirectory() as d:
            a.path=Path(d)/"score.psgproj.json"; a.save()
            a.load_path(a.path,confirm=False); self.root.update()
            self.assertEqual(a.data(),after)
            self.assertEqual(compile_project(a.project).frames,regs)
            self.assertEqual(len(a.piano_items),4)
            export=Path(d)/"export"
            with patch("main.filedialog.askdirectory",return_value=str(export)):
                a.export()
            ref=export/"untitled.lvgm"
            self.assertEqual(ref.read_bytes(),encode(compile_project(a.project)))
            self.assertEqual(import_lvgm(ref).frames,regs)
            self.assertTrue((export/"untitled.wav.gz").is_file())
            a.load_path(ref,confirm=False); self.root.update()
            self.assertFalse(a.combined_piano())
            self.assertEqual(str(a.mode_buttons[1].cget("state")),"disabled")
            self.assertTrue(a.arr_body.winfo_ismapped())
            self.assertFalse(a.piano_tools.winfo_ismapped())

    def test_preview_plays_combined_mix_and_mode_switch_is_read_only(self):
        a=self.app
        for pitch in (60,64,67):
            a.nlen.set("4"); self.drag(0,pitch)
        before=a.data()
        with patch.object(a.transport,"start") as start:
            a.play()
            timeline,loop=start.call_args.args
            self.assertEqual(timeline.frames,compile_project(a.project).frames)
            self.assertTrue(loop)
            self.assertTrue(all(v>0 for v in timeline.frames[0][1][8:11]))
            a.mutes[1].set(True)
            a.play()
            muted,_=start.call_args.args
            self.assertEqual(muted.frames,compile_project(a.project).mute([1]).frames)
        a.mode_buttons[0].invoke(); self.root.update()
        a.mode_buttons[1].invoke(); self.root.update()
        self.assertEqual(a.data(),before)
        self.showerror.assert_not_called()

    def test_absolute_timeline_cross_bar_keyboard_and_audition_without_clip(self):
        a=self.app
        with patch.object(a,"_play_scope") as play:
            a.hear_pitch(60)
            play.assert_called_once_with(("pitch",0,60,"Tone",12))
        # Scroll to the second bar and place a note crossing its boundary.
        a.piano.xview_moveto(.18); self.root.update()
        a.nlen.set("4")
        self.drag(31,60)
        n=piano_notes(a.project)[0]
        self.assertEqual((n.step,n.length),(31,4))
        a.piano.focus_force(); self.root.update()
        a.piano.event_generate("<Right>"); self.root.update()
        self.assertEqual(piano_notes(a.project)[0].step,32)
        a.piano.event_generate("<Shift-Right>"); self.root.update()
        self.assertEqual(piano_notes(a.project)[0].length,5)
        self.showerror.assert_not_called()


if __name__=="__main__":
    unittest.main()
