"""Local WAV comparison and editable draft import, with one audio transport."""
from array import array
from dataclasses import dataclass
from pathlib import Path
from queue import Empty, Queue
import sys
from subprocess import TimeoutExpired
from threading import Thread
import tkinter as tk
from tkinter import filedialog, ttk
from typing import Optional, Tuple

from audio import SAMPLE_RATE, render
from project import pitch_name
from wav_analysis import NoteAnalysis, analyze_pcm, read_pcm
from wav_fit import InstrumentFit, compare_rendered, fit_note, TAIL_MODES


@dataclass
class Comparison:
    analysis: NoteAnalysis
    source_pcm: bytes
    fit: Optional[InstrumentFit] = None
    fit_error: str = ""
    psg_pcm: bytes = b""
    measured: Tuple[float, ...] = ()
    error: Optional[float] = None
    render_error: str = ""


def prepare_comparison(path, reference, tail, smooth):
    """Bounded worker operation, independent of Tk and the sound device."""
    recording = read_pcm(path)
    analysis = analyze_pcm(recording, reference)
    # Trim to the actual audible span, downmix as in the analysis, retain
    # recording gain. This is a local audition, never an exported asset.
    samples = array("h", (max(-32768, min(32767, round(v * 32768)))
                          for v in recording.mono[analysis.onset_sample:analysis.end_sample]))
    if sys.byteorder != "little":
        samples.byteswap()
    result = Comparison(analysis, samples.tobytes())
    try:
        result.fit = fit_note(analysis, tail=tail, smooth=smooth)
    except ValueError as exc:
        result.fit_error = str(exc)
        return result
    try:
        result.psg_pcm = render(result.fit.timeline(), 1)
        result.measured, result.error = compare_rendered(result.fit, result.psg_pcm)
    except (OSError, ValueError, RuntimeError, TimeoutExpired) as exc:
        result.psg_pcm = b""
        result.render_error = str(exc)
    return result


def _worker(queue, path, reference, tail, smooth):
    # No Tk objects or bound window methods in this thread. A closed
    # dialog drops its queue; any bounded operation can finish privately.
    try:
        queue.put((prepare_comparison(path, reference, tail, smooth), ""))
    except Exception as exc:
        queue.put((None, str(exc)))


