"""Compact reusable instrument library dialog, independent of arrangement edits."""
from pathlib import Path
import re
import tkinter as tk
from tkinter import ttk, filedialog

from instrument_library import discover_presets, load_preset, save_preset, local_directory, SUFFIX
from project import pitch_name


class PresetPicker:
    def __init__(self,parent,current,apply,preview_on,preview_off,live=False):
        self.parent,self.current,self.apply_callback=parent,current,apply
        self.preview_on,self.preview_off=preview_on,preview_off
        self.live=live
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
        ttk.Label(pane,text="Choose a sound; Use draft does not change the project.").pack(anchor="w")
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
        row=ttk.Frame(pane);row.pack(fill="x")
        ttk.Button(row,text="Open preset…",command=self.open_file).pack(side="left")
        ttk.Button(row,text="Export draft…",command=self.export_file).pack(side="left",padx=4)
        ttk.Button(row,text="Cancel",command=self.cancel).pack(side="right")
        ttk.Button(row,text="Use draft",command=self.apply).pack(side="right",padx=4)
        self.status=tk.StringVar(value="; ".join(errors) if errors else "Bundled and local presets")
        ttk.Label(pane,textvariable=self.status,wraplength=550).pack(anchor="w")
        for entry in self.entries:
            self.listbox.insert("end",entry.name)
        if self.entries:
            self.listbox.selection_set(0)
            self.select()

    def selected(self):
        index=self.listbox.curselection()
        return self.entries[index[0]] if index else None

    def select(self):
        self.release()
        entry=self.selected()
        self.info.set(f"{entry.source} | Preview {pitch_name(entry.pitch)}" if entry else "No preset selected")

    def hear(self):
        try:
            entry=self.selected()
            if entry is None:
                raise ValueError("Select a sound")
            self.release()
            self.preview_on(entry.validated())
            self.active=True
        except Exception as exc:
            self.status.set(str(exc))

    def release(self):
        if self.active:
            self.preview_off()
            self.active=False

    def open_file(self):
        path=filedialog.askopenfilename(parent=self.window,title="Open editable instrument",
                                        filetypes=[("PSG instrument","*"+SUFFIX)])
        if path:
            try: self.add_file(path)
            except Exception as exc: self.status.set(str(exc))

    def add_file(self,path):
        entry=load_preset(path)
        self.entries.append(entry)
        self.listbox.insert("end",entry.name)
        self.listbox.selection_clear(0,"end")
        self.listbox.selection_set("end")
        self.listbox.see("end")
        self.select()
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
        self.release()
        self.window.destroy()
        if self.parent.winfo_exists():
            self.parent.grab_set()
