"""Common 50 Hz register timeline: users' authored notes or imported data."""
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import importlib.util
import math
from pathlib import Path
import re
import subprocess
import tempfile
import json
from project import STEPS
ROOT=Path(__file__).resolve().parent
SPEC=importlib.util.spec_from_file_location("psg_lvgm",ROOT/"codec/export-lvgm.py")
codec=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(codec)
CLOCK=1789773
RATE=50
MAX_TICKS=30000
MASKS=codec.MASKS

@dataclass
class Timeline:
    frames: list
    intro: int
    title: str
    source: str = "arrangement"
    source_hash: str = ""

    def validate(self):
        if type(self.intro) is not int or not 0<=self.intro<len(self.frames)<=MAX_TICKS:
            raise ValueError("Invalid or excessive timeline length")
        for trigger, regs in self.frames:
            if type(trigger) is not int or trigger not in (0,1) or len(regs)!=14:
                raise ValueError("Invalid PSG frame")
            if any(type(v) is not int or v<0 or v&~m for v,m in zip(regs,MASKS)):
                raise ValueError("Invalid PSG register values")
        return self

    @property
    def loop_ticks(self): return len(self.frames)-self.intro

    def repeat(self, periods=2):
        return self.frames[:self.intro]+self.frames[self.intro:]*periods

    def mute(self, channels):
        result=[]
        for trig,regs in self.frames:
            r=list(regs)
            for ch in channels:
                r[8+ch]=0
                r[7]|=(1<<ch)|(1<<(ch+3))
            result.append((trig,tuple(r)))
        return Timeline(result,self.intro,self.title,self.source,self.source_hash)

    def region(self,start,loop,end):
        if not 0<=start<=loop<end<=len(self.frames):
            raise ValueError("Expected 0 ≤ start ≤ loop < end")
        return Timeline(self.frames[start:end],loop-start,self.title,self.source,self.source_hash)

    def edit_channel(self, channel, start, end, semitones=0, attenuation=0):
        """Apply user-selected range edits without guessing/rebuilding notes."""
        if channel not in range(3) or not 0<=start<end<=len(self.frames):
            raise ValueError("Invalid channel or tick range")
        if not -24<=semitones<=24 or not 0<=attenuation<=15:
            raise ValueError("Transpose ±24 semitones or attenuation 0–15")
        out=list(self.frames)
        for i in range(start,end):
            trigger,regs=out[i]; r=list(regs)
            if r[8+channel] and not (r[7]&(1<<channel)) and semitones:
                n=r[2*channel]|(r[2*channel+1]<<8)
                n=round(max(1,n)*2**(-semitones/12))
                if not 1<=n<=4095: raise ValueError("Transposed pitch exceeds PSG range")
                r[2*channel],r[2*channel+1]=n&255,n>>8
            if attenuation and r[8+channel]&16:
                raise ValueError("Cannot attenuate a shared hardware envelope independently")
            r[8+channel]=max(0,r[8+channel]-attenuation)
            out[i]=(trigger,tuple(r))
        return Timeline(out,self.intro,self.title,self.source,self.source_hash).validate()

    def data(self):
        self.validate()
        return {"version":1,"kind":"registers","title":self.title,"source":self.source,
                "source_hash":self.source_hash,"intro":self.intro,
                "frames":[[t,*r] for t,r in self.frames]}

    @classmethod
    def from_data(cls,d):
        if d.get("version")!=1 or d.get("kind")!="registers":
            raise ValueError("Unsupported register project")
        return cls([(row[0],tuple(row[1:])) for row in d["frames"]],d["intro"],
                   d["title"],d["source"],d["source_hash"]).validate()

def step_tick(step,bpm):
    # Round cumulative time, not each note, avoiding tempo drift.
    return round(Fraction(step*60*RATE,bpm*4))

def period(pitch):
    return min(4095,max(1,round(CLOCK/(16*440*2**((pitch-69)/12)))))

def pitch_for_period(value):
    return 69+12*math.log2(CLOCK/(16*max(1,value)*440))

