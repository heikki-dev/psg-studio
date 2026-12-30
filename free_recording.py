"""Small main-window transport for free three-voice MIDI takes.

The audio worker owns the clock, the Tk thread owns the UI and project.
Captured samples are immutable after Stop; preparation is non-destructive.
"""
import logging
from time import monotonic
import tkinter as tk
from tkinter import ttk, messagebox

from free_take import FreeTake
from live_audio import LiveMonitor
from midi_input import MidiInput
from midi_controls import map_velocity
from timing import parse_decimal
from timeline import compile_project
from project import STEPS

LOG = logging.getLogger(__name__)


class FreeRecording:
    def __init__(self, app, parent, midi_factory=MidiInput, monitor_factory=LiveMonitor):
        self.app = app
        self.midi_factory, self.monitor_factory = midi_factory, monitor_factory
        self.midi = self.monitor = self.take = None
        self.recording = False
        self.prepared = None
        self.preview_grid = ()
        self.preview_dirty = False
        self.job = None
        self.next_check = 0
        self.port = tk.StringVar(value=app.last_midi_port)
        self.channel = tk.StringVar(value=str(app.last_midi_channel))
        self.velocity = tk.StringVar(value="Linear")
        self.info = tk.StringVar(value="Select an instrument, then Record free.")
        self.frame = ttk.Frame(parent)
        row = ttk.Frame(self.frame)
        row.pack(fill="x")
        ttk.Label(row, text="MIDI").pack(side="left")
        self.ports = ttk.Combobox(row, textvariable=self.port, state="readonly", width=23)
        self.ports.pack(side="left", padx=3)
        self.scan_button = ttk.Button(row, text="Scan", command=self.safe(self.scan))
        self.scan_button.pack(side="left")
        ttk.Label(row, text="Ch").pack(side="left", padx=(5, 1))
        self.channel_box = ttk.Combobox(row, textvariable=self.channel, state="readonly",
                                        values=tuple(range(1, 17)), width=3)
        self.channel_box.pack(side="left")
        self.velocity_box = ttk.Combobox(row, textvariable=self.velocity, state="readonly",
                                        values=("Linear", "3 levels", "Fixed"), width=8)
        self.velocity_box.pack(side="left", padx=3)
        self.record_button = ttk.Button(row, text="Record free", command=self.safe(self.start))
        self.record_button.pack(side="left", padx=3)
        self.stop_button = ttk.Button(row, text="Stop", command=self.safe(self.stop))
        self.stop_button.pack(side="left")
        ttk.Label(self.frame, textvariable=self.info, wraplength=810).pack(anchor="w")
        self.prepare_row = ttk.Frame(self.frame)
        self.bpm = tk.StringVar()
        self.quantum = tk.StringVar(value="1/16")
        self.first = tk.StringVar()
        self.last = tk.StringVar()
        self.bars = tk.StringVar(value="Auto")
        self.loop_first = tk.StringVar(value="1")
        self.loop_last = tk.StringVar(value="Auto")
        for label, var, width in (("BPM", self.bpm, 6), ("Grid", self.quantum, 5),
                                  ("Trim ticks", self.first, 6), ("–", self.last, 6),
                                  ("Bars", self.bars, 5), ("Loop", self.loop_first, 4),
                                  ("–", self.loop_last, 5)):
            ttk.Label(self.prepare_row, text=label).pack(side="left", padx=(4, 1))
            if var is self.quantum:
                ttk.Combobox(self.prepare_row, textvariable=var, state="readonly",
                             values=("1/16", "1/8", "1/4"), width=width).pack(side="left")
            else:
                ttk.Entry(self.prepare_row, textvariable=var, width=width).pack(side="left")
        self.actions = ttk.Frame(self.frame)
        self.preview_button = ttk.Button(self.actions, text="Preview loop", command=self.safe(self.preview))
        self.apply_button = ttk.Button(self.actions, text="Apply take", command=self.safe(self.apply))
        self.discard_button = ttk.Button(self.actions, text="Discard take", command=self.safe(self.discard))
        self.retry_button = ttk.Button(self.actions, text="Discard & retry", command=self.safe(self.retry))
        for button in (self.preview_button, self.apply_button, self.discard_button, self.retry_button):
            button.pack(side="left", padx=3)
        self.traces = [(var,var.trace_add("write",self.settings_changed)) for var in
                       (self.bpm,self.quantum,self.first,self.last,self.bars,self.loop_first,self.loop_last)]
        self.update_controls()

    def settings_changed(self,*_):
        if self.prepared is not None and not self.recording:
            self.app.stop()
            self.preview_dirty = True
            self.app.detail.set("Previous proposal | settings changed; Preview loop to refresh")
            self.info.set("Settings changed. Preview loop to check, or Apply take.")

    @property
    def locked(self):
        return self.take is not None

    def safe(self, fn):
        def run():
            try:
                fn()
            except Exception as exc:
                LOG.warning("Free recording: %s", exc)
                self.info.set(str(exc))
        return run

    def show(self, visible):
        if visible:
            if not self.frame.winfo_manager():
                self.frame.pack(fill="x")
        else:
            self.frame.pack_forget()
            if not self.locked:
                self.disconnect()

    def update_controls(self):
        pending = self.locked and not self.recording
        self.record_button.configure(state="disabled" if self.locked else "normal")
        self.stop_button.configure(state="normal" if self.locked else "disabled")
        for widget in (self.ports, self.channel_box, self.velocity_box):
            widget.configure(state="disabled" if self.locked else "readonly")
        self.scan_button.configure(state="disabled" if self.locked else "normal")
        if pending:
            self.prepare_row.pack(fill="x", pady=(2, 0))
            self.actions.pack(fill="x")
            for button in (self.preview_button, self.apply_button):
                button.configure(state="normal" if self.take.complete else "disabled")
        else:
            self.prepare_row.pack_forget()
            self.actions.pack_forget()

    def scan(self):
        if self.midi is None:
            self.midi = self.midi_factory()
        names = self.midi.names()
        self.ports.configure(values=names)
        if self.port.get() not in names:
            self.port.set(names[0] if names else "")
        self.info.set(f"{len(names)} MIDI input(s) found." if names else "No MIDI input found. Connect keyboard and Scan.")
        return names

    def disconnect(self):
        if self.midi:
            self.midi.close()

    def start(self):
        if self.locked:
            return
        a = self.app
        if not a.combined_piano():
            raise ValueError("Select Piano mode.")
        if a.audition:
            a.audition.close()
            if a.audition:
                raise ValueError("Close MIDI audition first.")
        if not self.scan():
            return
        channel = int(self.channel.get())
        if not 1 <= channel <= 16:
            raise ValueError("Choose a MIDI channel 1–16")
        instrument = a.instrument.get()
        take = FreeTake(a.project, instrument)
        limit = int(a.volume.get())
        if not 1 <= limit <= 15:
            raise ValueError("Set instrument volume to 1–15")
        a.last_midi_port, a.last_midi_channel = self.port.get(), channel
        self.capture_channel = channel
        self.capture_velocity = self.velocity.get()
        a.stop()
        a.note_drag = a.note_move = a.drag = None
        monitor = self.monitor_factory()
        monitor.configure(0, a.project.instruments[instrument], limit, voices=3)
        self.midi.open(self.port.get())
        self.midi.drain()
        self.prepared = None
        self.preview_dirty = False
        self.monitor, self.take = monitor, take
        self.recording = True
        self.next_check = monotonic() + 1
        self.update_controls()
        self.info.set("Recording… play up to three notes, then Stop.")
        LOG.info("Free MIDI record: port=%s channel=%s instrument=%s velocity=%s",
                 self.port.get(), channel, instrument, self.capture_velocity)
        try:
            monitor.start(None, take)
        except Exception:
            self.recording = False
            self.take = None
            self.monitor = None
            self.update_controls()
            self.disconnect()
            raise
        self.job = a.root.after(5, self.poll)

    def handle_event(self, event):
        message = event.message
        if getattr(message, "channel", -1) != self.capture_channel - 1:
            return
        if event.kind == "note_on":
            v = self.capture_velocity
            velocity = map_velocity(message.velocity, v == "Fixed", "Linear" if v == "Fixed" else v)
            self.monitor.note_on(message.note, velocity, received_ns=event.received_ns)
        elif event.kind == "note_off":
            self.monitor.note_off(message.note)
        elif event.kind == "control_change":
            if message.control == 64:
                self.monitor.sustain(message.value >= 64)
            elif message.control in (120, 121, 123):
                self.monitor.panic()

    def poll(self):
        self.job = None
        if not self.recording:
            return
        try:
            if self.midi.dropped:
                raise RuntimeError("MIDI queue overflow; retry recording")
            if monotonic() >= self.next_check:
                self.next_check = monotonic() + 1
                if self.midi.port_name not in self.midi.names():
                    raise RuntimeError("MIDI device removed; reconnect and retry")
            for event in self.midi.drain():
                self.handle_event(event)
            if self.midi.dropped:
                raise RuntimeError("MIDI queue overflow; retry recording")
            ticks, _, _ = self.monitor.playback_state()
            if not self.monitor.running:
                self.stop()
                return
            self.info.set(f"Recording {ticks/50:.1f} s | {self.monitor.sounding_count()}/3 notes"
                          f" | extra keys rejected: {self.take.overflows}")
        except Exception as exc:
            self.take.failure = str(exc)
            self.safe(self.stop)()
            self.disconnect()
            return
        self.job = self.app.root.after(5, self.poll)

    def stop(self):
        if not self.recording:
            self.app.stop()
            return
        if self.job is not None:
            self.app.root.after_cancel(self.job)
            self.job = None
        # Join before freezing captured frames. No new take before a successful join.
        try:
            self.monitor.stop()
        except Exception as exc:
            self.take.failure = str(exc)
            self.info.set(str(exc))
            return
        self.recording = False
        if self.midi.dropped:
            self.take.failure = "MIDI queue overflow; retry recording"
        if self.monitor.error:
            self.take.failure = self.monitor.error
        self.take.finish()
        self.disconnect()
        self.bpm.set(str(self.app.project.bpm))
        self.bars.set("Auto")
        self.loop_first.set("1")
        self.loop_last.set("Auto")
        self.first.set("0")
        self.last.set(str(len(self.take.samples)))
        self.update_controls()
        if self.take.failure:
            self.info.set(self.take.failure + " — discard take and retry.")
            return
        try:
            lanes = self.take.spans()
            self.first.set(str(min(n[0] for lane in lanes for n in lane)))
            self.last.set(str(max(n[1] for lane in lanes for n in lane)))
            prepared = self.prepare()
            self.show_proposal(prepared)
            self.describe(prepared)
        except ValueError as exc:
            self.info.set(str(exc))
        LOG.info("Free MIDI Stop: %s ticks, extra keys=%s", len(self.take.samples), self.take.overflows)

    def prepare(self):
        if not self.locked or self.recording:
            raise ValueError("Stop recording first")
        return self.take.prepare(self.app.project,
            bpm=parse_decimal(self.bpm.get(), 30, 240, "BPM"),
            quantum={"1/16": 1, "1/8": 2, "1/4": 4}[self.quantum.get()],
            start_tick=int(self.first.get()), end_tick=int(self.last.get()),
            bars=None if self.bars.get().strip().lower() in ("auto", "") else int(self.bars.get()),
            loop_start=int(self.loop_first.get())-1,
            loop_end=None if self.loop_last.get().strip().lower() in ("auto", "") else int(self.loop_last.get()))

    def describe(self, prepared, prefix="Take"):
        p = prepared.project
        g=p.grid()
        seconds=(g[p.loop_end*STEPS]-g[p.loop_start*STEPS])/50
        self.info.set(f"{prefix}: {prepared.note_count} notes | {p.bars} bars"
                      f" ({prepared.suggested_bars} suggested) | loop {seconds:.2f} s | raw {len(self.take.samples)/50:.2f} s"
                      + (" | " + "; ".join(prepared.warnings) if prepared.warnings else ""))

    def show_proposal(self, prepared):
        self.prepared = prepared
        self.preview_grid = prepared.project.grid()
        self.preview_dirty = False
        self.app.show_free_take(prepared)

    def preview(self):
        prepared = self.prepare()
        timeline = compile_project(prepared.project)
        self.app.stop()
        self.app.preview_origin_bar = None
        self.show_proposal(prepared)
        self.app.transport.start(timeline, True)
        self.describe(prepared, "Previewing loop")

    def apply(self):
        prepared = self.prepare()
        a = self.app
        if a.project.clips and not messagebox.askyesno("Replace arrangement?",
                "Apply this take as the new arrangement? Undo restores the previous score.", parent=a.root):
            return
        a.stop()
        # The only edit; one undo restores the exact former project.
        a.snapshot()
        a.project = prepared.project
        a.clip = a.note = None
        a.position = 0
        self.take = self.monitor = self.prepared = None
        self.preview_dirty = False
        self.update_controls()
        a.sync_settings()
        a.refresh()
        a.reveal_piano_note(center=True)
        self.info.set("Take applied. Edit the notes, Save, or Undo.")

    def discard(self):
        if self.recording:
            raise ValueError("Stop recording first")
        self.app.stop()
        self.take = self.monitor = self.prepared = None
        self.preview_dirty = False
        self.update_controls()
        self.app.refresh()
        self.app.reveal_piano_note()
        self.info.set("Take discarded. Ready to record again.")

    def retry(self):
        self.discard()
        self.start()

    def shutdown(self):
        # Remove bound Tk callbacks on the UI thread; otherwise the
        # interpreter/worker GC may retire a stale variable later.
        for var,token in self.traces:
            try: var.trace_remove("write",token)
            except tk.TclError: pass
        self.traces.clear()
        if self.job is not None:
            self.app.root.after_cancel(self.job)
            self.job = None
        try:
            if self.monitor:
                self.monitor.stop()
        finally:
            self.recording = False
            self.disconnect()
