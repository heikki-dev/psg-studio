"""Read-only, guided MIDI hardware monitor. No MIDI output or preset writes."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from importlib.metadata import version, PackageNotFoundError
import json
import logging
from pathlib import Path
import platform
import sys
import time

from midi_input import MidiInput, MidiUnavailable, input_names, real_backend

ROOT = Path(__file__).resolve().parent
LOG = logging.getLogger("controller_check")
BACKGROUND = {"clock", "active_sensing"}

# Physical labels, not assumed factory MIDI assignments.
STEPS = [
    ("keys", "25 keys", "Play each key once from left to right, release each. Don't change octave."),
    ("bend", "Pitch bend wheel", "Move fully down, fully up, then release to center."),
    ("mod", "Modulation wheel", "Move from minimum to maximum and back."),
    *[("encoder", "Encoder E%d" % n, "Turn clockwise several clicks, then counterclockwise.") for n in range(1, 9)],
    *[("pad", "Pad %d" % n, "Tap softly, then harder; release. Test pads in printed order.") for n in range(1, 9)],
    *[("button", name, "Press and release only this transport button.") for name in
      ("Loop", "Rewind", "Fast forward", "Stop", "Play", "Record")],
    ("octave", "Octave buttons", "Play leftmost key, press octave + and play again, restore octave and play again."),
    ("aftertouch", "Aftertouch (optional)", "Hold a key and vary pressure, then release."),
    ("pedal", "Sustain pedal (optional)", "With a pedal attached, press and release."),
]


def select_ports(names, query):
    exact = [n for n in names if n.casefold() == query.casefold()]
    return exact or [n for n in names if query.casefold() in n.casefold()]


def event_dict(port, event, origin):
    msg = event.message
    fields = msg.dict()
    fields.pop("time", None)
    if "channel" in fields:
        fields["channel"] += 1
    if "data" in fields:
        fields["data"] = list(fields["data"])
    return {"port": port, "ms": round((event.received_ns - origin) / 1e6, 3),
            "kind": event.kind, "message": fields}


def summarize(kind, rows, dropped=0, lowest=None):
    rows = [r for r in rows if r["kind"] not in BACKGROUND]
    held = Counter()
    notes_on = Counter()
    velocities = []
    unmatched = 0
    controls = defaultdict(list)
    bends = []
    types = Counter()
    for r in rows:
        m, k = r["message"], r["kind"]
        types[k] += 1
        if k in ("note_on", "note_off"):
            key = (r["port"], m["channel"], m["note"])
            if k == "note_on":
                notes_on[key] += 1
                held[key] += 1
                velocities.append(m["velocity"])
            elif held[key]:
                held[key] -= 1
            else:
                unmatched += 1
        elif k == "control_change":
            controls[(r["port"], m["channel"], m["control"])].append(m["value"])
        elif k == "pitchwheel":
            bends.append(m["pitch"])
    pitches = sorted({key[2] for key in notes_on})
    missing = []
    if kind == "keys":
        if lowest is None and pitches:
            lowest = pitches[0]
        if lowest is not None:
            missing = sorted(set(range(lowest, lowest + 25)) - set(pitches))
    result = {
        "events": len(rows), "types": dict(types), "distinct_notes": pitches,
        "note_on": sum(notes_on.values()), "held": sum(held.values()),
        "unmatched_off": unmatched,
        "velocity_range": [min(velocities), max(velocities)] if velocities else None,
        "missing_notes": missing,
        "cc": [{"port": p, "channel": c, "cc": num, "count": len(v),
                "min": min(v), "max": max(v), "first": v[0], "last": v[-1],
                "distinct_values": len(set(v))}
               for (p, c, num), v in sorted(controls.items())],
        "pitch_range": [min(bends), max(bends)] if bends else None,
        "pitch_final": bends[-1] if bends else None,
        "dropped": dropped,
        "status": "OBSERVED" if rows else "NOT SEEN",
    }
    if kind == "keys":
        ok = len(pitches) == 25 and not missing and pitches[-1] - pitches[0] == 24
        if ok and not result["held"] and not unmatched:
            result["status"] = "PASS"
        elif rows:
            result["status"] = "CHECK"
    elif kind == "bend":
        if bends:
            result["status"] = ("PASS" if min(bends) <= -8000 and max(bends) >= 8000
                                and abs(bends[-1]) <= 256 else "CHECK")
        else:
            result["status"] = "NOT SEEN" if not rows else "CHECK MAPPING"
    elif kind == "mod":
        mod = [v for (p, c, cc), values in controls.items() if cc == 1 for v in values]
        if mod:
            result["status"] = ("PASS" if min(mod) <= 3 and max(mod) >= 124
                                and mod[-1] <= 3 else "CHECK")
        else:
            result["status"] = "CHECK MAPPING" if rows else "NOT SEEN"
    elif kind == "octave":
        if len(pitches) == 2 and pitches[1] - pitches[0] == 12 and len(notes_on) >= 2:
            result["status"] = "PASS" if not result["held"] and not unmatched else "CHECK"
        elif rows:
            result["status"] = "CHECK"
    elif kind == "aftertouch":
        result["status"] = "OBSERVED" if types["aftertouch"] or types["polytouch"] else "NOT SEEN"
    elif kind == "pedal":
        pedal = [v for (p, c, cc), values in controls.items() if cc == 64 for v in values]
        result["status"] = ("PASS" if pedal and max(pedal) >= 64 and pedal[-1] < 64
                            else "CHECK" if pedal else "NOT SEEN")
    elif kind == "pad":
        if notes_on and (result["held"] or unmatched):
            result["status"] = "CHECK"
    if dropped:
        result["status"] = "RETRY (QUEUE DROPS)"
    return result


class Session:
    def __init__(self, names, backend):
        self.inputs = []
        self.origin = time.monotonic_ns()
        self.failures = []
        for name in names:
            midi = MidiInput(backend, capacity=8192)
            try:
                midi.open(name)
                self.inputs.append(midi)
                LOG.info("Opened %r", name)
            except MidiUnavailable as exc:
                self.failures.append(str(exc))
                LOG.error("%s", exc)
        if not self.inputs:
            raise MidiUnavailable("None of the selected MIDI ports could be opened")

    def drain(self):
        rows = [event_dict(m.port_name, e, self.origin)
                for m in self.inputs for e in m.drain()]
        return sorted(rows, key=lambda x: x["ms"])

    def dropped(self):
        return sum(m.dropped for m in self.inputs)

    def close(self):
        for m in self.inputs:
            try:
                m.close()
            except Exception as exc:
                LOG.warning("Close failed: %s", exc)


def log_rows(rows):
    for r in rows:
        LOG.info("EVENT %s", json.dumps(r, ensure_ascii=False))


def guided(session, report, lowest=None, prompt=input):
    """Press Enter after each physical action, s to skip, q to finish."""
    for kind, name, instruction in STEPS:
        log_rows(session.drain())  # Earlier or ambient events do not count.
        drops_before = session.dropped()
        LOG.info("STEP %s: %s", name, instruction)
        choice = prompt("  Do test, then Enter (s=skip, q=finish): ").strip().lower()
        # Allow a late note-off callback to arrive before analysis.
        time.sleep(0.08)
        rows = session.drain()
        log_rows(rows)
        if choice == "q":
            report["aborted"] = True
            return
        summary = ({"status": "SKIPPED"} if choice == "s" else
                   summarize(kind, rows, session.dropped() - drops_before, lowest))
        report["steps"].append({"name": name, "kind": kind, "summary": summary, "events": rows})
        LOG.info("RESULT %s: %s", name, json.dumps(summary, ensure_ascii=False))
    LOG.info("Guided checklist completed.")


def monitor(session, report, seconds):
    end = time.monotonic() + seconds
    rows = []
    LOG.info("Monitor %.1f seconds; use controls now. Ctrl+C ends early.", seconds)
    try:
        while time.monotonic() < end:
            block = session.drain()
            log_rows(block)
            rows.extend(block)
            time.sleep(.025)
    except KeyboardInterrupt:
        report["aborted"] = True
    block = session.drain()
    log_rows(block)
    rows.extend(block)
    report["steps"].append({"name": "Free monitor", "kind": "monitor",
                            "summary": summarize("monitor", rows, session.dropped()),
                            "events": rows})


def main(argv=None, backend=None, prompt=input):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List all OS MIDI inputs.")
    parser.add_argument("--port", default="AXIOM", help="Exact name or substring; opens all matches.")
    parser.add_argument("--seconds", type=float, help="Free monitor instead of guided checklist.")
    parser.add_argument("--lowest", type=int, help="Expected lowest MIDI note in the keyboard sweep, optional.")
    parser.add_argument("--log-dir", type=Path, default=ROOT / "logs")
    args = parser.parse_args(argv)
    if args.seconds is not None and not 0 < args.seconds <= 600:
        parser.error("--seconds must be 0–600, excluding zero")
    if args.lowest is not None and not 0 <= args.lowest <= 103:
        parser.error("--lowest must be 0–103")
    args.log_dir.mkdir(parents=True, exist_ok=True)
    tag = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    log_path = args.log_dir / ("controller_check-" + tag + ".log")
    json_path = log_path.with_suffix(".json")
    formatter = logging.Formatter("%(asctime)sZ %(levelname)s %(message)s", "%Y-%m-%dT%H:%M:%S")
    formatter.converter = time.gmtime
    handlers = [logging.FileHandler(log_path, encoding="utf-8"), logging.StreamHandler(sys.stdout)]
    for h in handlers:
        h.setFormatter(formatter)
        LOG.addHandler(h)
    LOG.setLevel(logging.INFO)
    LOG.propagate = False
    report = {"started_utc": datetime.now(timezone.utc).isoformat(),
              "python": platform.python_version(), "platform": platform.platform(),
              "dependencies": {}, "ports": [], "opened": [], "steps": [], "aborted": False}
    session = None
    status = 0
    try:
        for dep in ("mido", "python-rtmidi"):
            try:
                report["dependencies"][dep] = version(dep)
            except PackageNotFoundError:
                report["dependencies"][dep] = "not installed"
        LOG.info("Log: %s | Python %s | %s | %s", log_path, report["python"],
                 report["platform"], report["dependencies"])
        backend = real_backend() if backend is None else backend
        names = input_names(backend)
        report["ports"] = list(names)
        for i, name in enumerate(names, 1):
            LOG.info("INPUT %d: %s", i, name)
        if not names:
            LOG.warning("No MIDI inputs detected.")
        if args.list:
            return 0
        selected = select_ports(names, args.port)
        if not selected:
            raise MidiUnavailable("No matching input. Use --list and --port with the displayed name.")
        session = Session(selected, backend)
        report["opened"] = [m.port_name for m in session.inputs]
        report["open_failures"] = session.failures
        if args.seconds is not None:
            monitor(session, report, args.seconds)
        else:
            guided(session, report, args.lowest, prompt)
        LOG.info("SUMMARY %s", {s["name"]: s["summary"]["status"] for s in report["steps"]})
        if not any(s["summary"].get("events") for s in report["steps"]):
            LOG.warning("No MIDI activity verified. Check cable, port and controller settings.")
            status = 1
        elif session.dropped():
            status = 1
    except (KeyboardInterrupt, EOFError):
        report["aborted"] = True
        LOG.warning("Test stopped.")
        status = 130
    except MidiUnavailable as exc:
        report["error"] = str(exc)
        LOG.error("%s", exc)
        status = 2
    finally:
        if session:
            report["dropped"] = session.dropped()
            log_rows(session.drain())
            session.close()
        report["exit"] = status
        json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        LOG.info("Report: %s | exit=%d", json_path, status)
        for h in handlers:
            LOG.removeHandler(h)
            h.close()
    return status


if __name__ == "__main__":
    sys.exit(main())
