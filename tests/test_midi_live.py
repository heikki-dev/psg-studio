"""Diagnostic notes and actual AY stream, not copyrighted tune fixtures."""
import sys
import gc
import subprocess
import time
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import tkinter as tk

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from audio import render
from live_audio import (LiveVoice, NativeChip, LiveMonitor, LiveBacking, velocity_volume, PCM_BYTES)
from midi_input import MidiInput
from project import Project, Clip, Note, PRESETS
from timeline import Timeline, compile_project, compile_region, period, native_path, step_tick


class FakePort:
    def __init__(self, callback):
        self.callback=callback
        self.closed=False

    def send(self, kind, **kwargs):
        self.callback(SimpleNamespace(type=kind, channel=kwargs.pop("channel",0), **kwargs))

    def close(self):
        self.closed=True


class FakeBackend:
    def __init__(self):
        self.available=True
        self.port=None

    def get_input_names(self):
        return ["Diagnostic USB MIDI"] if self.available else []

    def open_input(self, name, callback):
        self.port=FakePort(callback)
        return self.port


class MidiBoundaryTests(unittest.TestCase):
    def test_normalization_bounded_queue_and_reconnect(self):
        backend=FakeBackend()
        midi=MidiInput(backend,capacity=2)
        midi.open("Diagnostic USB MIDI")
        old=backend.port
        old.send("note_on",note=60,velocity=75)
        old.send("note_on",note=60,velocity=0)
        old.send("note_on",note=62,velocity=80)
        events=midi.drain()
        self.assertEqual([e.kind for e in events],["note_on","note_off"])
        self.assertEqual(midi.dropped,1)
        self.assertLessEqual(events[0].received_ns,events[1].received_ns)
        midi.open("Diagnostic USB MIDI")
        self.assertTrue(old.closed)
        old.send("note_on",note=65,velocity=90)
        self.assertEqual(midi.drain(),[])
        self.assertEqual(midi.dropped,0)
        midi.close()


class VoiceTests(unittest.TestCase):
    def test_velocity_channel_and_exact_arrangement_voice(self):
        for ch in range(3):
            voice=LiveVoice()
            voice.configure(ch,PRESETS["Organ"],15)
            voice.note_on(60,127)
            p=Project(bpm=120,bars=1,loop_end=1)
            p.add_clip(Clip(ch,0,notes=[Note(0,4,60,"Organ",15)]))
            frames=compile_project(p).frames
            for i in range(20):
                f=voice.frame()
                self.assertEqual(f,frames[i])
                self.assertEqual(f[1][8+ch],max(12,15-2*i))
                self.assertEqual([v for j,v in enumerate(f[1][8:11]) if j!=ch],[0,0])
            self.assertEqual(voice.frame()[1][2*ch] | voice.frame()[1][2*ch+1]<<8,period(60))
            voice.note_off(60)
            self.assertEqual(voice.frame()[1][8:11],(0,0,0))
        self.assertEqual(velocity_volume(50,15),6)
        self.assertEqual(velocity_volume(1,15),1)
        self.assertEqual(velocity_volume(127,0),0)

    def test_last_note_priority_release_sustain_and_preset_snapshot(self):
        v=LiveVoice()
        v.configure(1,PRESETS["Tone"],15)
        v.note_on(64,100)
        tone=v.frame()
        v.configure(1,PRESETS["Noise hat"],15)
        self.assertEqual(v.frame()[1][7],tone[1][7])
        v.note_on(67,127)
        noise=v.frame()
        self.assertEqual(noise[1][6],3)
        self.assertEqual(noise[1][7]&2,2)
        self.assertEqual(noise[1][7]&16,0)
        v.sustain(True)
        v.note_off(67)
        self.assertIn(67,v.held)
        v.sustain(False)
        self.assertEqual(v.frame()[1][2] | v.frame()[1][3]<<8,period(64))
        v.note_off(64)
        self.assertEqual(v.frame()[1][8:11],(0,0,0))
        v.note_on(57,127)
        v.note_on(57,0)
        self.assertEqual(v.frame()[1][8:11],(0,0,0))
        v.note_on(60,127)
        v.configure(2,PRESETS["Tone"],15)
        self.assertEqual(v.frame()[1][8:11],(0,0,0))
        self.assertFalse(v.note_on(12,127))

    def test_stream_and_offline_renderer_are_byte_identical(self):
        v=LiveVoice()
        v.configure(2,PRESETS["Tone"],12)
        v.note_on(60,127)
        frames=[v.frame() for _ in range(9)]
        v.note_off(60)
        frames.extend(v.frame() for _ in range(3))
        v.configure(0,PRESETS["PSG Snare"],14)
        v.note_on(69,127)
        frames.extend(v.frame() for _ in range(9))
        expected=render(Timeline(frames,0,"Diagnostic"),1)
        with NativeChip() as chip:
            blocks=[chip.render(frame) for frame in frames]
        self.assertEqual(b"".join(blocks),expected)
        self.assertTrue(any(blocks[0]))
        self.assertTrue(all(len(b)==PCM_BYTES for b in blocks))
        invalid=subprocess.run([str(native_path()),"stream"],input=b"abc",
                               capture_output=True,timeout=2)
        self.assertNotEqual(invalid.returncode,0)
        self.assertEqual(invalid.stdout,b"")


