"""Actual Tk comparison UI and single-output transport tests."""
import sys
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audio import Transport
from test_wav_analysis import C4, diagnostic_piano, sine, write_pcm
from wav_import_dialog import WavImportDialog, prepare_comparison


class ComparisonTests(unittest.TestCase):
    def test_worker_retains_fit_when_native_preview_unavailable(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "note.wav"
            write_pcm(path, diagnostic_piano, seconds=3)
            with patch("wav_import_dialog.render", side_effect=ValueError("native missing")):
                c = prepare_comparison(path, None, "auto", True)
            self.assertIsNotNone(c.fit)
            self.assertTrue(c.source_pcm)
            self.assertFalse(c.psg_pcm)
            self.assertEqual(c.render_error, "native missing")

    def test_transport_uses_one_output_and_releases_private_pcm(self):
        streams = []
        class Output:
            def __init__(self, **kw):
                self.kw = kw; self.closed = False
                self.assert_previous_closed()
                streams.append(self)
            def assert_previous_closed(self):
                if streams and not streams[-1].closed:
                    raise RuntimeError("Two output streams")
            def start(self): pass
            def abort(self): pass
            def close(self): self.closed = True
        t = Transport()
        with patch.dict(sys.modules, {"sounddevice": SimpleNamespace(
                RawOutputStream=Output, CallbackStop=RuntimeError)}):
            t.start_pcm(b"\x00\x01" * 100, 16000)
            self.assertEqual(streams[-1].kw["samplerate"], 16000)
            self.assertEqual(t.pull(10), b"\x00\x01"*5)
            t.start_pcm(b"\x02\x01"*10, 44100)
            self.assertTrue(streams[0].closed)
            self.assertEqual(t.pull(30), b"\x02\x01"*10 + bytes(10))
            self.assertTrue(t.done)
            t.stop()
            self.assertTrue(streams[-1].closed)
            self.assertEqual(t.pcm, b"")
            self.assertFalse(t.raw_preview)


class WavDialogTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "note.wav"
        self.t = Transport()
        self.used = []
        self.dialog = WavImportDialog(self.root, self.used.append, self.t, self.t.stop)

    def tearDown(self):
        if hasattr(self, "dialog"):
            self.dialog.cancel()
            self.root.update()
            self.root.destroy()
            self.temp.cleanup()

    def pump(self, predicate, timeout=5):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            self.root.update()
            if predicate():
                return
            time.sleep(.01)
        self.fail("WAV UI worker did not finish")

    def test_actual_fit_refit_options_preview_and_use(self):
        write_pcm(self.path, diagnostic_piano, seconds=3)
        d = self.dialog
        d.open_path(self.path)
        self.assertEqual(str(d.use_button["state"]), "disabled")
        self.pump(lambda: d.result is not None)
        self.assertLessEqual(d.window.winfo_reqwidth(), 850)
        self.assertLessEqual(d.window.winfo_reqheight(), 590)
        self.assertIsNotNone(d.result.fit)
        self.assertIn("Envelope MAE", d.info.get())
        self.assertGreater(len(d.canvas.find_all()), 10)
        before = d.result.fit
        with patch.object(self.t, "_start_stream") as start:
            d.source_button.invoke()
            self.assertEqual(self.t.pcm, d.result.source_pcm)
            start.assert_called_with(16000)
            d.psg_button.invoke()
            self.assertEqual(self.t.pcm, d.result.psg_pcm)
            start.assert_called_with(44100)
        d.tail.set("hold")
        self.assertIsNone(d.result)
        self.assertEqual(self.t.pcm, b"")
        self.assertEqual(str(d.use_button["state"]), "disabled")
        d.fit_button.invoke()
        self.pump(lambda: d.result is not None)
        expected = d.result.fit.preset
        self.assertNotEqual(before.preset.instrument["volume_curve"],
                            expected.instrument["volume_curve"])
        d.use_button.invoke()
        self.assertEqual(self.used, [expected])
        self.assertEqual(self.t.pcm, b"")
        self.assertIsNone(d.result)
        self.assertIsNone(d.path)

    def test_invalid_input_rejected_without_using_previous_fit(self):
        write_pcm(self.path, lambda t: 0.4*sine(C4,t))
        d = self.dialog
        d.open_path(self.path)
        self.pump(lambda: d.result is not None)
        self.assertIsNotNone(d.result.fit)
        broken = self.path.with_name("broken.wav")
        broken.write_bytes(b"not wav")
        d.open_path(broken)
        self.pump(lambda: d.pending is None)
        self.assertIsNone(d.result)
        self.assertEqual(str(d.use_button["state"]), "disabled")
        d.use()
        self.assertFalse(self.used)

    def test_uncertain_reference_then_refit_and_cancel(self):
        # A short valid isolated tone cannot provide two pitch windows.
        write_pcm(self.path, lambda t: 0.4*sine(C4,t), seconds=.12)
        d = self.dialog
        d.open_path(self.path)
        self.pump(lambda: d.result is not None)
        self.assertIsNone(d.result.fit)
        self.assertIn("reference", d.status.get())
        self.assertEqual(str(d.source_button["state"]), "normal")
        d.reference.set("60")
        d.fit_button.invoke()
        self.pump(lambda: d.result is not None)
        self.assertEqual(d.result.fit.preset.pitch, 60)
        d.cancel()
        self.assertFalse(self.used)

    def test_close_while_worker_in_flight(self):
        entered, finish, exited = Event(), Event(), Event()
        def slow(*args):
            entered.set()
            finish.wait(3)
            exited.set()
            raise ValueError("cancelled diagnostic")
        with patch("wav_import_dialog.prepare_comparison", side_effect=slow):
            self.dialog.open_path(self.path)
            self.assertTrue(entered.wait(2))
            self.dialog.cancel()
            finish.set()
            self.assertTrue(exited.wait(2))
            self.root.update()
        self.assertIsNone(self.dialog.result)
        self.assertFalse(self.used)


if __name__ == "__main__":
    unittest.main()
