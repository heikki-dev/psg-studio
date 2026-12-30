"""Use actual main-window controls, fake MIDI and real native AY worker."""
from contextlib import contextmanager
from pathlib import Path
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

from main import Studio
from midi_input import MidiInput
from live_audio import LiveMonitor, NativeChip
from piano_roll import piano_notes
from project import Clip, Note
from free_take import FreeTake
from timeline import MAX_TICKS
from timeline import compile_project, encode, import_lvgm
from test_midi_live import FakeBackend


class FreeRecordingGui(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        with patch("main.discover_tracks", return_value=[]):
            self.app = Studio(self.root)
        self.root.geometry("850x590")
        self.root.update()
        self.app.mode_buttons[1].invoke()
        self.root.update()
        self.free = self.app.free_record
        self.backend = FakeBackend()
        self.free.midi_factory = lambda: MidiInput(self.backend)
        self.fail_write = False

        @contextmanager
        def output():
            def write(pcm):
                time.sleep(.007)
                return self.fail_write
            yield write

        self.free.monitor_factory = lambda: LiveMonitor(NativeChip, output)
        self.free.scan_button.invoke()
        self.assertEqual(self.free.port.get(),"Diagnostic USB MIDI")

    def tearDown(self):
        if hasattr(self, "app"):
            self.free.shutdown()
            self.app.stop()
            self.root.destroy()

    def pump(self, pred, timeout=3):
        deadline = time.monotonic()+timeout
        while not pred() and time.monotonic()<deadline:
            self.root.update()
            time.sleep(.005)
        self.root.update()
        self.assertTrue(pred(),self.free.info.get())

    def advance(self, ticks):
        frame = self.free.monitor.playback_state()[0]
        self.pump(lambda:self.free.monitor.playback_state()[0]>=frame+ticks)

    def test_record_stop_preview_apply_undo_and_save(self):
        a,f=self.app,self.free
        self.assertIsNone(a.clip)
        before=a.data()
        f.velocity.set("Fixed")
        f.record_button.invoke()
        self.assertTrue(f.recording, f.info.get())
        self.advance(4)
        port=self.backend.port
        # Wrong channel is ignored, velocity-zero is a release, pedal holds.
        port.send("note_on",note=55,velocity=75,channel=1)
        for pitch in (60,64,67,71):
            port.send("note_on",note=pitch,velocity=31)
        self.advance(22)
        self.assertEqual(f.take.overflows,1)
        self.assertEqual(f.monitor.sounding_count(),3)
        port.send("control_change",control=64,value=127)
        for pitch in (60,64,67):
            port.send("note_on",note=pitch,velocity=0)
        self.advance(8)
        self.assertEqual(f.monitor.sounding_count(),3)
        port.send("control_change",control=64,value=0)
        self.advance(16)
        port.send("note_on",note=69,velocity=60)
        self.advance(18)
        port.send("note_off",note=69,velocity=0)
        self.advance(5)
        # Ordinary mode switch is rejected without editing, even if a radio
        # button changed its tkinter variable before invoking the callback.
        a.mode_buttons[0].invoke()
        self.assertTrue(a.combined_piano())
        a.guarded(a.new)()
        self.assertEqual(a.data(),before)
        f.stop_button.invoke()
        self.assertFalse(f.recording)
        self.assertTrue(f.take.complete, f.info.get())
        self.assertTrue(port.closed)
        raw=f.take.samples
        self.assertIsInstance(raw,tuple)
        self.assertGreater(int(f.first.get()),0)
        self.assertLess(int(f.last.get()),len(raw))
        self.assertEqual(a.data(),before)
        self.assertTrue(f.prepare_row.winfo_manager())
        self.root.update()
        self.assertEqual(len(a.piano.find_withtag("piano_note")),4)
        self.assertFalse(a.piano_items)
        self.assertIn("read-only",a.detail.get())
        self.assertGreater(a.piano.winfo_height(),100)
        self.assertLessEqual(f.retry_button.winfo_rootx()+f.retry_button.winfo_width(),
                             self.root.winfo_rootx()+self.root.winfo_width())
        f.bpm.set("120")
        self.assertTrue(f.preview_dirty)
        f.bars.set("2")
        f.loop_first.set("2")
        with patch.object(a.transport,"start") as start:
            f.preview_button.invoke()
            timeline,loop=start.call_args.args
            self.assertTrue(loop)
            self.assertGreater(timeline.intro,0)
        self.assertFalse(f.preview_dirty)
        self.assertEqual(f.prepared.project.bpm,120)
        self.assertEqual(len(a.piano.find_withtag("piano_note")),4)
        # Native rendered loop preview includes a second traversal of the seam.
        a.transport.prepare(timeline,True)
        a.transport.pull(len(a.transport.pcm))
        self.assertFalse(a.transport.done)
        self.assertEqual(a.transport.tick(),timeline.intro)
        a.update_playhead()
        self.assertIsNotNone(a.piano_playhead)
        f.stop_button.invoke()
        self.assertTrue(a.transport.done)
        self.assertEqual(a.data(),before)
        self.assertIs(f.take.samples,raw)
        f.loop_first.set("1")
        f.apply_button.invoke()
        self.assertFalse(f.locked,f.info.get())
        self.assertEqual([n.pitch for n in piano_notes(a.project)],[60,64,67,69])
        self.assertTrue(all(n.volume==12 for n in piano_notes(a.project)))
        self.assertEqual(len(a.undo_stack),1)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"take.psgproj.json"
            a.path=path
            a.save()
            regs=compile_project(a.project).frames
            dest=Path(d)/"take.lvgm"; dest.write_bytes(encode(compile_project(a.project)))
            self.assertEqual(import_lvgm(dest).frames,regs)
            # Undo prior to loading a saved project (load resets undo).
            a.undo()
            self.assertEqual(a.data(),before)
            a.load_path(path,confirm=False)
            self.assertEqual(compile_project(a.project).frames,regs)

    def test_empty_and_failure_keep_score_and_retry(self):
        a,f=self.app,self.free
        before=a.data()
        f.record_button.invoke()
        self.advance(4)
        f.stop_button.invoke()
        self.assertIn("Empty take",f.info.get())
        self.assertEqual(a.data(),before)
        f.retry_button.invoke()
        self.assertTrue(f.recording)
        self.advance(4)
        self.fail_write=True
        self.pump(lambda:not f.recording)
        self.assertIn("underrun",f.info.get())
        self.assertEqual(str(f.apply_button.cget("state")),"disabled")
        self.assertEqual(a.data(),before)
        f.discard_button.invoke()
        self.fail_write=False
        f.record_button.invoke()
        self.advance(4)
        self.backend.available=False
        f.next_check=0
        self.pump(lambda:not f.recording)
        self.assertIn("removed",f.info.get())
        self.assertEqual(a.data(),before)
        f.discard_button.invoke()
        self.assertFalse(f.locked)

    def test_existing_score_confirm_cancel_discard_restore_and_retry(self):
        a,f=self.app,self.free
        a.project.add_clip(Clip(0,0,notes=[Note(0,4,50)]))
        a.refresh()
        before=a.data()
        f.record_button.invoke()
        self.advance(4)
        self.backend.port.send("note_on",note=60,velocity=90)
        self.advance(22)
        f.stop_button.invoke()
        self.assertEqual(len(a.piano.find_withtag("piano_note")),1)
        self.assertEqual(len(a.piano_items),0)
        self.assertEqual(a.data(),before)
        with patch("free_recording.messagebox.askyesno",return_value=False):
            f.apply_button.invoke()
        self.assertTrue(f.locked)
        self.assertEqual(a.data(),before)
        f.discard_button.invoke()
        self.assertEqual(a.data(),before)
        self.assertEqual([n.pitch for n in piano_notes(a.project)],[50])
        self.assertEqual(len(a.piano_items),1)
        self.assertEqual(len(a.undo_stack),0)
        f.record_button.invoke()
        self.advance(4)
        self.backend.port.send("note_on",note=62,velocity=90)
        self.advance(22)
        f.stop_button.invoke()
        with patch("free_recording.messagebox.askyesno",return_value=True):
            f.apply_button.invoke()
        self.assertEqual([n.pitch for n in piano_notes(a.project)],[62])
        a.undo()
        self.assertEqual(a.data(),before)

    def test_midi_queue_overflow_and_recording_cap(self):
        a,f=self.app,self.free
        before=a.data()
        f.midi=MidiInput(self.backend,capacity=2)
        f.record_button.invoke()
        for pitch in (60,62,64):
            self.backend.port.send("note_on",note=pitch,velocity=90)
        self.pump(lambda:not f.recording)
        self.assertIn("queue overflow",f.info.get())
        self.assertEqual(a.data(),before)
        self.assertEqual(str(f.apply_button.cget("state")),"disabled")
        f.discard_button.invoke()
        # A short injected cap exercises the worker's automatic Stop path.
        with patch("free_recording.FreeTake",side_effect=lambda p,i: FreeTake(p,i,max_ticks=28)):
            f.record_button.invoke()
            self.advance(3)
            self.backend.port.send("note_on",note=64,velocity=50)
            self.pump(lambda:not f.recording)
        self.assertTrue(f.take.reached_limit)
        self.assertTrue(f.take.complete)
        self.assertEqual(len(f.take.samples),28)
        self.assertIn("maximum duration",f.info.get())
        self.assertEqual(a.data(),before)
        f.apply_button.invoke()
        self.assertEqual([n.pitch for n in piano_notes(a.project)],[64])

    def test_ten_minute_raw_take_trim_without_mutation(self):
        a,f=self.app,self.free
        before=a.data()
        take=FreeTake(a.project,"Tone")
        # Long raw recording with sparse notes and silence; bounds are real.
        for tick in range(MAX_TICKS):
            active=((60,12,tick==10),None,None) if 10<=tick<50 else (
                   ((67,12,tick==MAX_TICKS-30),None,None) if tick>=MAX_TICKS-30 else (None,None,None))
            take.capture(tick,active)
        self.assertTrue(take.reached_limit)
        self.assertEqual(len(take.samples),MAX_TICKS)
        with self.assertRaisesRegex(ValueError,"128 bars"):
            take.prepare(a.project)
        raw=take.samples
        result=take.prepare(a.project,start_tick=MAX_TICKS-40,end_tick=MAX_TICKS)
        self.assertEqual([n.pitch for n in piano_notes(result.project)],[67])
        self.assertIs(take.samples,raw)
        self.assertEqual(a.data(),before)

if __name__=="__main__":
    unittest.main()
