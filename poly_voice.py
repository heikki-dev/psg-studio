"""Two/three real AY voices, deterministic allocation and per-key sound snapshots."""
from collections import OrderedDict
from copy import deepcopy
from dataclasses import dataclass

from project import PRESETS, PIANO_LOW, PIANO_HIGH, validate_instrument
from voice import apply_voice, velocity_volume


@dataclass
class Sounding:
    channel: int
    volume: int
    instrument: dict
    age: int = 0


class PolyVoice:
    """A+B or A+B+C, lowest free channel, then oldest released/oldest key.

    A stolen key does not return by itself. Repeated note-on of the same
    pitch retriggers its assigned channel. Each sounding key retains its
    own instrument and age, including while held by the sustain pedal.
    """
    def __init__(self,count):
        if count not in (2,3):
            raise ValueError("Polyphonic mode uses two or three PSG channels")
        self.channels=tuple(range(count))
        self.instrument=deepcopy(PRESETS["Tone"])
        self.limit=15
        self.held=OrderedDict()
        self.sustained=set()
        self.pedal=False
        self.noise_conflict=False

    def configure(self,channel,instrument,limit):
        if channel not in range(3) or type(limit) is not int or not 0<=limit<=15:
            raise ValueError("Invalid PSG channel or volume")
        self.instrument=validate_instrument(instrument)
        self.limit=limit

    def note_on(self,pitch,velocity):
        if not PIANO_LOW<=pitch<=PIANO_HIGH:
            return False
        if velocity==0:
            self.note_off(pitch)
            return True
        vol=velocity_volume(velocity,self.limit)
        previous=self.held.pop(pitch,None)
        self.sustained.discard(pitch)
        if previous is not None:
            channel=previous.channel
        else:
            occupied={note.channel for note in self.held.values()}
            channel=next((c for c in self.channels if c not in occupied),None)
            if channel is None:
                victim=next((k for k in self.held if k in self.sustained),next(iter(self.held)))
                channel=self.held.pop(victim).channel
                self.sustained.discard(victim)
        self.held[pitch]=Sounding(channel,vol,deepcopy(self.instrument))
        return True

    def note_off(self,pitch):
        if pitch not in self.held:
            return
        if self.pedal:
            self.sustained.add(pitch)
        else:
            self.held.pop(pitch)
            self.sustained.discard(pitch)

    def sustain(self,on):
        self.pedal=bool(on)
        if not on:
            for pitch in self.sustained:
                self.held.pop(pitch,None)
            self.sustained.clear()

    def clear(self):
        self.held.clear()
        self.sustained.clear()
        self.pedal=False
        self.noise_conflict=False

    def capture_state(self,reset=False):
        result=[None]*3
        for pitch,note in self.held.items():
            if reset:note.age=0
            result[note.channel]=(pitch,note.volume,note.age==0)
        return tuple(result)

    def frame(self):
        regs=[0]*14
        regs[7]=63
        noise=None
        self.noise_conflict=False
        # The lowest audible PSG channel owns the one physical noise period.
        for pitch,note in sorted(self.held.items(),key=lambda item:item[1].channel):
            ch=note.channel
            request=apply_voice(regs,ch,pitch,note.volume,note.instrument,note.age)
            note.age+=1
            if request is None:
                continue
            if noise is None:
                noise=request
                regs[6]=request
            elif noise!=request:
                self.noise_conflict=True
                regs[7]|=1<<(ch+3)
                if regs[7]&(1<<ch):
                    regs[8+ch]=0
        return 0,tuple(regs)
