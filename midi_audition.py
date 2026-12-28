"""Live audition and explicit one-pass recording in the selected clip."""
import logging
from copy import deepcopy
from logging.handlers import RotatingFileHandler
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
from time import monotonic

from live_audio import LiveBacking, LiveMonitor
from midi_input import MidiInput
from project import pitch_name, validate_instrument
from recording import Take, PolyTake
from instrument_designer import InstrumentDesigner
from instrument_library import Preset, available_name
from preset_picker import PresetPicker
from midi_controls import ControllerMap, PARAMETERS, config_path, VELOCITY_MAPS, map_velocity
from controller_panel import ControllerPanel
from timeline import compile_region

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
        self.window.title("PSG MIDI · audition / record")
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
        self.last_channel = app.last_midi_channel
        self.take = None
        self.designer = None
        self.library_dialog = None
        self.library_note = None
        self.designer_note = None
        self.controller_dialog = None
        self.controls_path=config_path()
        try:
            self.controls=ControllerMap.load(self.controls_path)
            controls_error=None
        except (ValueError,OSError) as exc:
            self.controls=ControllerMap()
            controls_error=str(exc)
        self.instrument_draft = {}
        self.recording = False
        self.frozen_widgets=[]
        self.count_in = tk.BooleanVar(value=True)
        self.voices = tk.IntVar(value=1)

        self.port = tk.StringVar(value=app.last_midi_port)
        self.midi_channel = tk.IntVar(value=app.last_midi_channel)
        self.channel = tk.StringVar(value="ABC"[app.clip.channel if app.clip else app.channel])
        selected=app.instrument.get()
        if selected not in app.project.instruments:
            selected=next(iter(app.project.instruments))
        self.preset = tk.StringVar(value=selected)
        self.tone = tk.BooleanVar()
        self.noise = tk.BooleanVar()
        self.fields = {key:tk.IntVar() for key in ("noise_period", "decay", "sustain", "period_offset")}
        self.limit = tk.IntVar(value=15)
        self.fixed_velocity = tk.BooleanVar(value=False)
        self.velocity_mode = tk.StringVar(value="Linear")
        self.status = tk.StringVar(value="Monitor off. No notes will be recorded.")
        self.curve_hint = tk.StringVar(value="Draft changes apply on the next key.")
        self.activity = tk.StringVar(value="MIDI disconnected")
        self.scope = tk.StringVar(value="Selected clip" if app.clip else "Solo")
        self.mono_scope=self.scope.get()
        self.previous_voice_count=1
        self.progress = tk.StringVar(value="")
        pane = ttk.Frame(self.window, padding=10)
        pane.pack(fill="both", expand=True)
        device=ttk.LabelFrame(pane,text="1. MIDI input",padding=5)
        device.pack(fill="x")
        self.ports=ttk.Combobox(device,textvariable=self.port,state="readonly",width=28)
        self.ports.pack(side="left",fill="x",expand=True)
        ttk.Button(device,text="Refresh",command=self.refresh_ports).pack(side="left",padx=3)
        self.connect_button=ttk.Button(device,text="Connect MIDI",command=self.toggle_midi)
        self.connect_button.pack(side="left",padx=3)
        self.controller_button=ttk.Button(device,text="CC Learn…",command=self.open_controller)
        self.controller_button.pack(side="left",padx=3)
        ttk.Label(device,text="Ch").pack(side="left",padx=(4,0))
        ttk.Spinbox(device,from_=1,to=16,textvariable=self.midi_channel,width=3).pack(side="left")

        sound=ttk.LabelFrame(pane,text="2. PSG sound",padding=5)
        sound.pack(fill="x",pady=4)
        line=ttk.Frame(sound)
        line.pack(fill="x")
        ttk.Label(line,text="Voices").pack(side="left")
        self.voices_box=ttk.Combobox(line,textvariable=self.voices,values=(1,2,3),state="readonly",width=3)
        self.voices_box.pack(side="left",padx=3)
        self.voices_box.bind("<<ComboboxSelected>>",lambda _:self.mode_changed())
        ttk.Label(line,text="Mono PSG").pack(side="left")
        self.channel_box=ttk.Combobox(line,textvariable=self.channel,values=("A","B","C"),
                                      state="readonly",width=3)
        self.channel_box.pack(side="left",padx=4)
        ttk.Label(line,text="Instrument").pack(side="left",padx=(5,0))
        self.preset_box=ttk.Combobox(line,textvariable=self.preset,
                             values=tuple(app.project.instruments),state="readonly",width=15)
        self.preset_box.pack(side="left",padx=4)
        self.preset_box.bind("<<ComboboxSelected>>",lambda _:self.select_preset())
        self.sound_button=ttk.Button(line,text="Sound settings ▸",command=self.toggle_sound)
        self.sound_button.pack(side="right")
        self.design_button=ttk.Button(line,text="Sound designer…",command=self.edit_curves)
        self.design_button.pack(side="right",padx=4)
        self.sound_settings=ttk.Frame(sound,padding=(0,5))
        switches=ttk.Frame(self.sound_settings)
        switches.grid(row=0,column=0,columnspan=4,sticky="w")
        ttk.Checkbutton(switches,text="Tone",variable=self.tone).pack(side="left")
        ttk.Checkbutton(switches,text="Noise",variable=self.noise).pack(side="left")
        ttk.Checkbutton(switches,text="Fixed velocity",variable=self.fixed_velocity).pack(side="left",padx=8)
        for i,(label,key,low,high) in enumerate((
                ("Noise period","noise_period",1,31),("Decay / tick","decay",0,15),
                ("Sustain volume","sustain",0,15),("Volume limit","limit",0,15),
                ("Pitch period offset","period_offset",-128,128))):
            row,col=1+i//2,(i%2)*2
            ttk.Label(self.sound_settings,text=label).grid(row=row,column=col,sticky="w")
            v=self.limit if key=="limit" else self.fields[key]
            ttk.Spinbox(self.sound_settings,from_=low,to=high,textvariable=v,width=5).grid(
                row=row,column=col+1,sticky="w",padx=(4,12))
        ttk.Label(self.sound_settings,text="Velocity map").grid(row=3,column=2,sticky="w")
        ttk.Combobox(self.sound_settings,textvariable=self.velocity_mode,values=VELOCITY_MAPS,
                     width=10,state="readonly").grid(row=3,column=3,sticky="w")
        ttk.Label(self.sound_settings,textvariable=self.curve_hint).grid(
            row=4,column=0,columnspan=3,sticky="w",pady=4)
        ttk.Button(self.sound_settings,text="Save instrument",command=self.save_instrument).grid(
            row=4,column=3,sticky="e")
        self.curve_button=ttk.Button(self.sound_settings,text="Edit curves…",command=self.edit_curves)
        self.curve_button.grid(row=5,column=0,columnspan=2,sticky="w")
        self.library_button=ttk.Button(self.sound_settings,text="Library…",command=self.open_library)
        self.library_button.grid(row=5,column=2,columnspan=2,sticky="w")
        self.sound_open=False

        playback=ttk.LabelFrame(pane,text="3. Play or record",padding=5)
        playback.pack(fill="x",pady=4)
        backing=ttk.Frame(playback)
        backing.pack(fill="x")
        ttk.Label(backing,text="Backing").pack(side="left")
        scopes=("Solo","Selected clip","Song loop") if app.clip else ("Solo","Song loop")
        self.scope_box=ttk.Combobox(backing,textvariable=self.scope,values=scopes,
                                   state="readonly",width=14)
        self.scope_box.pack(side="left",padx=4)
        self.monitor_button=ttk.Button(backing,text="Start monitor",command=self.toggle_monitor)
        self.monitor_button.pack(side="left",padx=3)
        self.test_key=ttk.Button(backing,text="Hold C4")
        self.test_key.pack(side="left",padx=3)
        self.test_key.bind("<ButtonPress-1>",lambda _:self.test_on())
        self.test_key.bind("<ButtonRelease-1>",lambda _:self.test_off())
        self.test_key.bind("<Leave>",lambda _:self.test_off())
        ttk.Button(backing,text="All notes off",command=self.panic_all).pack(side="left",padx=3)
        self.target=tk.StringVar()
        ttk.Label(playback,textvariable=self.target,wraplength=590).pack(anchor="w",pady=(7,2))
        record=ttk.Frame(playback)
        record.pack(fill="x")
        self.record_button=ttk.Button(record,text="Record clip",command=self.start_take)
        self.record_button.pack(side="left")
        ttk.Checkbutton(record,text="1 loop count-in",variable=self.count_in).pack(side="left",padx=5)
        self.apply_button=ttk.Button(record,text="Apply take",command=self.apply_take,state="disabled")
        self.apply_button.pack(side="left",padx=3)
        self.discard_button=ttk.Button(record,text="Discard",command=self.discard_take,state="disabled")
        self.discard_button.pack(side="left")
        footer=ttk.Frame(pane)
        footer.pack(fill="x")
        ttk.Label(footer,textvariable=self.activity,wraplength=540).pack(side="left",anchor="w")
        ttk.Button(footer,text="Close",command=self.close).pack(side="right")
        ttk.Label(pane,textvariable=self.status,wraplength=590).pack(anchor="w",pady=2)
        ttk.Label(pane,textvariable=self.progress,wraplength=590).pack(anchor="w")
        self.update_target()
        # Pending takes lock all configuration controls; discard/apply remains explicit.
        self.take_locked=[]
        def visit(widget):
            if isinstance(widget,(ttk.Combobox,ttk.Spinbox,ttk.Checkbutton)):
                self.take_locked.append(widget)
            for child in widget.winfo_children():
                visit(child)
        visit(pane)
        self.select_preset()
        self.refresh_ports()
        if controls_error:
            self.report("Controller settings not loaded: "+controls_error)
        self.after_id = self.window.after(10,self.poll)

    def toggle_sound(self):
        self.sound_open=not self.sound_open
        if self.sound_open:
            self.sound_settings.pack(fill="x")
        else:
            self.sound_settings.pack_forget()
        self.sound_button.configure(text="Sound settings ▾" if self.sound_open else "Sound settings ▸")

    def effective_channel(self):
        return self.designer.channel.get() if self.designer is not None else self.channel.get()

    def voice_channels(self):
        return "ABC"[:self.voices.get()] if self.voices.get()>1 else self.effective_channel()

    def mode_changed(self):
        if self.monitor.running or self.take is not None:
            return
        if self.voices.get()>1:
            if self.previous_voice_count==1:self.mono_scope=self.scope.get()
            self.scope.set("Solo")
            self.report(f"Solo PSG {self.voice_channels()}: one key per hardware channel.")
        else:
            self.scope.set(self.mono_scope)
            self.report("One voice: optional backing on the other two channels.")
        self.previous_voice_count=self.voices.get()
        self.monitor_controls(False)
        self.update_target()

    def update_target(self):
        clip=self.app.clip
        poly=self.voices.get()>1
        self.record_button.configure(text="Record "+self.voice_channels() if poly else "Record clip")
        if clip and poly:
            self.target.set(f"Solo PSG {self.voice_channels()} · bars {clip.bar+1}–{clip.bar+clip.bars} · apply replaces/creates aligned clips")
        elif clip:
            self.target.set(f"Record target: PSG {'ABC'[clip.channel]} · {clip.name} · bars {clip.bar+1}–{clip.bar+clip.bars}")
        else:
            self.target.set("To record, close and select or create a clip first.")

    def take_controls(self):
        busy=self.take is not None
        self.record_button.configure(state="disabled" if busy else "normal")
        self.controller_button.configure(state="disabled" if busy else "normal")
        self.curve_button.configure(state="disabled" if busy else "normal")
        self.design_button.configure(state="disabled" if busy else "normal")
        self.library_button.configure(state="disabled" if busy else "normal")
        self.apply_button.configure(state="normal" if busy and not self.recording and self.take.complete else "disabled")
        self.discard_button.configure(text="Cancel take" if self.recording else "Discard",
                                      state="normal" if busy else "disabled")
        if busy:
            self.monitor_button.configure(state="disabled")
            self.test_key.configure(state="disabled")
            if not self.frozen_widgets:
                self.frozen_widgets=[(w,str(w.cget("state"))) for w in self.take_locked]
                for w,_ in self.frozen_widgets:
                    w.configure(state="disabled")
        else:
            self.monitor_button.configure(state="normal")
            self.test_key.configure(state="normal")
            for w,state in self.frozen_widgets:
                w.configure(state=state)
            self.frozen_widgets=[]
            self.monitor_controls(False)
            self.ports.configure(state="disabled" if self.midi is not None and self.midi.connected else "readonly")

    def start_take(self):
        if self.designer is not None or self.library_dialog is not None:
            self.report("Use draft or save and close the sound designer before recording.")
            return
        if self.take is not None:
            self.report("Apply or discard the previous take first")
            return
        try:
            clip=self.app.clip
            channel,inst,limit=self.settings()
            voices=self.voices.get()
            if clip is None or (voices==1 and clip.channel!=channel):
                raise ValueError("Select a target clip range before recording (same PSG channel in mono)")
            if inst!=self.app.project.instruments.get(self.preset.get()):
                raise ValueError("Save the draft instrument before recording")
            if self.midi is None or not self.midi.connected:
                raise ValueError("Connect MIDI before recording")
            if self.monitor.worker is not None:
                self.monitor.stop()
            self.midi.drain()
            self.last_dropped=self.midi.dropped
            self.last_channel=self.midi_channel.get()
            if not 1<=self.last_channel<=16:
                raise ValueError("Select MIDI channel 1–16")
            if voices==1:
                take=Take(self.app.project,clip,self.preset.get(),self.count_in.get())
                backing=LiveBacking(self.app.project,channel,clip.bar,clip.bar+clip.bars)
                self.scope.set("Selected clip")
            else:
                take=PolyTake(self.app.project,clip,self.preset.get(),voices,self.count_in.get())
                backing=None
                self.scope.set("Solo")
            self.monitor.configure(channel,inst,limit,voices)
            self.take=take
            self.recording=True
            self.take_settings=(channel,inst,limit,self.fixed_velocity.get(),self.last_channel,voices,self.velocity_mode.get())
            self.monitor.start(backing,take)
            self.monitor_controls(True)
            self.take_controls()
            self.report(("Solo count-in: watch the REC timer." if voices>1 else "Count-in: listen for one clip loop.") if take.count_in else "Recording: play now.")
        except Exception as exc:
            if self.take is not None:
                self.discard_take("Recording could not start.")
            self.report(str(exc))

    def discard_take(self, reason="Take discarded. Project unchanged."):
        if self.take is None:
            return
        self.monitor.stop()
        self.take=None
        self.recording=False
        self.monitor_controls(False)
        self.take_controls()
        self.report(reason)

    def finish_take(self):
        if not self.recording:
            return
        take=self.take
        self.monitor.stop()
        self.recording=False
        self.monitor_controls(False)
        try:
            available=(self.midi is not None and self.midi.connected and
                       self.midi.dropped==self.last_dropped and self.midi.port_name in self.midi.names())
        except Exception:
            available=False
        if not available:
            self.discard_take("MIDI input disconnected or lost events; take discarded.")
            return
        if not take.complete:
            self.discard_take(take.failure or "Incomplete take discarded.")
            return
        self.take_controls()
        count=len(take.notes())
        LOG.info("Take completed: channels=%s ticks=%d notes=%d conflicts=%d",
                 self.voice_channels(),take.ticks,count,self.monitor.conflicts)
        if getattr(take,"polyphonic",False):
            self.report(f"Take ready: {count} notes. Apply replaces {self.voice_channels()} in the selected bars, or Discard.")
        else:
            self.report(f"Take ready: {count} notes. Apply replaces only the selected clip, or Discard.")

    def apply_take(self):
        try:
            if self.take is None or self.recording:
                return
            candidate,index=self.take.candidate(self.app.project)
            poly=getattr(self.take,"polyphonic",False)
            if poly and not messagebox.askyesno("Apply polyphonic take",
                    f"Replace or create PSG {''.join('ABC'[ch] for ch in self.take.channels)} clips in bars "
                    f"{self.take.first_bar+1}–{self.take.end_bar}? Empty captured lanes become empty clips. "
                    "Other bars/channels stay unchanged. One Undo restores the previous arrangement.",
                    parent=self.window):
                return
            self.app.snapshot()
            self.app.project=candidate
            self.app.clip=candidate.clips[index]
            self.app.note=None
            self.app.refresh()
            self.take=None
            self.take_controls()
            self.report("Polyphonic take applied. Undo restores all targeted clips." if poly else
                        "Take applied. Other channels unchanged. Undo restores the previous clip.")
        except Exception as exc:
            self.report(str(exc))

    def report(self, text):
        self.status.set(text)
        if self.controller_dialog is not None and self.controller_dialog.pending is None:
            self.controller_dialog.status.set(text)
        if self.designer is not None:
            self.designer.status.set(text)
        LOG.info("%s",text)

    def settings(self):
        # Browsing uses the selected instrument on the next key, without
        # altering the saved preset or the draft in the parent panel.
        if self.library_dialog is not None:
            entry=self.library_dialog.selected()
            if entry is not None:
                return "ABC".index(self.channel.get()),validate_instrument(entry.instrument),self.limit.get()
        # Full designer owns an independent draft, including input controls.
        if self.designer is not None:
            return "ABC".index(self.effective_channel()),self.designer.settings(),self.designer.limit.get()
        return "ABC".index(self.channel.get()),self.draft_instrument(),self.limit.get()

    def draft_instrument(self, base=None):
        base=self.instrument_draft if base is None else base
        inst={**base,"tone":self.tone.get(),"noise":self.noise.get(),
              **{k:v.get() for k,v in self.fields.items()}}
        if inst["period_offset"]==0 and "period_offset" not in base:
            inst.pop("period_offset")
        return validate_instrument(inst)

    def update_curve_hint(self):
        self.curve_hint.set("Volume curve active; decay/sustain bypassed." if "volume_curve" in self.instrument_draft
                            else "Draft changes apply on the next key.")

    def select_preset(self):
        self.load_draft(self.app.project.instruments[self.preset.get()])

    def load_draft(self, instrument):
        inst=deepcopy(instrument)
        self.instrument_draft = inst
        self.tone.set(inst["tone"])
        self.noise.set(inst["noise"])
        for key,value in self.fields.items():
            value.set(inst.get(key,0))
        self.update_curve_hint()

    def edit_curves(self):
        if self.take is not None or self.designer is not None or self.library_dialog is not None:
            return
        try:
            _, inst, _ = self.settings()
            def apply(new):
                if editor.loaded_name:
                    self.preset.set(available_name(Preset(editor.loaded_name,new),
                                                   self.app.project.instruments))
                self.load_draft(new)
                self.limit.set(editor.limit.get())
                self.fixed_velocity.set(editor.fixed_velocity.get())
                self.velocity_mode.set(editor.velocity_mode.get())
                if self.voices.get()==1:
                    self.channel.set(editor.channel.get())
                    self.update_target()
                self.report("Instrument saved to project." if editor.saved_to_project else
                            "Sound draft ready. Save instrument to keep it in the project.")
            context={"channel":self.channel.get(),"voices":self.voices.get(),
                     "limit":self.limit.get(),"fixed":self.fixed_velocity.get(),
                     "velocity_mode":self.velocity_mode.get(),"running":self.monitor.running,
                     "toggle_monitor":self.toggle_monitor,"panic":self.panic_all,
                     "cc_learn":lambda:self.open_controller(from_designer=True),
                     "channel_changed":self.designer_channel_changed,
                     "save":self.save_designer_instrument}
            editor = InstrumentDesigner(self.window,inst,apply,self.designer_preview,
                                        self.designer_release,live=True,live_context=context,
                                        wav_context=(self.app.transport,self.pause_for_wav),
                                        draft_name=self.preset.get())
            self.designer = editor
            def closed(event):
                if event.widget is editor.window:
                    self.designer = None
                    if self.voices.get()==1 and self.monitor.running and editor.channel.get()!=self.channel.get():
                        self.monitor.stop()
                        self.monitor_controls(False)
                        self.report("Monitor stopped; original PSG channel restored.")
            editor.window.bind("<Destroy>",closed,add="+")
            return editor
        except Exception as exc:
            self.report(str(exc))

    def panic_all(self):
        self.app.stop()
        self.monitor.panic()

    def pause_for_wav(self):
        """One output device owner: comparison/play-once always stops the live chip."""
        if self.monitor.running or self.monitor.worker is not None:
            self.monitor.stop()
            self.monitor_controls(False)
        self.app.stop()
        self.app.preview_origin_bar=None

    def designer_channel_changed(self):
        if self.monitor.running:
            self.monitor.stop()
            self.monitor_controls(False)
        self.report("PSG "+self.effective_channel()+" selected. Start monitor to audition.")

    def designer_preview(self, instrument):
        if not self.monitor.running:
            self.toggle_monitor()
        if self.monitor.running:
            self.configure()
            self.designer_note=instrument.get("preview_pitch",60)
            self.monitor.note_on(self.designer_note,127)

    def designer_release(self):
        if self.designer_note is not None:
            self.monitor.note_off(self.designer_note)
            self.designer_note=None

    def open_library(self):
        if self.take is not None or self.library_dialog is not None or self.designer is not None:
            return
        try:
            def use(entry):
                self.preset.set(available_name(entry,self.app.project.instruments))
                self.load_draft(entry.instrument)
                self.report("Library draft ready. Save instrument to use it in recordings.")
            # Export always captures the parent's draft, even while a library
            # entry is being auditioned.
            def current():
                inst=self.draft_instrument()
                return Preset(self.preset.get(),inst)
            dlg=PresetPicker(self.window,current,use,self.library_preview,self.library_release,live=True,
                             effect_context=(self.app.transport,self.pause_for_wav,
                                lambda:0 if self.voices.get()>1 else "ABC".index(self.effective_channel())))
            self.library_dialog=dlg
            def closed(event):
                if event.widget is dlg.window:
                    self.library_dialog=None
            dlg.window.bind("<Destroy>",closed,add="+")
            return dlg
        except Exception as exc:
            self.report(str(exc))

    def library_preview(self,entry):
        if not self.monitor.running:
            self.toggle_monitor()
        if self.monitor.running:
            self.configure()
            self.library_note=entry.pitch
            self.monitor.note_on(entry.pitch,127)

    def library_release(self):
        if self.library_note is not None:
            self.monitor.note_off(self.library_note)
            self.library_note=None

    def configure(self):
        if self.recording:
            self.monitor.configure(*self.take_settings[:3],self.take_settings[5])
        else:
            self.monitor.configure(*self.settings(),self.voices.get())

    def refresh_ports(self):
        try:
            if self.midi is None:
                self.midi = self.midi_factory()
            names = self.midi.names()
            LOG.info("MIDI inputs: %s",names)
            self.ports.configure(values=names)
            if self.midi.connected:
                self.port.set(self.midi.port_name)
            elif self.port.get() not in names:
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
        if self.controller_dialog is not None:
            self.controller_dialog.close()
        if self.recording:
            self.discard_take("MIDI disconnected; take discarded.")
        self.monitor.panic()
        if self.midi is not None:
            try:
                self.midi.close()
            except Exception as exc:
                LOG.warning("MIDI close failed: %s",exc)
        self.connect_button.configure(text="Connect MIDI")
        if self.take is None:
            self.ports.configure(state="readonly")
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
            self.app.last_midi_port=self.port.get()
            self.ports.configure(state="disabled")
            self.last_dropped = 0
            self.connect_button.configure(text="Disconnect")
            self.activity.set("Connected: "+self.port.get())
            LOG.info("Connected MIDI input: %s; input channel %d",self.port.get(),self.last_channel)
            self.report("Connected. Start monitor to hear PSG sounds; recording is off.")
        except Exception as exc:
            self.report(str(exc))

    def backing(self):
        scope = self.scope.get()
        if self.voices.get()>1 or scope == "Solo":
            return None
        project = self.app.project
        if scope == "Selected clip" and self.app.clip:
            start = self.app.clip.bar
            end = start + self.app.clip.bars
        elif scope == "Song loop":
            start, end = project.loop_start, project.loop_end
        else:
            raise ValueError("Select a clip first")
        return LiveBacking(project, "ABC".index(self.effective_channel()), start, end)

    def monitor_controls(self, running):
        self.monitor_button.configure(text="Stop monitor" if running else "Start monitor")
        if self.designer is not None:
            self.designer.monitor_state(running)
        poly=self.voices.get()>1
        locked=running or self.take is not None
        self.voices_box.configure(state="disabled" if locked else "readonly")
        self.channel_box.configure(state="disabled" if locked or poly else "readonly")
        self.scope_box.configure(state="disabled" if locked or poly else "readonly")
        if not running:
            self.progress.set("")

    def toggle_monitor(self):
        try:
            if self.designer is not None and self.designer.wav_dialog is not None:
                raise ValueError("Close WAV comparison before starting MIDI monitor")
            if self.take is not None:
                raise ValueError("Apply or discard the take first")
            if self.monitor.running:
                self.monitor.stop()
                self.monitor_controls(False)
                self.report("Monitor off. No notes recorded.")
            else:
                # Take back the output device from a complete-effect preview.
                self.app.stop()
                self.configure()
                backing = self.backing()
                self.monitor.start(backing)
                self.last_error = None
                self.monitor_controls(True)
                self.report("Monitoring PSG "+self.voice_channels()+"; recording is off."+
                            (" Backing plays on other two channels." if backing else ""))
        except Exception as exc:
            self.report(str(exc))

    def test_on(self):
        try:
            if self.take is not None:
                return
            if not self.monitor.running:
                self.toggle_monitor()
            if self.monitor.running:
                self.configure()
                self.monitor.note_on(60,127)
        except Exception as exc:
            self.report(str(exc))

    def test_off(self):
        if self.take is None:
            self.monitor.note_off(60)

    def commit_instrument(self,name,inst):
        """One validated, undoable instrument save; no draft mutation on error."""
        if self.take is not None:
            raise ValueError("Apply or discard the take before changing instruments")
        if inst==self.app.project.instruments.get(name):
            self.report("Instrument unchanged.")
            return
        candidate=deepcopy(self.app.project)
        candidate.instruments[name]=inst
        compile_region(candidate,0,candidate.bars)
        if self.monitor.running and self.monitor.backing is not None:
            self.monitor.stop()
            self.monitor_controls(False)
        self.app.snapshot()
        self.app.project.instruments[name]=inst
        self.app.project.validate()
        self.preset_box.configure(values=tuple(self.app.project.instruments))
        self.app.instruments.configure(values=tuple(self.app.project.instruments))
        self.app.refresh()
        self.report("Instrument saved to project. Audition still does not record.")

    def save_instrument(self):
        try:
            _, inst, _ = self.settings()
            self.commit_instrument(self.preset.get(),inst)
            return True
        except Exception as exc:
            self.report(str(exc))
            return False

    def save_designer_instrument(self,inst,name):
        name=available_name(Preset(name,inst),self.app.project.instruments) if name else self.preset.get()
        self.commit_instrument(name,inst)

    def open_controller(self, from_designer=False):
        if self.take is not None or self.library_dialog is not None:
            return
        if self.designer is not None and not from_designer:
            return
        if self.controller_dialog is not None:
            return self.controller_dialog
        if self.midi is None or not self.midi.connected or not 1<=self.last_channel<=16:
            self.report("Connect MIDI and choose its channel before CC Learn.")
            return
        self.controller_dialog=ControllerPanel(self,self.designer.window if self.designer is not None else None)
        return self.controller_dialog

    def save_controls(self, new):
        new.save(self.controls_path)
        self.controls=new
        LOG.info("Saved %d local MIDI CC bindings",len(new.bindings))

    def handle_cc(self, control, value):
        if self.designer is not None and self.designer.wav_dialog is not None:
            # MIDI controls cannot restart backing or edit the parent draft
            # while the comparison owns the shared output.
            if control in (120, 123):
                self.app.stop()
            return
        # Safety controls are never consumed by learn or mappings.
        if control in (120,123):
            self.panic_all()
        if control in (64,120,121,123) and self.monitor.running:
            if control==64:
                self.monitor.sustain(value>=64)
            elif control==121:
                self.monitor.sustain(False)
        if self.take is not None or self.library_dialog is not None:
            return
        if self.controller_dialog is not None and self.controller_dialog.receive(control):
            return
        if self.midi is None or not self.midi.connected:
            return
        binding=self.controls.get(self.midi.port_name,self.last_channel,control)
        if binding is None:
            return
        target=binding.target
        if target in PARAMETERS:
            owner=self.designer if self.designer is not None else self
            var=(getattr(owner,target) if target in ("tone","noise","limit","fixed_velocity")
                 else owner.fields[target])
            old=var.get()
            next_value=binding.value(value,old)
            if old==next_value:
                return
            # A mixer with neither tone nor noise isn't a valid instrument.
            if target in ("tone","noise") and not next_value and not (
                    owner.noise.get() if target=="tone" else owner.tone.get()):
                self.report("Keep Tone or Noise enabled.")
                return
            var.set(next_value)
            label=PARAMETERS[target][0]
            curve = (self.designer.panels["volume"].enabled.get() if self.designer is not None
                     else "volume_curve" in self.instrument_draft)
            bypass = target in ("decay","sustain") and curve
            self.report(f"CC {control}: {label} = {next_value} · "
                        + ("volume curve bypasses this setting" if bypass else "next key"))
        elif binding.value(value,0):
            if target=="panic":
                self.panic_all()
                self.report(f"CC {control}: all notes off")
            elif (target=="start" and not self.monitor.running) or (target=="stop" and self.monitor.running):
                self.toggle_monitor()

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
                owner=self.designer if self.designer is not None else self
                fixed=self.take_settings[3] if self.recording else owner.fixed_velocity.get()
                mode=self.take_settings[6] if self.recording else owner.velocity_mode.get()
                velocity=map_velocity(message.velocity,fixed,mode)
                self.monitor.note_on(message.note,velocity,received_ns=event.received_ns)
            else:
                self.monitor.note_off(message.note)
        elif kind=="control_change":
            LOG.info("MIDI CC channel=%d control=%d value=%d received_ns=%d",
                     message.channel+1,message.control,message.value,event.received_ns)
            self.handle_cc(message.control,message.value)

    def poll(self):
        if self.closed:
            return
        try:
            if self.recording:
                frames,_,_=self.monitor.playback_state()
                if not self.monitor.running:
                    self.finish_take()
                elif frames>=self.take.count_in:
                    self.status.set("Recording: play now.")
                if self.recording:
                    self.progress.set(f"{'Count-in' if frames<self.take.count_in else 'REC'} | "
                                      f"{(frames%self.take.ticks)/50:.2f} / {self.take.ticks/50:.2f} s"
                                      + (" | Shared noise conflict" if self.monitor.conflict else ""))
            if self.monitor.error and self.monitor.error!=self.last_error:
                self.last_error=self.monitor.error
                self.monitor_controls(False)
                self.report("Monitor error: "+self.monitor.error)
            if not self.recording and self.monitor.running and self.monitor.backing is not None:
                frames, conflict, count = self.monitor.playback_state()
                backing = self.monitor.backing
                self.progress.set(f"Loop {frames//backing.ticks+1} | {(frames%backing.ticks)/50:.2f} / {backing.ticks/50:.2f} s"
                                  + (f" | Noise conflict ({count} ticks): backing has priority" if conflict else
                                     (f" | Noise shared: {count} conflict ticks" if count else "")))
            if not self.recording and self.monitor.running and self.monitor.voices>1:
                frames,conflict,count=self.monitor.playback_state()
                keys="  ".join(f"{'ABC'[ch]}:{pitch_name(pitch) if pitch is not None else '–'}"
                               for ch,pitch in enumerate(self.monitor.poly_pitches()))
                self.progress.set("Solo "+keys
                    + (f" | Shared noise conflict ({count} ticks): lower channel wins" if conflict else ""))
            try:
                channel=self.midi_channel.get()
            except tk.TclError:
                channel=0
            if channel not in range(1,17):
                channel=0
            if channel!=self.last_channel:
                if self.controller_dialog is not None:
                    self.controller_dialog.close()
                if self.recording:
                    self.discard_take("MIDI channel changed; take discarded.")
                self.monitor.panic()
                self.last_channel=channel
                if channel:
                    self.app.last_midi_channel=channel
            if self.midi is not None and self.midi.connected:
                if self.midi.dropped!=self.last_dropped:
                    self.last_dropped=self.midi.dropped
                    self.midi.drain()
                    if self.recording:
                        self.discard_take("MIDI queue overflow; take discarded.")
                    self.monitor.panic()
                    self.report(f"MIDI queue overflow ({self.last_dropped}); all notes off")
                else:
                    for event in self.midi.drain():
                        self.handle_event(event)
                self.monitor.log_onset_timings()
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
            if self.recording:
                self.discard_take("Recording failed; take discarded.")
            self.monitor.panic()
            self.report(str(exc))
        finally:
            if not self.closed:
                delay=5 if self.midi is not None and self.midi.connected else 10
                self.after_id=self.window.after(delay,self.poll)

    def close(self):
        if self.closed:
            return
        if self.take is not None:
            self.report("Apply or discard the take before closing.")
            return
        if self.controller_dialog is not None:
            self.controller_dialog.close()
        if self.library_dialog is not None:
            self.library_dialog.cancel()
        if self.designer is not None:
            self.designer.cancel()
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
