"""Discover locally supplied tracks; no bundled game assets."""
import os
from pathlib import Path

MUSIC_DIR = Path(__file__).resolve().parent / "tracks"

def discover_tracks(directory=None):
    if directory is None:
        directory = Path(os.environ.get("PSG_STUDIO_TRACKS", MUSIC_DIR))
    directory = Path(directory)
    if not directory.is_dir():
        return ()
    paths = sorted((p for p in directory.iterdir() if p.is_file() and
                    (p.suffix.lower() in (".pt3", ".lvgm") or
                     p.name.lower().endswith(".psgproj.json"))),
                   key=lambda p: p.name.casefold())
    return tuple((p.name, p) for p in paths)
