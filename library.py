"""Discover bundled original examples and locally supplied tracks."""
import os
from pathlib import Path

MUSIC_DIR = Path(__file__).resolve().parent / "tracks"
PRISONER_DIR = MUSIC_DIR.parent / "examples" / "prisoner"
PRISONER_TRACKS = (
    ("Prisoner: Below the Surface (lVGM)", PRISONER_DIR / "below_the_surface.lvgm"),
    ("Prisoner: Below the Surface (PT3)", PRISONER_DIR / "below_the_surface.pt3"),
    ("Prisoner: Echoes in the Deep (PT3)", PRISONER_DIR / "echoes_in_the_deep.pt3"),
)

EDITABLE_EXAMPLES = (
    ("Prisoner: Below the Surface (editable)", PRISONER_DIR / "below_the_surface.editable.psgproj.json"),
)
ORIGINALS_DIR = MUSIC_DIR.parent / "examples" / "originals"
ORIGINAL_TRACKS = (
    ("Original: Pixel Escape (editable)", ORIGINALS_DIR / "pixel_escape.psgproj.json"),
    ("Original: Window Above the Yard (editable)", ORIGINALS_DIR / "window_above_the_yard.psgproj.json"),
    ("Original: Lantern Drift (editable)", ORIGINALS_DIR / "lantern_drift.psgproj.json"),
    ("Original: Glass Stair (editable)", ORIGINALS_DIR / "glass_stair.psgproj.json"),
    ("Original: Iron Warden (editable)", ORIGINALS_DIR / "iron_warden.psgproj.json"),
    ("Original: Red Alarm (editable)", ORIGINALS_DIR / "red_alarm.psgproj.json"),
    ("Original: Pressure Chamber (editable)", ORIGINALS_DIR / "pressure_chamber.psgproj.json"),
    ("Original: Voltage Bloom (editable)", ORIGINALS_DIR / "voltage_bloom.psgproj.json"),
    ("Original: Servo Riot (editable)", ORIGINALS_DIR / "servo_riot.psgproj.json"),
    ("Original: Neon Pinball (editable)", ORIGINALS_DIR / "neon_pinball.psgproj.json"),
    ("Original: Fractal Relay (editable)", ORIGINALS_DIR / "fractal_relay.psgproj.json"),
    ("Original: Memory of Rain (editable)", ORIGINALS_DIR / "memory_of_rain.psgproj.json"),
    ("Original: Six Green Lights (editable)", ORIGINALS_DIR / "six_green_lights.psgproj.json"),
    ("Original: The Last Lock (editable)", ORIGINALS_DIR / "the_last_lock.psgproj.json"),
)
BUNDLED_TRACKS = PRISONER_TRACKS + EDITABLE_EXAMPLES + ORIGINAL_TRACKS

def is_bundled_track(path):
    return any(p.resolve()==Path(path).resolve() for _,p in BUNDLED_TRACKS)

def discover_tracks(directory=None):
    bundled = ()
    if directory is None:
        directory = Path(os.environ.get("PSG_STUDIO_TRACKS", MUSIC_DIR))
        bundled = tuple((name, path) for name, path in BUNDLED_TRACKS if path.is_file())
    directory = Path(directory)
    if not directory.is_dir():
        return bundled
    paths = sorted((p for p in directory.iterdir() if p.is_file() and
                    (p.suffix.lower() in (".pt3", ".lvgm") or
                     p.name.lower().endswith(".psgproj.json"))),
                   key=lambda p: p.name.casefold())
    return bundled + tuple((p.name, p) for p in paths)
