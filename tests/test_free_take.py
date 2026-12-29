"""Free capture, immutable raw observations and non-destructive loop preview."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from free_take import FreeTake
from live_audio import LiveMonitor
from poly_voice import PolyVoice
from project import Project, Clip, Note, PRESETS
from timing import Grid
from timeline import compile_project, encode, codec


def fill(take, frames):
    for i, frame in enumerate(frames):
        take.capture(i, frame)
    take.finish()


class FreeTakeTests(unittest.TestCase):
    def test_free_without_clip_capture_pedal_chord_and_prepare(self):
        p = Project(bpm=100)
        t = FreeTake(p, "Organ")
        v = PolyVoice(3); v.configure(0, PRESETS["Organ"], 15)
        g = Grid(100)
        lead = 5
        for tick in range(lead+g.tick(24)+20):
            age = tick-lead
            if age == 0: v.note_on(48, 100)
            if age == g.tick(2): v.note_on(60, 127); v.note_on(64, 90)
            if age == g.tick(4): v.sustain(True); v.note_off(60); v.note_off(64)
            if age == g.tick(8): v.sustain(False); v.note_off(48)
            # Intentional internal rest, then a different phrase.
            if age == g.tick(16): v.note_on(65, 110)
            if age == g.tick(24): v.note_off(65)
            t.capture(tick, v.capture_state())
            v.frame()
        t.finish()
        raw = t.samples
        result = t.prepare(p)
        self.assertEqual((result.start_tick, result.end_tick, result.suggested_bars),
                         (lead, lead+g.tick(24), 2))
        self.assertEqual(result.note_count, 4)
        self.assertEqual([(n.step,n.length,n.pitch) for n in result.project.clips[0].notes],
                         [(0,8,48),(16,8,65)])
        self.assertEqual([(n.step,n.length,n.pitch) for n in result.project.clips[1].notes], [(2,6,60)])
        self.assertEqual([(n.step,n.length,n.pitch) for n in result.project.clips[2].notes], [(2,6,64)])
        self.assertIs(raw,t.samples)
        self.assertEqual(p.clips,[])
        # Reprepare at a different tempo/length; no capture data changes.
        q=t.prepare(p,bpm=120,bars=3,loop_start=1,loop_end=3)
        self.assertIs(raw,t.samples)
        self.assertEqual((q.project.bpm,q.project.bars,q.project.loop_start,q.project.loop_end),(120,3,1,3))
        reopened=Project.from_data(q.project.json_data())
        tl=compile_project(reopened)
        self.assertEqual(codec.decode(encode(tl),len(tl.repeat(2))),tl.repeat(2))

    def test_held_note_truncated_at_user_stop_and_raw_trim_override(self):
        p=Project(bpm=120)
        t=FreeTake(p,"Tone")
        fill(t,[(None,None,None)]*10+[((60,12,i==0),None,None) for i in range(35)])
        first=t.prepare(p)
        self.assertEqual((first.start_tick,first.end_tick),(10,45))
        later=t.prepare(p,start_tick=0,end_tick=45,bars=2)
        self.assertGreater(later.project.clips[0].notes[0].step,0)
        self.assertEqual(first.project.clips[0].notes[0].pitch,60)

    def test_reject_empty_corrupt_or_changed_capture(self):
        p=Project()
        t=FreeTake(p,"Tone")
        with self.assertRaisesRegex(ValueError,"Stop"):t.prepare(p)
        fill(t,[(None,None,None)]*10)
        with self.assertRaisesRegex(ValueError,"Empty"):t.prepare(p)
        t=FreeTake(p,"Tone")
        t.capture(0,(None,None,None),True)
        t.finish()
        with self.assertRaisesRegex(ValueError,"underrun"):t.prepare(p)
        t=FreeTake(p,"Tone")
        t.capture(1,(None,None,None))
        t.finish()
        with self.assertRaisesRegex(ValueError,"discontinuity"):t.prepare(p)
        t=FreeTake(p,"Tone")
        fill(t,[((60,15,True),None,None)]+[((60,15,False),None,None)]*6)
        p.title="Changed"
        with self.assertRaisesRegex(ValueError,"Project changed"):t.prepare(p)

    def test_grid_collision_errors_instead_of_silent_note_loss(self):
        p=Project(bpm=60)
        t=FreeTake(p,"Tone")
        fill(t,[((60,12,True),None,None),((62,12,True),None,None)])
        with self.assertRaisesRegex(ValueError,"collapse"):
            t.prepare(p)
        self.assertEqual(len(t.samples),2)

    def test_capture_limit_and_existing_project_not_mutated(self):
        p=Project()
        p.add_clip(Clip(0,0,notes=[Note(0,4,50)]))
        before=p.json_data()
        t=FreeTake(p,"Tone",max_ticks=8)
        for i in range(8):
            t.capture(i,((60,10,i==0),None,None))
        self.assertTrue(t.complete)
        self.assertTrue(t.reached_limit)
        result=t.prepare(p)
        self.assertIn("maximum",result.warnings[0])
        self.assertEqual(p.json_data(),before)
        self.assertEqual(result.project.clips[0].notes[0].pitch,60)

    def test_free_monitor_rejects_fourth_key_without_stealing(self):
        p=Project()
        t=FreeTake(p,"Tone")
        monitor=LiveMonitor()
        monitor.configure(0,PRESETS["Tone"],15,3)
        monitor.take=t; monitor.running=True
        for pitch in (60,64,67):
            self.assertTrue(monitor.note_on(pitch,100))
        self.assertFalse(monitor.note_on(71,100))
        self.assertEqual(t.overflows,1)
        self.assertEqual(list(monitor.voice.held),(list((60,64,67))))
        for i in range(12):
            t.capture(i,monitor.voice.capture_state())
            monitor.voice.frame()
        t.finish()
        result=t.prepare(p)
        self.assertIn("only three PSG voices",result.warnings[0])
        self.assertEqual(result.note_count,3)

    def test_live_worker_free_capture_and_explicit_stop(self):
        from contextlib import contextmanager
        from queue import Queue
        from threading import Semaphore
        from live_audio import NativeChip, PCM_BYTES

        frames = Queue()
        permit = Semaphore(0)
        @contextmanager
        def output():
            def write(pcm):
                frames.put(len(pcm))
                if not permit.acquire(timeout=3):
                    raise RuntimeError("Test audio gate timed out")
                return False
            yield write

        p = Project(bpm=120)
        t = FreeTake(p, "Tone")
        m = LiveMonitor(chip_factory=NativeChip, output_factory=output)
        m.configure(0, PRESETS["Tone"], 15, 3)
        m.start(None, t)
        try:
            self.assertEqual(frames.get(timeout=3), PCM_BYTES)
            for pitch in (60, 64, 67):
                self.assertTrue(m.note_on(pitch, 100))
            self.assertFalse(m.note_on(71, 100))
            permit.release()
            for _ in range(24):
                self.assertEqual(frames.get(timeout=3), PCM_BYTES)
                permit.release()
            for pitch in (60, 64, 67):
                m.note_off(pitch)
            self.assertEqual(frames.get(timeout=3), PCM_BYTES)
        finally:
            m.halt.set()
            permit.release()
            m.stop()
        t.finish()
        self.assertTrue(t.complete)
        self.assertEqual(t.overflows,1)
        result = t.prepare(p)
        self.assertEqual(result.note_count,3)
        self.assertEqual([c.notes[0].pitch for c in result.project.clips], [60,64,67])
        self.assertEqual(p.clips,[])


if __name__ == "__main__":
    unittest.main()
