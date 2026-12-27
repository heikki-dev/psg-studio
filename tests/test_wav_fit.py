"""Original isolated-note fitting: no external recordings or melodies."""
import json
import math
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audio import render
from instrument_library import load_preset, save_preset
from live_audio import LiveVoice
from project import Clip, Note, Project
from timeline import codec, compile_region, encode
from voice import MAX_CURVE_TICKS, voice_volume, voice_period
from wav_analysis import analyze_wav
from wav_fit import AY_LEVELS, WavFitError, compare_rendered, fit_note
from test_wav_analysis import C4, diagnostic_piano, sine, write_pcm


class WavFitTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "private-note.wav"

    def tearDown(self):
        self.temp.cleanup()

    def piano(self):
        write_pcm(self.path, diagnostic_piano, seconds=3, rate=44100)
        return analyze_wav(self.path)

    def test_exact_ay_table_not_linear(self):
        vendor = Path(__file__).resolve().parents[1] / "vendor" / "ayumi" / "ayumi.c"
        data = re.search(r"AY_dac_table\[\] = \{(.*?)\};", vendor.read_text(), re.S).group(1)
        vals = tuple(float(value.strip()) for value in data.split(",") if value.strip())
        self.assertEqual(AY_LEVELS, vals[1::2])
        # Drop to roughly 25% of initial RMS; linear 0–15 would select 4,
        # whereas true AY output needs about level 9–10.
        write_pcm(self.path, lambda t: (0.6 if t < 0.6 else 0.15) * sine(C4, t))
        fit = fit_note(analyze_wav(self.path), smooth=False)
        self.assertIn(fit.preset.instrument["volume_curve"][45], (9, 10))
        self.assertLess(fit.metrics.envelope_mae, 0.045)

    def test_harmonic_note_fit_deterministic_private_and_natively_audible(self):
        a = self.piano()
        before = self.path.read_bytes()
        fit = fit_note(a)
        self.assertEqual(fit, fit_note(a))
        self.assertEqual(self.path.read_bytes(), before)
        inst = fit.preset.instrument
        self.assertTrue(inst["tone"])
        self.assertFalse(inst["noise"])
        self.assertEqual(fit.preset.pitch, 60)
        self.assertNotIn("period_offset", inst)
        self.assertNotIn("period_curve", inst)
        self.assertLess(abs(fit.metrics.pitch_error_cents), 8)
        self.assertEqual(max(inst["volume_curve"]), 15)
        self.assertEqual(len(fit.source_levels), len(a.frames))
        self.assertLessEqual(len(inst["volume_curve"]), len(a.frames) + 1)
        self.assertEqual(fit.metrics.tail_volume, 0)
        self.assertEqual(voice_volume(15, inst, 300), 0)
        self.assertLess(fit.metrics.envelope_mae, 0.06)
        pcm = render(fit.timeline(), 1)
        levels, error = compare_rendered(fit, pcm)
        self.assertLess(error, 0.07)
        self.assertEqual(len(levels), fit.metrics.compared_ticks)
        self.assertGreater(levels[5], levels[-10] * 5)
        self.assertEqual(voice_period(72, inst, 15), voice_period(72, inst, 0))
        data = json.dumps(fit.preset.data())
        self.assertNotIn(str(self.path), data)
        self.assertNotIn(self.path.name, data)
        self.assertNotIn('"mono"', data)

    def test_live_and_project_registers_and_exact_export(self):
        fit = fit_note(self.piano())
        inst = fit.preset.instrument
        for channel in range(3):
            with self.subTest(channel=channel):
                preview = fit.timeline(channel)
                voice = LiveVoice()
                voice.configure(channel, inst, 15)
                voice.note_on(fit.preset.pitch, 127)
                frames = [voice.frame() for _ in range(fit.preview_ticks)]
                voice.note_off(fit.preset.pitch)
                frames += [voice.frame() for _ in range(4)]
                self.assertEqual(frames, preview.frames)
                self.assertEqual(codec.decode(encode(preview), len(preview.repeat(2))),
                                 preview.repeat(2))
                # BPM150 => exactly five ticks per sixteenth. Give the
                # arrangement a sufficiently long note to cover the curve.
                project = Project(bpm=150, bars=2, loop_start=0, loop_end=2,
                                  instruments={fit.preset.name: inst}, clips=[
                                      Clip(channel, 0, 2, "test",
                                           [Note(0, 28, fit.preset.pitch, fit.preset.name, 15)])])
                song = compile_region(project, 0, 2)
                self.assertEqual(song.frames[:fit.preview_ticks],
                                 preview.frames[:fit.preview_ticks])

    def test_unfinished_sustain_and_explicit_silent_tail(self):
        write_pcm(self.path, lambda t: 0.4 * sine(C4, t))
        a = analyze_wav(self.path)
        hold = fit_note(a)
        self.assertGreater(hold.metrics.tail_volume, 0)
        self.assertEqual(voice_volume(15, hold.preset.instrument, 500), 15)
        silent = fit_note(a, tail="silence")
        self.assertEqual(silent.metrics.curve_ticks, hold.metrics.curve_ticks + 1)
        self.assertEqual(voice_volume(15, silent.preset.instrument, 500), 0)
        self.assertEqual(hold.metrics.envelope_mae, silent.metrics.envelope_mae)
        with self.assertRaises(WavFitError):
            fit_note(a, tail="bad")

    def test_crop_preserves_clock_and_default_held_tail(self):
        write_pcm(self.path, lambda t: 0.4 * sine(C4, t), seconds=6, rate=8000)
        a = analyze_wav(self.path)
        fit = fit_note(a)
        self.assertEqual(fit.metrics.source_ticks, 300)
        self.assertEqual(fit.metrics.compared_ticks, MAX_CURVE_TICKS)
        self.assertEqual(fit.metrics.cropped_ticks, 44)
        self.assertEqual(fit.metrics.curve_ticks, MAX_CURVE_TICKS)
        self.assertEqual(fit.metrics.tail_volume, 15)
        self.assertTrue(any("first 256 ticks" in m for m in fit.warnings))
        silent = fit_note(a, tail="silence")
        self.assertEqual(silent.metrics.curve_ticks, MAX_CURVE_TICKS)
        self.assertEqual(silent.metrics.tail_volume, 0)
        self.assertTrue(any("Last curve tick" in m for m in silent.warnings))

    def test_observed_silence_after_held_note(self):
        write_pcm(self.path, lambda t: 0.4 * sine(C4, t) if t < 0.8 else 0)
        a = analyze_wav(self.path)
        self.assertEqual(fit_note(a).metrics.tail_volume, 0)
        self.assertGreater(fit_note(a, tail="hold").metrics.tail_volume, 0)

    def test_ambiguous_chord_rejected_even_with_reference(self):
        e4 = 440 * 2 ** ((64 - 69) / 12)
        write_pcm(self.path, lambda t: 0.3 * (sine(C4, t) + sine(e4, t)))
        with self.assertRaisesRegex(WavFitError, "multiple notes"):
            fit_note(analyze_wav(self.path, 60))

    def test_uncertain_pitch_needs_reference_not_inferred_noise(self):
        rng = random.Random(12)
        write_pcm(self.path, lambda _: 0.3 * rng.uniform(-1, 1))
        with self.assertRaisesRegex(WavFitError, "reference"):
            fit_note(analyze_wav(self.path))
        fit = fit_note(analyze_wav(self.path, 60))
        self.assertIsNone(fit.metrics.source_hz)
        self.assertIsNone(fit.metrics.pitch_error_cents)
        self.assertFalse(fit.preset.instrument["noise"])
        self.assertTrue(any("loudness only" in m for m in fit.warnings))

    def test_saved_preset_round_trip_and_cli_no_overwrite(self):
        a = self.piano()
        dest = self.path.with_name("suggested.psginst.json")
        fit = fit_note(a)
        save_preset(dest, fit.preset)
        self.assertEqual(load_preset(dest), fit.preset)
        before = dest.read_bytes()
        command = [sys.executable, str(Path(__file__).resolve().parents[1] / "wav_fit.py"),
                   str(self.path), "--midi", "60", "--output", str(dest)]
        failed = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(failed.returncode, 2)
        self.assertEqual(dest.read_bytes(), before)
        dest.unlink()
        ok = subprocess.run(command + ["--compare"], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        report = json.loads(ok.stdout)
        self.assertNotIn(self.path.name, ok.stdout)
        self.assertLess(report["native_envelope_mae"], 0.07)
        self.assertEqual(load_preset(dest), fit.preset)

    def test_bad_render_comparison_rejected(self):
        fit = fit_note(self.piano())
        with self.assertRaisesRegex(WavFitError, "shorter"):
            compare_rendered(fit, bytes(4))
        with self.assertRaisesRegex(WavFitError, "silent"):
            compare_rendered(fit, bytes(882 * 2 * fit.metrics.compared_ticks))


if __name__ == "__main__":
    unittest.main()