class BackingTests(unittest.TestCase):
    def test_exact_register_mix_for_all_channels_and_two_wraps(self):
        for ch in range(3):
            p = Project(bpm=137,bars=3,loop_start=1,loop_end=2)
            others = [c for c in range(3) if c != ch]
            p.add_clip(Clip(others[0],0,bars=2,notes=[Note(14,8,36,"Bass",12)]))
            p.add_clip(Clip(others[1],1,notes=[Note(0,1,48,"PSG Hat",11),Note(12,1,48,"PSG Snare",14)]))
            # Existing notes on the armed channel must not sound.
            old = p.add_clip(Clip(ch,1,notes=[Note(0,16,75,"Tone",15)]))
            before = p.json_data()
            backing = LiveBacking(p,ch,1,2)
            self.assertEqual(p.json_data(),before)
            self.assertEqual(backing.ticks,step_tick(32,137)-step_tick(16,137))
            p.clips.remove(old)
            voice=LiveVoice()
            voice.configure(ch,PRESETS["Tone"],10)
            # Compare exactly to an arrangement with a sustained replacement.
            p.add_clip(Clip(ch,1,notes=[Note(0,16,60,"Tone",10)]))
            expected = compile_region(p,1,2).frames
            voice.note_on(60,127)
            actual = [backing.mix(voice.frame(),i) for i in range(2*backing.ticks)]
            self.assertEqual([frame for frame,conflict in actual],expected*2)
            self.assertFalse(any(conflict for frame,conflict in actual))
            voice.note_off(60)
            self.assertEqual(backing.mix(voice.frame(),0),(backing.frames[0],False))
            # Same single chip renders the exact reference PCM.
            with NativeChip() as chip:
                pcm=b"".join(chip.render(frame) for frame,_ in actual)
            self.assertEqual(pcm,render(Timeline(expected,0,"Diagnostic"),2))

    def test_noise_conflict_never_changes_backing_and_recovers(self):
        p=Project(bpm=120,bars=1,loop_end=1)
        p.add_clip(Clip(0,0,notes=[Note(0,4,36,"Bass",12)]))
        p.add_clip(Clip(2,0,notes=[Note(0,2,48,"PSG Hat",11)]))
        # Existing armed noise conflicts; removal must happen before compilation.
        p.add_clip(Clip(1,0,notes=[Note(0,1,48,"PSG Snare",15)]))
        backing=LiveBacking(p,1,0,1)
        v=LiveVoice()
        v.configure(1,PRESETS["PSG Kick"],15)
        v.note_on(60,127)
        (trig,regs),conflict=backing.mix(v.frame(),0)
        base=backing.frames[0][1]
        self.assertTrue(conflict)
        self.assertEqual(regs[6],base[6])
        self.assertEqual(regs[8],base[8])
        self.assertEqual(regs[10],base[10])
        self.assertEqual(regs[7]&0b101101,base[7]&0b101101)
        self.assertEqual(regs[7]&2,0)  # live tone remains
        self.assertEqual(regs[7]&16,16)  # incompatible live noise suppressed
        v.configure(1,PRESETS["PSG Snare"],15)
        v.note_on(60,127)
        (_,regs),conflict=backing.mix(v.frame(),0)
        self.assertTrue(conflict)
        self.assertEqual(regs[9],0)  # noise-only voice silenced
        v.configure(1,PRESETS["PSG Hat"],15)
        v.note_on(60,127)
        (_,regs),conflict=backing.mix(v.frame(),0)
        self.assertFalse(conflict)
        self.assertEqual(regs[9],15)
        v.configure(1,PRESETS["PSG Snare"],15)
        v.note_on(60,127)
        (_,regs),conflict=backing.mix(v.frame(),15)
        self.assertFalse(conflict)
        self.assertEqual(regs[6],11)
        self.assertEqual(regs[9],15)


