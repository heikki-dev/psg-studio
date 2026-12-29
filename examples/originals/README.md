# Original PSG Studio music

Current audition projects will appear here as editable `.psgproj.json`
scores and matching 50 Hz `.lvgm` streams, with provenance and hashes
in `.lvgm.json`. The previous eight genre studies were retired from the
active library at the owner's request. They remain in Git history.

The existing Prisoner library and all instrument/effect presets are unchanged.

Each new composition must use at most three PSG voices, an original melody,
and a musically smooth loop. Build selected registered scores with:

```sh
python examples/originals/build_tracks.py
python examples/originals/build_tracks.py --check
```

The reusable builder helpers create editable clip/voice assignments, compile
50 Hz registers and verify the single-bank 8173-byte lVGM payload limit.