def compile_project(project):
    project.validate()
    end=step_tick(project.loop_end*STEPS,project.bpm)
    intro=step_tick(project.loop_start*STEPS,project.bpm)
    return Timeline(_compile_frames(project,0,end),intro,project.title).validate()


def compile_region(project, first_bar, end_bar, *, exclude=()):
    """Compile a short loop at absolute song time, including all channels.

    Notes already sounding at the beginning retain their decay age. Use the
    same cumulative rounding as export, even outside the song loop range.
    Excluded hardware channels are omitted before shared-noise resolution.
    """
    project.validate()
    if type(first_bar) is not int or type(end_bar) is not int or not 0 <= first_bar < end_bar <= project.bars:
        raise ValueError("Invalid preview bar range")
    start=step_tick(first_bar*STEPS,project.bpm)
    end=step_tick(end_bar*STEPS,project.bpm)
    exclude=tuple(exclude)
    if any(ch not in range(3) for ch in exclude):
        raise ValueError("Invalid excluded PSG channel")
    return Timeline(_compile_frames(project,start,end,exclude),0,project.title).validate()


def apply_voice(regs, channel, pitch, volume, instrument, age):
    """Apply one software-envelope voice; return its shared noise request."""
    vol=max(min(volume,instrument["sustain"]),volume-instrument["decay"]*age)
    if vol<=0:
        return None
    regs[8+channel]=vol
    if instrument["tone"]:
        p=period(pitch)
        regs[2*channel]=p&255
        regs[2*channel+1]=p>>8
        regs[7]&=~(1<<channel)
    if instrument["noise"]:
        regs[7]&=~(1<<(channel+3))
        return instrument["noise_period"]
    return None

def _compile_frames(project,first_tick,end,exclude=()):
    if not 0 <= first_tick < end or end-first_tick>MAX_TICKS:
        raise ValueError("Length exceeds 600 seconds or is empty")
    notes=[[] for _ in range(3)]
    for clip in project.clips:
        if clip.channel in exclude:
            continue
        for note in clip.notes:
            start=step_tick(clip.bar*STEPS+note.step,project.bpm)
            stop=step_tick(clip.bar*STEPS+note.step+note.length,project.bpm)
            notes[clip.channel].append((start,stop,note))
    for row in notes: row.sort(key=lambda x:x[0])
    indexes=[0]*3
    frames=[]
    for tick in range(first_tick,end):
        r=[0]*14
        r[7]=63
        noise=None; noise_channel=None
        for ch,row in enumerate(notes):
            i=indexes[ch]
            while i<len(row) and row[i][1]<=tick: i+=1
            indexes[ch]=i
            if i==len(row) or row[i][0]>tick: continue
            start,stop,note=row[i]
            inst=project.instruments[note.instrument]
            requested=apply_voice(r,ch,note.pitch,note.volume,inst,tick-start)
            if requested is not None:
                if noise is not None and requested!=noise:
                    raise ValueError(f"Shared noise period conflict at {tick/50:.2f} s: "
                                     f"Channel {'ABC'[noise_channel]} uses {noise}, "
                                     f"channel {'ABC'[ch]} uses {requested}. Use the same period or avoid overlap.")
                if noise is None: noise_channel=ch
                noise=requested
        r[6]=noise or 0
        frames.append((0,tuple(r)))
    return frames

def native_path():
    import os
    p=Path(__file__).parent/"bin"/("psg_native.exe" if os.name=="nt" else "psg_native")
    if not p.exists(): raise ValueError("Native helper missing; run build_native.py (see README).")
    return p

def native_call(mode,src,dst):
    result=subprocess.run([str(native_path()),mode,str(src),str(dst)],
                          capture_output=True,text=True,timeout=60)
    if result.returncode:
        raise ValueError(f"{mode} failed (exit {result.returncode}): {result.stderr[:250]}")
    return result.stdout

