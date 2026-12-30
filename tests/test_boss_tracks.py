"""Boss audition constraints: distinct grooves, recurring motifs, exact seam."""
import unittest
from itertools import groupby

from examples.originals.build_tracks import TRACKS
from timeline import compile_project, encode, codec


class BossTracks(unittest.TestCase):
    def test_boss_motif_and_native_three_channel_grooves(self):
        signatures=set()
        for slug in ("iron_warden","red_alarm","pressure_chamber"):
            with self.subTest(slug=slug):
                p=TRACKS[slug][0]()
                melody=sorted([c for c in p.clips if c.channel==1],key=lambda c:c.bar)
                first=lambda clip: tuple((n.step,n.pitch,n.length) for n in clip.notes if n.step<16)
                # Reappearance of the opening motif rather than a random sequence.
                self.assertEqual(first(melody[0]),first(melody[-1]))
                signatures.add(tuple(n.step for n in melody[0].notes if n.step<16))
                t=compile_project(p)
                self.assertIn(p.bars,(12,16))
                self.assertTrue(all(regs[7]&0x18==0x18 for _,regs in t.frames))
                self.assertTrue(any(not (regs[7]&0x20) and regs[10] for _,regs in t.frames))
                self.assertTrue(any((regs[7]&0x20) and regs[10] for _,regs in t.frames))
                # Real room/game loops should restart without a fade or pause.
                self.assertTrue(any(t.frames[-1][1][8:11]))
                self.assertTrue(any(t.frames[0][1][8:11]))
                muted=[not any(r[8:11]) for _,r in t.frames]
                self.assertLessEqual(max([len(list(g)) for k,g in groupby(muted+muted) if k] or [0]),10)
                stream=encode(t)
                self.assertLessEqual(len(stream),8173)
                self.assertEqual(codec.decode(stream,len(t.repeat(3))),t.repeat(3))
        self.assertEqual(len(signatures),3)


if __name__=="__main__":
    unittest.main()
