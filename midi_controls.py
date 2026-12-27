"""Local MIDI CC mappings. No GUI, audio or project mutation."""
from dataclasses import dataclass, asdict
import json
import os
from pathlib import Path
import tempfile

# label, min, max; pitch is an additive AY period offset, not semitones.
PARAMETERS = {
    "limit": ("Volume limit", 0, 15),
    "decay": ("Decay / tick", 0, 15),
    "sustain": ("Sustain volume", 0, 15),
    "noise_period": ("Noise period", 1, 31),
    "period_offset": ("Pitch period offset", -128, 128),
    "tone": ("Tone on/off", 0, 1),
    "noise": ("Noise on/off", 0, 1),
    "fixed_velocity": ("Fixed velocity", 0, 1),
}
ACTIONS = {"start": "Start monitor", "stop": "Stop monitor", "panic": "All notes off"}
MODES = ("Absolute", "Relative ±")
VELOCITY_MAPS = ("Linear", "3 levels")


def map_velocity(raw, fixed=False, mode="Linear"):
    """MIDI input response before the shared 0–15 PSG volume mapping."""
    if type(raw) is not int or not 0 <= raw <= 127 or mode not in VELOCITY_MAPS:
        raise ValueError("Invalid MIDI velocity or response")
    if not raw:
        return 0
    if fixed:
        return 127
    if mode == "3 levels":
        return 42 if raw <= 42 else 84 if raw <= 84 else 127
    return raw


MAX_BINDINGS = 64
MAX_BYTES = 32768


def config_path():
    return Path(os.environ.get("PSG_STUDIO_MIDI_CONTROL_CONFIG",
                               Path(__file__).parent / "logs" / "midi_controls.json"))


def usable_cc(control):
    return type(control) is int and 0 <= control < 120 and control != 64


@dataclass(frozen=True)
class Binding:
    port: str
    channel: int  # 1-based, same as the MIDI input panel
    control: int
    target: str
    mode: str = "Absolute"

    def __post_init__(self):
        if (not isinstance(self.port,str) or not 1 <= len(self.port) <= 256
                or type(self.channel) is not int or not 1 <= self.channel <= 16
                or not usable_cc(self.control)
                or self.target not in (*PARAMETERS,*ACTIONS)
                or self.mode not in MODES
                or (self.mode != "Absolute" and self.target in ACTIONS)):
            raise ValueError("Invalid or reserved MIDI CC mapping")

    @property
    def source(self):
        return self.port,self.channel,self.control

    @property
    def destination(self):
        return self.port,self.channel,self.target

    def value(self, raw, current):
        if type(raw) is not int or not 0 <= raw <= 127:
            raise ValueError("Invalid MIDI CC value")
        if self.target in ACTIONS:
            return raw >= 64
        _, lo, hi = PARAMETERS[self.target]
        if self.mode == "Absolute":
            if lo<0<hi:
                # The normal MIDI center (64) is exactly zero pitch offset.
                return lo+ (raw*(-lo)+32)//64 if raw<=64 else ((raw-64)*hi+31)//63
            return lo + (raw*(hi-lo)+63)//127
        # Explicit signed relative convention: 1..63 increment,
        # 65..127 decrement, 0 and 64 neutral (no auto-detection).
        delta = raw if raw < 64 else raw-128 if raw > 64 else 0
        return max(lo,min(hi,current+delta))


class ControllerMap:
    def __init__(self, bindings=()):
        self.bindings = tuple(bindings)
        if (len(self.bindings)>MAX_BINDINGS or
                len({b.source for b in self.bindings})!=len(self.bindings) or
                len({b.destination for b in self.bindings})!=len(self.bindings)):
            raise ValueError("Duplicate or too many MIDI CC mappings")

    def get(self, port, channel, control):
        return next((b for b in self.bindings if b.source==(port,channel,control)),None)

    def target(self, port, channel, target):
        return next((b for b in self.bindings if b.destination==(port,channel,target)),None)

    def assign(self, binding):
        conflict=self.get(*binding.source)
        if conflict is not None and conflict.target!=binding.target:
            raise ValueError("CC already assigned to "+conflict.target+"; remove it first")
        return ControllerMap([b for b in self.bindings if b.destination!=binding.destination]+[binding])

    def remove(self, port, channel, target=None):
        return ControllerMap(b for b in self.bindings if not
                             (b.port==port and b.channel==channel and
                              (target is None or b.target==target)))

    @classmethod
    def load(cls, path):
        try:
            with Path(path).open("rb") as f:
                raw=f.read(MAX_BYTES+1)
        except FileNotFoundError:
            return cls()
        if len(raw)>MAX_BYTES:
            raise ValueError("MIDI mapping file too large")
        try:
            data=json.loads(raw)
            if (not isinstance(data,dict) or type(data.get("version")) is not int or
                    data["version"]!=1 or not isinstance(data.get("bindings"),list)
                    or len(data["bindings"])>MAX_BINDINGS):
                raise ValueError("Unsupported MIDI mapping format")
            return cls(Binding(**b) for b in data["bindings"])
        except (ValueError,TypeError,UnicodeError,RecursionError) as exc:
            raise ValueError("Invalid MIDI mapping file: "+str(exc)) from exc

    def save(self, path):
        path=Path(path)
        data=(json.dumps({"version":1,"bindings":[asdict(b) for b in self.bindings]},
                         indent=2,ensure_ascii=False)+"\n").encode("utf-8")
        if len(data)>MAX_BYTES:
            raise ValueError("MIDI mapping file too large")
        path.parent.mkdir(parents=True,exist_ok=True)
        tmp=None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
                tmp=Path(f.name)
                f.write(data)
            os.replace(tmp,path)
        finally:
            if tmp is not None and tmp.exists():
                tmp.unlink()
