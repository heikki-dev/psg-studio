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
