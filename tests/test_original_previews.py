"""Verify the audition output uses a continuous native loop rendering."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples" / "originals"))
import preview_tracks
from build_tracks import pixel_escape
from audio import render, SAMPLES_PER_TICK
from timeline import compile_project, RATE


class OriginalPreviews(unittest.TestCase):
    def test_continuous_seam_and_exact_duration(self):
        timeline = compile_project(pixel_escape())
        count = (len(timeline.frames) + 6*RATE) * SAMPLES_PER_TICK * 2
        pcm = preview_tracks.preview_pcm(timeline)
        self.assertEqual(len(pcm), count)
        self.assertEqual(pcm, render(timeline, 2)[:count])

    def test_wav_export_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "auditions"
            with patch.dict(preview_tracks.TRACKS, {"pixel_escape": (
                    pixel_escape, "Arcade", "Original")}, clear=True):
                preview_tracks.export_previews(dest)
                self.assertTrue((dest / "01_pixel_escape.wav").is_file())
                self.assertIn("29.10 s", (dest / "README.md").read_text())
                with self.assertRaises(FileExistsError):
                    preview_tracks.export_previews(dest)
