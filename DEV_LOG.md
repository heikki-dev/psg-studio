# Development log

## 2026-12-25 — standalone baseline

Extracted the existing Python studio and native renderer/decoder into a
standalone repository. Removed game-specific paths and bundled track
dependencies; the local track library and test fixtures use user-provided
files or diagnostic register data. Kept the 50 Hz timeline and lVGM codec.

Initial Linux check: native helper build, 11 passing Studio host tests,
3 passing Tk widget tests (Xvfb), and 5 passing codec tests. Windows
helper is the existing cross-built executable (not yet run on Windows).
Next: drum step editor with PSG-aware presets and audition.

## 2026-12-25 — original Prisoner tracks

Added owner-approved standalone library entries for Below the Surface
(exact lVGM, PT3 and original readable score) and Echoes in the Deep (PT3).
No game source, artwork, or third-party-derived track content. Original
music files are byte-for-byte copies. Local track directory remains supported.
All 17 Studio tests (including actual Tk selection) and 5 codec tests pass.
Both original PT3 modules and the actual lVGM import, render across two loops
and re-export with exact register round-trips. Windows listening not tested.


## 2026-12-26 00:00 Finland — drum grid and short previews

Added per-bar 16-step kick/snare/hat editing, protected melodic/long notes,
isolated preset audition and one-bar or selected-clip mixed previews with
absolute playhead position. Real hardware noise-period conflicts are rejected
before editing; no extra voices or synthetic layers. Editing is undoable and
stops playback until preview is restarted.

Verification: 23 Studio tests (including real Tk widgets and native AY
renderer, all passed without skips), and 5 codec tests passed. These include
exact register/PCM mixing and loop range tests. The user's Casio USB-MIDI
connection diagnostic passed on Windows; that diagnostic remains on its
feature branch. Live MIDI instrument audition and sequential recording are
next, not yet tested on physical hardware.
