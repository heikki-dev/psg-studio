"""One physical drum voice, short-region precision, exact export round trip."""
import copy
import unittest
import sys
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from project import Project, Clip, Note
from drums import edit_hit, step_hit, audition_hit, HITS
from timeline import compile_project, compile_region, step_tick, codec, encode
from audio import Transport, render, export_project, SAMPLES_PER_TICK
from verify_export import verify


class DrumPreviewTests(unittest.TestCase):
    def fixture(self):
        p=Project(bpm=113,bars=6,loop_start=2,loop_end=4)
        p.add_clip(Clip(0,2,bars=2,name="Diagnostic bass",
                        notes=[Note(0,16,36,"Bass",10),Note(16,16,36,"Bass",10)]))
        c=p.add_clip(Clip(2,2,bars=2,name="Drums"))
        return p,c

    def test_short_region_matches_absolute_compiler(self):
        p=Project(bpm=113,bars=5,loop_end=4)
        p.add_clip(Clip(1,1,bars=4,notes=[Note(15,9,65,"Organ",15),Note(33,2,70)]))
        entire=compile_project(p)
        preview=compile_region(p,2,3)
        start=step_tick(32,113); end=step_tick(48,113)
        self.assertEqual(preview.frames,entire.frames[start:end])
        self.assertEqual(preview.intro,0)
        # Also available beyond song loop end: the full export stays unchanged.
        self.assertEqual(len(compile_region(p,4,5).frames),step_tick(80,113)-step_tick(64,113))
        self.assertEqual(compile_project(p),entire)

    def test_steps_replace_toggle_and_preserve_other_channel(self):
        p,c=self.fixture(); original=p.json_data()
        for step,hit in [(0,"Kick"),(4,"Snare"),(8,"Hat"),(12,"Snare")]:
            p,index=edit_hit(p,c,step,hit,12); c=p.clips[index]
            self.assertEqual(step_hit(c,step),hit)
        self.assertEqual(p.clips[0].notes,[Note(0,16,36,"Bass",10),Note(16,16,36,"Bass",10)])
        p,index=edit_hit(p,c,4,"Hat",9); c=p.clips[index]
        self.assertEqual(step_hit(c,4),"Hat"); self.assertEqual(len(c.notes),4)
        self.assertEqual(next(n.volume for n in c.notes if n.step==4),9)
        p,index=edit_hit(p,c,4,"Hat",9); c=p.clips[index]
        self.assertIsNone(step_hit(c,4)); self.assertEqual(len(c.notes),3)
        # Original snapshot unaffected, including the empty drum clip.
        self.assertEqual(original["clips"][1]["notes"],[])

    def test_conflict_and_melodic_notes_are_not_destroyed(self):
        p,c=self.fixture()
        c.notes=[Note(0,3,69,"Tone")]
        original=p.json_data()
        with self.assertRaisesRegex(ValueError,"melodic"):
            edit_hit(p,c,1,"Kick",12)
        self.assertEqual(p.json_data(),original)
        p.add_clip(Clip(1,2,notes=[Note(4,1,69,"Noise hat")]))
        original=p.json_data()
        with self.assertRaisesRegex(ValueError,"Shared noise period conflict"):
            edit_hit(p,c,4,"Kick",12)
        self.assertEqual(p.json_data(),original)
        # Same shared noise period is a valid simultaneous request.
        p,index=edit_hit(p,c,4,"Hat",12)
        t=compile_region(p,2,3)
        tick=step_tick(36,p.bpm)-step_tick(32,p.bpm)
        self.assertEqual(t.frames[tick][1][6],3)
        self.assertTrue(t.frames[tick][1][9] and t.frames[tick][1][10])

    def test_legacy_presets_and_isolated_audio_read_only(self):
        p,c=self.fixture()
        del p.instruments["PSG Kick"]
        original=p.json_data()
        t=audition_hit(p,2,"Kick",13)
        self.assertEqual(p.json_data(),original)
        self.assertGreater(t.frames[0][1][10],0)
        self.assertEqual(t.frames[0][1][6],24)
        self.assertTrue(all(not r[8] and not r[9] for _,r in t.frames))
        samples=render(t,1)
        self.assertEqual(len(samples),len(t.frames)*SAMPLES_PER_TICK*2)
        self.assertNotEqual(samples,bytes(len(samples)))
        edited,index=edit_hit(p,c,0,"Kick",13)
        self.assertIn("PSG Kick",edited.instruments)
        self.assertNotIn("PSG Kick",p.instruments)
        edited.instruments["PSG Kick"]["noise_period"]=19
        before=edited.json_data()
        self.assertEqual(audition_hit(edited,2,"Kick",13).frames[0][1][6],19)
        self.assertEqual(edited.json_data(),before)

    def test_two_wraps_save_reopen_export(self):
        p,c=self.fixture()
        p,index=edit_hit(p,c,0,"Kick",12); c=p.clips[index]
        p,index=edit_hit(p,c,4,"Hat",10); c=p.clips[index]
        bar=compile_region(p,2,3)
        self.assertTrue(bar.frames[0][1][8] and bar.frames[0][1][10])
        player=Transport()
        player.prepare(bar,True)
        n=len(player.pcm)
        player.pull(n+2*bar.loop_ticks*SAMPLES_PER_TICK*2)
        self.assertFalse(player.done)
        self.assertEqual(player.position,player.loop_start)
        reopened=Project.from_data(p.json_data())
        self.assertEqual(compile_region(reopened,2,3),bar)
        timeline=compile_project(reopened)
        self.assertEqual(codec.decode(encode(timeline),len(timeline.repeat(3))),timeline.repeat(3))
        with tempfile.TemporaryDirectory() as directory:
            key,size=export_project(directory,timeline,reopened.json_data())
            self.assertLessEqual(size,8173)
            self.assertEqual(verify(Path(directory)/(key+".lvgm.json")).frames,timeline.frames)


if __name__=="__main__": unittest.main()
