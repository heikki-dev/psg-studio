"""PSG Studio: simple clip arrangement and exact register inspection."""
from pathlib import Path
import copy
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from project import Project, Clip, Note, STEPS, pitch_name, write_json, PIANO_LOW, PIANO_HIGH, PIANO_KEYS
from timeline import (Timeline, compile_project, compile_region, import_pt3, import_lvgm,
                      pitch_for_period, encode)
from audio import Transport, export_project
from library import MUSIC_DIR, discover_tracks, is_bundled_track
from drums import edit_hit, audition_hit
from drum_grid import DrumGrid
from midi_audition import MidiAudition
from note_editor import edit_note, remove_note, audition_pitch, audition_instrument, clip_index
from instrument_designer import InstrumentDesigner
from timing import parse_decimal, step_position
from instrument_library import Preset, available_name
from preset_picker import PresetPicker
from starter import midi_starter
from piano_roll import piano_notes, edit_piano_note
from free_recording import FreeRecording

BG="#20242c"; PANEL="#2b303b"; GRID="#424957"; FG="#e1e6ef"
COLORS=("#6ed5bf","#e6bd68","#95adf0")

class Studio:
    def __init__(self,root):
        self.root=root; self.project=Project(); self.reference=None; self.path=None
        self.library_path=None
        self.last_midi_port=""; self.last_midi_channel=1
        self.library=discover_tracks()
        self.clip=None; self.note=None; self.channel=0; self.position=0; self.origin=48
        self.drag=None; self.note_drag=None; self.note_move=None; self.undo_stack=[]; self.dirty=False
        self.key_x=0; self.ruler_y=0
        self.editor_mode=tk.StringVar(value="Tracks"); self.voice_choice=tk.StringVar(value="Auto")
        self.piano_playhead=None; self.piano_items={}
        self.transport=Transport(); self.playhead=None; self.audition=None
        self.play_scope=("song",); self.preview_origin_bar=0
        self.bpm=tk.StringVar(value="100"); self.swing=tk.StringVar(value="50"); self.bars=tk.StringVar(value="8")
        self.loop_start=tk.StringVar(value="1"); self.loop_end=tk.StringVar(value="8")
        self.loop=tk.BooleanVar(value=True); self.mutes=[tk.BooleanVar() for _ in range(3)]
        self.solos=[tk.BooleanVar() for _ in range(3)]
        self.cname=tk.StringVar(value="Clip"); self.cbar=tk.StringVar(value="1"); self.clen=tk.StringVar(value="1")
        self.instrument=tk.StringVar(value="Tone"); self.volume=tk.StringVar(value="12"); self.nlen=tk.StringVar(value="1")
        self.status=tk.StringVar(value="Ready. Double-click empty track space to create a clip.")
        self.detail=tk.StringVar(value="")
        root.title("PSG Studio"); root.geometry("1140x700"); root.minsize(850,590)
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.make_ui()
        self.sync_settings()
        self.refresh()
        self.playhead_job=root.after(40,self.update_playhead)
        root.bind("<Destroy>",self.on_destroy,add="+")

    def guarded(self,fn):
        def run(*args):
            try:
                if getattr(self, "free_record", None) and self.free_record.locked:
                    if fn == self.stop:
                        return self.free_record.stop()
                    if fn != self.close:
                        self.editor_mode.set("Piano")
                        self.status.set("Stop, Apply or Discard the free MIDI take first.")
                        return "break"
                return fn(*args)
            except Exception as e:
                self.status.set(str(e)); messagebox.showerror("PSG Studio",str(e),parent=self.root)
        return run

    def button(self,parent,text,command,**kw):
        return ttk.Button(parent,text=text,command=self.guarded(command),**kw)

    def make_ui(self):
        menu=tk.Menu(self.root); file=tk.Menu(menu,tearoff=False)
        for label, fn in (("New blank project",self.new),("New MIDI starter",self.new_midi_starter),("Open project / PT3 / lVGM",self.open_file),
                          ("Save project",self.save),("Save project as…",lambda:self.save(True)),
                          ("Export MSX + WAV…",self.export),("Exit",self.close)):
            file.add_command(label=label,command=self.guarded(fn))
        menu.add_cascade(label="File",menu=file); edit=tk.Menu(menu,tearoff=False)
        edit.add_command(label="Undo",command=self.guarded(self.undo)); edit.add_command(label="Delete selection",command=self.guarded(self.delete))
        menu.add_cascade(label="Edit",menu=edit)
        library=tk.Menu(menu,tearoff=False)
        for label,path in self.library:
            library.add_command(label=label,command=self.guarded(lambda p=path:self.load_path(p)))
        if not self.library:
            library.add_command(label="Open a local track…",command=self.guarded(self.open_file))
        menu.add_cascade(label="Track library",menu=library)
        self.root.configure(menu=menu)
        top=ttk.Frame(self.root,padding=6); top.pack(fill="x")
        for text,cmd in (("Play",self.play),("Stop",self.stop),("Open",self.open_file),
                         ("Save",self.save),("Export",self.export),("Undo",self.undo),("MIDI starter",self.new_midi_starter)):
            self.button(top,text,cmd).pack(side="left",padx=2)
        ttk.Checkbutton(top,text="Loop",variable=self.loop).pack(side="left",padx=5)
        self.mode_buttons=[]
        for mode in ("Tracks","Piano"):
            b=ttk.Radiobutton(top,text=mode,value=mode,variable=self.editor_mode,
                              command=self.guarded(self.change_editor_mode))
            b.pack(side="left",padx=2); self.mode_buttons.append(b)
        settings=ttk.Frame(self.root,padding=(6,0)); settings.pack(fill="x")
        for label,var,w in (("BPM",self.bpm,7),("Swing %",self.swing,6),("Bars",self.bars,4),("Loop from",self.loop_start,6),("to",self.loop_end,6)):
            ttk.Label(settings,text=label).pack(side="left",padx=(8,2)); ttk.Entry(settings,textvariable=var,width=w).pack(side="left")
        self.button(settings,"Apply",self.apply_settings).pack(side="left",padx=4)
        titlebar=ttk.Frame(self.root,padding=(8,2)); titlebar.pack(fill="x")
        self.header=ttk.Label(titlebar,font=("TkDefaultFont",11,"bold"))
        self.header.pack(side="left",fill="x",expand=True)
        self.button(titlebar,"Rename",self.rename).pack(side="left",padx=4)
        ttk.Label(titlebar,text="Track library:").pack(side="left",padx=(4,4))
        self.library_box=ttk.Combobox(titlebar,values=[n for n,_ in self.library],state="readonly",width=32)
        self.library_box.pack(side="left")
        self.library_box.bind("<<ComboboxSelected>>",self.guarded(
            lambda event:self.choose_library()))
        body=ttk.Frame(self.root,padding=(6,0)); body.pack(fill="x"); self.arr_body=body
        lhs=ttk.Frame(body,width=154); lhs.pack(side="left",fill="y"); lhs.pack_propagate(False)
        ttk.Label(lhs,text="PSG CHANNELS",padding=(4,9)).pack(anchor="w")
        for ch in range(3):
            row=ttk.Frame(lhs,height=52); row.pack(fill="x"); row.pack_propagate(False)
            ttk.Label(row,text=f"Channel {'ABC'[ch]}",font=("TkDefaultFont",10,"bold")).pack(anchor="w")
            ttk.Checkbutton(row,text="Mute",variable=self.mutes[ch],command=self.mix_changed).pack(side="left")
            ttk.Checkbutton(row,text="Solo",variable=self.solos[ch],command=self.mix_changed).pack(side="left")
        tframe=ttk.Frame(body); tframe.pack(side="left",fill="both",expand=True)
        self.arr=tk.Canvas(tframe,height=184,bg=BG,highlightthickness=0)
        self.arr.pack(fill="x",expand=True)
        h=ttk.Scrollbar(tframe,orient="horizontal",command=self.arr.xview); h.pack(fill="x")
        self.arr.configure(xscrollcommand=h.set)
        self.arr.bind("<Button-1>",self.guarded(self.arr_click))
        self.arr.bind("<Double-Button-1>",self.guarded(self.arr_double))
        self.arr.bind("<ButtonRelease-1>",self.guarded(self.arr_release))
        self.arr.bind("<Motion>",lambda e:None)
        controls=ttk.Frame(self.root,padding=5); controls.pack(fill="x"); self.controls=controls
        self.piano_tools=ttk.Frame(controls)
        ttk.Label(self.piano_tools,text="Voice").pack(side="left")
        ttk.Combobox(self.piano_tools,textvariable=self.voice_choice,state="readonly",
                     values=("Auto","A","B","C"),width=6).pack(side="left",padx=4)
        for ch,color in enumerate(COLORS):
            tk.Label(self.piano_tools,text="ABC"[ch],bg=color,fg=BG,width=2).pack(side="left",padx=(8,1))
            ttk.Checkbutton(self.piano_tools,text="M",variable=self.mutes[ch],command=self.mix_changed).pack(side="left")
            ttk.Checkbutton(self.piano_tools,text="S",variable=self.solos[ch],command=self.mix_changed).pack(side="left")
        ttk.Label(self.piano_tools,text="M = mute, S = solo").pack(side="left",padx=6)
        self.arr_controls=ttk.Frame(controls); self.arr_controls.pack(fill="x")
        for label,cmd in (("Add clip",self.add_clip),("Duplicate →",self.duplicate_clip),("Delete",self.delete_clip)):
            self.button(self.arr_controls,label,cmd).pack(side="left",padx=2)
        for label,var,w in (("Name",self.cname,15),("Start bar",self.cbar,5),("Length",self.clen,5)):
            ttk.Label(self.arr_controls,text=label).pack(side="left",padx=(7,2))
            ttk.Entry(self.arr_controls,textvariable=var,width=w).pack(side="left")
        self.button(self.arr_controls,"Apply clip",self.apply_clip).pack(side="left",padx=3)
        self.preview_controls=ttk.Frame(controls)
        self.preview_controls.pack(fill="x",pady=(3,0))
        for label,cmd in (("Preview bar",self.play_bar),("Preview clip",self.play_clip),
                          ("Drum grid…",self.drum_grid),("MIDI audition…",self.midi_audition)):
            b=self.button(self.preview_controls,label,cmd); b.pack(side="left",padx=2)
            if label=="Preview clip": self.preview_clip_button=b
            if label=="Drum grid…": self.drum_grid_button=b
        ttk.Label(self.preview_controls,text="Mixed preview").pack(side="left",padx=8)
        self.free_record=FreeRecording(self,controls)
        self.import_controls=ttk.Frame(controls)
        ttk.Label(self.import_controls,text="Exact register view: range in 50 Hz ticks").pack(side="left")
        self.rstart=tk.StringVar(value="0"); self.rloop=tk.StringVar(value="0"); self.rend=tk.StringVar(value="1")
        for label,var in (("Start",self.rstart),("Loop",self.rloop),("End",self.rend)):
            ttk.Label(self.import_controls,text=label).pack(side="left",padx=(8,2))
            ttk.Entry(self.import_controls,textvariable=var,width=7).pack(side="left")
        self.button(self.import_controls,"Apply range",self.trim).pack(side="left",padx=4)
        self.import_actions=ttk.Frame(controls)
        self.button(self.import_actions,"Commit mutes",self.commit_mutes).pack(side="left",padx=4)
        self.button(self.import_actions,"Repeat range",self.repeat_range).pack(side="left",padx=4)
        self.button(self.import_actions,"Edit channel…",self.edit_channel_dialog).pack(side="left",padx=4)
        lower=ttk.Frame(self.root,padding=(6,1)); lower.pack(fill="both",expand=True)
        bar=ttk.Frame(lower); bar.pack(fill="x")
        ttk.Label(bar,textvariable=self.detail,font=("TkDefaultFont",10,"bold")).pack(side="left")
        self.note_controls=ttk.Frame(lower); self.note_controls.pack(fill="x")
        ttk.Label(self.note_controls,text="Instrument").pack(side="left")
        self.instruments=ttk.Combobox(self.note_controls,textvariable=self.instrument,state="readonly",width=14)
        self.instruments.pack(side="left",padx=4)
        ttk.Label(self.note_controls,text="Volume").pack(side="left")
        ttk.Spinbox(self.note_controls,from_=0,to=15,textvariable=self.volume,width=4).pack(side="left")
        ttk.Label(self.note_controls,text="Steps").pack(side="left",padx=(5,0))
        ttk.Spinbox(self.note_controls,from_=1,to=128,textvariable=self.nlen,width=4).pack(side="left")
        self.button(self.note_controls,"Apply note",self.apply_note).pack(side="left",padx=4)
        self.button(self.note_controls,"Instrument…",self.instrument_dialog).pack(side="left")
        self.button(self.note_controls,"Hear note",self.hear_selected_note).pack(side="left",padx=3)
        self.button(self.note_controls,"Copy note",self.copy_note).pack(side="left",padx=3)
        pf=ttk.Frame(lower); pf.pack(fill="both",expand=True)
        self.piano=tk.Canvas(pf,bg=BG,highlightthickness=0)
        self.piano.grid(row=0,column=0,sticky="nsew")
        pf.rowconfigure(0,weight=1); pf.columnconfigure(0,weight=1)
        v=ttk.Scrollbar(pf,orient="vertical",command=self.piano.yview); v.grid(row=0,column=1,sticky="ns")
        h=ttk.Scrollbar(pf,orient="horizontal",command=self.piano.xview); h.grid(row=1,column=0,sticky="ew")
        def sync_x(first,last):
            h.set(first,last)
            self.pin_piano()
        def sync_y(first,last):
            v.set(first,last)
            self.pin_piano()
        self.piano.configure(xscrollcommand=sync_x,yscrollcommand=sync_y)
        for key in ("Left","Right","Up","Down"):
            self.piano.bind("<"+key+">",self.guarded(self.note_key))
            self.piano.bind("<Shift-"+key+">",self.guarded(self.note_key))
        self.piano.bind("<Control-d>",self.guarded(lambda e:self.copy_note() or "break"))
        self.piano.bind("<Delete>",self.guarded(lambda e:self.delete_note() or "break"))
        self.piano.bind("<Button-1>",self.guarded(self.note_click)); self.piano.bind("<ButtonRelease-1>",self.guarded(self.note_release))
        self.piano.bind("<Button-3>",self.guarded(self.note_delete_at))
        self.piano.bind("<MouseWheel>",lambda e:self.piano.yview_scroll(-int(e.delta/120)*3,"units"))
        self.piano.bind("<Button-4>",lambda e:self.piano.yview_scroll(-3,"units"))
        self.piano.bind("<Button-5>",lambda e:self.piano.yview_scroll(3,"units"))
        ttk.Label(self.root,textvariable=self.status,relief="sunken",anchor="w",padding=5).pack(fill="x")
        self.root.bind("<Control-s>",self.guarded(lambda e:self.save()))
        self.root.bind("<Control-o>",self.guarded(lambda e:self.open_file()))
        self.root.bind("<Control-z>",self.guarded(lambda e:self.undo()))
        self.root.bind("<space>",self.on_space); self.root.bind("<Delete>",self.on_delete)
        self.root.after_idle(lambda:self.piano.yview_moveto(.40))

    def on_space(self,event):
        if isinstance(event.widget,(ttk.Entry,tk.Entry,ttk.Spinbox,ttk.Combobox)): return
        if self.free_record.locked:
            self.free_record.safe(self.free_record.stop)()
        else:
            self.guarded(self.play if self.transport.done else self.stop)()
        return "break"
    def on_delete(self,event):
        if not isinstance(event.widget,(ttk.Entry,tk.Entry,ttk.Spinbox)): self.guarded(self.delete)()

    def snapshot(self):
        self.undo_stack.append((copy.deepcopy(self.project),copy.deepcopy(self.reference)))
        self.undo_stack=self.undo_stack[-24:]; self.dirty=True; self.stop()

    def undo(self):
        if self.undo_stack:
            self.stop(); self.project,self.reference=self.undo_stack.pop()
            self.clip=self.note=None; self.sync_settings(); self.refresh(); self.dirty=True

    def confirm_discard(self):
        return not self.dirty or messagebox.askyesno("Unsaved work","Discard the unsaved changes?",parent=self.root)

    def rename(self):
        title=self.reference.title if self.reference else self.project.title
        value=simpledialog.askstring("Track title","Title",initialvalue=title,parent=self.root)
        if value and value.strip():
            self.snapshot()
            if self.reference: self.reference.title=value.strip()
            else: self.project.title=value.strip()
            self.refresh()

    def new(self):
        if not self.confirm_discard(): return
        self.stop(); self.project=Project(); self.reference=None; self.path=None; self.library_path=None; self.undo_stack=[]
        self.clip=self.note=None; self.dirty=False; self.position=0; self.sync_library(); self.sync_settings(); self.refresh()

    def new_midi_starter(self):
        if not self.confirm_discard():
            return
        self.stop()
        self.project=midi_starter()
        self.reference=self.path=self.library_path=None
        self.undo_stack=[]; self.dirty=False
        self.clip=self.project.clips[1]; self.note=None
        self.channel=1; self.position=0
        self.drag=self.note_drag=self.note_move=None
        self.cname.set(self.clip.name); self.cbar.set("1"); self.clen.set(str(self.clip.bars))
        self.instrument.set("Organ"); self.volume.set("12"); self.nlen.set("1")
        self.loop.set(True)
        for variable in self.mutes+self.solos:
            variable.set(False)
        self.sync_library(); self.sync_settings(); self.refresh(); self.reveal_clip()
        self.status.set("MIDI starter: bass A, empty melody B, drums C. Open MIDI audition to play or record.")
        return self.project

    def open_file(self):
        path=filedialog.askopenfilename(parent=self.root,initialdir=MUSIC_DIR if MUSIC_DIR.is_dir() else Path.home(),
                   filetypes=[("Supported files","*.json *.pt3 *.lvgm"),("All files","*.*")])
        if path: self.load_path(Path(path))

    def sync_library(self):
        self.library_box.set(next((label for label,path in self.library if path==self.library_path),""))

    def choose_library(self):
        index=self.library_box.current()
        if index>=0:
            try: self.load_path(self.library[index][1])
            finally: self.sync_library()

    def load_path(self,path,confirm=True):
        if confirm and not self.confirm_discard(): return
        self.stop(); path=Path(path); ref=None; project=Project()
        if path.suffix.lower()==".lvgm": ref=import_lvgm(path)
        elif path.suffix.lower()==".pt3": ref=import_pt3(path)
        elif path.suffix.lower()==".json":
            d=json.loads(path.read_text(encoding="utf-8"))
            if isinstance(d,dict) and d.get("kind")=="registers": ref=Timeline.from_data(d)
            elif isinstance(d,dict): project=Project.from_data(d)
            else: raise ValueError("This is not a PSG Studio project. Open the corresponding PT3 or lVGM source instead.")
        else: raise ValueError("Unsupported file")
        self.project,self.reference=project,ref; self.path=path if path.suffix.lower()==".json" and not is_bundled_track(path) else None
        self.library_path=next((p for _,p in self.library if p.resolve()==path.resolve()),None)
        self.sync_library()
        self.clip=self.note=None; self.drag=self.note_drag=self.note_move=None; self.undo_stack=[]; self.dirty=False; self.position=0
        self.sync_settings(); self.refresh()
        if is_bundled_track(path) and not ref:
            self.status.set("Opened editable example. Save creates your own project copy.")
        else:
            self.status.set(f"Opened {path.name}. Existing source files are not changed.")

    def data(self):
        return self.reference.data() if self.reference else self.project.json_data()

    def save(self,force=False):
        if force or not self.path:
            path=filedialog.asksaveasfilename(parent=self.root,defaultextension=".psgproj.json",
                   filetypes=[("PSG project","*.psgproj.json")],initialfile=(self.reference.title if self.reference else self.project.title)+".psgproj.json")
            if not path: return
            self.path=Path(path)
        write_json(self.path,self.data()); self.dirty=False; self.status.set("Saved "+self.path.name)

    def close(self):
        if self.free_record.locked and not messagebox.askyesno(
                "Free MIDI take", "Discard the free MIDI take and exit?", parent=self.root):
            return
        if self.confirm_discard():
            if self.audition:
                self.audition.close()
                if self.audition: return
            self.free_record.shutdown(); self.stop(); self.root.destroy()

    def sync_settings(self):
        p=self.project
        self.bpm.set(str(p.bpm)); self.swing.set(str(p.swing)); self.bars.set(str(p.bars)); self.loop_start.set(str(p.loop_start+1)); self.loop_end.set(str(p.loop_end))
        if self.reference:
            self.bpm.set("—"); self.swing.set("—"); self.bars.set("—"); self.loop_start.set("—"); self.loop_end.set("—")
            self.rstart.set("0"); self.rloop.set(str(self.reference.intro)); self.rend.set(str(len(self.reference.frames)))
        self.instruments.configure(values=tuple(p.instruments))
        if self.instrument.get() not in p.instruments:
            self.instrument.set(next(iter(p.instruments),""))

    def apply_settings(self):
        if self.reference: raise ValueError("Imported register tracks use 50 Hz ticks; use Apply range.")
        p=copy.deepcopy(self.project)
        p.bpm=parse_decimal(self.bpm.get(),30,240,"BPM"); p.swing=parse_decimal(self.swing.get(),50,75,"Swing %"); p.bars=int(self.bars.get()); p.loop_start=int(self.loop_start.get())-1; p.loop_end=int(self.loop_end.get())
        compile_project(p); self.snapshot(); self.project=p; self.clip=self.note=None; self.sync_settings(); self.refresh()

    def timeline(self):
        return self.reference or compile_project(self.project)
    def muted(self):
        solo=[i for i,v in enumerate(self.solos) if v.get()]
        return [ch for ch in range(3) if self.mutes[ch].get() or (solo and ch not in solo)]
    def mix_changed(self):
        if self.free_record.locked: return
        was_playing=not self.transport.done
        scope=self.play_scope
        self.stop()
        if was_playing: self.guarded(lambda:self._play_scope(scope))()

    def play(self):
        self._play_scope(("song",))

    def play_bar(self,bar=None):
        bar=self.position if bar is None else bar
        self._play_scope(("region",bar,bar+1))

    def play_clip(self):
        if not self.clip or self.reference:
            raise ValueError("Select an editable clip to preview")
        self._play_scope(("region",self.clip.bar,self.clip.bar+self.clip.bars))

    def hear_drum(self,kind,volume):
        self._play_scope(("hit",self.channel,kind,volume))

    def _play_scope(self,scope):
        self.stop()
        kind=scope[0]
        if kind=="song":
            timeline=self.timeline().mute(self.muted())
            label=f"Song: {timeline.title}"
            origin=0; loop=self.loop.get()
        elif kind=="region":
            if self.reference: raise ValueError("Short bar previews require an editable arrangement")
            start,end=scope[1:]
            timeline=compile_region(self.project,start,end).mute(self.muted())
            label=f"Bar {start+1}" if end==start+1 else f"Bars {start+1}–{end}"
            origin=start; loop=self.loop.get()
        elif kind=="hit":
            if self.reference: raise ValueError("Choose an editable channel first")
            channel,hit,volume=scope[1:]
            timeline=audition_hit(self.project,channel,hit,volume)
            label=f"Isolated {hit} · PSG {'ABC'[channel]}"
            origin=None; loop=False
        elif kind=="pitch":
            if self.reference: raise ValueError("Pitch preview requires an editable clip")
            channel,pitch,instrument,volume=scope[1:]
            timeline=audition_pitch(self.project,channel,pitch,instrument,volume)
            label=f"PSG {'ABC'[channel]} · {pitch_name(pitch)} · {instrument}"
            origin=None; loop=False
        else:
            raise ValueError("Unknown preview scope")
        self.status.set("Rendering preview…"); self.root.update_idletasks()
        self.transport.start(timeline,loop)
        self.play_scope=scope; self.preview_origin_bar=origin
        self.status.set(f"Playing {label} | {timeline.loop_ticks/50:.2f} s"+(" loop" if loop else ""))

    def stop(self):
        self.transport.stop()
        if self.playhead: self.arr.delete(self.playhead); self.playhead=None
        if self.piano_playhead: self.piano.delete(self.piano_playhead); self.piano_playhead=None

    def on_destroy(self,event):
        if event.widget is self.root:
            self.root.after_cancel(self.playhead_job)
            self.free_record.shutdown()

    def update_playhead(self):
        self.root.after_cancel(self.playhead_job)
        x=None
        monitor=self.audition.monitor if self.audition else None
        if monitor and monitor.running and monitor.backing is not None:
            backing=monitor.backing
            frames, _, _=monitor.playback_state()
            tick=frames%backing.ticks
            x=step_position(backing.start_tick+tick,backing.grid)*self.ax_scale/STEPS
        elif monitor and monitor.running and getattr(monitor.take,"polyphonic",False):
            take=monitor.take
            frames,_,_=monitor.playback_state()
            tick=frames%take.ticks
            x=step_position(take.start_tick+tick,take.absolute_grid)*self.ax_scale/STEPS
        elif (not self.transport.done and self.free_record.prepared is not None
              and not self.free_record.preview_dirty):
            x=step_position(self.transport.tick(),self.free_record.preview_grid)*self.ax_scale/STEPS
        elif not self.transport.done and self.preview_origin_bar is not None:
            tick=self.transport.tick()
            x=tick*self.ax_scale if self.reference else (
                step_position(self.beat_grid[self.preview_origin_bar*STEPS]+tick,self.beat_grid)
                *self.ax_scale/STEPS)
        if x is not None:
            if self.playhead: self.arr.delete(self.playhead)
            self.playhead=self.arr.create_line(x,0,x,184,fill="#fb716d",width=2)
        elif self.playhead: self.arr.delete(self.playhead); self.playhead=None
        if self.piano_playhead: self.piano.delete(self.piano_playhead); self.piano_playhead=None
        if x is not None and self.combined_piano():
            px=52+x*STEPS/self.ax_scale*self.px
            self.piano_playhead=self.piano.create_line(px,24,px,PIANO_KEYS*14+24,fill="#fb716d",width=2)
            self.pin_piano()
        self.playhead_job=self.root.after(40,self.update_playhead)

    def midi_audition(self):
        if self.reference or not self.project.instruments:
            raise ValueError("Use an editable arrangement with an instrument for audition")
        if self.audition:
            self.audition.window.lift()
            return self.audition
        self.stop()
        self.free_record.disconnect()
        self.audition=MidiAudition(self)
        return self.audition

    def drum_grid(self):
        if self.reference or not self.clip:
            raise ValueError("Select or create an editable clip first")
        self.channel=self.clip.channel
        return DrumGrid(self)

    def edit_drum_hit(self,step,kind,volume):
        if self.reference or not self.clip:
            raise ValueError("Select an editable clip first")
        candidate,index=edit_hit(self.project,self.clip,step,kind,volume)
        self.snapshot()
        self.project=candidate; self.clip=candidate.clips[index]; self.note=None
        self.instruments.configure(values=tuple(self.project.instruments))
        self.refresh()
        self.status.set("Drum step updated. Preview the bar to hear the mix.")

    def export(self):
        path=filedialog.askdirectory(parent=self.root,title="Export to a new folder")
        if not path: return
        self.status.set("Encoding and rendering export…"); self.root.update_idletasks()
        # Mute/solo are preview only; explicit Commit mutes affects reference.
        name,size=export_project(path,self.timeline(),self.data())
        self.status.set(f"Exported {name}: {size}/8173 bytes lVGM, project, header, metadata, WAV.gz")

    def combined_piano(self):
        return not self.reference and self.editor_mode.get()=="Piano"

    def change_editor_mode(self):
        self.note_drag=self.note_move=self.drag=None
        self.stop()
        self.refresh()
        self.root.update_idletasks()
        if self.combined_piano():
            self.reveal_piano_note(center=True)
            self.status.set("Click/drag to place notes. Auto picks a free voice; right-click deletes.")
        else:
            if self.clip: self.reveal_clip()
            self.status.set("Select a clip, or double-click empty track space to create one.")

    def piano_voice(self):
        value=self.voice_choice.get()
        return None if value=="Auto" else "ABC".index(value)

    def refresh(self):
        self.arr.delete("all"); self.piano.delete("all"); self.key_x=self.ruler_y=0
        self.playhead=self.piano_playhead=None; self.piano_items={}
        if self.reference: self.editor_mode.set("Tracks")
        for button in self.mode_buttons:
            button.configure(state="disabled" if self.reference else "normal")
        self.free_record.show(self.combined_piano())
        if self.combined_piano():
            self.arr_body.pack_forget()
            if self.preview_controls.winfo_manager():
                self.piano_tools.pack(fill="x",before=self.preview_controls)
            else:
                self.piano_tools.pack(fill="x")
            self.preview_clip_button.pack_forget(); self.drum_grid_button.pack_forget()
        else:
            if not self.arr_body.winfo_manager():
                self.arr_body.pack(fill="x",before=self.controls)
            self.piano_tools.pack_forget()
            if not self.preview_clip_button.winfo_manager():
                self.preview_clip_button.pack(side="left",padx=2,after=self.preview_controls.winfo_children()[0])
            if not self.drum_grid_button.winfo_manager():
                self.drum_grid_button.pack(side="left",padx=2,after=self.preview_clip_button)
        if self.reference:
            t=self.reference; self.ax_scale=.55
            self.header.configure(text=f"{t.title}  |  {t.source.upper()} · {len(t.frames)/50:.2f} s total · {t.loop_ticks/50:.2f} s loop")
            self.arr_controls.pack_forget(); self.preview_controls.pack_forget(); self.import_controls.pack(fill="x"); self.import_actions.pack(fill="x"); self.note_controls.pack_forget()
            width=max(700,len(t.frames)*self.ax_scale)
            self.arr.configure(scrollregion=(0,0,width,184))
            self.draw_ruler(width,200*self.ax_scale,lambda j:f"{j*4}s")
            self.draw_imported_arr(t)
            self.draw_reference_piano()
        else:
            p=self.project; self.ax_scale=112
            self.beat_grid=p.grid()
            self.header.configure(text=f"{p.title}  |  50 Hz PSG · 3 channels · {p.bpm} BPM"+(f" · swing {p.swing}%" if p.swing!=50 else ""))
            self.import_controls.pack_forget(); self.import_actions.pack_forget()
            if not self.combined_piano():
                if self.preview_controls.winfo_manager():
                    self.arr_controls.pack(fill="x",before=self.preview_controls)
                else:
                    self.arr_controls.pack(fill="x")
            self.preview_controls.pack(fill="x"); self.note_controls.pack(fill="x",before=self.piano.master)
            width=max(700,p.bars*self.ax_scale); self.arr.configure(scrollregion=(0,0,width,184))
            self.draw_ruler(width,self.ax_scale,lambda j:str(j+1))
            self.arr.create_rectangle(p.loop_start*self.ax_scale,2,p.loop_end*self.ax_scale,20,outline="#8ee5b1",width=2)
            for c in p.clips:
                x=c.bar*self.ax_scale; y=24+c.channel*53
                self.arr.create_rectangle(x+2,y+2,x+c.bars*self.ax_scale-2,y+48,fill=COLORS[c.channel],
                  outline="#ffffff" if c is self.clip else COLORS[c.channel],width=3 if c is self.clip else 1)
                self.arr.create_text(x+8,y+12,text=c.name[:20],anchor="w",fill=BG,font=("TkDefaultFont",10,"bold"))
                for n in c.notes:
                    a=x+n.step*self.ax_scale/STEPS
                    self.arr.create_line(a,y+43-(n.pitch%24),a+n.length*self.ax_scale/STEPS,y+43-(n.pitch%24),fill=BG,width=2)
            if self.combined_piano():
                self.arr_controls.pack_forget()
                self.draw_combined_piano()
            else:
                self.draw_edit_piano()
        self.root.title("PSG Studio | "+(self.reference.title if self.reference else self.project.title)+(" *" if self.dirty else ""))

    def draw_ruler(self,width,step,label):
        for ch in range(3):
            y=24+ch*53; self.arr.create_rectangle(0,y,width,y+52,fill=PANEL,outline=GRID)
        for j in range(int(width/step)+1):
            x=j*step; self.arr.create_line(x,0,x,184,fill=GRID)
            self.arr.create_text(x+5,10,text=label(j),fill=FG,anchor="w")
    def arr_click(self,e):
        x=self.arr.canvasx(e.x); ch=max(0,min(2,(e.y-24)//53))
        self.channel=ch
        if self.reference:
            self.position=max(0,min(len(self.reference.frames)-1,int(x/self.ax_scale)))//200*200
            self.rstart.set(str(self.position)); self.rend.set(str(min(len(self.reference.frames),self.position+200)))
            self.rloop.set(str(self.position))
            self.refresh(); return
        self.position=max(0,min(self.project.bars-1,int(x/self.ax_scale)))
        previous=self.clip
        self.clip=next((c for c in self.project.clips if c.channel==ch and c.bar<=self.position<c.bar+c.bars),None)
        self.note=None
        self.drag=(self.clip,self.position) if self.clip else None
        if self.clip:
            self.cname.set(self.clip.name); self.cbar.set(str(self.clip.bar+1)); self.clen.set(str(self.clip.bars))
        self.refresh()
        if self.clip is not previous and self.clip:
            self.reveal_clip()
    def arr_release(self,e):
        if not self.drag or self.reference: return
        clip,clicked=self.drag; self.drag=None
        pos=max(0,min(self.project.bars-1,int(self.arr.canvasx(e.x)/self.ax_scale)))
        if pos==clicked: return
        self.change_clip(clip,bar=clip.bar+pos-clicked)
    def arr_double(self,e):
        if not self.reference and self.clip is None: self.add_clip()
    def add_clip(self):
        if self.reference: return
        candidate=copy.deepcopy(self.project)
        candidate.add_clip(Clip(self.channel,self.position,name=f"Clip {len(self.project.clips)+1}"))
        self.select_candidate(candidate,len(candidate.clips)-1)
    def duplicate_clip(self):
        if not self.clip: return
        candidate=copy.deepcopy(self.project)
        source=candidate.clips[clip_index(self.project,self.clip)]
        clone=candidate.clone_clip(source,source.bar+source.bars)
        compile_region(candidate,clone.bar,clone.bar+clone.bars)
        self.select_candidate(candidate,len(candidate.clips)-1)
    def apply_clip(self):
        if not self.clip: return
        self.change_clip(self.clip,name=self.cname.get(),bar=int(self.cbar.get())-1,bars=int(self.clen.get()))
    def delete_clip(self):
        if not self.clip: return
        self.snapshot(); self.project.clips.remove(self.clip); self.clip=self.note=None; self.refresh()
    def delete(self):
        if self.note and self.clip:
            self.delete_note()
        elif not self.combined_piano(): self.delete_clip()

    def piano_grid(self,width,unit,label,spacing=1):
        self.piano.configure(scrollregion=(0,0,width,PIANO_KEYS*14+24))
        self.piano.create_rectangle(0,0,width,24,fill=BG,outline="",tags=("time_ruler",))
        for pitch in range(PIANO_HIGH,PIANO_LOW-1,-1):
            y=24+(PIANO_HIGH-pitch)*14
            black=pitch%12 in (1,3,6,8,10)
            self.piano.create_rectangle(0,y,width,y+14,fill="#232831" if black else "#303641",outline="#3a414c")
            self.piano.create_rectangle(0,y,52,y+14,fill="#31353c" if black else "#ccd2db",outline=BG,tags=("pitch_keys",))
            if pitch%12==0 or not black:
                self.piano.create_text(4,y+7,text=pitch_name(pitch),anchor="w",fill=FG if black else BG,font=("TkDefaultFont",8),tags=("pitch_keys",))
        for i in range(0,int((width-52)/unit)+1,spacing):
            x=52+i*unit
            self.piano.create_line(x,24,x,PIANO_KEYS*14+24,fill=GRID)
            text=label(i)
            if text: self.piano.create_text(x+2,10,text=text,anchor="w",fill=FG,font=("TkDefaultFont",8),tags=("time_ruler",))

    def draw_edit_piano(self):
        self.px=24
        if not self.clip:
            self.piano.configure(scrollregion=(0,0,700,400))
            self.piano.xview_moveto(0); self.piano.yview_moveto(0)
            self.detail.set("Select a clip to edit its notes")
            self.piano.create_text(30,40,text="Double-click an empty arrangement slot to add a clip.",anchor="w",fill=FG)
            return
        c=self.clip
        self.detail.set(f"Channel {'ABC'[c.channel]} · {c.name} | musical grid, swing {self.project.swing}% | arrows move, Shift+Left/Right resize")
        self.piano_grid(52+c.bars*STEPS*self.px,self.px,lambda i:f"{i//STEPS+1}.{i%STEPS//4+1}" if i%4==0 else "")
        for n in c.notes:
            x=52+n.step*self.px; y=24+(PIANO_HIGH-n.pitch)*14
            self.piano.create_rectangle(x+1,y+1,x+n.length*self.px-1,y+13,fill=COLORS[c.channel],
                                       outline="#fff" if n is self.note else BG,width=2)
        self.pin_piano()
    def show_free_take(self, prepared):
        """Render a read-only candidate in the same roll, not in the score."""
        self.piano.delete("all")
        self.piano_playhead=None
        self.piano_items={}
        self.key_x=self.ruler_y=0
        self.draw_combined_piano(prepared.project, pending=True)
        self.root.update_idletasks()
        notes=piano_notes(prepared.project)
        if notes:
            pitch=notes[0].pitch
            h=max(80,self.piano.winfo_height())
            self.piano.yview_moveto(max(0,24+(PIANO_HIGH-pitch)*14-h/2)/(PIANO_KEYS*14+24))
        self.piano.xview_moveto(0)
        self.pin_piano()

    def draw_combined_piano(self, project=None, pending=False):
        self.px=24
        project=self.project if project is None else project
        selected=f" · PSG {'ABC'[self.clip.channel]} {pitch_name(self.note.pitch)}" if self.note and self.clip else ""
        self.detail.set("Proposed take (read-only) | Apply take to edit" if pending else
                        "Piano"+selected+" | drag notes or right edge to resize")
        self.piano_grid(52+project.bars*STEPS*self.px,self.px,
                        lambda i:f"{i//STEPS+1}.{i%STEPS//4+1}" if i%4==0 else "")
        if pending:
            self.piano.create_rectangle(52+project.loop_start*STEPS*self.px,1,
                52+project.loop_end*STEPS*self.px,23,outline="#8ee5b1",width=2,tags=("time_ruler",))
        notes=piano_notes(project)
        active={}
        unisons=set()
        # Notes are sorted by start; at most 3 intervals can overlap.
        for n in notes:
            lane=[other for other in active.get(n.pitch,()) if other.step+other.length>n.step]
            if lane:
                unisons.add(n)
                unisons.update(lane)
            lane.append(n)
            active[n.pitch]=lane
        for n in notes:
            c=project.clips[n.clip_index]; note=c.notes[n.note_index]
            x=52+n.step*self.px; y=24+(PIANO_HIGH-n.pitch)*14
            # A unison shares the pitch row, but not a rectangle or a hit target.
            overlap=n in unisons
            low,high=(1+4*n.channel,5+4*n.channel) if overlap else (1,13)
            item=self.piano.create_rectangle(x+1,y+low,x+n.length*self.px-1,y+high,
                    fill=COLORS[n.channel],outline="#fff" if note is self.note else BG,
                    width=1 if overlap else 2,tags=("piano_note",))
            if not pending: self.piano_items[item]=(c,note)
        self.pin_piano()

    def reveal_piano_note(self,center=False):
        if not self.combined_piano(): return
        step=self.clip.bar*STEPS+self.note.step if self.note and self.clip else self.position*STEPS
        pitch=self.note.pitch if self.note else 60
        # Do not jump the view when a click changes which voice/clip is selected.
        x=52+step*self.px; y=24+(PIANO_HIGH-pitch)*14
        w=max(100,self.piano.winfo_width()); h=max(80,self.piano.winfo_height())
        if center or not self.piano.canvasx(52)<=x<self.piano.canvasx(w-10):
            self.piano.xview_moveto(max(0,x-w/2)/(52+self.project.bars*STEPS*self.px))
        if center or not self.piano.canvasy(24)<=y<self.piano.canvasy(h-14):
            self.piano.yview_moveto(max(0,y-h/2)/(PIANO_KEYS*14+24))

    def piano_hit(self,e):
        x=self.piano.canvasx(e.x); y=self.piano.canvasy(e.y)
        for item in reversed(self.piano.find_overlapping(x,y,x,y)):
            if item in self.piano_items:
                return self.piano_items[item]
        return None

    def piano_coords(self,e):
        return int((self.piano.canvasx(e.x)-52)//self.px),PIANO_HIGH-int((self.piano.canvasy(e.y)-24)//14)
    def pin_piano(self):
        # Keep pitch keys and time ruler visible while scrolling the note grid.
        x=max(0,self.piano.canvasx(0)); y=max(0,self.piano.canvasy(0))
        self.piano.move("pitch_keys",x-self.key_x,0)
        self.piano.move("time_ruler",0,y-self.ruler_y)
        self.key_x=x; self.ruler_y=y
        self.piano.tag_raise("pitch_keys")
        self.piano.tag_raise("time_ruler")

    def select_candidate(self,candidate,ci,ni=None):
        if candidate==self.project:
            return
        new_clip=self.clip is None or ci!=clip_index(self.project,self.clip)
        self.snapshot()
        self.project=candidate
        self.clip=candidate.clips[ci]
        self.channel=self.clip.channel
        if new_clip or not self.clip.bar<=self.position<self.clip.bar+self.clip.bars:
            self.position=self.clip.bar
        self.note=self.clip.notes[ni] if ni is not None else None
        if self.combined_piano() and self.note:
            self.position=self.clip.bar+self.note.step//STEPS
        self.cname.set(self.clip.name); self.cbar.set(str(self.clip.bar+1)); self.clen.set(str(self.clip.bars))
        self.sync_note_fields()
        self.refresh()
        if self.combined_piano():
            self.reveal_piano_note()
        elif new_clip:
            self.reveal_clip()

    def reveal_clip(self):
        if self.combined_piano():
            self.reveal_piano_note(center=True)
            return
        self.piano.xview_moveto(0)
        pitches=sorted(n.pitch for n in self.clip.notes)
        pitch=pitches[len(pitches)//2] if pitches else 60
        self.piano.yview_moveto(max(0,(PIANO_HIGH-pitch)*14-self.piano.winfo_height()/2)/(PIANO_KEYS*14+24))

    def change_clip(self,clip,**changes):
        ci=clip_index(self.project,clip)
        candidate=copy.deepcopy(self.project)
        target=candidate.clips[ci]
        candidate.edit_clip(target,**changes)
        if (target.bar,target.bars)!=(clip.bar,clip.bars):
            compile_region(candidate,target.bar,target.bar+target.bars)
        self.select_candidate(candidate,ci)

    def sync_note_fields(self):
        if self.note:
            self.instrument.set(self.note.instrument)
            self.volume.set(str(self.note.volume)); self.nlen.set(str(self.note.length))

    def note_click(self,e):
        if self.reference or (not self.combined_piano() and not self.clip): return
        self.piano.focus_set()
        self.note_drag=self.note_move=None
        step,pitch=self.piano_coords(e)
        if e.y<24:
            if self.combined_piano() and 0<=step<self.project.bars*STEPS and e.x>=52:
                self.position=step//STEPS
                self.status.set(f"Preview bar {self.position+1}")
            return
        if e.x<52:
            if PIANO_LOW<=pitch<=PIANO_HIGH:
                self.hear_pitch(pitch)
            return
        if self.combined_piano():
            if not 0<=step<self.project.bars*STEPS or not PIANO_LOW<=pitch<=PIANO_HIGH: return
            hit=self.piano_hit(e)
            choice=self.piano_voice()
            # Explicit channel lets the user place a unison over another
            # voice. Auto selects any visible note, including unison slices.
            if choice is not None and (not hit or hit[0].channel!=choice):
                hit=next(((c,n) for c in self.project.clips if c.channel==choice
                          for n in c.notes if n.pitch==pitch and
                          c.bar*STEPS+n.step<=step<c.bar*STEPS+n.step+n.length),None)
            self.position=step//STEPS
            if hit:
                self.clip,self.note=hit; self.channel=self.clip.channel
                self.cname.set(self.clip.name); self.cbar.set(str(self.clip.bar+1)); self.clen.set(str(self.clip.bars))
                self.sync_note_fields()
                right=52+(self.clip.bar*STEPS+self.note.step+self.note.length)*self.px
                resize=right-6<=self.piano.canvasx(e.x)<right
                self.note_move=(self.note,step,pitch,resize)
            else:
                self.clip=self.note=None
                self.note_drag=(step,pitch)
            self.refresh()
            return
        if not 0<=step<self.clip.bars*STEPS or not PIANO_LOW<=pitch<=PIANO_HIGH: return
        self.note=next((n for n in self.clip.notes if n.pitch==pitch and n.step<=step<n.step+n.length),None)
        if self.note:
            self.sync_note_fields()
            self.note_move=(self.note,step,pitch)
        else:
            self.note_drag=(step,pitch)
        self.refresh()

    def note_release(self,e):
        if self.note_move and self.clip and not self.reference:
            n,step,pitch,*extra=self.note_move; self.note_move=None
            end,target=self.piano_coords(e)
            if (end,target)!=(step,pitch):
                if self.combined_piano():
                    if extra and extra[0]:
                        if end!=step:
                            self.select_candidate(*edit_piano_note(self.project,self.clip,n,length=n.length+end-step))
                    else:
                        self.select_candidate(*edit_piano_note(self.project,self.clip,n,
                            step=self.clip.bar*STEPS+n.step+end-step,pitch=n.pitch+target-pitch))
                else:
                    self.select_candidate(*edit_note(self.project,self.clip,n,step=n.step+end-step,pitch=n.pitch+target-pitch))
            return
        if not self.note_drag or self.reference or (not self.combined_piano() and not self.clip): return
        step,pitch=self.note_drag; self.note_drag=None
        end,_=self.piano_coords(e)
        length=max(int(self.nlen.get()),end-step+1)
        if self.combined_piano():
            self.select_candidate(*edit_piano_note(self.project,channel=self.piano_voice(),step=step,
                length=min(length,self.project.bars*STEPS-step),pitch=pitch,
                instrument=self.instrument.get(),volume=int(self.volume.get())))
            return
        length=min(length,self.clip.bars*STEPS-step)
        self.select_candidate(*edit_note(self.project,self.clip,step=step,length=length,pitch=pitch,
                                         instrument=self.instrument.get(),volume=int(self.volume.get())))

    def note_delete_at(self,e):
        if self.reference or e.x<52 or e.y<24: return
        if self.combined_piano():
            hit=self.piano_hit(e)
            if hit:
                self.clip,self.note=hit; self.delete_note()
            return
        if not self.clip: return
        step,pitch=self.piano_coords(e)
        self.note=next((n for n in self.clip.notes if n.pitch==pitch and n.step<=step<n.step+n.length),None)
        if self.note: self.delete_note()

    def delete_note(self):
        if self.note and self.clip and not self.reference:
            self.select_candidate(*remove_note(self.project,self.clip,self.note))

    def apply_note(self):
        if not self.note: return
        changes=dict(instrument=self.instrument.get(),volume=int(self.volume.get()),length=int(self.nlen.get()))
        if self.combined_piano():
            self.select_candidate(*edit_piano_note(self.project,self.clip,self.note,channel=self.piano_voice(),**changes))
        else:
            self.select_candidate(*edit_note(self.project,self.clip,self.note,**changes))

    def note_key(self,e):
        if self.note and self.clip and not self.reference:
            n=self.note; key=e.keysym; shift=bool(e.state&1)
            if key in ("Left","Right"):
                delta=1 if key=="Right" else -1
                change={"length":n.length+delta} if shift else {"step":n.step+delta}
            elif key in ("Up","Down"):
                change={"pitch":n.pitch+(1 if key=="Up" else -1)*(12 if shift else 1)}
            else:
                return "break"
            try:
                if self.combined_piano():
                    if "step" in change: change["step"]+=self.clip.bar*STEPS
                    self.select_candidate(*edit_piano_note(self.project,self.clip,n,**change))
                else:
                    self.select_candidate(*edit_note(self.project,self.clip,n,**change))
            except ValueError as exc:
                self.status.set(str(exc))
        return "break"

    def copy_note(self):
        if self.note and self.clip and not self.reference:
            n=self.note
            if self.combined_piano():
                self.select_candidate(*edit_piano_note(self.project,channel=self.piano_voice(),
                    step=self.clip.bar*STEPS+n.step+n.length,length=n.length,
                    pitch=n.pitch,instrument=n.instrument,volume=n.volume))
            else:
                self.select_candidate(*edit_note(self.project,self.clip,step=n.step+n.length,length=n.length,
                                                 pitch=n.pitch,instrument=n.instrument,volume=n.volume))

    def hear_pitch(self,pitch):
        if self.combined_piano():
            voice=self.piano_voice()
            channel=self.channel if voice is None else voice
        else:
            channel=self.clip.channel
        self._play_scope(("pitch",channel,pitch,self.instrument.get(),int(self.volume.get())))

    def hear_selected_note(self):
        if self.note and self.clip and not self.reference:
            self._play_scope(("pitch",self.clip.channel,self.note.pitch,self.note.instrument,self.note.volume))

    def instrument_dialog(self):
        if self.reference: return
        self.stop()
        dlg=tk.Toplevel(self.root); dlg.title("Instrument settings"); dlg.transient(self.root); dlg.grab_set()
        name=self.instrument.get(); inst=copy.deepcopy(self.project.instruments[name])
        title=tk.StringVar(value=name); tone=tk.BooleanVar(value=inst["tone"]); noise=tk.BooleanVar(value=inst["noise"])
        fields={key:tk.StringVar(value=str(inst.get(key,0))) for key in ("noise_period","decay","sustain","period_offset")}
        hint=tk.StringVar()
        def update_hint():
            hint.set("Volume curve active; decay and sustain are bypassed." if "volume_curve" in inst
                     else "Legacy decay / sustain.")
        def draft():
            new={**copy.deepcopy(inst),"tone":tone.get(),"noise":noise.get(),**{k:int(v.get()) for k,v in fields.items()}}
            if new["period_offset"]==0 and "period_offset" not in inst:
                new.pop("period_offset")
            return new
        def curve_apply(new):
            nonlocal inst
            inst=new
            tone.set(inst["tone"]); noise.set(inst["noise"])
            for key,var in fields.items():
                var.set(str(inst.get(key,0)))
            update_hint()
        def preview(instrument,pitch=None):
            if pitch is None:
                pitch=instrument.get("preview_pitch",60)
            self.stop()
            length=max(len(instrument.get(k+"_curve",[])) for k in ("volume","period"))
            timeline=audition_instrument(instrument,self.channel,pitch=pitch,ticks=max(50,length+10))
            self.preview_origin_bar=None
            self.transport.start(timeline,False)
        def stop_comparison_audio():
            self.stop()
            self.preview_origin_bar=None
        def designer():
            def use(new):
                if editor.loaded_name:
                    title.set(available_name(Preset(editor.loaded_name,new),self.project.instruments))
                curve_apply(new)
            editor=InstrumentDesigner(dlg,draft(),use,preview,self.stop,
                                      wav_context=(self.transport,stop_comparison_audio),
                                      live_context={"preview_channel":self.channel},draft_name=title.get())
            return editor
        def library():
            def use(entry):
                nonlocal inst
                inst=entry.instrument
                title.set(available_name(entry,self.project.instruments))
                tone.set(inst["tone"]); noise.set(inst["noise"])
                for key,var in fields.items():
                    var.set(str(inst.get(key,0)))
                update_hint()
            return PresetPicker(dlg,lambda:Preset(title.get(),draft()),use,
                                lambda entry:preview(entry.instrument,entry.pitch),self.stop,
                                effect_context=(self.transport, stop_comparison_audio, lambda:self.channel))
        def cancel():
            self.stop(); dlg.destroy()
        dlg.protocol("WM_DELETE_WINDOW",cancel)
        dlg.bind("<Escape>",lambda _:cancel())
        ttk.Label(dlg,text="Name (new name creates a preset)").pack(anchor="w",padx=12)
        ttk.Entry(dlg,textvariable=title).pack(fill="x",padx=12)
        ttk.Checkbutton(dlg,text="Tone",variable=tone).pack(anchor="w",padx=12)
        ttk.Checkbutton(dlg,text="Noise",variable=noise).pack(anchor="w",padx=12)
        for key,var in fields.items():
            ttk.Label(dlg,text=key).pack(anchor="w",padx=12); ttk.Entry(dlg,textvariable=var).pack(fill="x",padx=12)
        update_hint()
        ttk.Label(dlg,textvariable=hint).pack(anchor="w",padx=12)
        self.button(dlg,"Library…",library).pack(pady=3)
        self.button(dlg,"Edit curves…",designer).pack(pady=3)
        self.button(dlg,"Hear C4",lambda:preview(draft())).pack(pady=3)
        def apply():
            n=title.get().strip()
            if not n: raise ValueError("Instrument name required")
            new=draft()
            p=copy.deepcopy(self.project); p.instruments[n]=new; compile_region(p,0,p.bars)
            if self.project.instruments.get(n)!=new:
                self.snapshot(); self.project.instruments[n]=new
            self.instrument.set(n)
            self.instruments.configure(values=tuple(self.project.instruments)); cancel(); self.refresh()
        self.button(dlg,"Apply",apply).pack(pady=8)
        return dlg

    def draw_imported_arr(self,t):
        self.arr.create_rectangle(t.intro*self.ax_scale,2,len(t.frames)*self.ax_scale,20,outline="#8ee5b1",width=2)
        # Activity is obtained from actual PSG amplitude register values.
        for ch in range(3):
            y=24+ch*53
            for i in range(0,len(t.frames),4):
                frames=t.frames[i:i+4]
                amp=max((r[8+ch]&15 if r[8+ch]<16 else 15) for _,r in frames)
                if amp:
                    x=i*self.ax_scale
                    self.arr.create_line(x,y+47,x,y+47-amp*2.7,fill=COLORS[ch],width=2)
        x=self.position*self.ax_scale
        self.arr.create_rectangle(x,24+self.channel*53,min(len(t.frames)*self.ax_scale,x+200*self.ax_scale),74+self.channel*53,outline="white",width=2)
    def draw_reference_piano(self):
        t=self.reference; ch=self.channel; start=self.position; stop=min(start+200,len(t.frames))
        self.px=4; self.piano_grid(52+max(1,stop-start)*self.px,self.px,lambda i:f"{(start+i)/50:.1f}" if i%25==0 else "",spacing=5)
        self.detail.set(f"Channel {'ABC'[ch]} · {start/50:.2f}–{stop/50:.2f} s | actual pitch / volume / noise")
        aud=[]
        for i in range(start,stop):
            _,r=t.frames[i]; amp=r[8+ch]; noise=not bool(r[7]&(1<<(ch+3)))
            tone=not bool(r[7]&(1<<ch)); period=r[ch*2]|(r[ch*2+1]<<8)
            if amp and tone:
                pitch=max(PIANO_LOW,min(PIANO_HIGH,round(pitch_for_period(period)))); aud.append(pitch)
                y=24+(PIANO_HIGH-pitch)*14; x=52+(i-start)*self.px
                self.piano.create_rectangle(x,y+1,x+self.px,y+13,fill=COLORS[ch],outline="")
            if amp and noise:
                x=52+(i-start)*self.px
                self.piano.create_rectangle(x,14,x+self.px,22,fill="#e89c64",outline="",tags=("time_ruler",))
        if aud:
            middle=sorted(aud)[len(aud)//2]
            self.piano.yview_moveto(max(0,(PIANO_HIGH-middle)*14-90)/(PIANO_KEYS*14+24))
        self.pin_piano()
    def trim(self):
        if not self.reference: return
        result=self.reference.region(int(self.rstart.get()),int(self.rloop.get()),int(self.rend.get()))
        self.snapshot(); self.reference=result; self.position=0; self.sync_settings(); self.refresh()
    def commit_mutes(self):
        if not self.reference: return
        self.snapshot(); self.reference=self.reference.mute(self.muted())
        for m in self.mutes+self.solos: m.set(False)
        self.refresh()
    def edit_channel_dialog(self):
        if not self.reference: return
        dlg=tk.Toplevel(self.root); dlg.title(f"Edit channel {'ABC'[self.channel]}"); dlg.transient(self.root); dlg.grab_set()
        semis=tk.StringVar(value="0"); attenuation=tk.StringVar(value="0")
        for label,var in (("Transpose semitones (−24 to +24)",semis),("Attenuate fixed volume (0–15)",attenuation)):
            ttk.Label(dlg,text=label).pack(anchor="w",padx=12)
            ttk.Entry(dlg,textvariable=var).pack(fill="x",padx=12)
        def apply():
            result=self.reference.edit_channel(self.channel,int(self.rstart.get()),int(self.rend.get()),int(semis.get()),int(attenuation.get()))
            self.snapshot(); self.reference=result; dlg.destroy(); self.refresh()
        self.button(dlg,"Apply",apply).pack(pady=8)

    def repeat_range(self):
        if not self.reference:return
        t=self.reference; start=int(self.rstart.get()); end=int(self.rend.get())
        if not 0<=start<end<=len(t.frames): raise ValueError("Invalid selected range")
        extra=t.frames[start:end]
        intro=t.intro+(len(extra) if end<=t.intro else 0)
        result=Timeline(t.frames[:end]+extra+t.frames[end:],intro,t.title,t.source,t.source_hash).validate()
        self.snapshot(); self.reference=result; self.sync_settings(); self.refresh()

def main():
    import argparse
    parser=argparse.ArgumentParser(description="Three-channel PSG Studio")
    parser.add_argument("file",nargs="?",type=Path)
    args=parser.parse_args()
    root=tk.Tk(); app=Studio(root)
    if args.file: app.guarded(lambda:app.load_path(args.file,False))()
    root.mainloop()
if __name__=="__main__": main()
