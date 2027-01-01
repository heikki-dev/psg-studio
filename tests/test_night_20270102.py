"""Hard-dance audition checks for the Jan 2 original score."""
import unittest

from examples.originals.night_20270102 import voltage_bloom
from timeline import compile_project, encode, codec
from voice import voice_period


class NightAuditions(unittest.TestCase):
    def test_voltage_bloom_four_on_floor_and_break(self):
        p=voltage_bloom()
        self.assertEqual((p.bpm,p.bars,p.loop_start,p.loop_end),(160,24,0,24))
        a=[c for c in p.clips if c.channel==0]
        self.assertEqual([c.bar for c in a],[0,4,12,16])
        for c in (a[1],a[3]):
            kicks=[n for n in c.notes if n.instrument=="Kick: Voltage"]
            bass=[n for n in c.notes if n.instrument=="Reverse bass"]
            self.assertEqual([n.step for n in kicks],list(range(0,128,4)))
            self.assertEqual([n.step for n in bass],list(range(2,128,4)))
        self.assertEqual(len([n for n in a[2].notes if n.instrument=="Kick: Voltage"]),3)
        kick=p.instruments["Kick: Voltage"]
        self.assertGreater(voice_period(36,kick,5),voice_period(36,kick,0)*5)
        self.assertGreater(p.instruments["Reverse bass"]["volume_curve"][-4],
                           p.instruments["Reverse bass"]["volume_curve"][0])
        b=[c for c in p.clips if c.channel==1]
        opening=lambda c:[(n.step,n.pitch,n.length) for n in c.notes if n.step<8]
        self.assertEqual(opening(b[1]),opening(b[3]))
        t=compile_project(p)
        self.assertEqual(t.loop_ticks,1800)
        self.assertTrue(all(r[7]&0x18==0x18 for _,r in t.frames))
        self.assertTrue(any(r[10] and not r[7]&0x20 for _,r in t.frames))
        self.assertTrue(any(r[10] and r[7]&0x20 for _,r in t.frames))
        binary=encode(t)
        self.assertLessEqual(len(binary),8173)
        self.assertEqual(codec.decode(binary,len(t.repeat(3))),t.repeat(3))
        self.assertTrue(any(t.frames[0][1][8:11]))
        self.assertTrue(any(t.frames[-1][1][8:11]))


if __name__=="__main__":
    unittest.main()