def import_pt3(path):
    path=Path(path)
    with tempfile.TemporaryDirectory() as d:
        target=Path(d)/"track.regs"
        stdout=native_call("pt3",path,target)
        wraps=[int(x) for x in re.findall(r"^WRAP (\d+)$",stdout,re.M)]
        if len(wraps)!=3 or wraps[2]-wraps[1]!=wraps[1]-wraps[0]:
            raise ValueError("PT3 loop length is not stable")
        raw=codec.read_psg_dump(target)
    period=wraps[2]-wraps[1]
    if raw[wraps[0]:wraps[1]]!=raw[wraps[1]:wraps[2]]:
        raise ValueError("PT3 register loop did not stabilize; import its verified lVGM instead")
    # Keep any leading order-list intro; preserve cold-start differences.
    start=wraps[0]-period
    intro=start+max((i+1 for i in range(period) if raw[start+i]!=raw[start+i+period]),default=0)
    return Timeline(raw[:intro+period],intro,path.stem,"pt3",
                    sha256(path.read_bytes()).hexdigest()).validate()

def lvgm_length(data):
    """Bounded scan of the same PSG-only subset the game encoder emits.
    Count wait commands in forward stream and verified replay references."""
    if len(data)<8 or data[:5] not in (b"lVGM\x03", codec.HEADER) or len(data)>8192:
        raise ValueError("Expected 50 Hz internal-PSG MSXgl lVGM")
    waits=0; marker=None; at=6; commands={}
    while at<len(data):
        start=at; code=data[at]; at+=1
        if code==0xfe:
            if marker is not None: raise ValueError("Duplicate loop marker")
            marker=waits
        elif code==0xff:
            if marker is None or marker>=waits or at!=len(data):
                raise ValueError("Invalid loop end")
            return marker,waits
        elif code==0xfb:
            if at+3>len(data): raise ValueError("Truncated replay")
            endat=at+3
            size=data[at]+5; source=start-int.from_bytes(data[at+1:endat],"little")
            target=source+size
            if source<6 or target>start: raise ValueError("Invalid replay extent")
            while source<target:
                if source not in commands: raise ValueError("Replay crosses a nonliteral command")
                source,n=commands[source]; waits+=n
            if source!=target: raise ValueError("Replay ends mid-command")
            at=endat
        else:
            n=0
            if code<0x10:
                if code>13 or at>=len(data): raise ValueError("Invalid register write")
                at+=1
            elif 0xe0<=code<=0xef: n=(code&15)+1
            elif code==0xfc:
                if at>=len(data): raise ValueError("Truncated long wait")
                n=data[at]+1
                at+=1
            elif code>0xdd: raise ValueError("Unsupported lVGM opcode")
            commands[start]=(at,n)
            waits+=n
        if waits>MAX_TICKS: raise ValueError("Track too long")
    raise ValueError("Missing lVGM loop end")

def import_lvgm(path):
    path=Path(path)
    data=path.read_bytes()
    intro,end=lvgm_length(data)
    frames=codec.decode(data,end+2*(end-intro))
    if frames[intro:end]!=frames[end:end+(end-intro)] or frames[intro:end]!=frames[end+(end-intro):]:
        raise ValueError("lVGM has a nonstationary loop register state")
    meta=path.with_suffix(".lvgm.json")
    m={}
    if meta.exists():
        m=json.loads(meta.read_text(encoding="utf-8"))
        if m["lvgm_sha256"]!=sha256(data).hexdigest() or (m["intro_ticks"],m["loop_ticks"])!=(intro,end-intro):
            raise ValueError("lVGM metadata does not match stream")
    return Timeline(frames[:end],intro,m.get("title",path.stem),"lvgm",sha256(data).hexdigest()).validate()

def encode(timeline,replay=True):
    """Compile explicit intro+loop, using the existing game's codec."""
    timeline.validate()
    data=codec.encode_range(timeline.frames,timeline.intro,timeline.loop_ticks,replay)
    if codec.decode(data,len(timeline.repeat(3)))!=timeline.repeat(3):
        raise ValueError("Loop register round-trip failed (check envelope state at seam)")
    return data

def raw_dump(frames):
    return bytes(value for trig,r in frames for value in (*r[:13],r[13] if trig else 255))
