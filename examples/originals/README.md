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

## Current audition: Pixel Escape

**Pixel Escape** — simple arcade/shooter beeper, D minor, 132 BPM,
16 bars (29.10 s loop), 1,589-byte lVGM. For the Prisoner computer
mini-game concept, not yet integrated into either game.

- 0:00–0:07.27: short square-wave question and higher answer.
- 0:07.27–0:14.55: repeat the hook, with a higher altered cadence.
- 0:14.55–0:21.82: F-major melodic lift; keep the bass pulse and backbeat.
- 0:21.82–0:29.10: recognisable hook returns; A7/C-sharp leads back to D minor.

A = short root/fifth/octave pulse; B = plain square-wave melody
(no pitch modulation); C = short tonal replies and sparse dry noise
clicks, not an extra percussion channel. No borrowed melody or recording.
The short motif shares its 0–4–7–8 syncopated onset shape across the
question, answer and echo; longer contrasting notes make the bridge
distinct without abandoning the underlying pulse. The A7 last bar
establishes a turnaround, not an ending or fade. The last pickup and
first note are contiguous across the exact 50 Hz loop seam.

Open **Track library → Original: Pixel Escape (editable)**, Play with
Loop enabled, or mute individual voices to hear the construction.
Export generates the single-bank lVGM, header and WAV bundle. The
editable score and deterministic builder are the source; change either
the generator or a saved project copy, not the exported bytes.
