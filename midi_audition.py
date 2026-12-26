"""Small instrument audition panel: MIDI input is not a recording mode."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from time import monotonic

from live_audio import LiveBacking, LiveMonitor
from midi_input import MidiInput
from project import pitch_name, validate_instrument

LOG = logging.getLogger("psg_studio.midi")


def setup_log():
    if LOG.handlers:
        return
    try:
        folder = Path(__file__).parent / "logs"
        folder.mkdir(exist_ok=True)
        handler = RotatingFileHandler(folder/"midi_audition.log", maxBytes=256*1024,
                                      backupCount=2, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        LOG.addHandler(handler)
        LOG.setLevel(logging.INFO)
    except OSError:
        # Audio and MIDI remain usable in read-only installations.
        LOG.addHandler(logging.NullHandler())


class MidiAudition:
    def __init__(self, app, midi_factory=MidiInput, monitor_factory=LiveMonitor):
        setup_log()
        self.app = app
        self.window = tk.Toplevel(app.root)
        self.window.title("PSG instrument audition")
        self.window.transient(app.root)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.grab_set()
        self.midi_factory = midi_factory
        self.midi = None
        self.monitor = monitor_factory()
        self.closed = False
        self.after_id = None
        self.last_poll = 0.0
        self.last_dropped = 0
        self.last_error = None
        self.last_channel = 1

        self.port = tk.StringVar()
        self.midi_channel = tk.IntVar(value=1)
        self.channel = tk.StringVar(value="ABC"[app.channel])
        selected=app.instrument.get()
        if selected not in app.project.instruments:
            selected=next(iter(app.project.instruments))
        self.preset = tk.StringVar(value=selected)
        self.tone = tk.BooleanVar()
        self.noise = tk.BooleanVar()
        self.fields = {key:tk.IntVar() for key in ("noise_period", "decay", "sustain")}
        self.limit = tk.IntVar(value=15)
        self.fixed_velocity = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Monitor off. No notes will be recorded.")
        self.activity = tk.StringVar(value="MIDI disconnected")
        self.scope = tk.StringVar(value="Solo")
        self.progress = tk.StringVar(value="")
        pane = ttk.Frame(self.window, padding=12)
        pane.pack(fill="both", expand=True)
        ttk.Label(pane, text="Play your keyboard through one real PSG voice.",
                  font=("TkDefaultFont", 10, "bold")).grid(row=0,column=0,columnspan=3,sticky="w")
        ttk.Label(pane,text="USB MIDI input").grid(row=1,column=0,sticky="w",pady=(8,0))
        self.ports = ttk.Combobox(pane,textvariable=self.port,state="readonly",width=28)
        self.ports.grid(row=1,column=1,sticky="ew",pady=(8,0))
        ttk.Button(pane,text="Refresh",command=self.refresh_ports).grid(row=1,column=2,padx=3,pady=(8,0))
        self.connect_button = ttk.Button(pane,text="Connect MIDI",command=self.toggle_midi)
        self.connect_button.grid(row=2,column=1,sticky="w",pady=4)
        ttk.Label(pane,text="MIDI channel").grid(row=3,column=0,sticky="w")
        ttk.Spinbox(pane,from_=1,to=16,textvariable=self.midi_channel,width=5).grid(row=3,column=1,sticky="w")
        ttk.Separator(pane).grid(row=4,column=0,columnspan=3,sticky="ew",pady=8)
        ttk.Label(pane,text="PSG channel").grid(row=5,column=0,sticky="w")
        self.channel_box = ttk.Combobox(pane,textvariable=self.channel,values=("A","B","C"),
                     state="readonly",width=5)
        self.channel_box.grid(row=5,column=1,sticky="w")
        ttk.Label(pane,text="Instrument").grid(row=6,column=0,sticky="w")
        presets = ttk.Combobox(pane,textvariable=self.preset,
                               values=tuple(app.project.instruments),state="readonly",width=18)
        presets.grid(row=6,column=1,sticky="w")
        presets.bind("<<ComboboxSelected>>",lambda _:self.select_preset())
        switches = ttk.Frame(pane)
        switches.grid(row=7,column=1,sticky="w")
        ttk.Checkbutton(switches,text="Tone",variable=self.tone).pack(side="left")
        ttk.Checkbutton(switches,text="Noise",variable=self.noise).pack(side="left")
        for row,(label,key,low,high) in enumerate((
                ("Noise period","noise_period",1,31),("Decay / tick","decay",0,15),
                ("Sustain volume","sustain",0,15),("Volume limit","limit",0,15)),8):
            ttk.Label(pane,text=label).grid(row=row,column=0,sticky="w")
            v = self.limit if key=="limit" else self.fields[key]
            ttk.Spinbox(pane,from_=low,to=high,textvariable=v,width=5).grid(row=row,column=1,sticky="w")
        ttk.Checkbutton(pane,text="Fixed velocity (ignore key strength)",
                        variable=self.fixed_velocity).grid(row=12,column=0,columnspan=3,sticky="w",pady=4)
        ttk.Label(pane,text="Draft sound changes apply on the next key. Save explicitly to keep.",
                  wraplength=420).grid(row=13,column=0,columnspan=3,sticky="w")
        backing = ttk.Frame(pane)
        backing.grid(row=14,column=0,columnspan=3,sticky="ew",pady=(5,0))
        ttk.Label(backing,text="Backing:").pack(side="left")
        scopes = ("Solo", "Selected clip", "Song loop") if app.clip else ("Solo", "Song loop")
        self.scope_box = ttk.Combobox(backing,textvariable=self.scope,values=scopes,
                                     state="readonly",width=16)
        self.scope_box.pack(side="left",padx=5)
        ttk.Label(backing,text="Other two PSG channels").pack(side="left")
        row = ttk.Frame(pane)
        row.grid(row=15,column=0,columnspan=3,sticky="ew",pady=8)
        self.monitor_button = ttk.Button(row,text="Start monitor",command=self.toggle_monitor)
        self.monitor_button.pack(side="left",padx=2)
        self.test_key = ttk.Button(row,text="Hold C4")
        self.test_key.pack(side="left",padx=2)
        self.test_key.bind("<ButtonPress-1>",lambda _:self.test_on())
        self.test_key.bind("<ButtonRelease-1>",lambda _:self.monitor.note_off(60))
        self.test_key.bind("<Leave>",lambda _:self.monitor.note_off(60))
        ttk.Button(row,text="All notes off",command=self.monitor.panic).pack(side="left",padx=2)
        ttk.Button(pane,text="Save instrument",command=self.save_instrument).grid(row=16,column=0,sticky="w")
        ttk.Button(pane,text="Close",command=self.close).grid(row=16,column=2,sticky="e")
        ttk.Label(pane,textvariable=self.activity).grid(row=17,column=0,columnspan=3,sticky="w",pady=(8,0))
        ttk.Label(pane,textvariable=self.status,wraplength=430).grid(row=18,column=0,columnspan=3,sticky="w")
        ttk.Label(pane,textvariable=self.progress,wraplength=430).grid(row=19,column=0,columnspan=3,sticky="w")
        pane.columnconfigure(1,weight=1)
        self.select_preset()
        self.refresh_ports()
        self.after_id = self.window.after(10,self.poll)

    def report(self, text):
        self.status.set(text)
        LOG.info("%s",text)

    def settings(self):
        inst = validate_instrument({"tone":self.tone.get(),"noise":self.noise.get(),
                                    **{k:v.get() for k,v in self.fields.items()}})
        return "ABC".index(self.channel.get()), inst, self.limit.get()

    def select_preset(self):
        inst = self.app.project.instruments[self.preset.get()]
        self.tone.set(inst["tone"])
        self.noise.set(inst["noise"])
        for key,value in self.fields.items():
            value.set(inst[key])

    def configure(self):
        self.monitor.configure(*self.settings())

    def refresh_ports(self):
        try:
            if self.midi is None:
                self.midi = self.midi_factory()
            names = self.midi.names()
            self.ports.configure(values=names)
            if self.port.get() not in names:
                self.port.set(next(iter(names),""))
            if not names:
                self.activity.set("No MIDI device. Mouse audition still available.")
            return names
        except Exception as exc:
            self.disconnect()
            self.report(str(exc))
            self.midi = None
            self.ports.configure(values=())
            return ()

    def disconnect(self):
        self.monitor.panic()
        if self.midi is not None:
            try:
                self.midi.close()
            except Exception as exc:
                LOG.warning("MIDI close failed: %s",exc)
        self.connect_button.configure(text="Connect MIDI")
        self.activity.set("MIDI disconnected")

    def toggle_midi(self):
        if self.midi is not None and self.midi.connected:
            self.disconnect()
            return
        try:
            if self.midi is None:
                self.refresh_ports()
            if self.midi is None or not self.port.get():
                raise ValueError("Select an available MIDI input; refresh after connecting USB")
            self.monitor.panic()
            self.midi.open(self.port.get())
            self.last_dropped = 0
            self.connect_button.configure(text="Disconnect")
            self.activity.set("Connected: "+self.port.get())
            self.report("Connected. Start monitor to hear PSG sounds; recording is off.")
        except Exception as exc:
            self.report(str(exc))

    def backing(self):
        scope = self.scope.get()
        if scope == "Solo":
            return None
        project = self.app.project
        if scope == "Selected clip" and self.app.clip:
            start = self.app.clip.bar
            end = start + self.app.clip.bars
        elif scope == "Song loop":
            start, end = project.loop_start, project.loop_end
        else:
            raise ValueError("Select a clip first")
        return LiveBacking(project, "ABC".index(self.channel.get()), start, end)

    def monitor_controls(self, running):
        self.monitor_button.configure(text="Stop monitor" if running else "Start monitor")
        self.channel_box.configure(state="disabled" if running else "readonly")
        self.scope_box.configure(state="disabled" if running else "readonly")
        if not running:
            self.progress.set("")

    def toggle_monitor(self):
        try:
            if self.monitor.running:
                self.monitor.stop()
                self.monitor_controls(False)
                self.report("Monitor off. No notes recorded.")
            else:
                self.configure()
                backing = self.backing()
                self.monitor.start(backing)
                self.last_error = None
                self.monitor_controls(True)
                self.report("Monitoring PSG "+self.channel.get()+"; recording is off."+
                            (" Backing plays on other two channels." if backing else ""))
        except Exception as exc:
            self.report(str(exc))

    def test_on(self):
        try:
            if not self.monitor.running:
                self.toggle_monitor()
            if self.monitor.running:
                self.configure()
                self.monitor.note_on(60,127)
        except Exception as exc:
            self.report(str(exc))

    def save_instrument(self):
        try:
            _, inst, _ = self.settings()
            if inst==self.app.project.instruments[self.preset.get()]:
                self.report("Instrument unchanged.")
                return
            # The backing is an immutable compiled snapshot. Restart after edits.
            if self.monitor.running and self.monitor.backing is not None:
                self.monitor.stop()
                self.monitor_controls(False)
            self.app.snapshot()
            self.app.project.instruments[self.preset.get()] = inst
            self.app.project.validate()
            self.app.refresh()
            self.report("Instrument saved to project. Audition still does not record.")
        except Exception as exc:
            self.report(str(exc))

    def handle_event(self, event):
        message = event.message
        if not self.last_channel or getattr(message,"channel",-1)+1 != self.last_channel:
            return
        kind = event.kind
        if kind in ("note_on","note_off"):
            self.activity.set(f"{kind.replace('_',' ')} {pitch_name(message.note)}"
                              + (f"  velocity {message.velocity}" if kind=="note_on" else ""))
            LOG.info("MIDI %s channel=%d pitch=%d velocity=%d received_ns=%d",
                     kind,message.channel+1,message.note,message.velocity,event.received_ns)
            if not self.monitor.running:
                return
            if kind=="note_on":
                self.configure()
                velocity=127 if self.fixed_velocity.get() else message.velocity
                self.monitor.note_on(message.note,velocity)
            else:
                self.monitor.note_off(message.note)
        elif kind=="control_change" and self.monitor.running:
            if message.control==64:
                self.monitor.sustain(message.value>=64)
            elif message.control in (120,123):
                self.monitor.panic()
            elif message.control==121:
                self.monitor.sustain(False)

    def poll(self):
        if self.closed:
            return
        try:
            if self.monitor.error and self.monitor.error!=self.last_error:
                self.last_error=self.monitor.error
                self.monitor_controls(False)
                self.report("Monitor error: "+self.monitor.error)
            if self.monitor.running and self.monitor.backing is not None:
                frames, conflict, count = self.monitor.playback_state()
                backing = self.monitor.backing
                self.progress.set(f"Loop {frames//backing.ticks+1} | {(frames%backing.ticks)/50:.2f} / {backing.ticks/50:.2f} s"
                                  + (f" | Noise conflict ({count} ticks): backing has priority" if conflict else
                                     (f" | Noise shared: {count} conflict ticks" if count else "")))
            try:
                channel=self.midi_channel.get()
            except tk.TclError:
                channel=0
            if channel not in range(1,17):
                channel=0
            if channel!=self.last_channel:
                self.monitor.panic()
                self.last_channel=channel
            if self.midi is not None and self.midi.connected:
                if self.midi.dropped!=self.last_dropped:
                    self.last_dropped=self.midi.dropped
                    self.midi.drain()
                    self.monitor.panic()
                    self.report(f"MIDI queue overflow ({self.last_dropped}); all notes off")
                else:
                    for event in self.midi.drain():
                        self.handle_event(event)
                now=monotonic()
                if now-self.last_poll>=1.0:
                    self.last_poll=now
                    try:
                        available=self.midi.names()
                    except Exception as exc:
                        self.disconnect()
                        self.report("MIDI device unavailable: "+str(exc))
                    else:
                        if self.midi.port_name not in available:
                            self.disconnect()
                            self.report("MIDI device removed; refresh and reconnect.")
        except Exception as exc:
            self.monitor.panic()
            self.report(str(exc))
        finally:
            if not self.closed:
                self.after_id=self.window.after(10,self.poll)

    def close(self):
        if self.closed:
            return
        self.disconnect()
        try:
            self.monitor.stop()
        except Exception as exc:
            self.report(str(exc))
            return
        self.closed=True
        if self.after_id is not None:
            self.window.after_cancel(self.after_id)
        LOG.info("Audition closed: frames=%d underflows=%d noise_conflicts=%d",
                 self.monitor.frames,self.monitor.underflows,self.monitor.conflicts)
        self.window.destroy()
        self.app.audition=None
