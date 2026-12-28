"""Portable, bounded sound presets. No note or song content is stored here."""
from dataclasses import dataclass
import json
import os
from pathlib import Path

from project import validate_instrument

BUNDLED_DIR = Path(__file__).resolve().parent / "examples" / "instruments"
LOCAL_DIR = BUNDLED_DIR.parent.parent / "instruments"
SUFFIX = ".psginst.json"
MAX_FILE_BYTES = 64 * 1024
PRESET_GROUPS = ("All sounds", "Instruments", "Game SFX")
INSTRUMENT_FIELDS = frozenset(("tone","noise","noise_period","decay","sustain",
    "volume_curve","volume_loop_start","period_offset","period_curve","period_loop_start","provenance","preview_pitch"))


def local_directory():
    return Path(os.environ.get("PSG_STUDIO_INSTRUMENTS", LOCAL_DIR))


@dataclass
class Preset:
    name: str
    instrument: dict

    def validated(self):
        if (not isinstance(self.name,str) or not 1 <= len(self.name.strip()) <= 80
                or any(ord(c)<32 for c in self.name)):
            raise ValueError("Instrument name must contain 1–80 printable characters")
        inst=validate_instrument(self.instrument)
        if set(inst)-INSTRUMENT_FIELDS:
            raise ValueError("Instrument file contains unsupported fields")
        return Preset(self.name.strip(),inst)

    @property
    def is_effect(self):
        return self.name.casefold().startswith("sfx:")

    @property
    def pitch(self):
        return self.instrument.get("preview_pitch",60)

    @property
    def source(self):
        return self.instrument.get("provenance","User preset (source not specified)")

    def data(self):
        preset=self.validated()
        return {"version":1,"kind":"instrument","name":preset.name,"instrument":preset.instrument}


def load_preset(path):
    path=Path(path)
    with path.open("rb") as f:
        raw=f.read(MAX_FILE_BYTES+1)
    if len(raw)>MAX_FILE_BYTES:
        raise ValueError("Instrument file exceeds 64 KiB")
    try:
        data=json.loads(raw)
    except (ValueError,UnicodeError,RecursionError) as exc:
        raise ValueError("Invalid instrument JSON") from exc
    if not isinstance(data,dict) or type(data.get("version")) is not int or data["version"]!=1 or data.get("kind")!="instrument":
        raise ValueError("Unsupported instrument file format")
    return Preset(data.get("name"),data.get("instrument")).validated()


def save_preset(path, preset):
    """Export a new file, never silently replace a saved preset."""
    raw=(json.dumps(preset.data(),indent=2,ensure_ascii=False)+"\n").encode("utf-8")
    if len(raw)>MAX_FILE_BYTES:
        raise ValueError("Instrument file exceeds 64 KiB")
    path=Path(path)
    if not path.name.lower().endswith(SUFFIX):
        raise ValueError("Instrument filename must end in "+SUFFIX)
    # Exclusive creation preserves any existing file, even if another tool
    # creates it between the file picker and this call.
    with path.open("xb") as f:
        f.write(raw)


def discover_presets(directory=None):
    """Return named presets and readable filenames of rejected entries."""
    entries,errors=[],[]
    for folder in (BUNDLED_DIR, local_directory() if directory is None else Path(directory)):
        if not folder.is_dir():
            continue
        paths=(p for p in folder.iterdir() if p.is_file() and p.name.lower().endswith(SUFFIX))
        for path in sorted(paths,key=lambda p:p.name.casefold()):
            try:
                entries.append(load_preset(path))
            except (OSError,ValueError) as exc:
                errors.append(f"{path.name}: {exc}")
    return entries,errors


def filter_presets(entries, group):
    """The SFX: name prefix also categorizes portable user presets."""
    if group == "All sounds":
        return list(entries)
    if group == "Game SFX":
        return [entry for entry in entries if entry.is_effect]
    if group == "Instruments":
        return [entry for entry in entries if not entry.is_effect]
    raise ValueError("Unknown preset group")


def available_name(preset, instruments):
    """Preserve existing sounds; identical copies can reuse the same name."""
    name=preset.name
    n=2
    while name in instruments and instruments[name]!=preset.instrument:
        suffix=f" ({n})"
        name=preset.name[:80-len(suffix)]+suffix
        n+=1
    return name
