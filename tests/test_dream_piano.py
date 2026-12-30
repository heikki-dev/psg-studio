"""Original key studies obey the physical three-voice piano model."""
import gc
from pathlib import Path
import tempfile
import tkinter as tk
import unittest


from examples.originals.build_tracks import TRACKS, HERE, preset
from main import Studio
from piano_roll import piano_notes
from timeline import compile_project, encode, import_lvgm

DREAMS = {"window_above_the_yard":"piano_warm_long",
          "lantern_drift":"organ_xyz", "glass_stair":"piano_bright"}


class DreamPiano(unittest.TestCase):
    def test_exact_preset_hands_rhythm_and_loop(self):
        rhythms = set()
        for slug, instrument in DREAMS.items():
            with self.subTest(slug=slug):
                p=TRACKS[slug][0]()
                sound=preset(instrument)
                self.assertEqual(p.instruments,{sound.name:sound.instrument})
                self.assertTrue(80<=p.bpm<=105)
                t=compile_project(p)
                notes=piano_notes(p)
                for bar in range(p.bars):
                    left=[n for n in notes if n.channel==0 and n.step//16==bar]
                    self.assertEqual(len(left),1)
                    self.assertEqual((left[0].step,left[0].length),(bar*16,16))
                melody=[n for n in notes if n.channel==2]
                rhythms.add(tuple((n.step,n.length) for n in melody))
                self.assertTrue(all(regs[7]&0x38==0x38 for _,regs in t.frames))
                self.assertTrue(any(all(v>0 for v in regs[8:11]) for _,regs in t.frames))
                self.assertEqual(import_lvgm(HERE/(slug+".lvgm")).frames,t.frames)
        self.assertEqual(len(rhythms),len(DREAMS))

    def test_open_every_dream_in_combined_piano_move_undo_export(self):
        try:
            root=tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        try:
            app=Studio(root)
            root.geometry("1000x650")
            root.update()
            app.mode_buttons[1].invoke()
            for slug in DREAMS:
                with self.subTest(slug=slug):
                    source=HERE/(slug+".psgproj.json")
                    before=source.read_bytes()
                    app.load_path(source,confirm=False)
                    root.update()
                    self.assertTrue(app.combined_piano())
                    baseline=app.data()
                    notes=piano_notes(app.project)
                    self.assertEqual(len(app.piano_items),len(notes))
                    self.assertEqual({c.channel for c,n in app.piano_items.values()},{0,1,2})
                    # Select an actual visible melody rectangle and use a
                    # normal piano keyboard move, with a reversible edit.
                    first=next(n for n in notes if n.channel==2)
                    app.clip=app.project.clips[first.clip_index]
                    app.note=app.clip.notes[first.note_index]
                    app.reveal_piano_note(center=True)
                    app.piano.focus_force()
                    root.update()
                    app.piano.event_generate("<Up>")
                    root.update()
                    self.assertNotEqual(app.data(),baseline)
                    app.undo()
                    root.update()
                    self.assertEqual(app.data(),baseline)
                    regs=compile_project(app.project).frames
                    with tempfile.TemporaryDirectory() as d:
                        path=Path(d)/"test.lvgm"
                        path.write_bytes(encode(compile_project(app.project)))
                        self.assertEqual(import_lvgm(path).frames,regs)
                    self.assertEqual(source.read_bytes(),before)
                    self.assertTrue(app.path is None)
        finally:
            app.stop()
            root.destroy()
            del app,root
            gc.collect()


if __name__=="__main__":
    unittest.main()
