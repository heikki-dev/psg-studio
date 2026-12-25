import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from project import *
from timeline import *
from audio import *
from verify_export import verify
from library import discover_tracks

def diagnostic():
    """Isolated A440 test tone, silence, and exact register loop."""
    p=Project(bpm=120,bars=1,loop_end=1)
    p.add_clip(Clip(0,0,notes=[Note(0,4,69)]))
    return compile_project(p)

class Projects(unittest.TestCase):
    def test_blank_roundtrip(self):
        p=Project(); self.assertEqual(p,Project.from_data(p.json_data()))
        t=compile_project(p)
        self.assertEqual(t.intro,0); self.assertTrue(all(not any(r[8:11]) for _,r in t.frames))
        with self.assertRaises(ValueError): encode(t)
    def test_clip_operations(self):
        p=Project(); c=p.add_clip(Clip(0,0)); p.clone_clip(c,1); self.assertEqual(len(p.clips),2)
        with self.assertRaises(ValueError): p.edit_clip(c,bar=1)
        self.assertEqual(c.bar,0)
        with self.assertRaises(ValueError): p.edit_clip(c,bars=2)
        p.edit_clip(c,channel=2,bars=2)
        self.assertEqual(c.channel,2); self.assertEqual(c.bars,2)
    def test_single_note_and_loop_quantization(self):
        # Isolated pitch, no composed test song.
        p=Project(bpm=113,bars=3,loop_start=1,loop_end=3)
        p.add_clip(Clip(0,1,notes=[Note(0,4,69)]))
        t=compile_project(p); self.assertEqual(t.intro,step_tick(16,113))
        self.assertEqual(t.frames[t.intro][1][8],12)
        self.assertEqual(t.frames[t.intro][1][0]|t.frames[t.intro][1][1]<<8,period(69))
        self.assertEqual(codec.decode(encode(t),len(t.repeat(3))),t.repeat(3))
    def test_overlap_and_noise_conflict(self):
        p=Project()
        with self.assertRaises(ValueError): p.add_clip(Clip(0,0,notes=[Note(0,4,60),Note(1,2,60)]))
        p.add_clip(Clip(0,0,notes=[Note(0,1,60,"Noise hat")]))
        p.add_clip(Clip(1,0,notes=[Note(0,1,60,"Noise drum")]))
        with self.assertRaisesRegex(ValueError,"Shared noise"): compile_project(p)
    def test_register_timeline_muting_and_editing(self):
        t=diagnostic()
        q=t.edit_channel(0,0,10,1,1)
        self.assertEqual(len(q.frames),len(t.frames)); self.assertEqual(q.frames[10:],t.frames[10:])
        self.assertTrue(all(qr[1][8]<=tr[1][8] for qr,tr in zip(q.frames,t.frames)))
        m=t.mute([0]); self.assertTrue(all(r[8]==0 for _,r in m.frames))
        self.assertEqual(m,Timeline.from_data(m.data()))

class StandaloneMusic(unittest.TestCase):
    def test_local_library_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            p=base/"diagnostic.lvgm"; t=diagnostic()
            p.write_bytes(encode(t))
            (base/"ignore.txt").write_text("not a track")
            self.assertEqual(discover_tracks(base),((p.name,p),))
            actual=import_lvgm(p)
            self.assertEqual(actual.frames,t.frames)
            self.assertEqual(actual.intro,t.intro)
            self.assertEqual(codec.decode(encode(actual),len(actual.repeat(3))),actual.repeat(3))
    def test_real_render_and_export(self):
        import array
        with tempfile.TemporaryDirectory() as d:
            t=diagnostic()
            samples=array.array("h"); samples.frombytes(render(t,1))
            self.assertEqual(len(samples),len(t.frames)*SAMPLES_PER_TICK)
            self.assertGreater(max(samples),100)
            self.assertLess(max(samples),32767); self.assertGreater(min(samples),-32768)
            key,n=export_project(d,t,t.data()); self.assertLessEqual(n,8173)
            actual=verify(Path(d)/(key+".lvgm.json"))
            self.assertEqual(actual,t)
            with self.assertRaisesRegex(ValueError,"overwrite"): export_project(d,t,t.data())
    def test_playback_buffer_wrap(self):
        t=diagnostic()
        player=Transport()
        pcm=b"\x00\x01"*(len(t.frames)+t.loop_ticks)*SAMPLES_PER_TICK
        with patch("audio.render",return_value=pcm):
            player.prepare(t,True)
            player.position=len(pcm)-2
            self.assertEqual(player.pull(4),b"\x00\x01"*2)
            self.assertEqual(player.position,player.loop_start+2)
            self.assertFalse(player.done)
            player.prepare(t,False); player.position=len(pcm)-2
            self.assertEqual(player.pull(4),b"\x00\x01\x00\x00"); self.assertTrue(player.done)
    def test_invalid_pt3(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"invalid.pt3"; p.write_bytes(b"not a module")
            with self.assertRaises(ValueError): import_pt3(p)

    def test_long_wait_and_header_variants(self):
        # Silent diagnostic register writes, not musical content.
        for header in (b"lVGM\x03",b"lVGM\x13"):
            data=header+bytes([0,0xfe,0xd7,0xfc,255,0xff])
            self.assertEqual(lvgm_length(data),(0,256))
            self.assertEqual(codec.decode(data,512),[(0,(0,)*14)]*512)
            with self.assertRaisesRegex(ValueError,"Truncated long wait"):
                lvgm_length(data[:-2])
        for options in (0x02,0x07,0x23):
            with self.assertRaises(ValueError):
                lvgm_length(b"lVGM"+bytes([options,0,0xfe,0xe0,0xff]))
    def test_malformed_lvgm(self):
        for data in (b"",b"lVGM\x13\x00\xfe\xff",b"lVGM\x13\x00\xfb\x02\xff\xff\xfe\xe0\xff"):
            with self.assertRaises(ValueError): lvgm_length(data)
if __name__=="__main__": unittest.main()
