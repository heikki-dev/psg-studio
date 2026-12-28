"""Resizable draft-only editor for the shared 20 ms software voice curves."""
from copy import deepcopy
import tkinter as tk
from tkinter import ttk, filedialog

from project import validate_instrument
from voice import MAX_CURVE_TICKS, PERIOD_MAX, voice_volume
from instrument_library import Preset, discover_presets, filter_presets, PRESET_GROUPS
from game_sfx import preview_effect, export_effect
from midi_controls import PARAMETERS, VELOCITY_MAPS
from wav_import_dialog import WavImportDialog


class CurvePanel:
    """One bounded curve, with explicit sample edits and a mouse drawing area."""
    def __init__(self, parent, key, instrument):
        self.key = key
        self.low, self.high = (0, 15) if key == "volume" else (1-PERIOD_MAX, PERIOD_MAX-1)
        self.curve_key, self.loop_key = key+"_curve", key+"_loop_start"
        legacy = {k:instrument[k] for k in ("decay","sustain")}
        default = ([voice_volume(15, legacy, i) for i in range(16)]
                   if key == "volume" else [0]*16)
        self.default = default
        self.values = list(instrument.get(self.curve_key, default))
        self.loop = instrument.get(self.loop_key)
        self.had_null = self.loop_key in instrument and self.loop is None
        self.enabled = tk.BooleanVar(value=self.curve_key in instrument)
        self.length = tk.StringVar(value=str(len(self.values)))
        self.index = tk.StringVar(value="0")
        self.value = tk.StringVar(value=str(self.values[0]))
        self.selected = 0
        self.last_draw = None
        self.message = tk.StringVar()
        self.frame = ttk.LabelFrame(parent, text="Volume level (0–15)" if key=="volume"
                                    else "Tone period curve (added to base offset)", padding=5)
        row = ttk.Frame(self.frame); row.pack(fill="x")
        ttk.Checkbutton(row,text="Enable curve",variable=self.enabled,command=self.redraw).pack(side="left")
        ttk.Label(row,text="Ticks").pack(side="left",padx=(8,2))
        ttk.Spinbox(row,from_=1,to=MAX_CURVE_TICKS,textvariable=self.length,width=5).pack(side="left")
        ttk.Button(row,text="Resize",command=self.resize).pack(side="left",padx=3)
        ttk.Button(row,text="Reset",command=lambda:self.reset(self.default)).pack(side="left")
        ttk.Label(row,textvariable=self.message).pack(side="right")
        self.canvas = tk.Canvas(self.frame,width=720,height=105,bg="#20242c",highlightthickness=0)
        self.canvas.pack(fill="both",expand=True)
        self.canvas.bind("<Configure>",lambda _:self.redraw())
        self.canvas.bind("<Button-1>",self.draw_start)
        self.canvas.bind("<B1-Motion>",self.draw_move)
        self.canvas.bind("<ButtonRelease-1>",lambda _:self.end_drag())
        self.canvas.bind("<Leave>",lambda _:self.end_drag())
        row = ttk.Frame(self.frame); row.pack(fill="x")
        ttk.Label(row,text="Tick").pack(side="left")
        ttk.Spinbox(row,from_=0,to=MAX_CURVE_TICKS-1,textvariable=self.index,width=5).pack(side="left",padx=2)
        ttk.Button(row,text="Select",command=self.select).pack(side="left")
        ttk.Label(row,text="Value").pack(side="left",padx=(8,2))
        ttk.Spinbox(row,from_=self.low,to=self.high,textvariable=self.value,width=7).pack(side="left")
        ttk.Button(row,text="Set point",command=self.set_point).pack(side="left",padx=3)
        self.tail = tk.StringVar(value="hold" if self.loop is None else "loop")
        ttk.Label(row,text="Tail:").pack(side="left",padx=(8,0))
        ttk.Radiobutton(row,text="Loop from tick",variable=self.tail,value="loop",
                        command=self.set_loop).pack(side="left",padx=3)
        ttk.Radiobutton(row,text="Hold last",variable=self.tail,value="hold",
                        command=self.hold).pack(side="left")
        self.redraw()

    def load(self, instrument):
        """Replace only this editor's draft with a selected reusable sound."""
        legacy={k:instrument[k] for k in ("decay","sustain")}
        self.default=([voice_volume(15,legacy,i) for i in range(16)]
                      if self.key=="volume" else [0]*16)
        self.values=list(instrument.get(self.curve_key,self.default))
        self.loop=instrument.get(self.loop_key)
        self.had_null=self.loop_key in instrument and self.loop is None
        self.enabled.set(self.curve_key in instrument)
        self.length.set(str(len(self.values)))
        self.last_draw=None
        self.choose(0)
        self.redraw()

    def checked(self, var, low, high, label):
        try:
            n = int(var.get())
            if not low <= n <= high:
                raise ValueError()
            return n
        except ValueError:
            self.message.set(f"{label}: {low}–{high}")
            return None

    def choose(self, index):
        self.selected = index
        self.index.set(str(index))
        self.value.set(str(self.values[index]))

    def select(self):
        index = self.checked(self.index,0,len(self.values)-1,"Tick")
        if index is not None:
            self.choose(index); self.redraw()

    def set_point(self):
        index = self.checked(self.index,0,len(self.values)-1,"Tick")
        if index is None:
            return
        value = self.checked(self.value,self.low,self.high,"Value")
        if value is not None:
            self.values[index] = value
            self.enabled.set(True); self.choose(index); self.redraw()

    def resize(self):
        length = self.checked(self.length,1,MAX_CURVE_TICKS,"Ticks")
        if length is None:
            return
        self.values = (self.values+[self.values[-1]]*length)[:length]
        if self.loop is not None and self.loop >= length:
            self.loop = None
        self.choose(min(self.selected,length-1)); self.redraw()

    def reset(self, default):
        self.values = list(default); self.loop = None
        self.length.set(str(len(self.values)))
        self.choose(0); self.redraw()

    def set_loop(self):
        index = self.checked(self.index,0,len(self.values)-1,"Tick")
        if index is not None:
            self.loop = index; self.choose(index); self.redraw()
        else:
            self.tail.set("hold" if self.loop is None else "loop")

    def hold(self):
        self.loop = None; self.redraw()

    def bounds(self):
        # A useful small default pitch range, expanding to include exact edits.
        limit = min(self.high,max(64,max(abs(x) for x in self.values)))
        return (0,15) if self.key=="volume" else (-limit,limit)

    def geometry(self):
        return 42,12,max(43,self.canvas.winfo_width()-12),max(13,self.canvas.winfo_height()-22)

    def redraw(self):
        c = self.canvas
        c.delete("all")
        x0,y0,x1,y1 = self.geometry()
        lo,hi = self.drag_bounds if self.last_draw is not None else self.bounds()
        width = (x1-x0)/len(self.values)
        def y(v): return y1-(v-lo)/(hi-lo)*(y1-y0)
        # A focused volume graph has room for every hardware amplitude.
        levels = (range(16) if self.key=="volume" and y1-y0>=210
                  else (0,5,10,15) if self.key=="volume" else sorted({lo,0,hi}))
        for level in levels:
            c.create_line(x0,y(level),x1,y(level),fill="#424957")
            c.create_text(x0-4,y(level),text=str(level),anchor="e",fill="#e1e6ef")
        if self.loop is not None:
            c.create_rectangle(x0+self.loop*width,y0,x1,y1,fill="#31473f",outline="")
        color = "#6ed5bf" if self.enabled.get() else "#818790"
        for i,v in enumerate(self.values):
            x = x0+i*width
            c.create_line(x,y(v),x+width,y(v),fill=color,width=2)
            if i:
                c.create_line(x,y(self.values[i-1]),x,y(v),fill=color)
        x = x0+(self.selected+.5)*width
        c.create_line(x,y0,x,y1,fill="#e6bd68",dash=(2,2))
        c.create_oval(x-3,y(self.values[self.selected])-3,x+3,y(self.values[self.selected])+3,fill="#e6bd68",outline="")
        c.create_text(x0,y1+12,text="0 ms",anchor="w",fill="#e1e6ef")
        c.create_text(x1,y1+12,text=f"{len(self.values)*20} ms",anchor="e",fill="#e1e6ef")
        if x1-x0>=420 and len(self.values)>=8:
            for tick in sorted({len(self.values)*n//4 for n in (1,2,3)}):
                x=x0+tick*width
                c.create_line(x,y0,x,y1,fill="#68707C",dash=(2,6))
                c.create_text(x,y1+12,text=f"{tick*20} ms",fill="#e1e6ef")
        self.tail.set("hold" if self.loop is None else "loop")
        self.message.set("Off (legacy)" if not self.enabled.get() else
                         ("Hold last" if self.loop is None else f"Loop from {self.loop}")
                         + f" · tick {self.selected}: {self.values[self.selected]}")

    def draw_start(self,event):
        self.last_draw = None
        self.drag_bounds = self.bounds()
        self.draw_move(event)

    def draw_move(self,event):
        x0,y0,x1,y1 = self.geometry()
        lo,hi = self.drag_bounds
        i = min(len(self.values)-1,max(0,int((event.x-x0)*len(self.values)/(x1-x0))))
        v = min(hi,max(lo,round(lo+(y1-event.y)*(hi-lo)/(y1-y0))))
        if self.last_draw is not None:
            old_i,old_v = self.last_draw
            if old_i != i:
                for j in range(min(old_i,i),max(old_i,i)+1):
                    self.values[j] = round(old_v+(v-old_v)*(j-old_i)/(i-old_i))
        self.values[i] = v
        self.last_draw = (i,v)
        self.enabled.set(True); self.choose(i); self.redraw()

    def end_drag(self):
        self.last_draw = None
        self.redraw()

    def apply_to(self, instrument):
        instrument.pop(self.curve_key,None)
        instrument.pop(self.loop_key,None)
        if self.enabled.get():
            instrument[self.curve_key] = list(self.values)
            if self.loop is not None or self.had_null:
                instrument[self.loop_key] = self.loop


class InstrumentDesigner:
    """Modal draft: editing and preview never change the project or undo stack."""
    def __init__(self, parent, instrument, apply, preview_on, preview_off, live=False,
                 live_context=None, wav_context=None, draft_name=None):
        self.original = validate_instrument(instrument)
        self.apply_callback = apply
        self.preview_on, self.preview_off = preview_on, preview_off
        self.parent = parent
        self.live = live
        self.live_context = live_context or {}
        self.wav_context = wav_context
        self.wav_dialog = None
        self.draft_name = draft_name
        self.effect_active = False
        self.loaded_name = None
        self.saved_to_project = False
        self.preview_active = False
        self.window = tk.Toplevel(parent)
        self.window.title("PSG Sound Designer")
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW",self.cancel)
        self.window.bind("<Escape>",lambda _:self.cancel())
        self.window.grab_set()
        pane = ttk.Frame(self.window,padding=(8,3)); pane.pack(fill="both",expand=True)
        self.window.resizable(True,True)
        # All scalar tone/noise settings, input response and both curve
        # drafts belong to this window. Parent state changes only on Apply.
        self.tone=tk.BooleanVar(value=self.original["tone"])
        self.noise=tk.BooleanVar(value=self.original["noise"])
        self.fields={k:tk.IntVar(value=self.original.get(k,0)) for k in
                     ("noise_period","period_offset","decay","sustain")}
        self.limit=tk.IntVar(value=self.live_context.get("limit",15))
        self.fixed_velocity=tk.BooleanVar(value=self.live_context.get("fixed",False))
        self.velocity_mode=tk.StringVar(value=self.live_context.get("velocity_mode","Linear"))
        self.channel=tk.StringVar(value=self.live_context.get("channel","A"))
        self.entries, errors=discover_presets()
        top=ttk.Frame(pane);top.pack(fill="x",pady=(0,3))
        self.preset_group=tk.StringVar(value=PRESET_GROUPS[0])
        self.group_box=ttk.Combobox(top,textvariable=self.preset_group,
                                    values=PRESET_GROUPS,state="readonly",width=11)
        self.group_box.pack(side="left")
        self.group_box.bind("<<ComboboxSelected>>",lambda _:self.refresh_presets())
        self.preset_choice=tk.StringVar()
        self.visible_entries=[]
        self.preset_box=ttk.Combobox(top,textvariable=self.preset_choice,
                                    state="readonly",width=24)
        self.preset_box.pack(side="left",padx=4)
        self.load_button=ttk.Button(top,text="Load preset",command=self.load_selected)
        self.load_button.pack(side="left")
        self.refresh_presets()
        if self.wav_context:
            ttk.Button(top,text="Fit WAV…",command=self.open_wav).pack(side="left",padx=4)
        else:
            ttk.Label(top,text="Draft only").pack(side="left",padx=5)
        if self.live:
            voices=self.live_context.get("voices",1)
            if voices==1:
                self.channel_box=ttk.Combobox(top,textvariable=self.channel,values=("A","B","C"),
                                              state="readonly",width=3)
                self.channel_box.pack(side="right",padx=3)
                ttk.Label(top,text="PSG").pack(side="right",padx=(4,0))
                self.channel_box.bind("<<ComboboxSelected>>",lambda _:self.change_channel())
            else:
                ttk.Label(top,text="PSG "+"+".join("ABC"[:voices])).pack(side="right")
        sound=ttk.LabelFrame(pane,text="Sound parameters",padding=(5,2))
        sound.pack(fill="x")
        row=ttk.Frame(sound);row.pack(fill="x")
        ttk.Checkbutton(row,text="Tone",variable=self.tone).pack(side="left")
        ttk.Checkbutton(row,text="Noise",variable=self.noise).pack(side="left",padx=(4,8))
        for key in ("noise_period","period_offset"):
            label,lo,hi=PARAMETERS[key]
            ttk.Label(row,text=label).pack(side="left",padx=(4,2))
            ttk.Spinbox(row,from_=lo,to=hi,textvariable=self.fields[key],width=5).pack(side="left",padx=(0,8))
        row=ttk.Frame(sound);row.pack(fill="x",pady=(2,0))
        for key in ("decay","sustain"):
            label,lo,hi=PARAMETERS[key]
            ttk.Label(row,text=label).pack(side="left",padx=(3,2))
            ttk.Spinbox(row,from_=lo,to=hi,textvariable=self.fields[key],width=4).pack(side="left",padx=(0,6))
        if self.live:
            ttk.Label(row,text="Vol limit").pack(side="left")
            ttk.Spinbox(row,from_=0,to=15,textvariable=self.limit,width=4).pack(side="left",padx=(2,6))
            ttk.Checkbutton(row,text="Fixed velocity",variable=self.fixed_velocity).pack(side="left")
            ttk.Label(row,text="Map").pack(side="left",padx=(4,0))
            ttk.Combobox(row,textvariable=self.velocity_mode,values=VELOCITY_MAPS,state="readonly",width=10).pack(side="left",padx=3)
        views=ttk.Frame(pane); views.pack(fill="x",pady=(1,0))
        ttk.Label(views,text="Graph:").pack(side="left")
        self.view = tk.StringVar(value="Volume")
        for mode in ("Volume","Pitch","Both"):
            ttk.Radiobutton(views,text=mode,variable=self.view,value=mode,
                            command=self.set_view).pack(side="left",padx=6)
        ttk.Label(views,text="20 ms / tick").pack(side="right")
        if self.wav_context:
            self.sfx_hear_button=ttk.Button(views,text="Hear SFX",command=self.hear_effect)
            self.sfx_hear_button.pack(side="left",padx=(8,2))
            self.sfx_export_button=ttk.Button(views,text="Export SFX…",command=self.export_sfx)
            self.sfx_export_button.pack(side="left",padx=2)
            self.update_effect_buttons()
        # A separate expanding container preserves the footer at small sizes.
        self.graphs=ttk.Frame(pane); self.graphs.pack(fill="both",expand=True)
        self.panels = {k:CurvePanel(self.graphs,k,self.original) for k in ("volume","period")}
        self.status = tk.StringVar(value="; ".join(errors) if errors else "Draft only. Play a new key after changing sound; Cancel discards.")
        ttk.Label(pane,textvariable=self.status,wraplength=720).pack(anchor="w")
        row = ttk.Frame(pane); row.pack(fill="x",pady=(4,0))
        self.preview = ttk.Button(row,text="Hold test note" if live else "Hear test note")
        self.preview.pack(side="left")
        if live:
            self.preview.bind("<ButtonPress-1>",lambda _:self.hear())
            self.preview.bind("<ButtonRelease-1>",lambda _:self.release_preview())
            self.preview.bind("<Leave>",lambda _:self.release_preview())
            self.monitor_button=ttk.Button(row,text="Stop monitor" if self.live_context.get("running",False) else "Start monitor",
                                           command=self.live_context.get("toggle_monitor"))
            self.monitor_button.pack(side="left",padx=4)
            if self.live_context.get("cc_learn"):
                ttk.Button(row,text="CC Learn…",command=self.live_context["cc_learn"]).pack(side="left",padx=4)
            if self.live_context.get("panic"):
                ttk.Button(row,text="All notes off",command=self.live_context["panic"]).pack(side="left",padx=4)
        else:
            self.preview.configure(command=self.hear)
        ttk.Button(row,text="Cancel",command=self.cancel).pack(side="right")
        ttk.Button(row,text="Use draft",command=self.apply).pack(side="right",padx=4)
        if self.live_context.get("save"):
            ttk.Button(row,text="Save instrument",command=self.save).pack(side="right",padx=3)
        self.set_view()

    def open_wav(self):
        if not self.wav_context or self.wav_dialog is not None:
            return
        try:
            self.release_preview()
            self.stop_effect()
            transport, stop = self.wav_context
            stop()
            dialog = WavImportDialog(self.window, self.load_entry, transport, stop)
            self.wav_dialog = dialog
            def closed(event):
                if event.widget is dialog.window:
                    self.wav_dialog = None
            dialog.window.bind("<Destroy>", closed, add="+")
            return dialog
        except Exception as exc:
            self.status.set(str(exc))

    def set_view(self):
        mode=self.view.get()
        visible=("volume","period") if mode=="Both" else ("period",) if mode=="Pitch" else ("volume",)
        for panel in self.panels.values():
            panel.end_drag()
            panel.frame.pack_forget()
        for key in visible:
            panel=self.panels[key]
            panel.canvas.configure(height=280 if len(visible)==1 else 105)
            panel.frame.pack(fill="both",expand=True,pady=3)
        # Keep the control rows visible, even when the user resizes.
        # The default requested size remains below 850×590.
        self.window.update_idletasks()
        self.window.minsize(self.window.winfo_reqwidth(), max(350,self.window.winfo_reqheight()-100))

    def control_var(self,target):
        return getattr(self,target) if target in ("tone","noise","limit","fixed_velocity") else self.fields[target]

    def change_channel(self):
        self.stop_effect()
        self.release_preview()
        callback=self.live_context.get("channel_changed")
        if callback:callback()

    def monitor_state(self,running):
        if self.live:
            self.monitor_button.configure(text="Stop monitor" if running else "Start monitor")

    def refresh_presets(self):
        index=self.preset_box.current()
        selected=self.visible_entries[index] if 0<=index<len(self.visible_entries) else None
        self.visible_entries=filter_presets(self.entries,self.preset_group.get())
        labels=[]
        for entry in self.visible_entries:
            label=entry.name
            index=2
            while label in labels:
                label=f"{entry.name} ({index})";index+=1
            labels.append(label)
        self.preset_box.configure(values=labels)
        self.load_button.configure(state="normal" if labels else "disabled")
        if labels:
            index=next((i for i,e in enumerate(self.visible_entries) if e is selected),0)
            self.preset_box.current(index)
        else:
            self.preset_choice.set("")

    def load_selected(self):
        index=self.preset_box.current()
        if 0<=index<len(self.visible_entries):self.load_entry(self.visible_entries[index])

    def load_entry(self,entry):
        self.stop_effect()
        self.release_preview()
        entry=entry.validated()
        self.original=deepcopy(entry.instrument)
        self.loaded_name=entry.name
        self.tone.set(self.original["tone"]); self.noise.set(self.original["noise"])
        for key,var in self.fields.items():var.set(self.original.get(key,0))
        for panel in self.panels.values():panel.load(self.original)
        self.update_effect_buttons()
        self.status.set(f"Loaded {entry.name}. " + ("Hear SFX to play the full effect" if entry.is_effect
                        else "Play MIDI or Hold test note" if self.live else "Hear test note") + "; draft only.")

    def settings(self):
        inst = deepcopy(self.original)
        inst.update(tone=self.tone.get(),noise=self.noise.get(),
                    **{k:v.get() for k,v in self.fields.items()})
        if inst["period_offset"]==0 and "period_offset" not in self.original:
            inst.pop("period_offset")
        for panel in self.panels.values():
            panel.apply_to(inst)
        return validate_instrument(inst)

    def current_effect(self):
        return Preset(self.loaded_name or self.draft_name or "",self.settings()).validated()

    def update_effect_buttons(self):
        if self.wav_context:
            is_effect=(self.loaded_name or self.draft_name or "").casefold().startswith("sfx:")
            state="normal" if is_effect else "disabled"
            self.sfx_hear_button.configure(state=state)
            self.sfx_export_button.configure(state=state)

    def stop_effect(self):
        if self.effect_active:
            self.wav_context[0].stop()
            self.effect_active=False

    def hear_effect(self):
        try:
            self.release_preview()
            self.stop_effect()
            transport,stop=self.wav_context
            channel=(0 if self.live_context.get("voices",1)>1
                     else "ABC".index(self.channel.get()) if self.live else
                     self.live_context.get("preview_channel",0))
            effect=preview_effect(self.current_effect(),transport,stop,channel)
            self.effect_active=True
            self.status.set(f"Playing {effect.preset.name} · {effect.curve_ticks*20} ms; "
                            + ("restart monitor for MIDI." if self.live else "draft only."))
        except Exception as exc:
            self.status.set(str(exc))

    def export_sfx(self):
        try:
            entry=self.current_effect()
            folder=filedialog.askdirectory(parent=self.window,title="Export effect into a new subfolder")
            if folder:
                path=export_effect(folder,entry)
                self.status.set(f"Exported {path.name} · editable preset, lVGM, WAV and C table")
        except Exception as exc:
            self.status.set(str(exc))

    def hear(self):
        try:
            self.stop_effect()
            self.preview_on(self.settings())
            self.preview_active = True
        except Exception as exc:
            self.status.set(str(exc))

    def apply(self):
        try:
            self.apply_callback(self.settings())
        except Exception as exc:
            self.status.set(str(exc))
            return
        self.cancel()

    def save(self):
        """Validate and save directly; failure leaves the parent draft intact."""
        try:
            inst=self.settings()
            self.live_context["save"](inst,self.loaded_name)
            self.saved_to_project=True
            self.apply_callback(inst)
        except Exception as exc:
            self.status.set(str(exc))
            return
        self.cancel()

    def release_preview(self):
        if self.preview_active:
            self.preview_off()
            self.preview_active = False

    def cancel(self):
        if self.wav_dialog is not None:
            self.wav_dialog.cancel()
        self.stop_effect()
        self.release_preview()
        self.window.destroy()
        if self.parent.winfo_exists():
            self.parent.grab_set()
