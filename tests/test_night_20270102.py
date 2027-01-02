"""Hard-dance audition checks for the Jan 2 original score."""
import unittest

from examples.originals.night_20270102 import voltage_bloom, servo_riot, neon_pinball, fractal_relay, memory_of_rain, six_green_lights, the_last_lock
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


    def test_servo_riot_kick_switch_and_tritone_call(self):
        p=servo_riot()
        self.assertEqual((p.bpm,p.bars,p.loop_start,p.loop_end),(174,24,0,24))
        a=[c for c in p.clips if c.channel==0]
        kicks=lambda clip,bar: [n.step-16*bar for n in clip.notes
                               if n.step//16==bar and n.instrument.startswith("Kick:")]
        self.assertEqual(kicks(a[1],0),[0,4,8,12])
        self.assertEqual(kicks(a[3],0),[0,3,6,8,12])
        self.assertEqual(kicks(a[3],1),[0,4,8,11,13])
        self.assertEqual(kicks(a[2],0),[])
        self.assertTrue(any(n.instrument=="Kick: Metal" for n in a[3].notes))
        b=[c for c in p.clips if c.channel==1]
        opening=lambda c:[(n.step,n.pitch,n.length) for n in c.notes if n.step<16]
        self.assertEqual(opening(b[1]),opening(b[3]))
        self.assertIn(6,{n.pitch-72 for n in b[1].notes if n.step<16})
        self.assertNotEqual(opening(b[1]),[(n.step,n.pitch,n.length)
                          for n in voltage_bloom().clips[4].notes if n.step<16])
        t=compile_project(p)
        self.assertEqual(t.loop_ticks,1655)
        self.assertTrue(all(r[7]&0x18==0x18 for _,r in t.frames))
        self.assertTrue(any(r[10] and not (r[7]&0x20) for _,r in t.frames))
        self.assertTrue(any(r[10] and (r[7]&0x20) for _,r in t.frames))
        binary=encode(t)
        self.assertLessEqual(len(binary),8173)
        self.assertEqual(codec.decode(binary,len(t.repeat(3))),t.repeat(3))
        self.assertTrue(any(t.frames[0][1][8:11]))
        self.assertTrue(any(t.frames[-1][1][8:11]))


    def test_neon_pinball_major_hook_and_two_relay_patterns(self):
        p=neon_pinball()
        self.assertEqual((p.bpm,p.bars,p.loop_start,p.loop_end),(192,24,0,24))
        a=[c for c in p.clips if c.channel==0]
        self.assertEqual([c.bar for c in a],[0,4,12,16,20])
        kicks=lambda clip: [n.step for n in clip.notes
                            if n.step<16 and n.instrument=="Kick: Pinball"]
        self.assertEqual(kicks(a[1]),[0,4,8,12])
        self.assertEqual(kicks(a[2]),[0,6,10])
        self.assertEqual(kicks(a[3]),[6,14])
        self.assertEqual(kicks(a[4]),[0,4,8,12])
        b=[c for c in p.clips if c.channel==1]
        opening=lambda c:[(n.step,n.pitch,n.length) for n in c.notes if n.step<16]
        self.assertEqual(opening(b[0]),opening(b[1]))
        self.assertEqual(opening(b[1]),opening(b[4]))
        self.assertEqual([n.pitch for n in b[0].notes if n.step<8],[81,85,88])
        # The relay passage uses the third channel for replies, not a fourth voice.
        c=[c for c in p.clips if c.channel==2][2]
        self.assertTrue(any(n.instrument=="Spark echo" and n.step%16==5 for n in c.notes))
        t=compile_project(p)
        self.assertEqual(t.loop_ticks,1500)
        self.assertTrue(all(r[7]&0x18==0x18 for _,r in t.frames))
        self.assertTrue(any(r[10] and not (r[7]&0x20) for _,r in t.frames))
        self.assertTrue(any(r[10] and (r[7]&0x20) for _,r in t.frames))
        binary=encode(t)
        self.assertLessEqual(len(binary),8173)
        self.assertEqual(codec.decode(binary,len(t.repeat(3))),t.repeat(3))
        self.assertTrue(any(t.frames[0][1][8:11]))
        self.assertTrue(any(t.frames[-1][1][8:11]))


    def test_fractal_relay_phase_and_detuned_aperture(self):
        p=fractal_relay()
        self.assertEqual((p.bpm,p.bars,p.loop_start,p.loop_end),(120,20,0,20))
        a=[c for c in p.clips if c.channel==0]
        self.assertEqual([c.bar for c in a],[0,5,10,15])
        for c in (a[0],a[1],a[3]):
            self.assertEqual([n.step for n in c.notes],list(range(0,80,5)))
            self.assertEqual([n.step for n in c.notes if n.instrument=="Orbit accent"],[0,35,70])
            self.assertTrue(any(n.step%16==15 and n.length==3 for n in c.notes))
        b=[c for c in p.clips if c.channel==1]
        c=[c for c in p.clips if c.channel==2]
        self.assertFalse(any(n.step==7 for n in b[0].notes))
        self.assertEqual(next(n.pitch for n in c[0].notes if n.step==7),81)
        self.assertEqual(next(n.pitch for n in b[1].notes if n.step==7),81)
        self.assertEqual(next(n.pitch for n in b[3].notes if n.step==7),81)
        for bar in range(5):
            n=next(n for n in b[2].notes if n.step==bar*16)
            twin=next(n for n in c[2].notes if n.step==bar*16)
            self.assertEqual((n.pitch,n.length),(twin.pitch,twin.length))
            self.assertNotEqual(voice_period(n.pitch,p.instruments[n.instrument],0),
                                voice_period(twin.pitch,p.instruments[twin.instrument],0))
        t=compile_project(p)
        self.assertEqual(t.loop_ticks,2000)
        self.assertTrue(all(r[7]&0x18==0x18 for _,r in t.frames))
        self.assertTrue(any(r[10] and not (r[7]&0x20) for _,r in t.frames))
        self.assertTrue(any(r[10] and r[7]&0x20 for _,r in t.frames))
        binary=encode(t)
        self.assertLessEqual(len(binary),8173)
        self.assertEqual(codec.decode(binary,len(t.repeat(3))),t.repeat(3))
        self.assertTrue(any(t.frames[0][1][8:11]))
        self.assertTrue(any(t.frames[-1][1][8:11]))


    def test_memory_of_rain_signal_recovers_and_echoes(self):
        p=memory_of_rain()
        self.assertEqual((p.bpm,p.bars,p.loop_start,p.loop_end),(90,16,0,16))
        a=[c for c in p.clips if c.channel==0]
        self.assertEqual([c.bar for c in a],[0,4,8,12])
        self.assertTrue(all(n.length>=8 for n in a[2].notes))
        b=[c for c in p.clips if c.channel==1]
        c=[c for c in p.clips if c.channel==2]
        first=lambda clip:[(n.step,n.pitch,n.length) for n in clip.notes if n.step<16]
        self.assertEqual([n.pitch for n in b[0].notes if n.step<16],[71,73])
        self.assertEqual(next(n.pitch for n in c[0].notes if n.step==10),78)
        self.assertEqual(first(b[1]),first(b[3]))
        self.assertTrue(all(n.instrument=="Human signal" for n in b[1].notes))
        self.assertTrue(all(n.instrument=="Signal fragment" for n in b[0].notes))
        self.assertGreater(max(n.length for n in b[2].notes),max(n.length for n in b[0].notes))
        self.assertEqual(next(n.pitch for n in c[1].notes if n.step==4),71)
        self.assertEqual(next(n.pitch for n in c[1].notes if n.step==8),59)
        self.assertTrue(p.instruments["Rain particle"]["tone"])
        self.assertTrue(p.instruments["Rain particle"]["noise"])
        t=compile_project(p)
        self.assertEqual(t.loop_ticks,2133)
        self.assertTrue(all(r[7]&0x18==0x18 for _,r in t.frames))
        self.assertTrue(any(r[10] and not (r[7]&0x24) for _,r in t.frames))
        self.assertTrue(any(r[10] and (r[7]&0x24)==0x04 for _,r in t.frames))
        self.assertTrue(any(r[10] and (r[7]&0x24)==0x20 for _,r in t.frames))
        binary=encode(t)
        self.assertLessEqual(len(binary),8173)
        self.assertEqual(codec.decode(binary,len(t.repeat(3))),t.repeat(3))
        self.assertTrue(any(t.frames[0][1][8:11]))
        self.assertTrue(any(t.frames[-1][1][8:11]))


    def test_six_green_lights_nine_beat_puzzle_and_reprise(self):
        p=six_green_lights()
        self.assertEqual((p.bpm,p.bars,p.loop_start,p.loop_end),(100,18,0,18))
        a=[c for c in p.clips if c.channel==0]
        self.assertEqual([c.bar for c in a],[0,9])
        for c in a:
            for start in range(0,144,36):
                self.assertEqual([n.step-start for n in c.notes
                                  if start<=n.step<start+36 and n.instrument=="Low magnetic hold"],
                                 [20,24])
                self.assertEqual([n.step-start for n in c.notes
                                  if start<=n.step<start+36 and n.instrument=="Core accent"],
                                 [0,16,28])
        b=[c for c in p.clips if c.channel==1]
        opening=lambda c:[(n.step,n.pitch,n.length) for n in c.notes if n.step<20]
        self.assertEqual(opening(b[0]),opening(b[1]))
        self.assertEqual([n.pitch for n in b[0].notes if n.step<20],[64,67,65,70,69])
        c=[c for c in p.clips if c.channel==2]
        for clip in c:
            for start in range(0,144,36):
                self.assertEqual([n.step-start for n in clip.notes
                                  if start<=n.step<start+36 and n.instrument=="Open chord"],
                                 [20,24])
                self.assertFalse(any(20<=n.step-start<28 and p.instruments[n.instrument]["noise"]
                                     for n in clip.notes))
        t=compile_project(p)
        self.assertEqual(t.loop_ticks,2160)
        self.assertTrue(all(r[7]&0x18==0x18 for _,r in t.frames))
        # Two beats of complete noise-free three-tone harmony per phrase.
        for start in range(0,2160,270):
            self.assertTrue(all(r[7]&0x38==0x38 for _,r in t.frames[start+150:start+210]))
        binary=encode(t)
        self.assertLessEqual(len(binary),8173)
        self.assertEqual(codec.decode(binary,len(t.repeat(3))),t.repeat(3))
        self.assertTrue(any(t.frames[0][1][8:11]))
        self.assertTrue(any(t.frames[-1][1][8:11]))


    def test_last_lock_gallop_crosses_grid_and_returns(self):
        p=the_last_lock()
        self.assertEqual((p.bpm,p.bars,p.loop_start,p.loop_end),(160,24,0,24))
        a=[c for c in p.clips if c.channel==0]
        self.assertEqual([c.bar for c in a],[0,6,12,18])
        for c in (a[0],a[1],a[3]):
            self.assertEqual([n.step for n in c.notes if n.instrument=="Gallop root"],
                             list(range(0,96,6)))
            self.assertEqual([n.step for n in c.notes],list(range(0,96,2)))
        self.assertTrue(all(n.instrument=="Firm pedal" and n.length==6 for n in a[2].notes))
        b=[c for c in p.clips if c.channel==1]
        opening=lambda c:[(n.step,n.pitch,n.length) for n in c.notes if n.step<12]
        self.assertEqual(opening(b[0]),opening(b[1]))
        self.assertEqual(opening(b[0]),opening(b[3]))
        self.assertEqual([n.pitch for n in b[0].notes if n.step<12],[67,74,72,70,74])
        self.assertTrue(all(n.instrument=="Long cry" for n in b[2].notes))
        self.assertGreater(max(n.pitch for n in b[3].notes),max(n.pitch for n in b[0].notes))
        c=[c for c in p.clips if c.channel==2]
        self.assertEqual([n.step for n in c[0].notes if n.instrument=="Gate drum"],
                         list(range(0,96,6)))
        t=compile_project(p)
        self.assertEqual(t.loop_ticks,1800)
        self.assertTrue(all(r[7]&0x18==0x18 for _,r in t.frames))
        self.assertTrue(any(r[10] and not (r[7]&0x20) for _,r in t.frames))
        self.assertTrue(any(r[10] and r[7]&0x20 for _,r in t.frames))
        binary=encode(t)
        self.assertLessEqual(len(binary),8173)
        self.assertEqual(codec.decode(binary,len(t.repeat(3))),t.repeat(3))
        self.assertTrue(any(t.frames[0][1][8:11]))
        self.assertTrue(any(t.frames[-1][1][8:11]))


if __name__=="__main__":
    unittest.main()
