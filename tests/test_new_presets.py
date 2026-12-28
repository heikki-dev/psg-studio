"""Original Studio sound library extension: shape semantics and native audition."""
from pathlib import Path
import tempfile
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from audio import render
from instrument_library import discover_presets, load_preset, save_preset, available_name
from project import PRESETS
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

class SuppliedOrganTests(unittest.TestCase):
    def test_exact_owner_instrument_and_held_voice(self):
        found, errors = discover_presets("/nonexistent")
        self.assertFalse(errors)
        entries = [e for e in found if e.name == "Organ"]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        expected = {"tone": True, "noise": False, "noise_period": 1,
                    "decay": 2, "sustain": 12, "period_offset": 3,
                    "volume_curve": [15,15,14,11,9,7,5,3,0,1,4,6,8,9,12,
                                     11,9,7,6,4,3,2,2,5,6,7,7,6,4,4]}
        self.assertEqual(entry.instrument, expected)
        self.assertEqual(available_name(entry, PRESETS), "Organ (2)")
        self.assertNotEqual(entry.instrument, PRESETS["Organ"])
        for ch, pitch in enumerate((48,60,67)):
            with self.subTest(channel=ch):
                timeline = audition_instrument(entry.instrument, ch, pitch, 15, 150)
                voice = LiveVoice()
                voice.configure(ch, entry.instrument, 15)
                voice.note_on(pitch,127)
                frames = [voice.frame() for _ in range(150)]
                voice.note_off(pitch)
                frames.extend(voice.frame() for _ in range(4))
                self.assertEqual(frames, timeline.frames)
                self.assertEqual([r[8+ch] for _,r in frames[:30]],expected["volume_curve"])
                self.assertTrue(all(r[8+ch] == 4 for _,r in frames[30:150]))
                self.assertTrue(any(render(timeline,1)))
                self.assertEqual(codec.decode(encode(timeline),len(timeline.repeat(2))),
                                 timeline.repeat(2))
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d)/"organ.psginst.json"
            save_preset(copy,entry)
            self.assertEqual(load_preset(copy),entry)


# Original patches intended for the next jazz, blues, swing, retro and
# dreamy arrangements. All are independent portable PSG sound definitions.
NIGHT_PALETTE = {
    "Bass: Upright", "Bass: Picked", "Keys: Jazz comp", "Keys: Glass mallet",
    "Keys: Dream pad", "Lead: Mellow reed", "Lead: Muted brass",
    "Lead: Blues bend", "Lead: Arcade sparkle", "Drum: Brush", "Drum: Rim click",
}


class NightPaletteTests(unittest.TestCase):
    def setUp(self):
        found, errors = discover_presets("/nonexistent")
        self.assertFalse(errors)
        self.palette = {e.name:e for e in found if e.name in NIGHT_PALETTE}
        self.assertEqual(self.palette.keys(), NIGHT_PALETTE)

    def test_playable_distinct_patches_and_exact_native_export(self):
        from array import array
        signatures = set()
        for name, entry in sorted(self.palette.items()):
            with self.subTest(preset=name):
                inst = entry.instrument
                self.assertFalse(entry.is_effect)
                self.assertIn("Original Studio sound.", entry.source)
                # Compare shapes at a common pitch so signature differences
                # cannot be explained solely by different recommended keys.
                signature = audition_instrument(inst, 1, 60, 15, 100)
                signatures.add(tuple(signature.frames))
                for ch, level, velocity in ((0,5,42),(1,10,84),(2,15,127)):
                    timeline = audition_instrument(inst,ch,entry.pitch,level,120)
                    voice = LiveVoice()
                    voice.configure(ch,inst,15)
                    voice.note_on(entry.pitch,velocity)
                    frames = [voice.frame() for _ in range(120)]
                    voice.note_off(entry.pitch)
                    frames += [voice.frame() for _ in range(4)]
                    self.assertEqual(frames,timeline.frames)
                    self.assertTrue(all(r[8+ch] == 0 for _,r in frames[-4:]))
                    self.assertEqual(codec.decode(encode(timeline),len(timeline.repeat(2))),
                                     timeline.repeat(2))
                pcm = array("h")
                pcm.frombytes(render(timeline,1))
                self.assertGreater(max(abs(v) for v in pcm),100)
                with tempfile.TemporaryDirectory() as d:
                    copy = Path(d)/"patch.psginst.json"
                    save_preset(copy,entry)
                    self.assertEqual(load_preset(copy),entry)
        self.assertEqual(len(signatures),len(NIGHT_PALETTE))

    def test_deliberate_held_and_finite_shapes(self):
        from voice import period
        held = ("Keys: Dream pad","Lead: Mellow reed","Lead: Arcade sparkle")
        for name, entry in self.palette.items():
            inst = entry.instrument
            if name in held:
                self.assertGreater(min(voice_volume(15,inst,t) for t in range(100,300)),0)
                self.assertGreater(len({voice_volume(15,inst,t) for t in range(100,300)}),1)
            else:
                self.assertEqual(voice_volume(15,inst,300),0)
        bend = self.palette["Lead: Blues bend"]
        p = period(bend.pitch)
        self.assertGreater(voice_period(bend.pitch,bend.instrument,0),p)
        self.assertEqual(voice_period(bend.pitch,bend.instrument,5),p)
        self.assertFalse(self.palette["Drum: Brush"].instrument["tone"])
        self.assertTrue(self.palette["Drum: Brush"].instrument["noise"])
        self.assertTrue(self.palette["Drum: Rim click"].instrument["tone"])
        self.assertTrue(self.palette["Drum: Rim click"].instrument["noise"])

    def test_three_psg_voice_chord_and_noise_backing(self):
        from project import Project, Clip, Note
        from timeline import compile_project
        p = Project(bpm=100,bars=1,loop_end=1)
        for name in ("Keys: Jazz comp","Bass: Upright","Drum: Brush"):
            p.instruments[name] = self.palette[name].instrument
        p.add_clip(Clip(0,0,notes=[Note(0,4,40,"Bass: Upright",13)]))
        p.add_clip(Clip(1,0,notes=[Note(0,2,64,"Keys: Jazz comp",12)]))
        p.add_clip(Clip(2,0,notes=[Note(0,2,67,"Keys: Jazz comp",12),
                                  Note(4,2,60,"Drum: Brush",12)]))
        t=compile_project(p)
        self.assertTrue(all(t.frames[0][1][i]>0 for i in (8,9,10)))
        self.assertEqual(t.frames[0][1][7]&7,0)
        self.assertTrue(any(r[6]==15 and not r[7]&32 for _,r in t.frames))
        self.assertEqual(codec.decode(encode(t),len(t.repeat(3))),t.repeat(3))
