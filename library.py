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
    ("Jazz: After Hours Window", ORIGINALS_DIR / "after_hours_window.psgproj.json"),
    ("Blues: Cellblock Shuffle", ORIGINALS_DIR / "cellblock_shuffle.psgproj.json"),
    ("Swing: Last Train Hop", ORIGINALS_DIR / "last_train_hop.psgproj.json"),
    ("8-bit: Keys After Curfew", ORIGINALS_DIR / "keys_after_curfew.psgproj.json"),
    ("Chiptune: Pixel Skylines", ORIGINALS_DIR / "pixel_skylines.psgproj.json"),
    ("Dream: Moon Through Bars", ORIGINALS_DIR / "moon_through_bars.psgproj.json"),
    ("Dream: Quiet Blue Morning", ORIGINALS_DIR / "quiet_blue_morning.psgproj.json"),
    ("Dream: Weightless Corridor", ORIGINALS_DIR / "weightless_corridor.psgproj.json"),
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
