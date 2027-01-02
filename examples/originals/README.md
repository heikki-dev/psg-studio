# Original PSG Studio music

Current audition projects are available here as editable `.psgproj.json`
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

## Listen to the auditions

Open the editable projects from Track library in Studio, or render audio
previews directly. Use a new output directory outside the repository:

```sh
python examples/originals/preview_tracks.py auditions-wav
python examples/originals/preview_tracks.py auditions-mp3 --mp3
python examples/originals/preview_tracks.py selected --mp3 --include-projects --track voltage_bloom --track six_green_lights
```

WAV requires only Studio's native renderer; MP3 requires ffmpeg on PATH.
Repeat `--track SLUG` to choose playback order. With no selection the
whole original library is rendered, as before. `--include-projects`
adds the editable project, lVGM, and provenance metadata for each
selected song. The audition README lists the actual ROM bytes and
loop seam; output is written only to a new directory.
Each file contains the full loop and six seconds of the next pass, with
no added fade or gain. The accompanying README lists tempo and seam time.
The output directory must not already exist. These auditions are not
integrated into Prisoner or any other game.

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

## Three boss-fight auditions

| Title | Key / tempo | Feel | Loop | lVGM |
| --- | --- | --- | ---: | ---: |
| Iron Warden | E-centered Phrygian, 108 BPM | Heavy robot march, brass-like stabs | 26.66 s | 3,370 B |
| Red Alarm | B minor, 156 BPM | Fast angular escape, clipped melody | 24.62 s | 4,391 B |
| Pressure Chamber | A minor, 96 BPM, 55% swing | Half-time dub tension, offbeat organ | 30.00 s | 3,351 B |

**Iron Warden**: a low repeated step sets the weight. The E–B♭–F–E
tritone question is answered and developed, with a higher chromatic
alarm section over C–F–E♭–B. 0–8.89 s heavy steps, 8.89–17.78 s
alarm lift, 17.78–26.66 s return. A uses the sustained deep bass to
keep the march forceful, B is muted-brass lead, C trades low pitched
kicks, dry rim clicks and short tonal stabs. B7 leads back to E.

**Red Alarm**: a fast angular question with a short answering phrase;
a staggered eighth/sixteenth pulse instead of a continuous run of
arpeggios. 0–6.15 s pursuit, 6.15–12.31 s variant, 12.31–18.46 s
narrow escape, 18.46–24.62 s return. Bass and lead carry the energy,
the third lane interleaves short tonal replies and percussion. The
F♯ dominant cadence returns to B minor.

**Pressure Chamber**: a heavier, unhurried bass groove and a sparse
E–C–B♭–A blue-note call, followed by a response; guarded organ
offbeats and dry clicks keep the tension while leaving space.
0–10 s pressure, 10–20 s warning, 20–30 s return. E7 leads back to
A minor. All bass and melody notes are freshly written; no existing
riddim or tune is reproduced.

Three real PSG hardware voices, with noise only on C. The last bar
of each audition leads back into its opening motif, no fade or
one-off intro. For a robot puzzle boss I would audition Iron Warden
first; for a faster arcade boss, Red Alarm; for something less
conventional and more atmospheric, Pressure Chamber. None is added
to the game ROM yet.


## 2027-01-02 — modern hard dance / experimental / boss auditions

**Voltage Bloom** — euphoric hardstyle, F♯ minor, 160 BPM, 24 bars /
36.00-second loop, 6,720-byte lVGM. An original syncopated F♯–A–C♯
ascent opens into a high E; a descending answer and higher final
variation keep the identity. No borrowed melody, recording, or rhythm.

| Time | Arrangement |
| --- | --- |
| 0–6 s | Ignition: fragment of the hook with half-density kicks |
| 6–18 s | First drop: four-on-floor pitched kick and rising reverse bass |
| 18–24 s | Air break: sustained melody and two-note harmony, short kick build |
| 24–36 s | Final drop: higher hook, return via C♯ dominant cadence |
| 36–42 s | Preview only: first six seconds of the next loop |

Channel A time-shares the descending pitched kick (20 ms period
and volume curves) and the swelling offbeat bass; B sings the hook;
C alternates short noise hats/claps with harmonic replies. All three
voices are real PSG channels. No FM, samples, effects processing,
or added channels. The break drops the quarter-note kick briefly and
reintroduces it before the drop; no fade at the seam.
Open **Track library → Original: Voltage Bloom (editable)**.
The source is `night_20270102.py`; use the regular builder and export.

**Servo Riot** — industrial rawstyle, C minor with chromatic D♭/G♭
pressure notes, 174 BPM, 24 bars / 33.10-second loop, 7,807-byte lVGM.
The terse tritone call is answered by lower register stabs, then an
exposed half-time siren break. A distinctly darker, more mechanical
track than Voltage Bloom.

| Time | Arrangement |
| --- | --- |
| 0–5.52 s | Lock in: low-register warning call, half-density kicks |
| 5.52–16.56 s | Raw drop: distorted-feeling pitched kick and gated bass |
| 16.56–22.06 s | Siren break: sustained bass and alarm notes, kick build |
| 22.06–33.10 s | Kick switch: 3+3+2+4+4 and 4+4+3+2+3 kick accent groups |
| 33.10–39.10 s | Preview only: first six seconds of next loop |

Channel A uses two original kick curves and a short gated, pitched bass
tail. B alternates a raw pulse/tuning wobble with a cleaner warning
voice. C shares short noise clicks, steel snare and clipped tonal stabs.
The second drop changes kick timbre and rhythm; it retains the main
hook. All tone/noise generation stays within the three PSG channels.
Open **Track library → Original: Servo Riot (editable)**.

