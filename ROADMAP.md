# Development roadmap

Aim: fast, enjoyable composition for real three-channel MSX PSG.

1. Standalone baseline, clean project paths and repeatable run/test.
2. Drum grid: kick/snare/hat instruments, one-click step editing, audition,
   shared-noise constraints and fast loop preview.
3. Bass and melodic writing: clear piano roll, step length, editing helpers,
   pitch audition, keyboard controls, groove options.
4. Arrange: reusable patterns, copy/duplicate/resize, song sections, undo,
   reliable start/stop/loop transport.
5. Instrument designer: practical PSG tone/noise/envelope controls, volume
   shaping, hardware conflict explanation and preview.
6. Import/export: deterministic JSON/lVGM/C/WAV, test PT3 and PSG files,
   evaluate PT3 export without promising unsupported conversion.
7. Polish: compact Windows layout, actual GUI tests, MSX1/MSX2 50/60 Hz
   register comparison, documentation and ready-to-try release.

One verified, coherent improvement per iteration; prioritize usability over
feature count. Keep the hardware constraints visible and the source simple.
