"""Hardware-independent tests of actual MIDI diagnostic entry functions."""
import argparse
import io
import logging
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from midi_input import MidiInput, MidiUnavailable
from midi_check import Monitor, make_log, pitch_name, run, select_port


def message(kind, **fields):
    return SimpleNamespace(type=kind, **fields)


def press(note=60):
    return message("note_on", channel=0, note=note, velocity=100)


def release(note=60, zero=True):
    return message("note_on" if zero else "note_off", channel=0, note=note, velocity=0)


class Port:
    def __init__(self, callback):
        self.callback = callback
        self.closed = False

    def close(self):
        self.closed = True


class Backend:
    def __init__(self, names=("CASIO USB-MIDI",), events=()):
        self.names = list(names)
        self.events = events
        self.ports = []

    def get_input_names(self):
        return list(self.names)

    def open_input(self, name, callback):
        if name not in self.names:
            raise OSError("device missing")
        port = Port(callback)
        self.ports.append(port)
        for event in self.events:
            callback(event)
        return port


class FakeClock:
    def __init__(self, hook=None):
        self.now = 0
        self.hook = hook

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        if self.hook:
            self.hook(self.now)


class MidiTests(unittest.TestCase):
    def setUp(self):
        self.output = io.StringIO()
        self.log = logging.Logger("test",logging.INFO)
        self.log.addHandler(logging.StreamHandler(self.output))

    def test_select_port(self):
        names = ("Other", "CASIO USB-MIDI")
        self.assertEqual(select_port(names,None),names[1])
        self.assertEqual(select_port(names,"1"),names[0])
        self.assertEqual(select_port(names,"casio"),names[1])
        self.assertEqual(select_port(names,names[1]),names[1])
        for ports,query in (((),None),(("One","Two"),None),(("CASIO 1","CASIO 2"),"casio"),(names,"9"),(names,"missing")):
            with self.subTest(ports=ports,query=query), self.assertRaises(ValueError):
                select_port(ports,query)

    def test_queue_and_normalization(self):
        backend=Backend(events=(press(),release()))
        with MidiInput(backend) as midi:
            midi.open(backend.names[0])
            self.assertTrue(midi.connected)
            events=midi.drain()
            self.assertEqual([x.kind for x in events],["note_on","note_off"])
            self.assertLessEqual(events[0].received_ns,events[1].received_ns)
            self.assertEqual(midi.drain(),[])
        self.assertTrue(backend.ports[0].closed)
        self.assertFalse(midi.connected)

    def test_reconnect_discards_stale_callback_and_overflow(self):
        backend=Backend()
        with MidiInput(backend,capacity=1) as midi:
            midi.open(backend.names[0])
            old=backend.ports[0]
            old.callback(press()); old.callback(release())
            self.assertEqual(midi.dropped,1)
            midi.open(backend.names[0])
            old.callback(press(61))
            backend.ports[-1].callback(press(62))
            self.assertEqual(midi.dropped,0)
            self.assertEqual([x.message.note for x in midi.drain()],[62])
            self.assertTrue(old.closed)

    def test_backend_failures(self):
        backend=Backend()
        with MidiInput(backend) as midi:
            with self.assertRaisesRegex(MidiUnavailable,"Can't open MIDI input"):
                midi.open("missing")
            with patch.object(backend,"get_input_names",side_effect=OSError("bad service")):
                with self.assertRaisesRegex(MidiUnavailable,"Can't enumerate"):
                    midi.names()

    def check_run(self, backend, seconds=.05, list_only=False, port=None, hook=None):
        clock=FakeClock(hook)
        return run(argparse.Namespace(list=list_only,port=port,seconds=seconds),self.log,
                   backend_factory=lambda: backend,clock=clock.clock,sleep=clock.sleep)

    def test_diagnostic_pair_and_pedal(self):
        backend=Backend(events=(press(),message("control_change",channel=0,control=64,value=127),
                                release(),message("control_change",channel=0,control=64,value=0)))
        self.assertEqual(self.check_run(backend),0)
        log=self.output.getvalue()
        self.assertIn("CASIO USB-MIDI",log)
        self.assertIn("channel=1 note=60 velocity=100 key=C4",log)
        self.assertIn("raw=note_on",log)
        self.assertIn("control=64 value=127",log)
        self.assertIn("PASS",log)
        self.assertTrue(backend.ports[0].closed)

    def test_list_does_not_open_and_absent_input(self):
        backend=Backend()
        self.assertEqual(self.check_run(backend,list_only=True),0)
        self.assertEqual(backend.ports,[])
        self.assertEqual(self.check_run(Backend(names=()),list_only=True),2)
        self.assertEqual(self.check_run(Backend(names=())),1)

    def test_no_note_pair_and_unpaired(self):
        self.assertEqual(self.check_run(Backend()),2)
        self.assertEqual(self.check_run(Backend(events=(press(),release(),press(62)))),3)
        self.assertIn("held_keys=1",self.output.getvalue())

    def test_disconnected_input(self):
        backend=Backend(events=(press(),release(zero=False)))
        def unplug(now):
            if now>=1:
                backend.names.clear()
        self.assertEqual(self.check_run(backend,seconds=3,hook=unplug),3)
        self.assertIn("Selected input disappeared",self.output.getvalue())
        self.assertTrue(backend.ports[0].closed)

    def test_ctrl_c_finishes_and_closes(self):
        backend=Backend(events=(press(),release()))
        def interrupt(_):
            raise KeyboardInterrupt
        self.assertEqual(self.check_run(backend,seconds=0,hook=interrupt),0)
        self.assertTrue(backend.ports[0].closed)

    def test_log_file_no_overwrite_and_pitch_name(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"one.log"
            log=make_log(path)
            log.info("test line")
            for h in log.handlers:
                h.close()
            self.assertIn("test line",path.read_text())
            with self.assertRaises(FileExistsError):
                make_log(path)
        self.assertEqual(pitch_name(60),"C4")

    def test_actual_mido_messages_if_installed(self):
        try:
            import mido
        except ImportError:
            self.skipTest("optional mido package missing")
        backend=Backend(events=(mido.Message("note_on",note=60,velocity=90),
                                mido.Message("note_off",note=60,velocity=45)))
        self.assertEqual(self.check_run(backend),0)
        self.assertIn("velocity=45",self.output.getvalue())


if __name__=="__main__":
    unittest.main()
