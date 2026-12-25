"""A compact, one-bar-at-a-time editor over the selected arrangement clip."""
import tkinter as tk
from tkinter import ttk
from drums import HITS, step_hit


class DrumGrid:
    def __init__(self, studio):
        self.studio = studio
        self.window = tk.Toplevel(studio.root)
        self.window.title("PSG drum steps")
        self.window.transient(studio.root)
        self.window.grab_set()
        self.bar = tk.StringVar(value=str(max(0,min(studio.clip.bars-1,
                                                      studio.position-studio.clip.bar))+1))
        self.volume = tk.StringVar(value="12")
        self.info = tk.StringVar()
        self.message = tk.StringVar(value="Click to toggle; another hit replaces it. One real PSG channel.")
        self.cells = {}
        box = ttk.Frame(self.window,padding=10)
        box.pack(fill="both",expand=True)
        ttk.Label(box,textvariable=self.info).pack(anchor="w")
        top = ttk.Frame(box); top.pack(fill="x",pady=6)
        ttk.Label(top,text="Clip bar").pack(side="left")
        choice = ttk.Combobox(top,textvariable=self.bar,state="readonly",
                              values=tuple(str(n+1) for n in range(studio.clip.bars)),width=5)
        choice.pack(side="left",padx=4)
        choice.bind("<<ComboboxSelected>>",lambda e:self.refresh())
        ttk.Label(top,text="Volume").pack(side="left",padx=(8,2))
        ttk.Spinbox(top,from_=0,to=15,textvariable=self.volume,width=4).pack(side="left")
        ttk.Label(top,text="Sixteenth notes · 4 steps per beat").pack(side="left",padx=8)
        grid = ttk.Frame(box)
        grid.pack(fill="x")
        for step in range(16):
            ttk.Label(grid,text=str(step+1),anchor="center").grid(row=0,column=step+2,sticky="ew",
                       padx=(5 if step%4==0 else 0,1))
        for row,kind in enumerate(HITS,1):
            ttk.Label(grid,text=kind).grid(row=row,column=0,sticky="w")
            studio.button(grid,"Hear",lambda k=kind:self.hear(k),width=5).grid(row=row,column=1,padx=3)
            for step in range(16):
                btn=ttk.Button(grid,width=3,command=lambda k=kind,s=step:self.try_toggle(k,s))
                btn.grid(row=row,column=step+2,padx=(5 if step%4==0 else 0,1),pady=2)
                self.cells[kind,step] = btn
        ttk.Label(box,textvariable=self.message,wraplength=680).pack(anchor="w",pady=6)
        controls=ttk.Frame(box); controls.pack(fill="x")
        studio.button(controls,"Preview bar (all channels)",self.preview).pack(side="left")
        studio.button(controls,"Stop",studio.stop).pack(side="left",padx=4)
        ttk.Button(controls,text="Close",command=self.window.destroy).pack(side="right")
        self.refresh()

    def refresh(self):
        c=self.studio.clip
        n=int(self.bar.get())-1
        self.info.set(f"Channel {'ABC'[c.channel]} · {c.name} · Song bar {c.bar+n+1}")
        for (kind,step),btn in self.cells.items():
            value=step_hit(c,n*16+step)
            btn.configure(text="×" if value=="Note" else "●" if value==kind else "·",
                          state="disabled" if value=="Note" else "normal")

    def try_toggle(self,kind,step):
        try:
            self.toggle(kind,step)
        except (ValueError,TypeError) as error:
            self.message.set(str(error))
            self.studio.status.set(str(error))

    def toggle(self,kind,step):
        self.studio.edit_drum_hit((int(self.bar.get())-1)*16+step,kind,int(self.volume.get()))
        self.message.set("Hit updated. Preview to hear the full bar; Undo is available in the main editor.")
        self.refresh()

    def hear(self,kind):
        self.studio.hear_drum(kind,int(self.volume.get()))

    def preview(self):
        bar=self.studio.clip.bar+int(self.bar.get())-1
        self.studio.play_bar(bar)
