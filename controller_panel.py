"""Small MIDI Learn window, one row per useful sound/transport control."""
import tkinter as tk
from tkinter import ttk, messagebox

from midi_controls import PARAMETERS, ACTIONS, MODES, Binding, usable_cc


class ControllerPanel:
    def __init__(self, audition, parent=None):
        self.audition=audition
        self.parent=parent or audition.window
        self.window=tk.Toplevel(self.parent)
        self.window.title("MIDI controller · CC Learn")
        self.window.transient(self.parent)
        self.window.protocol("WM_DELETE_WINDOW",self.close)
        self.window.bind("<Escape>",lambda _:self.cancel_learn() if self.pending else self.close())
        self.window.grab_set()
        self.pending=None
        self.port=audition.midi.port_name
        self.channel=audition.last_channel
        frame=ttk.Frame(self.window,padding=10)
        frame.pack(fill="both",expand=True)
        ttk.Label(frame,text=f"{self.port} · MIDI Ch {self.channel}",wraplength=550).grid(row=0,column=0,columnspan=5,sticky="w")
        ttk.Label(frame,text="Choose mode, click Learn, then move one knob or press a button.").grid(row=1,column=0,columnspan=5,sticky="w",pady=4)
        self.rows={}
        for i,(target,label) in enumerate(
                [(k,v[0]) for k,v in PARAMETERS.items()]+list(ACTIONS.items()),2):
            ttk.Label(frame,text=label).grid(row=i,column=0,sticky="w",padx=(0,8))
            mapping=tk.StringVar()
            mode=tk.StringVar(value="Absolute")
            ttk.Label(frame,textvariable=mapping,width=10).grid(row=i,column=1,sticky="w")
            box=ttk.Combobox(frame,textvariable=mode,state="readonly",width=12,
                             values=MODES if target in PARAMETERS else MODES[:1])
            box.grid(row=i,column=2,padx=3,pady=2)
            ttk.Button(frame,text="Learn",command=lambda k=target:self.learn(k)).grid(row=i,column=3,padx=3)
            ttk.Button(frame,text="Remove",command=lambda k=target:self.remove(k)).grid(row=i,column=4)
            self.rows[target]=(mapping,mode)
        row=len(self.rows)+2
        self.status=tk.StringVar(value="Mappings are saved locally, per input and MIDI channel.")
        ttk.Label(frame,textvariable=self.status,wraplength=550).grid(row=row,column=0,columnspan=5,sticky="w",pady=6)
        ttk.Button(frame,text="Cancel learn",command=self.cancel_learn).grid(row=row+1,column=0)
        ttk.Button(frame,text="Clear this input/ch",command=self.clear).grid(row=row+1,column=1,columnspan=2)
        ttk.Button(frame,text="Done",command=self.close).grid(row=row+1,column=4)
        self.refresh()

    def refresh(self):
        for target,(mapping,mode) in self.rows.items():
            b=self.audition.controls.target(self.port,self.channel,target)
            mapping.set(f"CC {b.control}" if b else "—")
            if b: mode.set(b.mode)

    def learn(self,target):
        self.pending=target,self.rows[target][1].get()
        self.status.set("Learning "+target+" · move the control (first CC is not applied).")

    def cancel_learn(self):
        self.pending=None
        self.status.set("Learn cancelled.")

    def receive(self,control):
        if self.pending is None:
            return False
        if not usable_cc(control):
            self.status.set("Reserved CC: choose another control; still learning.")
            return True
        target,mode=self.pending
        try:
            new=self.audition.controls.assign(Binding(self.port,self.channel,control,target,mode))
            self.audition.save_controls(new)
        except (ValueError,OSError) as exc:
            self.status.set(str(exc))
            return True
        self.pending=None
        self.refresh()
        self.status.set(f"Saved CC {control} → {target}. Play a note to test.")
        return True

    def remove(self,target):
        try:
            self.audition.save_controls(self.audition.controls.remove(self.port,self.channel,target))
        except OSError as exc:
            self.status.set(str(exc)); return
        self.pending=None
        self.refresh()
        self.status.set("Mapping removed.")

    def clear(self):
        if messagebox.askyesno("Clear mappings","Remove all mappings for this input and MIDI channel?",
                               parent=self.window):
            self.remove(None)

    def close(self):
        self.pending=None
        self.window.destroy()
        self.audition.controller_dialog=None
        if not self.audition.closed and self.parent.winfo_exists():
            self.parent.grab_set()
