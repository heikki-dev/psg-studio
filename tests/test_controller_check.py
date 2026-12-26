import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from controller_check import main, select_ports, summarize
from midi_input import MidiEvent
from controller_check import event_dict


class Message:
    def __init__(self, kind, **fields):
        self.type = kind
        self.fields = fields
        self.__dict__.update(fields)

    def dict(self):
        return dict(type=self.type, time=0, **self.fields)


def row(kind, port="Axiom 25", **kw):
    return event_dict(port, MidiEvent(1234567, Message(kind, **kw)), 1234567)


def key(note, velocity=65):
    return [row("note_on", channel=0, note=note, velocity=velocity),
            row("note_on", channel=0, note=note, velocity=0)]


class FakePort:
    def __init__(self, name, cb):
        self.name, self.cb, self.closed = name, cb, False
    def close(self):
        self.closed = True


class FakeBackend:
    def __init__(self, names=()):
        self.names, self.ports = names, []
    def get_input_names(self):
        return self.names
    def open_input(self, name, callback):
        p = FakePort(name, callback)
        self.ports.append(p)
        return p


class ControllerTests(unittest.TestCase):
    def test_select_multiple_and_exact(self):
        names = ["CASIO USB-MIDI", "AXIOM 25 0", "Axiom MIDI In"]
        self.assertEqual(select_ports(names, "axiom"), names[1:])
        self.assertEqual(select_ports(names, "axiom 25 0"), names[1:2])

    def test_full_key_sweep_and_missing(self):
        rows = [r for note in range(48, 73) for r in key(note)]
        self.assertEqual(summarize("keys", rows)["status"], "PASS")
        r = summarize("keys", rows[:10] + rows[12:], lowest=48)
        self.assertEqual(r["status"], "CHECK")
        self.assertEqual(r["missing_notes"], [53])
        self.assertEqual(summarize("keys", rows[:-1])["held"], 1)
        self.assertEqual(summarize("keys", rows, 1)["status"], "RETRY (QUEUE DROPS)")

    def test_pads_encoders_and_sysex(self):
        self.assertEqual(summarize("pad", key(36))["status"], "OBSERVED")
        self.assertEqual(summarize("pad", key(36)[:1])["status"], "CHECK")
        rows = [row("control_change", channel=4, control=42, value=v) for v in [1, 1, 127]]
        s = summarize("encoder", rows)
        self.assertEqual(s["status"], "OBSERVED")
        self.assertEqual(s["cc"][0]["cc"], 42)
        self.assertEqual(s["cc"][0]["channel"], 5)
        self.assertEqual(s["cc"][0]["distinct_values"], 2)
        sx = row("sysex", data=(127, 127, 6, 2))
        self.assertEqual(sx["message"]["data"], [127, 127, 6, 2])
        self.assertEqual(summarize("button", [sx])["status"], "OBSERVED")

    def test_wheels_pedal_octave(self):
        self.assertEqual(summarize("bend", [row("pitchwheel", channel=0, pitch=p)
                                            for p in [-8192, 8191, 0]])["status"], "PASS")
        self.assertEqual(summarize("bend", [row("pitchwheel", channel=0, pitch=2000)])["status"], "CHECK")
        self.assertEqual(summarize("mod", [row("control_change", channel=0, control=1, value=v)
                                           for v in [0, 127, 0]])["status"], "PASS")
        self.assertEqual(summarize("pedal", [row("control_change", channel=0, control=64, value=v)
                                            for v in [127, 0]])["status"], "PASS")
        self.assertEqual(summarize("octave", key(48)+key(60)+key(48))["status"], "PASS")
        self.assertEqual(summarize("aftertouch", [row("aftertouch",channel=0,value=76)])["status"], "OBSERVED")

    def test_real_cli_path_with_fake_backend(self):
        backend = FakeBackend(["CASIO", "AXIOM 25 USB 0", "AXIOM 25 MIDI IN"])
        def actions(_):
            p = backend.ports[0]
            for note in range(48, 73):
                p.cb(Message("note_on", channel=0, note=note, velocity=70))
                p.cb(Message("note_off", channel=0, note=note, velocity=20))
            actions.calls += 1
            return "" if actions.calls == 1 else "q"
        actions.calls = 0
        with tempfile.TemporaryDirectory() as d, patch("controller_check.time.sleep"):
            args = ["--port", "AXIOM", "--log-dir", d]
            self.assertEqual(main(args, backend, actions), 0)
            report = json.loads(next(Path(d).glob("*.json")).read_text())
            self.assertEqual(len(report["opened"]), 2)
            self.assertTrue(report["aborted"])
            self.assertEqual(report["steps"][0]["summary"]["status"], "PASS")
            self.assertTrue(all(p.closed for p in backend.ports))
            self.assertEqual(len(list(Path(d).glob("*.log"))), 1)

    def test_missing_port(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(main(["--log-dir",d], FakeBackend(["CASIO"])), 2)
            self.assertIn("No matching input", json.loads(next(Path(d).glob("*.json")).read_text())["error"])


if __name__ == "__main__":
    unittest.main()
