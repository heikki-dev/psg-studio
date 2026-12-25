#!/usr/bin/env python3
"""Exercise the register-delta exporter without an emulator."""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("encoder", Path(__file__).with_name("export-lvgm.py"))
encoder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(encoder)


def frame(fine, shape=0, trigger=0):
    return trigger, (fine, 9, 0, 0, 3, 11, 25, 32, 7, 18, 12, 0, 0, shape)


class LvgmTests(unittest.TestCase):
    def assert_round_trip(self, frames, period, intro):
        data, actual = encoder.encode(frames, period)
        self.assertEqual(actual, intro)
        self.assertEqual(data[:5], b"lVGM\x13")
        self.assertEqual(encoder.decode(data, len(frames)), frames)

    def test_marker_before_all_writes_and_envelope_at_the_seam(self):
        story = [frame(25, 12), frame(47, 12, 1), frame(3, 12)]
        # First tick uses a different value and a real envelope trigger.
        frames = [frame(52, 12, 1), *story[1:], *story, *story]
        self.assert_round_trip(frames, len(story), 1)

    def test_loop_marker_on_initial_frame_and_long_wait(self):
        frames = [frame(18)] * 42 + [frame(50)] * 5
        self.assert_round_trip(frames * 3, len(frames), 0)

    def test_same_envelope_is_retriggered_when_requested(self):
        frames = [frame(33, 12, 1), frame(33, 12), frame(33, 12, 1)]
        self.assert_round_trip(frames * 3, len(frames), 0)

    def test_replay_round_trip_with_waits_and_loop(self):
        motif = [frame(25)] * 4 + [frame(47)] * 2 + [frame(3)] * 6
        score = motif * 120
        raw, _ = encoder.encode(score * 3, len(score))
        replay, intro = encoder.encode(score * 3, len(score), replay=True)
        self.assertEqual(intro, 0)
        self.assertIn(0xfb, replay)
        self.assertLess(len(replay), len(raw) * 3 // 4)
        self.assertEqual(encoder.decode(replay, len(score) * 3), score * 3)

    def test_refuses_unstable_period(self):
        with self.assertRaisesRegex(ValueError, "not stable"):
            encoder.encode([frame(21), frame(21), frame(68)], 1)


if __name__ == "__main__":
    unittest.main()
