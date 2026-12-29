# Development roadmap

Aim: fast, enjoyable composition for real three-channel MSX PSG.

1. Standalone baseline, clean project paths and repeatable run/test.
2. **Done:** drum grid, kick/snare/hat presets, one-click step editing,
   independent hit audition, mixed bar/clip preview and shared-noise checks.
3. **Live audition, backing and recording done:** selected real PSG channel,
   editable instrument, velocity, sustain, one-pass quantized clip recording
   with optional backing count-in, explicit replace/discard and undo.
   **Polyphonic solo capture done:** two or three real channels, sustain,
   deterministic allocation and atomic aligned clip replacement.
   Next: improve editing ergonomics and keyboard/recording workflow after
   physical PC feedback; no overdub or latency compensation yet.
   The verified connection-check branch remains separate; its reusable input
   boundary is shared byte-for-byte.
4. **Core editing done:** pinned piano keys/time ruler, isolated pitch
   audition, move/resize/copy/transpose shortcuts, atomic validation.
   **Swing and fractional BPM done:** exact shared quantization, region
   playback, recording and musical playhead. Richer step-entry later.
5. Arrange: reusable patterns, copy/duplicate/resize, song sections, undo,
   reliable start/stop/loop transport.
6. **Shared instrument engine done:** optional bounded 20 ms volume and
   period curves with separate hold/loop tails; old instruments retain exact
   register output. **Graphical designer done:** mouse drawing, exact point
   edit, resize, independent loops, draft/live preview and explicit save.
   **Instrument library done:** portable per-sound JSON, live draft browsing,
   original Below the Surface sample shapes and generic presets. The original
   score is now a separate editable arrangement. 2/3-channel keyboard
   audition and polyphonic recording are implemented. **MIDI CC Learn done:**
   eight sound/input targets, start/stop/panic, local per-device/channel
   mapping, explicit absolute/relative modes. No multi-pad mapping.
   Next: physical PC trial and feedback. Unified Sound Designer, 18 presets
   and velocity maps are implemented. **WAV analysis done:** bounded
   local PCM decode, 20 ms RMS/peak, trimmed audible span, pitch confidence
   and possible multiple-note diagnostics. **Editable AY fitting done:**
   nonlinear volume levels, explicit crop/hold/silence and native envelope
   comparison. **GUI draft importer done:** source/PSG audition, visual RMS
   comparison and isolated draft transfer. **Game SFX library done:** 12
   original finite one-channel effects, categorized in Designer/Library.
   **Complete-effect preview/export done:** exclusive one-shot audition,
   finite lVGM with silent loop, WAV and channel-relative C table.
   **Independent MSX1/MSX2 PAL/NTSC verification done:** 24 streams,
   including all standalone effects and fresh WAV-fit diagnostics.
   **Clean desktop regression done:** 137 passing tests, original
   assets and compiler unchanged. Next: physical PC feedback; an actual
   Casio note sample and optional release-tail design remain open.
7. Import/export: deterministic JSON/lVGM/C/WAV, test PT3 and PSG files,
   evaluate PT3 export without promising unsupported conversion.
8. **PC trial workflow ready:** compact layout, fresh MIDI starter, Windows
   MIDI launcher and quick-start. Actual Tk and independent MSX1/MSX2
   50/60 Hz register regressions passed. Physical Windows/Casio feedback
   confirmed core MIDI recording on Windows. New instrument-design,
   polyphonic capture and controller tuning are ready for physical trial.
   December 30 feedback priority: [combined piano mode and free recording](PIANO_MODE_PLAN.md).
   Foundation complete; main-window view and compact free transport next.

One verified, coherent improvement per iteration; prioritize usability over
feature count. Keep the hardware constraints visible and the source simple.
