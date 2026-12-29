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
    def test_basic_instrument_copy_preserves_curve_and_undo(self):
        from tkinter import ttk
        app=self.app
        app.project.instruments["Tone"].update(volume_curve=[15,9,3], period_curve=[12,-2],
                                               period_loop_start=1)
        app.instrument.set("Tone")
        before=app.data()
        app.instrument_dialog()
        self.root.update()
        dlg=next(w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel))
        entry=next(w for w in dlg.winfo_children() if isinstance(w,ttk.Entry))
        entry.delete(0,"end");entry.insert(0,"Curve copy")
        apply=next(w for w in dlg.winfo_children() if isinstance(w,ttk.Button) and w.cget("text")=="Apply")
        apply.invoke()
        self.assertEqual(app.project.instruments["Curve copy"],app.project.instruments["Tone"])
        self.assertIsNot(app.project.instruments["Curve copy"]["volume_curve"],
                         app.project.instruments["Tone"]["volume_curve"])
        app.undo()
        self.assertEqual(app.data(),before)

    def test_wav_import_project_designer_apply_and_undo(self):
        import time
        from tkinter import ttk
        from instrument_designer import InstrumentDesigner
        from test_wav_analysis import diagnostic_piano, write_pcm
        app=self.app; before=app.data()
        dlg=app.instrument_dialog()
        button=next(w for w in dlg.winfo_children() if isinstance(w,ttk.Button) and w.cget("text")=="Edit curves…")
        captured=[]
        with patch("main.InstrumentDesigner",side_effect=lambda *a,**kw:captured.append(InstrumentDesigner(*a,**kw)) or captured[-1]):
            button.invoke(); self.root.update()
        editor=captured[0]
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"note.wav"; write_pcm(path,diagnostic_piano,seconds=3)
            comparison=editor.open_wav()
            comparison.open_path(path)
            end=time.monotonic()+5
            while comparison.pending is not None and time.monotonic()<end:
                self.root.update(); time.sleep(.01)
            self.assertIsNotNone(comparison.result)
            expected=comparison.result.fit.preset
            comparison.use()
            self.assertEqual(editor.settings(),expected.instrument)
            editor.apply()
            self.assertEqual(app.data(),before)
            apply=next(w for w in dlg.winfo_children() if isinstance(w,ttk.Button) and w.cget("text")=="Apply")
            apply.invoke()
        self.assertEqual(app.project.instruments[expected.name],expected.instrument)
        self.assertEqual(len(app.undo_stack),1)
        app.undo(); self.assertEqual(app.data(),before)

    def test_large_curve_focus_resize_preserves_both_drafts(self):
        from instrument_designer import InstrumentDesigner
        from project import PRESETS
        before=self.app.data()
        accepted=[]
        editor=InstrumentDesigner(self.root,PRESETS["Tone"],accepted.append,
                                  lambda _:None,lambda:None)
        self.root.update()
        v,p=editor.panels["volume"],editor.panels["period"]
        self.assertEqual(editor.view.get(),"Volume")
        self.assertTrue(v.canvas.winfo_ismapped())
        self.assertFalse(p.canvas.winfo_ismapped())
        self.assertGreaterEqual(v.canvas.winfo_height(),275)
        self.assertLessEqual(editor.window.winfo_reqwidth(),850)
        self.assertLessEqual(editor.window.winfo_reqheight(),590)
        v.length.set("100");v.resize()
        v.index.set("99");v.value.set("3");v.set_point()
        v.set_loop();self.assertEqual(v.tail.get(),"loop")
        v.hold();self.assertEqual(v.tail.get(),"hold")
        self.assertIn("Hold last",v.message.get())
        self.root.update()
        initial=v.canvas.winfo_height()
        editor.window.geometry("1000x700")
        self.root.update()
        self.assertGreater(v.canvas.winfo_height(),initial+100)
        self.assertGreaterEqual(v.canvas.winfo_width(),900)
        draft=editor.settings()
        editor.view.set("Pitch");editor.set_view();self.root.update()
        self.assertFalse(v.canvas.winfo_ismapped())
        self.assertTrue(p.canvas.winfo_ismapped())
        self.assertGreater(p.canvas.winfo_height(),350)
        self.assertEqual(editor.settings(),draft)
        p.length.set("2");p.resize();p.index.set("1");p.value.set("-8");p.set_point()
        p.set_loop();self.assertEqual(p.tail.get(),"loop")
        editor.view.set("Both");editor.set_view();self.root.update()
        self.assertTrue(v.canvas.winfo_ismapped() and p.canvas.winfo_ismapped())
        self.assertGreaterEqual(v.canvas.winfo_height(),105)
        self.assertGreaterEqual(p.canvas.winfo_height(),105)
        self.assertEqual(v.values[-1],3)
        self.assertEqual(p.values,[0,-8])
        self.assertEqual(editor.settings()["period_loop_start"],1)
        self.assertEqual(self.app.data(),before)
        editor.apply()
        self.assertEqual(len(accepted),1)
        self.assertEqual(accepted[0]["volume_curve"][-1],3)
        self.assertEqual(accepted[0]["period_curve"],[0,-8])
        self.assertEqual(self.app.data(),before)

    def test_graphical_curve_draft_preview_cancel_save_and_undo(self):
        from tkinter import ttk
        from voice import period
        app=self.app
        before=app.data()
        dlg=app.instrument_dialog()
        button=next(w for w in dlg.winfo_children() if isinstance(w,ttk.Button) and w.cget("text")=="Edit curves…")
        # Real edit through the shared modal and main dialog integration.
        from instrument_designer import InstrumentDesigner
        captured=[]
        with patch("main.InstrumentDesigner",side_effect=lambda *a,**kw:captured.append(InstrumentDesigner(*a,**kw)) or captured[-1]):
            button.invoke(); self.root.update()
        editor=captured[0]
        self.assertLessEqual(editor.window.winfo_reqwidth(),850)
        self.assertLessEqual(editor.window.winfo_reqheight(),590)
        v=editor.panels["volume"]; p=editor.panels["period"]
        v.length.set("4"); v.resize()
        v.index.set("0"); v.value.set("12"); v.set_point()
        v.index.set("1"); v.value.set("0"); v.set_point(); v.set_loop()
        p.length.set("2");p.resize()
        p.index.set("0");p.value.set("65");p.set_point();p.hold()
        # Reject invalid sizes and values without changing points.
        p.length.set("257"); p.resize()
        p.index.set("1");p.value.set("4095");p.set_point()
        self.assertEqual(p.values,[65,0])
        x0,y0,x1,y1=v.geometry()
        v.canvas.event_generate("<Button-1>",x=int(x0+2.5*(x1-x0)/4),y=y0)
        v.canvas.event_generate("<B1-Motion>",x=int(x0+3.5*(x1-x0)/4),y=y1)
        v.canvas.event_generate("<ButtonRelease-1>",x=x1-2,y=y1)
        self.root.update()
        self.assertEqual(v.values,[12,0,15,0])
        with patch.object(app.transport,"start",side_effect=app.transport.prepare):
            editor.hear()
            frames=app.transport.timeline.frames
            self.assertEqual([r[8] for _,r in frames[:6]],[12,0,15,0,0,15])
            self.assertEqual(frames[0][1][0] | frames[0][1][1]<<8,period(60)+65)
            self.assertTrue(any(app.transport.pcm))
            editor.apply()
            self.assertTrue(app.transport.done)
        self.assertEqual(app.data(),before)
        self.assertEqual(app.undo_stack,[])
        apply=next(w for w in dlg.winfo_children() if isinstance(w,ttk.Button) and w.cget("text")=="Apply")
        apply.invoke()
        self.assertEqual(app.project.instruments["Tone"]["volume_curve"],[12,0,15,0])
        self.assertEqual(app.project.instruments["Tone"]["volume_loop_start"],1)
        app.undo();self.assertEqual(app.data(),before)
        dlg=app.instrument_dialog()
        button=next(w for w in dlg.winfo_children() if isinstance(w,ttk.Button) and w.cget("text")=="Edit curves…")
        with patch("main.InstrumentDesigner",side_effect=lambda *a,**kw:captured.append(InstrumentDesigner(*a,**kw)) or captured[-1]):
            button.invoke(); self.root.update()
        editor=captured[-1]; editor.panels["volume"].enabled.set(True)
        editor.cancel()
        dlg.destroy()
        self.assertEqual(app.data(),before)

    def test_instrument_library_main_draft_and_explicit_import(self):
        from tkinter import ttk
        from instrument_library import Preset,save_preset
        from preset_picker import PresetPicker
        from project import PRESETS
        app=self.app;before=app.data()
        dlg=app.instrument_dialog()
        button=next(w for w in dlg.winfo_children() if isinstance(w,ttk.Button) and w.cget("text")=="Library…")
        captured=[]
        with patch("main.PresetPicker",side_effect=lambda *a,**kw:captured.append(PresetPicker(*a,**kw)) or captured[-1]):
            button.invoke();self.root.update()
        picker=captured[0]
        self.assertLessEqual(picker.window.winfo_reqwidth(),850)
        self.assertLessEqual(picker.window.winfo_reqheight(),590)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"custom.psginst.json"
            entry=Preset("Tone",{**PRESETS["Tone"],"volume_curve":[8,0],"preview_pitch":40,
                                 "provenance":"Custom diagnostic"})
            save_preset(path,entry);picker.add_file(path)
            with patch.object(app.transport,"start",side_effect=app.transport.prepare):
                picker.hear()
                self.assertEqual(app.transport.timeline.frames[0][1][8],8)
                self.assertTrue(any(app.transport.pcm))
                picker.apply()
                self.assertTrue(app.transport.done)
        self.assertEqual(app.data(),before)
        self.assertEqual(app.undo_stack,[])
        apply=next(w for w in dlg.winfo_children() if isinstance(w,ttk.Button) and w.cget("text")=="Apply")
        apply.invoke()
        self.assertEqual(app.project.instruments["Tone (2)"],entry.instrument)
        self.assertEqual(app.project.instruments["Tone"],PRESETS["Tone"])
        app.undo();self.assertEqual(app.data(),before)

    def test_sfx_library_group_preview_and_explicit_save(self):
        from tkinter import ttk
        from preset_picker import PresetPicker
        from instrument_designer import InstrumentDesigner
        from instrument_library import Preset, save_preset
        from project import PRESETS
        app=self.app; before=app.data()
        dlg=app.instrument_dialog()
        button=next(w for w in dlg.winfo_children() if isinstance(w,ttk.Button) and w.cget("text")=="Library…")
        captured=[]
        with patch("main.PresetPicker",side_effect=lambda *a,**kw:captured.append(PresetPicker(*a,**kw)) or captured[-1]):
            button.invoke();self.root.update()
        picker=captured[0]
        picker.preset_group.set("Game SFX");picker.group_box.event_generate("<<ComboboxSelected>>");self.root.update()
        self.assertEqual(picker.listbox.size(),20)
        index=next(i for i,e in enumerate(picker.visible_entries) if e.name=="SFX: Jump")
        picker.listbox.selection_clear(0,"end");picker.listbox.selection_set(index);picker.select()
        entry=picker.selected()
        self.assertIn("200 ms",picker.info.get())
        with patch.object(app.transport,"start",side_effect=app.transport.prepare):
            picker.hear()
            frames=app.transport.timeline.frames
            self.assertEqual([r[8] for _,r in frames[:10]],entry.instrument["volume_curve"])
            self.assertTrue(all(r[8]==0 for _,r in frames[10:]))
            # New complete-effect playback has the intended short duration
            # and silent-loop lVGM semantics rather than a one-second audition.
            picker.sfx_hear_button.invoke()
            self.assertEqual(app.transport.timeline.intro,9)
            self.assertEqual(app.transport.timeline.loop_ticks,5)
            self.assertEqual(len(app.transport.timeline.frames),14)
            with tempfile.TemporaryDirectory() as output:
                with patch("preset_picker.filedialog.askdirectory",return_value=output):
                    picker.sfx_export_button.invoke()
                exported=Path(output)/"sfx_jump"
                self.assertTrue((exported/"sfx_jump_sfx.h").is_file())
            from game_sfx import compile_effect
            idx=next(i for i,e in enumerate(picker.visible_entries) if e.name=="SFX: Waterfall gentle")
            picker.listbox.selection_clear(0,"end");picker.listbox.selection_set(idx);picker.select()
            self.assertIn("Ambient loop",picker.info.get())
            ambient=compile_effect(picker.selected())
            picker.sfx_hear_button.invoke()
            self.assertEqual(app.transport.timeline,ambient.preview_timeline())
            self.assertFalse(app.transport.loop)
            self.assertIn("3-cycle preview",picker.status.get())
            with tempfile.TemporaryDirectory() as output:
                with patch("preset_picker.filedialog.askdirectory",return_value=output):
                    picker.sfx_export_button.invoke()
                header=Path(output)/"sfx_waterfall_gentle"/"sfx_waterfall_gentle_sfx.h"
                self.assertIn("_LOOP_START 4",header.read_text())
            picker.cancel()
            self.assertTrue(app.transport.done)
        self.assertEqual(app.data(),before)
        # File import outside the current filter switches to All sounds.
        with tempfile.TemporaryDirectory() as folder:
            custom=Path(folder)/"new.psginst.json"
            save_preset(custom,Preset("Custom",PRESETS["Tone"]))
            with patch("main.PresetPicker",side_effect=lambda *a,**kw:captured.append(PresetPicker(*a,**kw)) or captured[-1]):
                button.invoke()
            picker=captured[-1]
            picker.preset_group.set("Game SFX");picker.refresh_presets()
            opened=picker.add_file(custom)
            self.assertEqual(picker.preset_group.get(),"All sounds")
            self.assertEqual(picker.selected(),opened)
            picker.cancel()
        designer_button=next(w for w in dlg.winfo_children() if isinstance(w,ttk.Button) and w.cget("text")=="Edit curves…")
        editors=[]
        with patch("main.InstrumentDesigner",side_effect=lambda *a,**kw:editors.append(InstrumentDesigner(*a,**kw)) or editors[-1]):
            designer_button.invoke();self.root.update()
        editor=editors[0]
        editor.preset_group.set("Game SFX");editor.refresh_presets()
        self.assertEqual(len(editor.visible_entries),20)
        editor.preset_box.current(next(i for i,e in enumerate(editor.visible_entries) if e.name=="SFX: Jump"))
        editor.load_selected()
        self.assertEqual(editor.settings(),entry.instrument)
        editor.preset_group.set("Instruments");editor.refresh_presets()
        self.assertIn("Organ", {entry.name for entry in editor.visible_entries})
        self.assertEqual(editor.settings(),entry.instrument)  # browsing is not loading
        with tempfile.TemporaryDirectory() as output:
            from instrument_library import load_preset
            editor.panels["volume"].values[0]=10
            with patch("instrument_designer.filedialog.askdirectory",return_value=output):
                editor.sfx_export_button.invoke()
            exported=load_preset(Path(output)/"sfx_jump"/"sfx_jump.psginst.json")
            self.assertEqual(exported.instrument["volume_curve"][0],10)
            self.assertNotEqual(exported.instrument,entry.instrument)
            editor.panels["volume"].values[0]=entry.instrument["volume_curve"][0]
        editor.apply()
        self.assertEqual(app.data(),before)
        apply=next(w for w in dlg.winfo_children() if isinstance(w,ttk.Button) and w.cget("text")=="Apply")
        apply.invoke()
        self.assertEqual(app.project.instruments[entry.name],entry.instrument)
        app.undo();self.assertEqual(app.data(),before)

    def test_fractional_swing_gui_and_real_playhead(self):
        from audio import SAMPLES_PER_TICK
        from timeline import compile_region
        app=self.app; before=app.data()
        app.bpm.set("112.5");app.swing.set("56.25");app.bars.set("5");app.loop_end.set("5")
        app.apply_settings();self.root.update()
        p=app.project
        self.assertEqual((p.bpm,p.swing),(112.5,56.25))
        app.clip=p.add_clip(Clip(1,2,bars=2,notes=[Note(1,2,60,"Tone",15)]))
        app.position=2;app.refresh()
        self.assertIn("swing 56.25%",app.header.cget("text"))
        self.assertIn("musical grid",app.detail.get())
        with patch.object(app.transport,"start",side_effect=app.transport.prepare):
            app.play_clip()
            self.assertEqual(app.transport.timeline.frames,compile_region(p,2,4).frames)
            grid=p.grid(); start=grid[32]
            for step in (32,33,34,47,63):
                app.transport.position=(grid[step]-start)*SAMPLES_PER_TICK*2
                app.update_playhead()
                self.assertAlmostEqual(app.arr.coords(app.playhead)[0],step*app.ax_scale/16)
            app.stop()
        app.undo()
        self.assertEqual(app.data(),before)
        self.assertEqual(app.swing.get(),"50")
        self.assertEqual(app.bpm.get(),"100")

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
    def test_drum_grid_preview_origin_and_undo(self):
        app=self.app
        app.project=Project(bpm=113,bars=6,loop_end=4)
        app.project.add_clip(Clip(0,2,notes=[Note(0,16,36,"Bass",10)]))
        app.clip=app.project.add_clip(Clip(2,2,bars=2,name="Drum grid"))
        app.channel=2; app.position=2
        app.sync_settings(); app.refresh()
        dlg=app.drum_grid(); self.root.update()
        from drums import step_hit
        from timeline import compile_region
        dlg.cells["Kick",0].invoke(); dlg.cells["Snare",4].invoke()
        dlg.cells["Hat",4].invoke()
        self.assertEqual(step_hit(app.clip,0),"Kick")
        self.assertEqual(step_hit(app.clip,4),"Hat")
        self.assertEqual(len(app.clip.notes),2)
        before=app.data()
        # Real native rendering and buffer, but not a physical audio device.
        with patch.object(app.transport,"start",side_effect=app.transport.prepare):
            dlg.preview(); self.root.update()
            self.assertEqual(app.transport.timeline.frames,compile_region(app.project,2,3).frames)
            self.assertEqual(app.preview_origin_bar,2)
            app.update_playhead()
            self.assertAlmostEqual(app.arr.coords(app.playhead)[0],2*app.ax_scale,places=3)
            app.mutes[0].set(True); app.mix_changed()
            self.assertEqual(app.preview_origin_bar,2)
            self.assertTrue(all(r[8]==0 for _,r in app.transport.timeline.frames))
            app.play_clip()
            self.assertEqual(app.transport.timeline.frames,compile_region(app.project,2,4).mute([0]).frames)
            self.assertEqual(app.preview_origin_bar,2)
            dlg.hear("Kick")
            self.assertIsNone(app.preview_origin_bar)
            self.assertFalse(app.transport.loop)
            self.assertEqual(app.data(),before)
            app.stop()
        dlg.window.destroy()
        app.undo()
        c=next(c for c in app.project.clips if c.channel==2)
        self.assertEqual(step_hit(c,4),"Snare")

    def test_piano_roll_scrolling_audition_keys_and_atomic_edits(self):
        app=self.app
        app.project=Project(bpm=120,bars=8,loop_end=8)
        app.clip=app.project.add_clip(Clip(0,0,bars=8,notes=[Note(0,2,60,"Bass",12),Note(4,2,64)]))
        app.refresh()
        self.root.geometry("850x590")
        self.root.update()
        self.assertGreaterEqual(app.note_controls.winfo_width(),app.note_controls.winfo_reqwidth())
        self.assertGreaterEqual(app.arr_controls.winfo_width(),app.arr_controls.winfo_reqwidth())
        app.piano.xview_moveto(.5)
        app.piano.yview_moveto(.5)
        self.root.update()
        # Actual canvas overlay positions follow both scrolling axes.
        self.assertAlmostEqual(app.piano.bbox("pitch_keys")[0],app.piano.canvasx(0),delta=2)
        self.assertAlmostEqual(app.piano.bbox("time_ruler")[1],app.piano.canvasy(0),delta=2)
        before=app.data()
        from types import SimpleNamespace
        _,pitch=app.piano_coords(SimpleNamespace(x=15,y=70))
        with patch.object(app.transport,"start",side_effect=app.transport.prepare):
            app.piano.event_generate("<Button-1>",x=15,y=70)
            app.piano.event_generate("<ButtonRelease-1>",x=15,y=70)
            self.root.update()
            from note_editor import audition_pitch
            self.assertEqual(app.transport.timeline.frames,
                             audition_pitch(app.project,0,pitch,app.instrument.get(),int(app.volume.get())).frames)
            self.assertFalse(app.transport.loop)
            self.assertIsNone(app.preview_origin_bar)
            self.assertEqual(app.data(),before)
            self.assertFalse(app.dirty)
            self.assertEqual(app.undo_stack,[])
            app.stop()
        app.refresh(); self.root.update()
        self.assertAlmostEqual(app.piano.bbox("pitch_keys")[0],app.piano.canvasx(0),delta=2)
        self.assertAlmostEqual(app.piano.bbox("time_ruler")[1],app.piano.canvasy(0),delta=2)
        app.piano.xview_moveto(0)
        app.piano.yview_moveto((108-60)*14/(88*14+24)-.045)
        self.root.update()
        y=int(24+(108-60)*14+7-app.piano.canvasy(0))
        app.piano.event_generate("<Button-1>",x=56,y=y)
        app.piano.event_generate("<ButtonRelease-1>",x=56,y=y)
        self.root.update()
        self.assertIsNotNone(app.note)
        app.piano.focus_force(); self.root.update()
        app.piano.event_generate("<KeyPress-Right>"); self.root.update()
        self.assertEqual(app.note.step,1)
        app.piano.event_generate("<Shift-KeyPress-Right>"); self.root.update()
        self.assertEqual(app.note.length,3)
        app.piano.event_generate("<KeyPress-Up>"); self.root.update()
        self.assertEqual(app.note.pitch,61)
        # Rejected copy or move must not make an undo or dirty edit.
        changed=app.data(); count=len(app.undo_stack)
        with self.assertRaises(ValueError):
            app.copy_note()
        self.assertEqual(app.data(),changed)
        self.assertEqual(len(app.undo_stack),count)
        app.piano.event_generate("<Shift-KeyPress-Left>"); self.root.update()
        app.piano.event_generate("<KeyPress-Left>"); self.root.update()
        app.piano.event_generate("<Control-KeyPress-d>"); self.root.update()
        self.assertEqual(app.note.step,2)
        self.assertEqual(len(app.clip.notes),3)
        app.piano.event_generate("<KeyPress-Delete>"); self.root.update()
        self.assertEqual(len(app.clip.notes),2)
        self.assertEqual(len(app.project.clips),1)
        # Delete without a selected note must not delete its entire clip.
        app.piano.event_generate("<KeyPress-Delete>"); self.root.update()
        self.assertEqual(len(app.project.clips),1)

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
