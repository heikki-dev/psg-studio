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

## 2026-12-25 — USB-MIDI connection diagnostic (feature branch)

Added optional Mido/RtMidi input boundary and separate Windows/CLI monitor
to check Casio PX-S7000 key/pedal events. Bounded queue, timestamped callback,
explicit device selection, missing-device and reconnect handling, release
pair summary and local logs. Hardware-independent tests use injected MIDI
events; actual Mido messages are tested when optional dependencies exist.
Next: physical Windows/Casio check before live audition and recording.
Verification: 11 MIDI tests, 17 existing Studio tests under Xvfb, 5 codec
tests passed; native dependency discovery failure logged on cloud without
ALSA sequencer. Windows Python 3.9 x64 dependency wheels available.