**Neon Pinball** — happy-hardcore / playful Japanese-style hard dance,
A major, 192 BPM, 24 bars / 30.00-second loop, 6,521-byte lVGM.
The A–C♯–E question and F♯-minor reply have a bright, bouncing
arcade personality, in contrast with the dark Servo Riot.

| Time | Arrangement |
| --- | --- |
| 0–5 s | Launch: Hook straight away, reduced kick density |
| 5–15 s | Fast rally: four-on-floor with skipping bass notes |
| 15–20 s | Broken relay: 0/6/10-step kicks, melodic calls alternate B/C |
| 20–25 s | Singalong: longer two-voice harmony with half-density kicks |
| 25–30 s | Last rally: original hook returns, dominant turnaround |
| 30–36 s | Preview only: first six seconds of next loop |

A uses a fast pitched kick and clipped, bouncy root/fifth bass. B's
Glint patch sings the hook; C replies in its gaps, sharing a channel
with clipped noise percussion. The major/minor contrasts, a staggered
relay and sustained singalong make the arrangement move without extra
PSG hardware. Open **Track library → Original: Neon Pinball (editable)**.

**Fractal Relay** — futuristic rhythmic phase relay, D Dorian with a
brief F♯ color in the bridge, 120 BPM, 20 bars / 40.00-second loop,
4,129-byte lVGM. Five-bar phrases replace the standard four-bar cycle.
The bass repeats every five sixteenth steps, so its placement shifts
against the 4/4 grid; the louder accent occurs every seven bass pulses.
The main D–F–A signal trades its third tone between B and C, then
reassembles into one line.

| Time | Arrangement |
| --- | --- |
| 0–10 s | Seed signal: quieter orbit, melody passed between channels |
| 10–20 s | Orbit: louder five-step rhythm, completed hook and response |
| 20–30 s | Aperture: held, slightly detuned square waves and low gravity bass |
| 30–40 s | Reassembly: orbit and hook return, suspended turnaround |
| 40–46 s | Preview only: first six seconds of next loop |

The aperture intentionally uses B and C on the same nominal pitch
with different tone periods, producing interference/beating rather
than an external chorus effect. C supplies quiet data clicks in the
remaining gaps. No extra PSG voice, FM, samples or processing.
Open **Track library → Original: Fractal Relay (editable)**.

**Memory of Rain** — futuristic organic-signal ambient, B minor
opening into D major with a G Lydian color, 90 BPM, 16 bars /
42.66-second loop, 6,979-byte lVGM. Rather than another dance beat,
the soundscape evolves from fragmented machine-like packets into a
long, human-feeling melody. The little tonal rain noises and fading
replies are played as real notes on the third voice, not digitally
added effects.

| Time | Arrangement |
| --- | --- |
| 0–10.67 s | Cold boot: incomplete melodic questions, rain particles |
| 10.67–21.33 s | First memory: full hook, softer staggered octave echoes |
| 21.33–32.00 s | Sky opens: broad sustained notes, contrary lower line |
| 32.00–42.66 s | Last transmission: return of the hook and F♯ turnaround |
| 42.66–48.66 s | Preview only: first six seconds of next loop |

A uses a slow breathing volume curve with a low held pedal; B's
short signal fragment develops into a soft-envelope voice; C
switches between pitched noise particles, pure tone and air.
Each sound is editable. No FM, samples, extra hardware voices or
external processing. Open **Track library → Original: Memory of Rain
(editable)**.

**Six Green Lights** — AI puzzle boss, E minor with chromatic
tension and a brief major release, 100 BPM, 18 bars /
43.20-second loop, 2,513-byte lVGM. A nine-beat phrase (5.4 s)
instead of conventional four-beat repetition mirrors the
conceptual rhythm of the AI mid-boss lamps. The signal has five
searching beats, a two-beat noise-free harmonic opening and two
beats of renewed tension. The opening is a musical idea, not a
guaranteed in-game switch-timing cue.

| Time | Arrangement |
| --- | --- |
| 0–10.8 s | Search: establish E–G–F–B♭–A question and major opening |
| 10.8–21.6 s | Different search responses and register lift |
| 21.6–32.4 s | Pressure: sharper lead and double bass pickups |
| 32.4–43.2 s | Final circuit and dominant turnaround |
| 43.2–49.2 s | Preview only: first six seconds of next loop |

A is the core pulse with short pitch-down accents; B carries
the recurring signal; C ticks and answers, switching to clear
tone for the open chord. The palette stays deliberately less
busy than a shooter theme so it can play while the player
solves a timed puzzle. Open **Track library → Original: Six
Green Lights (editable)**. Not integrated into Prisoner.

**The Last Lock** — heroic final-boss gallop, G harmonic minor with
relative-major bridge, 160 BPM Studio grid (106.7 BPM dotted pulse),
24 bars / 36.00-second loop, 4,810-byte lVGM. The 12-sixteenth
musical measures cross the Studio 4/4 bar lines for a genuine 6/8
feel. The original G–D–C–B♭–D horn call answers in E♭ and turns
through D7. A broad middle section opens into B♭ major before the
final, higher-register return.

| Time | Arrangement |
| --- | --- |
| 0–9 s | Last gate: establish horn hook and galloping root/fifth bass |
| 9–18 s | Rising alarm: bristling horn and higher bass pickups |
| 18–27 s | Against the machine: longer heroic lines, breathing bass |
| 27–36 s | Break the lock: reprise, upper octave and dominant return |
| 36–42 s | Preview only: first six seconds of next loop |

The galloping accents are on A; B is the sustained PSG horn;
C alternates short steel noise drums and pitched counter-stabs.
The bridge uses fewer drum hits and long harmonies, giving a
meaningful contrast to the action and to Six Green Lights'
methodical puzzle feel. Open **Track library → Original: The
Last Lock (editable)**. Not yet integrated into Prisoner.
