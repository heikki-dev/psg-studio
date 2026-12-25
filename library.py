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

def discover_tracks(directory=None):
    bundled = ()
    if directory is None:
        directory = Path(os.environ.get("PSG_STUDIO_TRACKS", MUSIC_DIR))
        bundled = tuple((name, path) for name, path in PRISONER_TRACKS if path.is_file())
    directory = Path(directory)
    if not directory.is_dir():
        return bundled
    paths = sorted((p for p in directory.iterdir() if p.is_file() and
                    (p.suffix.lower() in (".pt3", ".lvgm") or
                     p.name.lower().endswith(".psgproj.json"))),
                   key=lambda p: p.name.casefold())
    return bundled + tuple((p.name, p) for p in paths)
