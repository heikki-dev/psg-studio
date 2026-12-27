"""Diagnostic-only MIDI onset timing and optional host buffer granularity."""
from contextlib import contextmanager
import os
from pathlib import Path
import sys
import time
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from live_audio import LiveMonitor, NativeChip, PCM_BYTES, audio_output
from audio import SAMPLES_PER_TICK
from project import PRESETS


class LatencyTests(unittest.TestCase):
    def test_device_granularity_opt_in(self):
        class FakeRawOutput:
            samplerate=44100
            latency=0.01
            def __init__(self, **kwargs):
                self.kwargs=kwargs
                streams.append(self)
            def __enter__(self):
                return self
            def __exit__(self, *_):
                pass
            def write(self, data):
                self.writes.append(data)
                return False
            writes=[]
        streams=[]
        with patch.dict(sys.modules, {"sounddevice":SimpleNamespace(RawOutputStream=FakeRawOutput)}):
            for value, blocksize in (("0",SAMPLES_PER_TICK),("1",0)):
                with patch.dict(os.environ, {"PSG_STUDIO_AUDIO_HOST_BLOCK":value}):
                    with audio_output() as write:
                        self.assertFalse(write(bytes(PCM_BYTES)))
                    self.assertEqual(streams[-1].kwargs["blocksize"],blocksize)
                    self.assertEqual(streams[-1].kwargs["latency"],"low")
                    self.assertEqual(len(streams[-1].writes[-1]),PCM_BYTES)

    def test_measured_midi_onset_reaches_native_pcm(self):
        # Gate the initial silent write so the note definitely arrives
        # between register frames. No real device, no wall-clock claims.
        for voices in (1,3):
            with self.subTest(voices=voices):
                ready=Event()
                advance=Event()
                blocks=[]
                @contextmanager
                def output():
                    def write(pcm):
                        blocks.append(pcm)
                        if len(blocks)==1:
                            ready.set()
                            if not advance.wait(2):
                                raise RuntimeError("Test timeout")
                        else:
                            time.sleep(0.002)
                        return False
                    yield write
                monitor=LiveMonitor(chip_factory=NativeChip,output_factory=output)
                monitor.configure(0,PRESETS["Tone"],15,voices=voices)
                with self.assertLogs("psg_studio.midi",level="INFO") as logs:
                    try:
                        monitor.start()
                        self.assertTrue(ready.wait(2))
                        pitches=(60,) if voices==1 else (60,64,67)
                        for pitch in pitches:
                            self.assertTrue(monitor.note_on(pitch,127,received_ns=time.monotonic_ns()))
                        advance.set()
                        deadline=time.monotonic()+2
                        while monitor.frames<3 and time.monotonic()<deadline:
                            time.sleep(.005)
                        self.assertGreaterEqual(monitor.frames,3)
                        self.assertEqual(monitor.log_onset_timings(),len(pitches))
                        self.assertEqual(monitor.log_onset_timings(),0)
                    finally:
                        advance.set()
                        monitor.stop()
                onset_logs=[line for line in logs.output if "MIDI onset pitch=" in line]
                self.assertEqual(len(onset_logs),len(pitches))
                for pitch in pitches:
                    self.assertTrue(any(f"MIDI onset pitch={pitch} " in line and "not speaker latency" in line for line in onset_logs))
                self.assertTrue(all(len(block)==PCM_BYTES for block in blocks))
                self.assertTrue(any(blocks[1]))
                self.assertFalse(monitor._onset_times)


if __name__=="__main__":
    unittest.main()
