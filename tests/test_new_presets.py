"""Original Studio sound library extension: shape semantics and native audition."""
from pathlib import Path
import tempfile
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from audio import render
from instrument_library import discover_presets, load_preset, save_preset
from live_audio import LiveVoice
from note_editor import audition_instrument
from timeline import encode, codec
from voice import voice_volume, voice_period

NEW_NAMES = {
    "Piano: Long warm", "Piano: Bright", "Pluck: Crisp", "Bass: Deep",
    "Bass: Bounce", "Organ: Tremolo", "Lead: Vibrato", "Bell: Soft",
    "Drum: Tone kick", "Drum: Open hat",
}


class NewPresetsTests(unittest.TestCase):
    def setUp(self):
        found, errors = discover_presets("/nonexistent")
        self.assertFalse(errors)
        self.entries = {e.name:e for e in found if e.name in NEW_NAMES}
        self.assertEqual(self.entries.keys(), NEW_NAMES)

    def test_native_audition_matches_live_registers_and_export(self):
        # Audition each recommended pitch for its entire programmed shape,
        # including a quiet/held tail; no song or protected melody required.
        signatures = set()
        for name, entry in self.entries.items():
            with self.subTest(preset=name):
                inst = entry.instrument
                ticks = max(50, len(inst.get("volume_curve", [])) + 8,
                            len(inst.get("period_curve", [])) + 8)
                timeline = audition_instrument(inst, 1, entry.pitch, 15, ticks)
                voice = LiveVoice()
                voice.configure(1, inst, 15)
                voice.note_on(entry.pitch, 127)
                frames = [voice.frame() for _ in range(ticks)]
                voice.note_off(entry.pitch)
                frames += [voice.frame() for _ in range(4)]
                self.assertEqual(frames, timeline.frames)
                self.assertTrue(any(render(timeline, 1)))
                self.assertEqual(codec.decode(encode(timeline),len(timeline.repeat(2))),
                                 timeline.repeat(2))
                signatures.add(tuple(timeline.frames))
                with tempfile.TemporaryDirectory() as d:
                    copy = Path(d)/"copy.psginst.json"
                    save_preset(copy,entry)
                    self.assertEqual(load_preset(copy),entry)
        self.assertEqual(len(signatures), len(NEW_NAMES))

    def test_long_piano_and_held_timbres(self):
        inst = self.entries["Piano: Long warm"].instrument
        self.assertGreaterEqual(len(inst["volume_curve"]), 200)
        self.assertEqual(voice_volume(15,inst,0),15)
        self.assertGreater(voice_volume(15,inst,150),0)
        self.assertEqual(voice_volume(15,inst,300),0)
        self.assertTrue(all(a>=b for a,b in zip(inst["volume_curve"],inst["volume_curve"][1:])))
        organ=self.entries["Organ: Tremolo"].instrument
        lead=self.entries["Lead: Vibrato"].instrument
        self.assertGreater(min(voice_volume(15,organ,t) for t in range(100,200)),0)
        self.assertGreater(len({voice_volume(15,organ,t) for t in range(100,200)}),1)
        self.assertGreater(len({voice_period(72,lead,t) for t in range(100,200)}),1)

    def test_percussion_and_bass_tails(self):
        for name in ("Drum: Tone kick","Drum: Open hat","Bass: Bounce","Pluck: Crisp"):
            inst=self.entries[name].instrument
            self.assertEqual(voice_volume(15,inst,50),0)
        kick=self.entries["Drum: Tone kick"].instrument
        self.assertTrue(kick["tone"])
        self.assertFalse(kick["noise"])
        self.assertLess(voice_period(36,kick,0),voice_period(36,kick,6))
        hat=self.entries["Drum: Open hat"].instrument
        self.assertFalse(hat["tone"])
        self.assertTrue(hat["noise"])
        self.assertGreater(voice_volume(15,self.entries["Bass: Deep"].instrument,300),0)