class MidiGuiTests(unittest.TestCase):
    def setUp(self):
        # Prior tests create/destroy independent Tcl interpreters. Collect
        # their unreachable widget cycles on the Tk thread, not audio worker.
        gc.collect()
        try:
            self.root=tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        from main import Studio
        from midi_audition import MidiAudition
        self.app=Studio(self.root)
        self.app.project.add_clip(Clip(0,0,notes=[Note(0,4,36,"Bass",12)]))
        self.app.project.add_clip(Clip(2,0,notes=[Note(0,1,48,"PSG Hat",11)]))
        self.app.refresh()
        self.root.update()
        self.backend=FakeBackend()
        self.blocks=[]
        self.registers=[]
        registers=self.registers
        class TraceChip(NativeChip):
            def render(self, frame):
                registers.append(frame)
                return super().render(frame)
        @contextmanager
        def fake_output():
            def write(pcm):
                self.blocks.append(pcm)
                time.sleep(.005)
                return False
            yield write
        self.monitor=LiveMonitor(chip_factory=TraceChip,output_factory=fake_output)
        self.local_controls=tempfile.TemporaryDirectory()
        self.addCleanup(self.local_controls.cleanup)
        with patch("midi_audition.config_path",return_value=Path(self.local_controls.name)/"cc.json"), \
                patch("main.MidiAudition",side_effect=lambda app:MidiAudition(
                app,lambda:MidiInput(self.backend),lambda:self.monitor)):
            self.dlg=self.app.midi_audition()

    def tearDown(self):
        if hasattr(self,"dlg") and not self.dlg.closed:
            if self.dlg.take is not None:
                self.dlg.discard_take()
            self.dlg.close()
        if hasattr(self,"root"):
            self.root.destroy()

    def pump(self, predicate, timeout=1.5):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            self.root.update()
            if predicate():
                return
            time.sleep(.01)
        self.fail("GUI/audio worker did not reach expected state")

    def test_cc_learn_next_note_persistence_transport_and_take_lock(self):
        from midi_controls import ControllerMap
        d=self.dlg
        before=self.app.data()
        d.channel.set("B")
        d.scope.set("Solo")
        d.preset.set("Tone"); d.select_preset()
        d.connect_button.invoke()
        panel=d.open_controller()
        self.root.update()
        self.assertLessEqual(panel.window.winfo_width(),850)
        self.assertLessEqual(panel.window.winfo_height(),590)
        send=self.backend.port.send
        def cc(control,value=127,channel=0):
            send("control_change",control=control,value=value,channel=channel)
        panel.learn("limit")
        cc(7,50,channel=1)
        cc(64)
        self.pump(lambda:"Reserved" in panel.status.get())
        self.assertIsNotNone(panel.pending)
        cc(7,50)
        self.pump(lambda:panel.pending is None)
        self.assertEqual(d.limit.get(),15)  # learning event must not change draft
        panel.learn("decay")
        cc(7)
        self.pump(lambda:"already assigned" in panel.status.get())
        panel.cancel_learn()
        panel.rows["period_offset"][1].set("Relative ±")
        panel.learn("period_offset")
        cc(74,1)
        self.pump(lambda:panel.pending is None)
        panel.learn("start");cc(20)
        self.pump(lambda:panel.pending is None)
        panel.learn("stop");cc(21)
        self.pump(lambda:panel.pending is None)
        panel.close()
        self.assertEqual(ControllerMap.load(d.controls_path).bindings,d.controls.bindings)
        cc(20,0)
        cc(20)
        self.pump(lambda:self.monitor.running)
        send("note_on",note=60,velocity=127)
        self.pump(lambda:60 in self.monitor.voice.held)
        cc(7,64);cc(74,6);cc(74,127)
        self.pump(lambda:d.limit.get()==8 and d.fields["period_offset"].get()==5)
        with self.monitor.lock:
            self.assertEqual(self.monitor.voice.held[60][0],15)
            self.assertNotIn("period_offset",self.monitor.voice.held[60][1])
        send("note_on",note=62,velocity=127)
        self.pump(lambda:62 in self.monitor.voice.held)
        with self.monitor.lock:
            self.assertEqual(self.monitor.voice.held[62][0],8)
            self.assertEqual(self.monitor.voice.held[62][1]["period_offset"],5)
        self.pump(lambda:any(r[1][2]+256*r[1][3]==period(62)+5 for r in self.registers))
        cc(64)
        send("note_off",note=62,velocity=0)
        self.pump(lambda:62 in self.monitor.voice.sustained)
        cc(123,0)
        self.pump(lambda:not self.monitor.voice.held)
        self.assertEqual(self.app.data(),before)
        self.assertFalse(self.app.dirty)
        cc(21)
        self.pump(lambda:not self.monitor.running)
        # Clear one mapping and verify persistence after reopening.
        panel=d.open_controller()
        panel.remove("period_offset")
        self.assertIsNone(ControllerMap.load(d.controls_path).get(d.midi.port_name,1,74))
        panel.close()
        # Save explicitly, then recording must freeze all learned controls.
        d.save_instrument()
        self.assertEqual(self.app.project.instruments["Tone"]["period_offset"],5)
        self.app.clip=self.app.project.add_clip(Clip(1,0))
        d.update_target()
        d.count_in.set(True)
        d.start_take()
        self.assertIsNotNone(d.take)
        cc(7,127);cc(21)
        self.pump(lambda:self.monitor.frames>=2)
        self.assertEqual(d.limit.get(),8)
        self.assertTrue(d.recording)
        d.discard_take()
        # Same learned CCs also work with the real three-voice engine.
        d.voices.set(3);d.mode_changed()
        cc(20)
        self.pump(lambda:self.monitor.running)
        for pitch in (60,64,67):
            send("note_on",note=pitch,velocity=127)
        self.pump(lambda:self.monitor.poly_pitches()==(60,64,67))
        cc(7,127)
        self.pump(lambda:d.limit.get()==15)
        cc(21)
        self.pump(lambda:not self.monitor.running)

    def test_cc_all_sound_targets_and_modal_safety(self):
        from midi_controls import Binding, PARAMETERS
        d=self.dlg
        d.preset.set("Tone"); d.select_preset()
        d.connect_button.invoke()
        mapping=d.controls
        for index,target in enumerate(PARAMETERS):
            mapping=mapping.assign(Binding(d.midi.port_name,1,30+index,target))
        d.save_controls(mapping)
        def cc(target,value):
            control=30+list(PARAMETERS).index(target)
            self.backend.port.send("control_change",control=control,value=value)
        cc("tone",0)
        self.pump(lambda:"Keep Tone" in d.status.get())
        self.assertTrue(d.tone.get())
        cc("noise",127);cc("tone",0);cc("noise_period",127)
        cc("decay",127);cc("sustain",64);cc("fixed_velocity",127)
        self.pump(lambda:d.fixed_velocity.get())
        self.assertFalse(d.tone.get())
        self.assertTrue(d.noise.get())
        self.assertEqual(d.fields["noise_period"].get(),31)
        self.assertEqual(d.fields["decay"].get(),15)
        self.assertEqual(d.fields["sustain"].get(),8)
        d.toggle_sound()
        d.window.update_idletasks()
        self.assertLessEqual(d.window.winfo_width(),850)
        self.assertLessEqual(d.window.winfo_height(),590)
        modal=d.edit_curves()
        cc("noise_period",0);cc("limit",0)
        self.pump(lambda:modal.fields["noise_period"].get()==1 and modal.limit.get()==0)
        self.assertEqual(d.fields["noise_period"].get(),31)
        self.assertEqual(d.limit.get(),15)
        modal.cancel()
        self.assertEqual(d.fields["noise_period"].get(),31)
        self.assertEqual(d.limit.get(),15)
        panel=d.open_controller()
        panel.learn("limit")
        d.disconnect()
        self.assertIsNone(d.controller_dialog)
        self.assertIsNone(panel.pending)
        self.assertFalse(d.midi.connected)
        self.assertFalse(self.app.dirty)

    def test_unified_designer_preset_cc_velocity_channel_and_save(self):
        d=self.dlg
        app=self.app
        before=app.data()
        d.channel.set("B"); d.scope.set("Solo")
        d.connect_button.invoke()
        editor=d.edit_curves();self.root.update()
        self.assertLessEqual(editor.window.winfo_reqwidth(),850)
        self.assertLessEqual(editor.window.winfo_reqheight(),590)
        self.assertIn("Organ", {entry.name for entry in editor.entries})
        supplied = next(i for i,e in enumerate(editor.entries) if e.name=="Organ")
        editor.preset_box.current(supplied);editor.load_selected()
        self.assertEqual(editor.loaded_name,"Organ")
        self.assertEqual(editor.settings(),editor.entries[supplied].instrument)
        self.assertEqual(app.data(),before)
        bend = next(i for i,e in enumerate(editor.entries) if e.name=="Lead: Blues bend")
        editor.preset_box.current(bend);editor.load_selected()
        self.assertEqual(editor.loaded_name,"Lead: Blues bend")
        self.assertEqual(editor.settings(),editor.entries[bend].instrument)
        self.assertEqual(app.data(),before)
        index=next(i for i,e in enumerate(editor.entries) if e.name=="Piano: Long warm")
        editor.preset_box.current(index);editor.load_selected()
        self.assertEqual(editor.loaded_name,"Piano: Long warm")
        self.assertGreater(len(editor.settings()["volume_curve"]),180)
        self.assertEqual(app.data(),before)
        editor.velocity_mode.set("3 levels")
        editor.monitor_button.invoke()
        self.pump(lambda:self.monitor.running)
        for velocity,expected in ((25,5),(60,10),(110,15)):
            self.backend.port.send("note_on",note=60,velocity=velocity)
            self.pump(lambda:60 in self.monitor.voice.held)
            with self.monitor.lock:
                self.assertEqual(self.monitor.voice.held[60][0],expected)
            self.backend.port.send("note_off",note=60,velocity=0)
            self.pump(lambda:60 not in self.monitor.voice.held)
        editor.fixed_velocity.set(True)
        self.backend.port.send("note_on",note=64,velocity=25)
        self.pump(lambda:64 in self.monitor.voice.held)
        with self.monitor.lock:
            self.assertEqual(self.monitor.voice.held[64][0],15)
        self.backend.port.send("note_off",note=64,velocity=0)
        self.pump(lambda:not self.monitor.voice.held)
        editor.fixed_velocity.set(False)
        controls=d.open_controller(from_designer=True)
        self.assertIs(controls.parent,editor.window)
        controls.learn("limit")
        self.backend.port.send("control_change",control=7,value=60)
        self.pump(lambda:controls.pending is None)
        controls.close()
        self.backend.port.send("control_change",control=7,value=64)
        self.pump(lambda:editor.limit.get()==8)
        self.assertEqual(d.limit.get(),15)
        editor.channel.set("C");editor.change_channel()
        self.assertFalse(self.monitor.running)
        editor.monitor_button.invoke()
        self.pump(lambda:self.monitor.running)
        self.backend.port.send("note_on",note=65,velocity=60)
        self.pump(lambda:65 in self.monitor.voice.held)
        with self.monitor.lock:
            self.assertEqual(self.monitor.voice.channel,2)
            self.assertEqual(self.monitor.voice.held[65][0],5)
        self.backend.port.send("note_off",note=65,velocity=0)
        self.pump(lambda:not self.monitor.voice.held)
        self.assertEqual(app.data(),before)
        editor.save()
        self.assertIsNone(d.designer)
        self.assertIn("Piano: Long warm",app.project.instruments)
        self.assertEqual(d.channel.get(),"C")
        self.assertEqual(d.velocity_mode.get(),"3 levels")
        self.assertEqual(d.limit.get(),8)
        self.assertEqual(len(app.undo_stack),1)
        saved=app.data()
        # A cancelled channel and preset change must not leave the monitor
        # running on the discarded channel or mutate the saved project.
        editor=d.edit_curves()
        editor.preset_box.current(0);editor.load_selected()
        editor.channel.set("A");editor.change_channel()
        editor.monitor_button.invoke()
        self.pump(lambda:self.monitor.running)
        editor.cancel()
        self.assertFalse(self.monitor.running)
        self.assertEqual(d.channel.get(),"C")
        self.assertEqual(app.data(),saved)

    def test_wav_comparison_stops_backing_and_saves_editable_midi_patch(self):
        from test_wav_analysis import diagnostic_piano, write_pcm
        d, app = self.dlg, self.app
        before=app.data()
        d.channel.set("B"); d.scope.set("Song loop")
        d.connect_button.invoke(); d.monitor_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        editor=d.edit_curves()
        old=editor.settings()
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"private-note.wav"
            write_pcm(path,diagnostic_piano,seconds=3)
            comparison=editor.open_wav()
            self.assertFalse(self.monitor.running)
            comparison.open_path(path)
            self.pump(lambda:comparison.result is not None,timeout=5)
            expected=comparison.result.fit.preset
            with patch.object(app.transport,"_start_stream"):
                comparison.hear("psg")
                d.toggle_monitor()
                self.assertFalse(self.monitor.running)
                self.assertFalse(app.transport.done)
                comparison.cancel()
            self.assertEqual(app.transport.pcm,b"")
            self.assertEqual(editor.settings(),old)
            self.assertEqual(app.data(),before)
            comparison=editor.open_wav()
            comparison.open_path(path)
            self.pump(lambda:comparison.result is not None,timeout=5)
            comparison.use()
            self.assertIsNone(editor.wav_dialog)
            self.assertEqual(editor.settings(),expected.instrument)
            self.assertEqual(app.data(),before)
            editor.monitor_button.invoke()
            self.pump(lambda:self.monitor.running)
            self.backend.port.send("note_on",note=60,velocity=127)
            self.pump(lambda:60 in self.monitor.voice.held)
            with self.monitor.lock:
                self.assertEqual(self.monitor.voice.held[60][1],expected.instrument)
            self.backend.port.send("note_off",note=60,velocity=0)
            self.pump(lambda:not self.monitor.voice.held)
            editor.save()
            self.assertEqual(app.project.instruments[expected.name],expected.instrument)
            self.assertEqual(len(app.undo_stack),1)
            app.undo()
            self.assertEqual(app.data(),before)

    def test_game_sfx_complete_preview_releases_device_before_midi_restart(self):
        from game_sfx import compile_effect
        d,app=self.dlg,self.app
        before=app.data()
        d.channel.set("B"); d.scope.set("Song loop")
        d.connect_button.invoke();d.monitor_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        editor=d.edit_curves();self.root.update()
        self.assertLessEqual(editor.window.winfo_reqwidth(),850)
        self.assertLessEqual(editor.window.winfo_reqheight(),590)
        editor.preset_group.set("Game SFX");editor.refresh_presets()
        entry=next(e for e in editor.visible_entries if e.name=="SFX: Door mechanism")
        editor.preset_box.current(editor.visible_entries.index(entry));editor.load_selected()
        self.assertEqual(str(editor.sfx_hear_button["state"]),"normal")
        with patch.object(app.transport,"_start_stream"):
            editor.sfx_hear_button.invoke()
            self.assertFalse(self.monitor.running)
            self.assertEqual(app.transport.timeline,compile_effect(entry,1).timeline)
            self.assertFalse(app.transport.loop)
            self.assertFalse(app.transport.done)
            # Merely moving the cursor away must not cut off the one-shot.
            editor.sfx_hear_button.event_generate("<Leave>")
            self.root.update()
            self.assertFalse(app.transport.done)
            editor.monitor_button.invoke()
            self.pump(lambda:self.monitor.running)
            self.assertTrue(app.transport.done)
            self.backend.port.send("note_on",note=entry.pitch,velocity=127)
            self.pump(lambda:entry.pitch in self.monitor.voice.held)
            with self.monitor.lock:
                self.assertEqual(self.monitor.voice.held[entry.pitch][1],entry.instrument)
            self.backend.port.send("note_off",note=entry.pitch,velocity=0)
            self.pump(lambda:not self.monitor.voice.held)
            editor.sfx_hear_button.invoke()
            self.assertFalse(self.monitor.running)
            self.assertFalse(app.transport.done)
            editor.cancel()
            self.assertTrue(app.transport.done)
        self.assertEqual(app.data(),before)
        self.assertEqual(app.undo_stack,[])
        # The Library uses the same exclusive full-effect preview.
        d.monitor_button.invoke();self.pump(lambda:self.monitor.running)
        picker=d.open_library();picker.preset_group.set("Game SFX");picker.refresh_presets()
        index=next(i for i,e in enumerate(picker.visible_entries) if e.name=="SFX: Jump")
        picker.listbox.selection_clear(0,"end");picker.listbox.selection_set(index);picker.select()
        with patch.object(app.transport,"_start_stream"):
            picker.sfx_hear_button.invoke()
            self.assertFalse(self.monitor.running)
            self.assertEqual(app.transport.timeline,compile_effect(picker.selected(),1).timeline)
            self.assertFalse(app.transport.done)
            index=next(i for i,e in enumerate(picker.visible_entries) if e.name=="SFX: Waterfall heavy")
            picker.listbox.selection_clear(0,"end");picker.listbox.selection_set(index);picker.select()
            picker.sfx_hear_button.invoke()
            self.assertFalse(self.monitor.running)
            self.assertEqual(app.transport.timeline,compile_effect(picker.selected(),1).preview_timeline())
            self.assertFalse(app.transport.loop)
            picker.preset_group.set("Instruments");picker.refresh_presets()
            self.assertTrue(app.transport.done)
            self.assertEqual(str(picker.sfx_hear_button["state"]),"disabled")
            picker.cancel()
        self.assertEqual(app.data(),before)

    def test_record_three_level_velocity_map(self):
        d=self.dlg
        app=self.app
        app.project.bpm=240
        app.clip=app.project.add_clip(Clip(1,0))
        d.channel.set("B");d.preset.set("Tone");d.select_preset()
        d.velocity_mode.set("3 levels")
        d.count_in.set(False)
        d.connect_button.invoke()
        d.start_take()
        self.pump(lambda:self.monitor.frames>=2)
        self.backend.port.send("note_on",note=60,velocity=25)
        self.pump(lambda:60 in self.monitor.voice.held)
        self.pump(lambda:self.monitor.frames>=15)
        self.backend.port.send("note_off",note=60,velocity=0)
        self.pump(lambda:not d.recording,timeout=4)
        self.assertTrue(d.take.complete)
        d.apply_take()
        self.assertEqual(len(app.clip.notes),1)
        self.assertEqual(app.clip.notes[0].volume,5)

    def test_injected_midi_monitor_no_recording_and_disconnect(self):
        dlg=self.dlg
        app=self.app
        before=app.data()
        dlg.channel.set("B")
        dlg.connect_button.invoke()
        self.assertTrue(dlg.midi.connected)
        dlg.monitor_button.invoke()
        self.pump(lambda:self.monitor.frames>1)
        self.backend.port.send("note_on",note=60,velocity=75)
        self.pump(lambda:"note on C4" in dlg.activity.get() and bool(self.monitor.voice.held))
        with self.monitor.lock:
            self.assertEqual(self.monitor.voice.channel,1)
            self.assertEqual(self.monitor.voice.held[60][0],velocity_volume(75,15))
        self.pump(lambda:any(any(block) for block in self.blocks))
        self.backend.port.send("note_on",note=60,velocity=0)
        self.pump(lambda:not self.monitor.voice.held)
        dlg.preset.set("Noise hat")
        dlg.select_preset()
        self.backend.port.send("note_on",note=65,velocity=95)
        self.pump(lambda:65 in self.monitor.voice.held)
        with self.monitor.lock:
            self.assertEqual(self.monitor.voice.held[65][1]["noise_period"],3)
        self.backend.port.send("control_change",control=64,value=127)
        self.backend.port.send("note_off",note=65,velocity=0)
        self.pump(lambda:65 in self.monitor.voice.sustained)
        self.backend.port.send("control_change",control=123,value=0)
        self.pump(lambda:not self.monitor.voice.held)
        self.assertEqual(app.data(),before)
        self.assertFalse(app.dirty)
        self.assertEqual(app.undo_stack,[])
        self.backend.port.send("note_on",note=62,velocity=100)
        self.pump(lambda:62 in self.monitor.voice.held)
        self.backend.available=False
        dlg.last_poll=0
        self.pump(lambda:not dlg.midi.connected)
        self.assertFalse(self.monitor.voice.held)
        self.assertTrue(self.backend.port.closed)
        dlg.close()
        self.assertFalse(self.monitor.running)
        self.assertIsNone(app.audition)
        self.assertEqual(app.data(),before)

    def test_backing_loop_with_injected_midi_and_no_project_mutation(self):
        dlg=self.dlg
        app=self.app
        app.project.loop_end=1
        app.project.bpm=240
        before=app.data()
        dlg.channel.set("B")
        dlg.scope.set("Song loop")
        dlg.connect_button.invoke()
        dlg.monitor_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        self.assertEqual(str(dlg.channel_box.cget("state")),"disabled")
        self.assertEqual(str(dlg.scope_box.cget("state")),"disabled")
        self.backend.port.send("note_on",note=60,velocity=75)
        self.pump(lambda:bool(self.monitor.voice.held))
        backing=self.monitor.backing
        self.pump(lambda:self.monitor.frames>=2*backing.ticks+1,timeout=4)
        self.assertIsNotNone(app.playhead)
        self.pump(lambda:dlg.progress.get().startswith("Loop ") and
                  int(dlg.progress.get().split()[1])>=3)
        self.backend.port.send("note_off",note=60,velocity=0)
        self.pump(lambda:not self.monitor.voice.held)
        dlg.monitor_button.invoke()
        self.assertFalse(self.monitor.running)
        self.assertEqual(str(dlg.scope_box.cget("state")),"readonly")
        self.assertGreater(len(self.registers),2*backing.ticks)
        self.assertTrue(any(f[1][9] for f in self.registers))
        for i,(_,r) in enumerate(self.registers):
            base=backing.frames[i%backing.ticks][1]
            self.assertEqual(r[:2],base[:2])
            self.assertEqual(r[4:6],base[4:6])
            self.assertEqual((r[8],r[10]),(base[8],base[10]))
            self.assertEqual(r[7]&0b101101,base[7]&0b101101)
            self.assertEqual(r[6],base[6])
        self.assertEqual(app.data(),before)
        self.assertFalse(app.dirty)
        self.assertEqual(app.undo_stack,[])
        # Restart on another channel: clock resets; no previous held note.
        dlg.channel.set("A")
        dlg.monitor_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        self.assertEqual(self.monitor.backing.channel,0)
        self.assertEqual(self.monitor.conflicts,0)
        self.assertFalse(self.monitor.voice.held)

    def test_selected_clip_scope_and_save_stops_immutable_backing(self):
        dlg=self.dlg
        app=self.app
        app.clip=app.project.add_clip(Clip(1,2,bars=2,notes=[]))
        dlg.scope.set("Selected clip")
        dlg.channel.set("B")
        dlg.monitor_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        backing=self.monitor.backing
        self.assertEqual((backing.first_bar,backing.end_bar),(2,4))
        self.assertEqual(backing.start_tick,step_tick(32,app.project.bpm))
        self.pump(lambda:app.playhead is not None)
        self.assertGreaterEqual(app.arr.coords(app.playhead)[0],2*app.ax_scale)
        dlg.fields["sustain"].set(7)
        dlg.save_instrument()
        self.assertFalse(self.monitor.running)
        self.assertEqual(app.project.instruments["Tone"]["sustain"],7)
        self.assertEqual(len(app.undo_stack),1)

    def test_record_clip_with_count_in_and_apply_one_undo(self):
        dlg=self.dlg
        app=self.app
        app.project.bpm=120
        app.project.loop_end=1
        app.clip=app.project.add_clip(Clip(1,0,notes=[Note(0,1,73,"Tone",12)]))
        dlg.update_target()
        before=app.data()
        dlg.channel.set("B")
        dlg.connect_button.invoke()
        dlg.record_button.invoke()
        self.assertTrue(dlg.recording)
        self.assertEqual(str(dlg.channel_box.cget("state")),"disabled")
        take=dlg.take
        self.pump(lambda:self.monitor.frames>=4)
        self.backend.port.send("note_on",note=50,velocity=75)
        self.pump(lambda:50 in self.monitor.voice.held)
        self.backend.port.send("note_off",note=50,velocity=0)
        self.pump(lambda:not self.monitor.voice.held)
        self.pump(lambda:self.monitor.frames>=take.count_in+5,timeout=4)
        self.backend.port.send("note_on",note=60,velocity=90)
        self.pump(lambda:60 in self.monitor.voice.held)
        self.backend.port.send("control_change",control=64,value=127)
        self.backend.port.send("note_off",note=60,velocity=0)
        self.pump(lambda:60 in self.monitor.voice.sustained)
        self.pump(lambda:self.monitor.frames>=take.count_in+35)
        self.backend.port.send("control_change",control=64,value=0)
        self.pump(lambda:not self.monitor.voice.held)
        self.pump(lambda:not dlg.recording,timeout=4)
        self.assertTrue(take.complete)
        self.assertEqual(len(take.samples),take.ticks)
        self.assertEqual([n.pitch for n in take.notes()],[60])
        self.assertEqual(take.notes()[0].volume,velocity_volume(90,15))
        self.assertFalse(app.dirty)
        self.assertEqual(app.undo_stack,[])
        self.assertEqual(app.data(),before)
        self.assertEqual(str(dlg.apply_button.cget("state")),"normal")
        # Every frame of the two backing voices is untouched in count-in and take.
        backing=self.monitor.backing
        for i,(_,r) in enumerate(self.registers):
            base=backing.frames[i%backing.ticks][1]
            self.assertEqual((r[:2],r[4:6],r[8],r[10],r[7]&0b101101,r[6]),
                             (base[:2],base[4:6],base[8],base[10],base[7]&0b101101,base[6]))
        dlg.apply_button.invoke()
        self.assertIsNone(dlg.take)
        self.assertEqual(app.clip.notes,take.notes())
        self.assertEqual(len(app.undo_stack),1)
        self.assertEqual([c for c in app.data()["clips"] if c["channel"]!=1],
                         [c for c in before["clips"] if c["channel"]!=1])
        self.assertEqual(str(dlg.channel_box.cget("state")),"readonly")
        dlg.close()
        app.undo()
        self.assertEqual(app.data(),before)

    def test_cancel_disconnect_and_empty_take_are_non_destructive(self):
        dlg=self.dlg
        app=self.app
        app.project.bpm=240
        app.clip=app.project.add_clip(Clip(1,0,notes=[Note(0,1,73)]))
        before=app.data()
        dlg.channel.set("B")
        dlg.count_in.set(False)
        dlg.connect_button.invoke()
        dlg.record_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        dlg.discard_button.invoke()
        self.assertIsNone(dlg.take)
        self.assertEqual(app.data(),before)
        dlg.record_button.invoke()
        self.pump(lambda:not dlg.recording,timeout=4)
        self.assertTrue(dlg.take.complete)
        dlg.apply_button.invoke()
        self.assertIn("Empty take",dlg.status.get())
        self.assertEqual(app.data(),before)
        dlg.discard_button.invoke()
        dlg.record_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        dlg.connect_button.invoke()  # disconnect while recording
        self.assertIsNone(dlg.take)
        self.assertFalse(self.monitor.running)
        self.assertEqual(app.data(),before)
        self.assertEqual(app.undo_stack,[])

    def test_sequential_gui_takes_and_serialized_export(self):
        import tempfile
        import json
        from midi_audition import MidiAudition
        from project import write_json
        from timeline import encode, codec
        app=self.app
        app.project.bpm=240
        app.project.loop_end=1
        app.project.add_clip(Clip(1,0,notes=[]))
        for ch in range(3):
            self.dlg.close()
            app.clip=next(c for c in app.project.clips if c.channel==ch)
            app.channel=ch
            with patch("midi_audition.config_path",return_value=Path(self.local_controls.name)/"cc.json"), \
                patch("main.MidiAudition",side_effect=lambda app:MidiAudition(
                    app,lambda:MidiInput(self.backend),lambda:self.monitor)):
                self.dlg=app.midi_audition()
            dlg=self.dlg
            before=app.data()
            dlg.count_in.set(False)
            dlg.connect_button.invoke()
            dlg.record_button.invoke()
            self.pump(lambda:self.monitor.frames>=2)
            self.backend.port.send("note_on",note=60+ch,velocity=90)
            self.pump(lambda:(60+ch) in self.monitor.voice.held)
            self.pump(lambda:self.monitor.frames>=15)
            self.backend.port.send("note_off",note=60+ch,velocity=0)
            self.pump(lambda:not dlg.recording,timeout=4)
            self.assertTrue(dlg.take.complete)
            dlg.apply_button.invoke()
            self.assertIsNone(dlg.take)
            self.assertEqual([c for c in app.data()["clips"] if c["channel"]!=ch],
                             [c for c in before["clips"] if c["channel"]!=ch])
        self.assertEqual(len(app.undo_stack),3)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"take.psgproj.json"
            write_json(path,app.data())
            reopened=Project.from_data(json.loads(path.read_text()))
        self.assertEqual({c.channel:c.notes[0].pitch for c in reopened.clips},{0:60,1:61,2:62})
        timeline=compile_project(reopened)
        self.assertEqual(codec.decode(encode(timeline),len(timeline.repeat(2))),timeline.repeat(2))

    def test_compact_starter_workflow_and_remembered_device(self):
        from midi_audition import MidiAudition
        self.dlg.close()
        app=self.app
        app.loop.set(False)
        app.new_midi_starter()
        self.assertTrue(app.loop.get())
        self.assertIsNone(app.path)
        self.assertEqual(app.channel,1)
        self.assertEqual(app.clip.channel,1)
        self.assertEqual(app.clip.notes,[])
        before=app.data()
        with patch("midi_audition.config_path",return_value=Path(self.local_controls.name)/"cc.json"), \
                patch("main.MidiAudition",side_effect=lambda app:MidiAudition(
                app,lambda:MidiInput(self.backend),lambda:self.monitor)):
            self.dlg=app.midi_audition()
        dlg=self.dlg
        self.root.update()
        self.assertEqual(dlg.channel.get(),"B")
        self.assertEqual(dlg.preset.get(),"Organ")
        self.assertEqual(dlg.scope.get(),"Selected clip")
        self.assertFalse(dlg.sound_settings.winfo_ismapped())
        self.assertLessEqual(dlg.window.winfo_reqheight(),480)
        dlg.sound_button.invoke(); self.root.update()
        self.assertTrue(dlg.sound_settings.winfo_ismapped())
        self.assertLessEqual(dlg.window.winfo_reqheight(),590)
        self.assertLessEqual(dlg.window.winfo_reqwidth(),850)
        dlg.sound_button.invoke(); self.root.update()
        dlg.connect_button.invoke()
        self.assertEqual(str(dlg.ports.cget("state")),"disabled")
        dlg.monitor_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        self.backend.port.send("note_on",note=64,velocity=75)
        self.pump(lambda:64 in self.monitor.voice.held)
        self.backend.port.send("note_off",note=64,velocity=0)
        self.pump(lambda:not self.monitor.voice.held)
        dlg.monitor_button.invoke()
        self.assertEqual(app.data(),before)
        self.assertEqual(app.undo_stack,[])
        dlg.close()
        # Opening a second panel preselects the same USB device without
        # opening it or entering record mode automatically.
        with patch("midi_audition.config_path",return_value=Path(self.local_controls.name)/"cc.json"), \
                patch("main.MidiAudition",side_effect=lambda app:MidiAudition(
                app,lambda:MidiInput(self.backend),lambda:self.monitor)):
            self.dlg=app.midi_audition()
        self.assertEqual(self.dlg.port.get(),"Diagnostic USB MIDI")
        self.assertFalse(self.dlg.midi.connected)
        self.assertFalse(self.monitor.running)

    def test_curve_preset_gui_monitor_and_basic_edit_preserve_shape(self):
        dlg=self.dlg
        app=self.app
        app.project.instruments["Tone"].update(volume_curve=[15,0],volume_loop_start=0,
                                               period_curve=[32,-16],period_loop_start=0)
        dlg.select_preset()
        self.assertIn("Volume curve active",dlg.curve_hint.get())
        before=app.data()
        dlg.scope.set("Solo")
        dlg.connect_button.invoke()
        dlg.monitor_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        self.backend.port.send("note_on",note=60,velocity=127)
        self.pump(lambda:60 in self.monitor.voice.held)
        self.pump(lambda:sum(1 for _,r in self.registers if r[8+self.monitor.voice.channel])>=3)
        ch=self.monitor.voice.channel
        voiced=[r for _,r in self.registers if r[8+ch]]
        self.assertTrue(all(r[2*ch] | r[2*ch+1]<<8 == period(60)+32 for r in voiced))
        self.backend.port.send("note_off",note=60,velocity=0)
        self.pump(lambda:not self.monitor.voice.held)
        self.assertEqual(app.data(),before)
        dlg.monitor_button.invoke()
        dlg.fields["noise_period"].set(7)
        dlg.save_instrument()
        actual=app.project.instruments["Tone"]
        self.assertEqual(actual["volume_curve"],[15,0])
        self.assertEqual(actual["period_curve"],[32,-16])
        self.assertEqual(actual["noise_period"],7)
        dlg.close();app.undo()
        self.assertEqual(app.data(),before)

    def test_designer_live_draft_next_key_cancel_and_apply(self):
        dlg=self.dlg
        app=self.app
        before=app.data()
        dlg.channel.set("B");dlg.scope.set("Song loop")
        dlg.connect_button.invoke();dlg.monitor_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        original_worker=self.monitor.worker
        editor=dlg.edit_curves();self.root.update()
        self.assertLessEqual(editor.window.winfo_reqheight(),590)
        self.assertLessEqual(editor.window.winfo_reqwidth(),850)
        v=editor.panels["volume"]
        v.length.set("1");v.resize();v.value.set("3");v.set_point()
        p=editor.panels["period"]
        p.length.set("1");p.resize();p.value.set("32");p.set_point()
        self.backend.port.send("note_on",note=60,velocity=127)
        self.pump(lambda:any(r[9]==3 and (r[2] | r[3]<<8)==period(60)+32 for _,r in self.registers))
        self.backend.port.send("note_off",note=60,velocity=0)
        self.pump(lambda:not self.monitor.voice.held)
        editor.cancel();self.root.update()
        self.assertIsNone(dlg.designer)
        self.assertNotIn("volume_curve",dlg.settings()[1])
        self.assertEqual(app.data(),before)
        self.assertIs(self.monitor.worker,original_worker)
        self.backend.port.send("note_on",note=62,velocity=127)
        self.pump(lambda:any(r[9]==15 and (r[2] | r[3]<<8)==period(62) for _,r in self.registers))
        self.backend.port.send("note_off",note=62,velocity=0)
        self.pump(lambda:not self.monitor.voice.held)
        editor=dlg.edit_curves()
        v=editor.panels["volume"];v.length.set("1");v.resize();v.value.set("6");v.set_point()
        editor.hear();self.pump(lambda:60 in self.monitor.voice.held)
        editor.apply();self.pump(lambda:60 not in self.monitor.voice.held)
        self.assertEqual(dlg.settings()[1]["volume_curve"],[6])
        self.assertEqual(app.data(),before)
        self.assertIs(self.monitor.worker,original_worker)
        self.assertEqual(app.undo_stack,[])
        dlg.save_instrument()
        self.assertFalse(self.monitor.running)
        self.assertEqual(app.project.instruments["Tone"]["volume_curve"],[6])
        dlg.close();app.undo();self.assertEqual(app.data(),before)

    def test_instrument_save_rejects_shared_noise_conflict_without_mutation(self):
        dlg=self.dlg
        app=self.app
        app.project.add_clip(Clip(1,0,notes=[Note(0,4,60,"Tone",15)]))
        before=app.data()
        dlg.noise.set(True)
        dlg.fields["noise_period"].set(31)
        dlg.save_instrument()
        self.assertIn("Shared noise period conflict",dlg.status.get())
        self.assertEqual(app.data(),before)
        self.assertEqual(app.undo_stack,[])

    def test_instrument_library_midi_preview_export_cancel_and_save(self):
        from instrument_library import Preset, load_preset, save_preset
        import tempfile
        dlg=self.dlg; app=self.app; before=app.data()
        dlg.channel.set("B");dlg.scope.set("Song loop")
        dlg.connect_button.invoke();dlg.monitor_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        worker=self.monitor.worker
        picker=dlg.open_library();self.root.update()
        self.assertLessEqual(picker.window.winfo_reqheight(),590)
        self.assertLessEqual(picker.window.winfo_reqwidth(),850)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"custom.psginst.json"
            entry=Preset("Tone",{**PRESETS["Tone"],"volume_curve":[7],"preview_pitch":40})
            save_preset(path,entry);picker.add_file(path)
            self.backend.port.send("note_on",note=60,velocity=127)
            self.pump(lambda:any(r[9]==7 for _,r in self.registers))
            self.backend.port.send("note_off",note=60,velocity=0)
            self.pump(lambda:not self.monitor.voice.held)
            picker.hear();self.pump(lambda:40 in self.monitor.voice.held)
            picker.cancel();self.pump(lambda:40 not in self.monitor.voice.held)
            self.assertIsNone(dlg.library_dialog)
            self.assertIs(self.monitor.worker,worker)
            self.assertEqual(dlg.settings()[1],PRESETS["Tone"])
            self.assertEqual(app.data(),before)
            picker=dlg.open_library();picker.add_file(path);picker.apply()
            self.assertEqual(dlg.preset.get(),"Tone (2)")
            self.assertEqual(dlg.settings()[1],entry.instrument)
            self.assertEqual(app.data(),before)
            # Export the parent draft, not whichever library preset is auditioned.
            picker=dlg.open_library()
            dest=Path(d)/"export.psginst.json"
            with patch("preset_picker.local_directory",return_value=Path(d)),patch("preset_picker.filedialog.asksaveasfilename",return_value=str(dest)):
                picker.export_file()
            self.assertEqual(load_preset(dest),Preset("Tone (2)",entry.instrument))
            picker.cancel()
            self.assertEqual(app.undo_stack,[])
            dlg.save_instrument()
            self.assertEqual(app.project.instruments["Tone (2)"],entry.instrument)
            self.assertEqual(app.project.instruments["Tone"],PRESETS["Tone"])
            self.assertFalse(self.monitor.running)
        dlg.close();app.undo();self.assertEqual(app.data(),before)

    def test_fractional_swing_actual_gui_backing_and_take(self):
        dlg=self.dlg; app=self.app
        app.project.bpm=112.5;app.project.swing=56.25
        app.clip=app.project.add_clip(Clip(1,2,notes=[]))
        app.project.add_clip(Clip(0,2,notes=[Note(1,3,36,"Bass",12)]))
        app.sync_settings();app.refresh();dlg.update_target()
        dlg.channel.set("B");dlg.connect_button.invoke()
        dlg.count_in.set(False);dlg.record_button.invoke()
        self.assertTrue(dlg.recording)
        grid=app.project.grid()
        take=dlg.take
        backing=self.monitor.backing
        self.assertEqual(take.grid,[t-grid[32] for t in grid[32:49]])
        self.assertEqual(backing.start_tick,grid[32])
        with patch.object(self.monitor,"playback_state",return_value=(take.grid[1],False,0)):
            app.update_playhead()
            self.assertAlmostEqual(app.arr.coords(app.playhead)[0],33*app.ax_scale/16)
        self.pump(lambda:self.monitor.frames>=3)
        self.backend.port.send("note_on",note=60,velocity=75)
        self.pump(lambda:60 in self.monitor.voice.held)
        self.pump(lambda:self.monitor.frames>=take.grid[3])
        self.backend.port.send("note_off",note=60,velocity=0)
        self.pump(lambda:not self.monitor.voice.held)
        self.pump(lambda:not dlg.recording,timeout=4)
        self.assertTrue(take.complete)
        self.assertTrue(take.notes())
        before=app.data()
        dlg.apply_take()
        self.assertEqual(app.clip.notes,take.notes())
        dlg.close();app.undo();self.assertEqual(app.data(),before)

    def test_poly_keyboard_gui_chord_pedal_disconnect_and_mono_backing(self):
        dlg=self.dlg; app=self.app; before=app.data()
        dlg.scope.set("Song loop")
        dlg.voices.set(3);dlg.mode_changed();self.root.update()
        self.assertEqual(dlg.scope.get(),"Solo")
        self.assertEqual(str(dlg.scope_box.cget("state")),"disabled")
        dlg.sound_button.invoke();self.root.update()
        self.assertLessEqual(dlg.window.winfo_reqwidth(),850)
        self.assertLessEqual(dlg.window.winfo_reqheight(),590)
        dlg.connect_button.invoke();dlg.monitor_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        self.assertEqual(self.monitor.voices,3)
        self.assertIsNone(self.monitor.backing)
        self.assertEqual(str(dlg.voices_box.cget("state")),"disabled")
        for pitch in (21,60,108):
            self.backend.port.send("note_on",note=pitch,velocity=127)
        self.pump(lambda:any(r[8:11]==(15,15,15) for _,r in self.registers))
        sounding=[r for _,r in self.registers if r[8:11]==(15,15,15)][-1]
        self.assertEqual([sounding[2*c]|sounding[2*c+1]<<8 for c in range(3)],
                         [period(p) for p in (21,60,108)])
        self.pump(lambda:"A:A0" in dlg.progress.get() and "C:C8" in dlg.progress.get())
        self.backend.port.send("control_change",control=64,value=127)
        for pitch in (21,60,108):
            self.backend.port.send("note_off",note=pitch,velocity=0)
        self.pump(lambda:len(self.monitor.voice.sustained)==3)
        self.assertEqual(self.monitor.sounding_count(),3)
        self.backend.port.send("control_change",control=64,value=0)
        self.pump(lambda:self.monitor.sounding_count()==0)
        self.pump(lambda:self.registers[-1][1][8:11]==(0,0,0))
        self.backend.port.send("note_on",note=64,velocity=100)
        self.pump(lambda:self.monitor.sounding_count()==1)
        self.backend.available=False;dlg.last_poll=0
        self.pump(lambda:not dlg.midi.connected)
        self.assertEqual(self.monitor.sounding_count(),0)
        dlg.monitor_button.invoke()
        dlg.voices.set(2);dlg.mode_changed()
        dlg.monitor_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        self.assertEqual(self.monitor.voices,2)
        self.assertFalse(self.monitor.backing)
        dlg.monitor_button.invoke()
        dlg.voices.set(1);dlg.mode_changed()
        self.assertEqual(dlg.scope.get(),"Song loop")
        dlg.channel.set("B")
        dlg.monitor_button.invoke()
        self.pump(lambda:self.monitor.frames>=2)
        self.assertEqual(self.monitor.voices,1)
        self.assertEqual(self.monitor.backing.channel,1)
        self.assertEqual(app.data(),before)
        self.assertEqual(app.undo_stack,[])

    def test_poly_capture_gui_atomic_confirm_cancel_and_undo(self):
        dlg=self.dlg;app=self.app
        app.project.bpm=112.5;app.project.swing=56.25
        app.clip=app.project.add_clip(Clip(0,2,notes=[Note(0,2,48)]))
        app.project.add_clip(Clip(1,2,notes=[Note(2,1,65)]))
        # C range missing; existing C clip in another bar is protected.
        app.sync_settings();app.refresh();before=app.data()
        dlg.voices.set(3);dlg.mode_changed()
        dlg.connect_button.invoke();dlg.count_in.set(False)
        dlg.record_button.invoke()
        self.assertTrue(dlg.recording)
        take=dlg.take
        self.assertEqual(take.channels,(0,1,2))
        self.assertEqual(take.ticks,app.project.grid()[48]-app.project.grid()[32])
        self.assertIsNone(self.monitor.backing)
        self.pump(lambda:self.monitor.frames>=2)
        for pitch in (48,60,67):
            self.backend.port.send("note_on",note=pitch,velocity=100)
        self.pump(lambda:self.monitor.sounding_count()==3)
        self.pump(lambda:self.monitor.frames>=take.grid[5])
        for pitch in (48,60,67):
            self.backend.port.send("note_off",note=pitch,velocity=0)
        self.pump(lambda:self.monitor.sounding_count()==0)
        self.pump(lambda:not dlg.recording,timeout=4)
        self.assertTrue(take.complete)
        self.assertEqual(app.data(),before)
        self.assertEqual(str(dlg.voices_box.cget("state")),"disabled")
        self.assertEqual(str(dlg.scope_box.cget("state")),"disabled")
        self.assertEqual(len(app.undo_stack),0)
        with patch("midi_audition.messagebox.askyesno",return_value=False):
            dlg.apply_take()
        self.assertIs(dlg.take,take);self.assertEqual(app.data(),before)
        with patch("midi_audition.messagebox.askyesno",return_value=True):
            dlg.apply_take()
        clips=[next(c for c in app.project.clips if c.channel==ch and c.bar==2) for ch in range(3)]
        self.assertEqual([[n.pitch for n in c.notes] for c in clips],[[48],[60],[67]])
        self.assertEqual(len(app.undo_stack),1)
        self.assertEqual(str(dlg.voices_box.cget("state")),"readonly")
        self.assertEqual(str(dlg.scope_box.cget("state")),"disabled")
        dlg.close();app.undo();self.assertEqual(app.data(),before)

    def test_poly_capture_disconnect_discards_without_creating_clips(self):
        dlg=self.dlg;app=self.app
        app.clip=app.project.add_clip(Clip(0,2,bars=2,notes=[Note(0,1,55)]))
        app.refresh();before=app.data()
        dlg.voices.set(2);dlg.mode_changed()
        dlg.connect_button.invoke();dlg.count_in.set(False)
        dlg.record_button.invoke()
        self.assertTrue(dlg.recording)
        self.pump(lambda:self.monitor.frames>=2)
        self.backend.port.send("note_on",note=60,velocity=75)
        self.pump(lambda:self.monitor.sounding_count()==1)
        self.backend.available=False;dlg.last_poll=0
        self.pump(lambda:not dlg.midi.connected)
        self.assertIsNone(dlg.take);self.assertFalse(dlg.recording)
        self.assertFalse(self.monitor.running)
        self.assertEqual(self.monitor.sounding_count(),0)
        self.assertEqual(app.data(),before)
        self.assertEqual(app.undo_stack,[])

    def test_draft_preset_edit_is_explicit_and_undoable(self):
        before=self.app.data()
        self.dlg.fields["sustain"].set(7)
        self.assertEqual(self.app.data(),before)
        self.dlg.save_instrument()
        self.assertEqual(self.app.project.instruments["Tone"]["sustain"],7)
        self.assertTrue(self.app.dirty)
        self.dlg.close()
        self.app.undo()
        self.assertEqual(self.app.data(),before)


if __name__=="__main__":
    unittest.main()
