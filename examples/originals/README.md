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

## Three faster dream-piano auditions

All three are 12-bar original loops with a sustained single left-hand
note per bar and a one/two-note right hand. No percussion, FM, samples or
extra PSG voices. They deliberately differ in rhythm and sound.

| Title | Key / tempo | Feel | Loop | lVGM |
| --- | --- | --- | ---: | ---: |
| Window Above the Yard | E major, 92 BPM | Warm lyrical piano, floating ninths | 31.30 s | 778 B |
| Lantern Drift | D Dorian, 84 BPM, 57% swing | Modal, gently swaying exact Organ_xyz | 34.28 s | 1,759 B |
| Glass Stair | F major, 104 BPM | Bright, light 3+3+2 eighth-note pulse | 27.70 s | 1,024 B |

**Window Above the Yard** uses Piano: Long warm. The B–G♯–F♯–E
question descends, answered by a rising E–G♯–B phrase. The bridge
lifts the melody over F♯m7–G♯m7–A–B and returns to a varied dominant
cadence. 0–10.43 s question, 10.43–20.87 s lift, 20.87–31.30 s return.

**Lantern Drift** uses the owner's exact Organ_xyz patch on A/B/C,
including its held volume tail and pitch offset (unchanged). F–A–B–A
is the modal pickup, answered in G and C, then A7 leads back to D minor.
The bridge lets longer notes breathe with light swing. 0–11.43 s
lantern, 11.43–22.86 s blue lift, 22.86–34.28 s return.

**Glass Stair** uses Piano: Bright. C–A–G falls on 0, 6, 12 sixteenth
steps, answered by A–C–D rising; the brief middle expands the contour
before reintroducing the rhythmic motif. The final C harmony leads
back to F. 0–9.23 s step up, 9.23–18.46 s float, 18.46–27.70 s step home.

Open any of these in **Track library**, select **Piano**, then Play.
A is left hand, B is right-hand lower note, C is right-hand melody.
The combined roll displays the actual three notes; edit, undo and save
a separate project copy. Each entire arrangement repeats, no fade.
