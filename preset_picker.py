"""Compact reusable instrument library dialog, independent of arrangement edits."""
from pathlib import Path
import re
import tkinter as tk
from tkinter import ttk, filedialog

from instrument_library import (discover_presets, load_preset, save_preset, local_directory,
                                SUFFIX, filter_presets, PRESET_GROUPS)
from project import pitch_name
from game_sfx import preview_effect, export_effect


class PresetPicker:
    def __init__(self,parent,current,apply,preview_on,preview_off,live=False,effect_context=None):
        self.parent,self.current,self.apply_callback=parent,current,apply
        self.preview_on,self.preview_off=preview_on,preview_off
        self.live=live
        self.effect_context=effect_context
        self.effect_active=False
        self.active=False
        self.entries,errors=discover_presets()
        self.window=tk.Toplevel(parent)
        self.window.title("Instrument library")
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW",self.cancel)
        self.window.bind("<Escape>",lambda _:self.cancel())
        self.window.grab_set()
        pane=ttk.Frame(self.window,padding=10)
        pane.pack(fill="both",expand=True)
        row=ttk.Frame(pane);row.pack(fill="x")
        ttk.Label(row,text="Choose a sound; Use draft does not change the project.").pack(side="left")
        self.preset_group=tk.StringVar(value=PRESET_GROUPS[0])
        self.group_box=ttk.Combobox(row,textvariable=self.preset_group,values=PRESET_GROUPS,
                                    state="readonly",width=11)
        self.group_box.pack(side="right",padx=(8,0))
        self.group_box.bind("<<ComboboxSelected>>",lambda _:self.refresh_presets())
        self.visible_entries=[]
        row=ttk.Frame(pane);row.pack(fill="both",expand=True,pady=5)
        self.listbox=tk.Listbox(row,width=47,height=10,exportselection=False)
        self.listbox.pack(side="left",fill="both",expand=True)
        sc=ttk.Scrollbar(row,orient="vertical",command=self.listbox.yview)
        sc.pack(side="right",fill="y");self.listbox.configure(yscrollcommand=sc.set)
        self.listbox.bind("<<ListboxSelect>>",lambda _:self.select())
        self.info=tk.StringVar()
        ttk.Label(pane,textvariable=self.info,wraplength=550).pack(anchor="w")
        row=ttk.Frame(pane);row.pack(fill="x",pady=4)
        self.hear_button=ttk.Button(row,text="Hold test note" if live else "Hear test note")
        self.hear_button.pack(side="left")
        if live:
            self.hear_button.bind("<ButtonPress-1>",lambda _:self.hear())
            self.hear_button.bind("<ButtonRelease-1>",lambda _:self.release())
            self.hear_button.bind("<Leave>",lambda _:self.release())
            ttk.Label(row,text="Or play connected MIDI keys").pack(side="left",padx=5)
        else:
            self.hear_button.configure(command=self.hear)
        if self.effect_context:
            self.sfx_hear_button=ttk.Button(row,text="Hear SFX",command=self.hear_effect)
            self.sfx_hear_button.pack(side="left",padx=3)
            self.sfx_export_button=ttk.Button(row,text="Export SFX…",command=self.export_sfx)
            self.sfx_export_button.pack(side="left",padx=3)
        row=ttk.Frame(pane);row.pack(fill="x")
        ttk.Button(row,text="Open preset…",command=self.open_file).pack(side="left")
        ttk.Button(row,text="Export draft…",command=self.export_file).pack(side="left",padx=4)
        ttk.Button(row,text="Cancel",command=self.cancel).pack(side="right")
        ttk.Button(row,text="Use draft",command=self.apply).pack(side="right",padx=4)
        self.status=tk.StringVar(value="; ".join(errors) if errors else "Bundled and local presets")
        ttk.Label(pane,textvariable=self.status,wraplength=550).pack(anchor="w")
        self.refresh_presets()

    def refresh_presets(self,selected=None):
        if selected is None:
            selected=self.selected()
        self.release()
        self.visible_entries=filter_presets(self.entries,self.preset_group.get())
        self.listbox.delete(0,"end")
        for entry in self.visible_entries:
            self.listbox.insert("end",entry.name)
        if self.visible_entries:
            index=next((i for i,e in enumerate(self.visible_entries) if e is selected),0)
            self.listbox.selection_set(index)
            self.listbox.see(index)
        self.select()

    def selected(self):
        index=self.listbox.curselection()
        return self.visible_entries[index[0]] if index else None

    def select(self):
        self.release()
        self.stop_effect()
        entry=self.selected()
        if self.effect_context:
            state="normal" if entry and entry.is_effect else "disabled"
            self.sfx_hear_button.configure(state=state)
            self.sfx_export_button.configure(state=state)
        if entry:
            duration = (f" | {len(entry.instrument['volume_curve'])*20} ms curve"
                        if entry.is_effect and "volume_curve" in entry.instrument else "")
            if entry.is_effect and entry.instrument.get("volume_loop_start") is not None:
                duration += " | Ambient loop"
            self.info.set(f"{entry.source} | Preview {pitch_name(entry.pitch)}"+duration)
        else:
            self.info.set("No preset selected")

    def hear(self):
        try:
            entry=self.selected()
            if entry is None:
                raise ValueError("Select a sound")
            self.release()
            self.stop_effect()
            self.preview_on(entry.validated())
            self.active=True
        except Exception as exc:
            self.status.set(str(exc))

    def release(self):
        if self.active:
            self.preview_off()
            self.active=False

    def stop_effect(self):
        if self.effect_active:
            self.effect_context[0].stop()
            self.effect_active=False

    def hear_effect(self):
        try:
            self.release()
            self.stop_effect()
            entry=self.selected()
            if entry is None:
                raise ValueError("Select an effect")
            transport,stop,channel=self.effect_context
            effect=preview_effect(entry,transport,stop,channel())
            self.effect_active=True
            self.status.set(f"Playing {effect.preset.name} · {effect.description}; "
                            + ("restart monitor for MIDI." if self.live else "draft only."))
        except Exception as exc:
            self.status.set(str(exc))

    def export_sfx(self):
        try:
            entry=self.selected()
            if entry is None:
                raise ValueError("Select an effect")
            folder=filedialog.askdirectory(parent=self.window,title="Export selected effect into a new subfolder")
            if folder:
                path=export_effect(folder,entry)
                self.status.set(f"Exported {path.name} · editable preset, lVGM, WAV and C table")
        except Exception as exc:
            self.status.set(str(exc))

    def open_file(self):
        path=filedialog.askopenfilename(parent=self.window,title="Open editable instrument",
                                        filetypes=[("PSG instrument","*"+SUFFIX)])
        if path:
            try: self.add_file(path)
            except Exception as exc: self.status.set(str(exc))

    def add_file(self,path):
        entry=load_preset(path)
        self.entries.append(entry)
        if not filter_presets([entry],self.preset_group.get()):
            self.preset_group.set(PRESET_GROUPS[0])
        self.refresh_presets(entry)
        self.status.set("Opened "+Path(path).name+" (draft only)")
        return entry

    def export_file(self):
        try:
            entry=self.current().validated()
            folder=local_directory()
            folder.mkdir(parents=True,exist_ok=True)
            basename=re.sub(r"[^a-zA-Z0-9_-]+","_",entry.name).strip("_") or "instrument"
            path=filedialog.asksaveasfilename(parent=self.window,title="Export current draft as a new preset",
                initialdir=folder,initialfile=basename+SUFFIX,defaultextension=SUFFIX,
                filetypes=[("PSG instrument","*"+SUFFIX)])
            if path:
                save_preset(path,entry)
                self.status.set("Exported "+Path(path).name+"; reopen it from the library.")
        except Exception as exc:
            self.status.set(str(exc))

    def apply(self):
        try:
            entry=self.selected()
            if entry is None:
                raise ValueError("Select a sound")
            self.apply_callback(entry.validated())
        except Exception as exc:
            self.status.set(str(exc))
            return
        self.cancel()

    def cancel(self):
        self.stop_effect()
        self.release()
        self.window.destroy()
        if self.parent.winfo_exists():
            self.parent.grab_set()
