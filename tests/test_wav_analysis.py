"""Original isolated PCM fixtures; no downloaded music or recorded instrument assets."""
import math
from pathlib import Path
import random
import subprocess
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from wav_analysis import (MAX_SECONDS, WavAnalysisError, analyze_wav, frame_levels,
                          read_pcm)

C4 = 440 * 2 ** ((60 - 69) / 12)


def write_pcm(path, fn, seconds=1.5, rate=16000, width=2, channels=1):
    """Streaming integer PCM encoder used only for synthetic diagnostics."""
    limit = 1 << (8 * width - 1)
    raw = bytearray()
    for i in range(round(seconds * rate)):
        value = fn(i / rate)
        values = (value,) if channels == 1 else value
        for amplitude in values:
            number = max(-limit, min(limit - 1, round(amplitude * limit)))
            raw.extend(number.to_bytes(width, "little", signed=True))
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(width)
        wav.setframerate(rate)
        wav.writeframes(raw)


def sine(hz, t):
    return math.sin(2 * math.pi * hz * t)


def diagnostic_piano(t):
    # A decaying harmonic-rich single note, not a sampled instrument.
    t -= 0.2
    if not 0 <= t < 2.4:
        return 0.0
    attack = min(1.0, t / 0.02)
    tail = min(1.0, max(0.0, (2.4 - t) / 0.25))
    return attack * tail * (0.50 * math.exp(-t / 1.0) * sine(C4, t) +
                            0.24 * math.exp(-t / 0.43) * sine(C4 * 2, t) +
                            0.08 * math.exp(-t / 0.18) * sine(C4 * 3, t))


class WavAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "note.wav"

    def tearDown(self):
        self.temp.cleanup()

    def test_isolated_harmonic_note_onset_decay_pitch(self):
        write_pcm(self.path, diagnostic_piano, seconds=3, rate=44100)
        before = self.path.read_bytes()
        result = analyze_wav(self.path)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual((result.sample_rate, result.channels, result.sample_width), (44100, 1, 2))
        self.assertEqual(result.reference_midi, 60)
        self.assertTrue(result.pitch.reliable, result.pitch)
        self.assertLess(abs(1200 * math.log2(result.pitch.hz / C4)), 12)
        self.assertAlmostEqual(result.onset_sample / result.sample_rate, 0.2, delta=0.02)
        self.assertAlmostEqual(result.end_sample / result.sample_rate, 2.6, delta=0.08)
        self.assertGreater(result.frames[8].rms, 3 * result.frames[-10].rms)
        self.assertTrue(all(f.samples == 882 for f in result.frames))
        self.assertEqual(result.warnings, ())

    def test_24bit_stereo_and_fractional_sample_clock(self):
        rate = 11025
        write_pcm(self.path, lambda t: (0.6 * sine(440, t), 0.4 * sine(440, t)),
                  rate=rate, width=3, channels=2)
        recording = read_pcm(self.path)
        self.assertEqual((recording.channels, recording.sample_width), (2, 3))
        self.assertAlmostEqual(max(recording.mono), 0.5, delta=0.001)
        result = analyze_wav(self.path)
        self.assertTrue(result.pitch.reliable, result.pitch)
        self.assertEqual(result.reference_midi, 69)
        self.assertLess(abs(result.pitch.hz - 440), 3)
        levels = frame_levels(recording.mono, rate)
        self.assertEqual(sum(f.samples for f in levels), len(recording.mono))
        self.assertEqual([f.samples for f in levels[:4]], [220, 221, 220, 221])
        self.assertEqual(sum(f.samples for f in levels[:-1]), (len(levels) - 1) * rate // 50)

    def test_opposite_stereo_phase_uses_louder_channel(self):
        write_pcm(self.path, lambda t: (0.7 * sine(C4, t), -0.65 * sine(C4, t)), channels=2)
        result = analyze_wav(self.path)
        self.assertEqual(result.reference_midi, 60)
        self.assertTrue(any("cancellation" in message for message in result.warnings))

    def test_clipping_and_manual_reference_mismatch(self):
        write_pcm(self.path, lambda t: 1.5 * sine(C4, t))
        result = analyze_wav(self.path, 67)
        self.assertEqual(result.reference_midi, 67)
        self.assertTrue(result.pitch.reliable)
        self.assertGreater(result.clipped_fraction, 0.1)
        self.assertTrue(any("Clipped" in message for message in result.warnings))
        self.assertTrue(any("differs" in message for message in result.warnings))
        for value in (20, 109, "60", True):
            with self.subTest(value=value), self.assertRaises(WavAnalysisError):
                analyze_wav(self.path, value)

    def test_noise_and_sequential_pitches_are_not_autoselected(self):
        rng = random.Random(12)
        write_pcm(self.path, lambda _: 0.3 * rng.uniform(-1, 1))
        result = analyze_wav(self.path)
        self.assertIsNone(result.reference_midi)
        self.assertFalse(result.pitch.reliable)
        self.assertTrue(any("uncertain" in message for message in result.warnings))
        write_pcm(self.path, lambda t: 0.45 * sine(C4 if t < 0.65 else 440, t))
        result = analyze_wav(self.path)
        self.assertFalse(result.pitch.reliable, result.pitch)
        self.assertIsNone(result.reference_midi)
        self.assertTrue(any("multiple notes" in message for message in result.warnings))

    def test_simultaneous_notes_are_flagged_as_ambiguous(self):
        # C4 and E4 have a near-common periodic subharmonic but lack its
        # fundamental. Avoid falsely selecting a low bass note.
        e4 = 440 * 2 ** ((64 - 69) / 12)
        write_pcm(self.path, lambda t: 0.32 * (sine(C4, t) + sine(e4, t)))
        result = analyze_wav(self.path)
        self.assertFalse(result.pitch.reliable, result.pitch)
        self.assertIsNone(result.reference_midi)
        self.assertTrue(result.possible_multiple_notes)
        self.assertTrue(any("multiple notes" in message or "chord" in message
                            for message in result.warnings))

    def test_separated_notes_and_long_curve_warning(self):
        write_pcm(self.path, lambda t: 0.5 * sine(C4, t) if t < 1 or t > 1.2 else 0,
                  seconds=1.8)
        result = analyze_wav(self.path)
        self.assertTrue(any("Separated" in message for message in result.warnings))
        self.assertTrue(result.possible_multiple_notes)
        self.assertIsNone(result.reference_midi)
        write_pcm(self.path, lambda t: 0.4 * sine(C4, t), seconds=5.6, rate=8000)
        result = analyze_wav(self.path)
        self.assertEqual(len(result.frames), 280)
        self.assertTrue(any("256-tick" in message for message in result.warnings))

    def test_invalid_silence_dc_truncation_formats_and_bounds(self):
        for fn, seconds in ((lambda _: 0, 0.5), (lambda _: 0.3, 0.5),
                            (lambda t: 0.2 * sine(C4, t), 0.02)):
            write_pcm(self.path, fn, seconds=seconds)
            with self.assertRaises(WavAnalysisError):
                analyze_wav(self.path)
        write_pcm(self.path, lambda t: 0.4 * sine(C4, t), seconds=0.5)
        self.path.write_bytes(self.path.read_bytes()[:-10])
        with self.assertRaisesRegex(WavAnalysisError, "Truncated"):
            analyze_wav(self.path)
        self.path.write_bytes(b"not a wav")
        with self.assertRaises(WavAnalysisError):
            analyze_wav(self.path)
        write_pcm(self.path, lambda t: 0.4 * sine(C4, t), rate=4000)
        with self.assertRaisesRegex(WavAnalysisError, "8–96"):
            analyze_wav(self.path)
        write_pcm(self.path, lambda t: 0.4 * sine(C4, t), width=4)
        with self.assertRaisesRegex(WavAnalysisError, "16/24-bit"):
            analyze_wav(self.path)
        write_pcm(self.path, lambda _: 0, seconds=MAX_SECONDS + 0.1, rate=8000)
        with self.assertRaisesRegex(WavAnalysisError, "15 seconds"):
            analyze_wav(self.path)

    def test_usable_low_and_high_pitches_at_realistic_sample_rates(self):
        for midi, rate in ((21, 48000), (40, 8000), (84, 44100), (91, 96000)):
            hz = 440 * 2 ** ((midi - 69) / 12)
            write_pcm(self.path, lambda t: 0.5 * sine(hz, t), seconds=0.85, rate=rate)
            result = analyze_wav(self.path)
            with self.subTest(midi=midi, rate=rate):
                self.assertTrue(result.pitch.reliable, result.pitch)
                self.assertEqual(result.reference_midi, midi)
                self.assertLess(abs(1200 * math.log2(result.pitch.hz / hz)), 25)

    def test_pcm_extensible_on_older_windows_python(self):
        write_pcm(self.path, lambda t: 0.4 * sine(C4, t), width=3)
        ordinary = self.path.read_bytes()
        # The wave writer emits the standard 16-byte fmt chunk. Construct
        # an equivalent 40-byte WAVE_FORMAT_EXTENSIBLE integer PCM header.
        self.assertEqual(ordinary[12:16], b"fmt ")
        self.assertEqual(int.from_bytes(ordinary[16:20], "little"), 16)
        fmt = bytearray(ordinary[20:36])
        fmt[0:2] = b"\xfe\xff"
        fmt += struct.pack("<HHI", 22, 24, 4)
        fmt += bytes.fromhex("0100000000001000800000aa00389b71")
        data = b"WAVEfmt " + struct.pack("<I", len(fmt)) + fmt + ordinary[36:]
        self.path.write_bytes(b"RIFF" + struct.pack("<I", len(data)) + data)
        original_open = wave.open

        def old_wave(stream, mode):
            # Emulate Python 3.9 rejecting the extensible header.
            offset = stream.tell()
            header = stream.read(22)
            stream.seek(offset)
            if header[20:22] == b"\xfe\xff":
                raise wave.Error("unknown format: 65534")
            return original_open(stream, mode)

        with patch("wav_analysis.wave.open", side_effect=old_wave):
            result = analyze_wav(self.path)
        self.assertEqual((result.sample_width, result.reference_midi), (3, 60))
        self.assertTrue(result.pitch.reliable)

    def test_file_size_limit_is_checked_before_decode(self):
        with self.path.open("wb") as stream:
            stream.truncate(16 * 1024 * 1024 + 1)
        with self.assertRaisesRegex(WavAnalysisError, "16 MiB"):
            analyze_wav(self.path)

    def test_cli_json_does_not_store_source_file_or_audio_samples(self):
        write_pcm(self.path, lambda t: 0.35 * sine(C4, t), seconds=0.9)
        result = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / "wav_analysis.py"),
                                 str(self.path), "--midi", "60"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(str(self.path), result.stdout)
        self.assertNotIn('"mono"', result.stdout)
        self.assertIn('"reference_midi": 60', result.stdout)


if __name__ == "__main__":
    unittest.main()
