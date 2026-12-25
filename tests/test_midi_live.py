"""Diagnostic notes and actual AY stream, not copyrighted tune fixtures."""
import sys
import subprocess
import time
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import tkinter as tk

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from audio import render
from live_audio import (LiveVoice, NativeChip, LiveMonitor, velocity_volume, PCM_BYTES)
from midi_input import MidiInput
from project import Project, Clip, Note, PRESETS
from timeline import Timeline, compile_project, period, native_path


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


class MidiGuiTests(unittest.TestCase):
    def setUp(self):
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
        @contextmanager
        def fake_output():
            def write(pcm):
                self.blocks.append(pcm)
                time.sleep(.005)
                return False
            yield write
        self.monitor=LiveMonitor(output_factory=fake_output)
        with patch("main.MidiAudition",side_effect=lambda app:MidiAudition(
                app,lambda:MidiInput(self.backend),lambda:self.monitor)):
            self.dlg=self.app.midi_audition()

    def tearDown(self):
        if hasattr(self,"dlg") and not self.dlg.closed:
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