class WavImportDialog:
    def __init__(self, parent, apply, transport, stop_audio):
        self.parent, self.apply_callback = parent, apply
        self.transport, self.stop_audio = transport, stop_audio
        self.path = None
        self.result = None
        self.pending = None
        self.job = None
        self.closed = False
        self.window = tk.Toplevel(parent)
        self.window.title("Fit WAV to PSG instrument")
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        self.window.bind("<Escape>", lambda _: self.cancel())
        self.window.grab_set()
        pane = ttk.Frame(self.window, padding=10)
        pane.pack(fill="both", expand=True)
        ttk.Label(pane, text="One isolated note → one editable PSG tone. Not a sampled piano.").pack(anchor="w")
        row = ttk.Frame(pane); row.pack(fill="x", pady=5)
        self.open_button = ttk.Button(row, text="Open WAV…", command=self.open_file)
        self.open_button.pack(side="left")
        self.file_label = tk.StringVar(value="Choose a local note recording")
        ttk.Label(row, textvariable=self.file_label, wraplength=480).pack(side="left", padx=8)
        row = ttk.Frame(pane); row.pack(fill="x")
        ttk.Label(row, text="Reference MIDI (blank = auto)").pack(side="left")
        self.reference = tk.StringVar()
        self.reference_box = ttk.Entry(row, textvariable=self.reference, width=5)
        self.reference_box.pack(side="left", padx=4)
        ttk.Label(row, text="Tail").pack(side="left", padx=(7, 2))
        self.tail = tk.StringVar(value="auto")
        self.tail_box = ttk.Combobox(row, textvariable=self.tail, state="readonly",
                                    values=TAIL_MODES, width=7)
        self.tail_box.pack(side="left")
        self.smooth = tk.BooleanVar(value=True)
        self.smooth_box = ttk.Checkbutton(row, text="Smooth", variable=self.smooth)
        self.smooth_box.pack(side="left", padx=5)
        self.fit_button = ttk.Button(row, text="Refit", command=self.analyze)
        self.fit_button.pack(side="left")
        self.info = tk.StringVar(value="16/24-bit PCM WAV · mono/stereo · up to 15 seconds")
        ttk.Label(pane, textvariable=self.info, wraplength=680).pack(anchor="w", pady=5)
        self.canvas = tk.Canvas(pane, width=680, height=235, background="#20242c",
                                highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _: self.draw())
        row = ttk.Frame(pane); row.pack(fill="x", pady=(3, 0))
        ttk.Label(row, text="Blue: source RMS", foreground="#2879b9").pack(side="left")
        ttk.Label(row, text="Green: rendered PSG RMS", foreground="#257d53").pack(side="left", padx=12)
        ttk.Label(row, text="Relative level, not timbre similarity").pack(side="right")
        self.status = tk.StringVar(value="The original recording stays local.")
        # Fixed-height scrolled warnings leave controls visible on small PCs.
        details_row = ttk.Frame(pane); details_row.pack(fill="x", pady=5)
        self.details = tk.Text(details_row, height=4, width=73, wrap="word",
                               state="disabled", relief="flat")
        self.details.pack(side="left", fill="x", expand=True)
        scroll = ttk.Scrollbar(details_row, orient="vertical", command=self.details.yview)
        scroll.pack(side="right", fill="y")
        self.details.configure(yscrollcommand=scroll.set)
        ttk.Label(pane, textvariable=self.status, wraplength=680).pack(anchor="w")
        row = ttk.Frame(pane); row.pack(fill="x", pady=5)
        self.source_button = ttk.Button(row, text="Hear source", command=lambda: self.hear("source"))
        self.source_button.pack(side="left")
        self.psg_button = ttk.Button(row, text="Hear PSG", command=lambda: self.hear("psg"))
        self.psg_button.pack(side="left", padx=4)
        ttk.Button(row, text="Stop", command=self.stop_audio).pack(side="left")
        ttk.Button(row, text="Cancel", command=self.cancel).pack(side="right")
        self.use_button = ttk.Button(row, text="Use draft", command=self.use)
        self.use_button.pack(side="right", padx=4)
        self.refresh_controls()
        self.draw()
        for var in (self.reference, self.tail, self.smooth):
            var.trace_add("write", self.options_changed)
        self.window.bind("<Destroy>", self.destroyed, add="+")

    def options_changed(self, *_):
        if self.closed or self.pending is not None or self.result is None:
            return
        try:
            self.stop_audio()
            message = "Refit to apply the selected options."
        except Exception as exc:
            message = str(exc)
        self.result = None
        self.info.set("Options changed; no current fit")
        self.status.set(message)
        self.set_details(())
        self.refresh_controls(); self.draw()

    def refresh_controls(self):
        busy = self.pending is not None
        self.open_button.configure(state="disabled" if busy else "normal")
        self.reference_box.configure(state="disabled" if busy else "normal")
        self.tail_box.configure(state="disabled" if busy else "readonly")
        self.smooth_box.configure(state="disabled" if busy else "normal")
        self.fit_button.configure(state="normal" if self.path and not busy else "disabled")
        for button, available in ((self.source_button, self.result and self.result.source_pcm),
                                  (self.psg_button, self.result and self.result.psg_pcm),
                                  (self.use_button, self.result and self.result.fit)):
            button.configure(state="normal" if not busy and available else "disabled")

    def open_file(self):
        path = filedialog.askopenfilename(parent=self.window, title="Open local isolated note",
                                          filetypes=[("PCM WAV", "*.wav")])
        if path:
            self.open_path(path)

    def open_path(self, path):
        if self.pending is not None:
            return
        self.path = Path(path)
        # Re-evaluate the reference for each new file.
        self.reference.set("")
        self.file_label.set(self.path.name)
        self.analyze()

    def set_details(self, messages):
        self.details.configure(state="normal")
        self.details.delete("1.0", "end")
        self.details.insert("1.0", "\n".join(messages))
        self.details.configure(state="disabled")

    def analyze(self):
        if self.pending is not None or not self.path:
            return
        try:
            self.stop_audio()
            ref = self.reference.get().strip()
            reference = int(ref) if ref else None
            if reference is not None and not 21 <= reference <= 108:
                raise ValueError("Reference must be MIDI 21–108 (C4 = 60), or blank.")
        except Exception as exc:
            self.result = None
            self.status.set(str(exc))
            self.info.set("No current fit")
            self.set_details(())
            self.refresh_controls(); self.draw()
            return
        self.result = None
        self.pending = Queue(maxsize=1)
        self.status.set("Analyzing and rendering…")
        self.info.set("Reading isolated note")
        self.set_details(())
        self.refresh_controls(); self.draw()
        Thread(target=_worker, args=(self.pending, self.path, reference, self.tail.get(),
                                    self.smooth.get()), daemon=True).start()
        self.job = self.window.after(30, self.poll)

    def poll(self):
        self.job = None
        if self.closed or self.pending is None:
            return
        try:
            result, error = self.pending.get_nowait()
        except Empty:
            self.job = self.window.after(30, self.poll)
            return
        self.pending = None
        self.result = result
        if result is None:
            self.status.set(error)
            self.info.set("No current fit")
        else:
            a = result.analysis
            pitch = ("{:.2f} Hz{}".format(a.pitch.hz, "" if a.pitch.reliable else " (uncertain)")
                     if a.pitch.hz is not None else "unknown pitch")
            self.info.set("Source: {:.2f} s · {} · onset {:.2f} s".format(
                a.duration_seconds, pitch, a.onset_sample / a.sample_rate))
            if result.fit:
                f = result.fit
                m = f.metrics
                self.info.set(self.info.get() + "\nPSG: {} · {:.2f} s · {:.2f} Hz · {}. {}".format(
                    pitch_name(f.preset.pitch), m.curve_ticks / 50, m.psg_hz,
                    "silent tail" if m.tail_volume == 0 else "held tail",
                    "Envelope MAE {:.3f}".format(result.error) if result.error is not None
                    else "Native preview unavailable"))
                self.set_details(f.warnings + ((result.render_error,) if result.render_error else ()))
                self.status.set("Hear both, then Use draft to edit or play on MIDI.")
            else:
                self.set_details(a.warnings)
                self.status.set(result.fit_error + " Set reference and Refit when appropriate.")
        self.refresh_controls(); self.draw()

    def draw(self):
        c = self.canvas
        c.delete("all")
        x0, y0 = 38, 12
        x1, y1 = max(x0 + 1, c.winfo_width() - 12), max(y0 + 1, c.winfo_height() - 25)
        for level in (0, .25, .5, .75, 1):
            y = y1 - level * (y1 - y0)
            c.create_line(x0, y, x1, y, fill="#424957")
            c.create_text(x0 - 4, y, anchor="e", text=str(level), fill="#e1e6ef")
        if not self.result:
            return
        if self.result.fit:
            source = self.result.fit.source_levels
            other = self.result.measured
        else:
            a = self.result.analysis
            source = tuple(f.rms / a.peak_rms for f in a.frames)
            other = ()
        def plot(values, color):
            points = []
            for i, v in enumerate(values):
                x = x0 + i * (x1 - x0) / max(1, len(source) - 1)
                points.extend((x, y1 - v * (y1 - y0)))
            if len(points) >= 4:
                c.create_line(*points, fill=color, width=2)
        plot(source, "#7cbfff"); plot(other, "#6ed5bf")
        c.create_text(x0, y1 + 12, anchor="w", text="0 s", fill="#e1e6ef")
        c.create_text(x1, y1 + 12, anchor="e", text=f"{len(source)/50:.2f} s", fill="#e1e6ef")

    def hear(self, source):
        if self.pending is not None or not self.result:
            return
        try:
            self.stop_audio()
            if source == "source":
                self.transport.start_pcm(self.result.source_pcm, self.result.analysis.sample_rate)
            elif source == "psg":
                self.transport.start_pcm(self.result.psg_pcm, SAMPLE_RATE)
            else:
                return
            self.status.set("Playing " + ("source note" if source == "source" else "one-channel PSG approximation"))
        except Exception as exc:
            self.status.set(str(exc))

    def use(self):
        if self.pending is not None or not self.result or not self.result.fit:
            return
        try:
            self.stop_audio()
            self.apply_callback(self.result.fit.preset)
        except Exception as exc:
            self.status.set(str(exc))
            return
        self.cancel()

    def destroyed(self, event):
        if event.widget is self.window and not self.closed:
            self.closed = True
            if self.job is not None:
                self.window.after_cancel(self.job)
            self.pending = None; self.result = None; self.path = None
            self.transport.stop()

    def cancel(self):
        if self.closed:
            return
        self.closed = True
        if self.job is not None:
            self.window.after_cancel(self.job)
        self.pending = None; self.result = None; self.path = None
        try:
            self.stop_audio()
        finally:
            self.window.destroy()
            if self.parent.winfo_exists():
                self.parent.grab_set()
