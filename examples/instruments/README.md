# Editable sound library

Each `*.psginst.json` contains one instrument only, with an optional recommended
preview key and provenance. Six sounds come from the owner-authorized original
[Below the Surface PT3](../prisoner/below_the_surface.pt3), by reading the
actual 50 Hz sample definitions 1–6 (not the melody or rhythm). Twenty-three other sounds are original Studio presets; the supplied Organ
is preserved as its own portable preset.

| Preset | Source | Preview |
| --- | --- | --- |
| Below: Rounded bass | Sample 1, 10 ticks | E2 |
| Below: Muted pluck | Sample 2, 14 ticks | B3 |
| Below: Pitch kick | Sample 3, 7 ticks, signed period sweep | E2 |
| Below: Closed hat | Sample 4, 4 ticks, noise period 3 | C4 |
| Below: Dry snare | Sample 5, 7 ticks, noise period 14 | C4 |
| Below: Quiet reply | Sample 6, 6 ticks | A3 |
| Soft piano | Generic software amplitude curve | C4 |
| Organ | Heikki's Organ_xyz; exact 30-tick custom volume curve, held tail | C4 |
| Short organ | Generic short attack / decay | C4 |
| Piano: Long warm | Long held decay (4.36 s envelope) | C4 |
| Piano: Bright | Brief initial pitch settling; 1.74 s envelope | C5 |
| Pluck: Crisp | Dry short pluck; 220 ms envelope | G4 |
| Bass: Deep | Held low sustain, initial pitch scoop | C2 |
| Bass: Bounce | 320 ms envelope; quick pitch settling | G2 |
| Organ: Tremolo | Sustained repeating amplitude tremolo | C4 |
| Lead: Vibrato | Sustained tone, delayed repeating pitch vibrato | C5 |
| Bell: Soft | High square tone; 1.54 s decay | G5 |
| Drum: Tone kick | Downward pitch sweep; 180 ms envelope, tone-only | C2 |
| Drum: Open hat | Noise-only, 360 ms decay | C4 |

## Expanded musical palette

The following eleven original patches are intended especially for small
jazz/blues/swing and retro game arrangements. Each occupies one voice.

| Preset | Character and use | Preview |
| --- | --- | --- |
| Bass: Upright | Rounded plucked attack, 420 ms decay; walking bass | E2 |
| Bass: Picked | Tight dry 200 ms attack for rhythmic eighth-notes | G2 |
| Keys: Jazz comp | Short chord stab, two notes on separate channels | E4 |
| Keys: Glass mallet | Bright strike, pitch settling, ringing 620 ms decay | G5 |
| Keys: Dream pad | Gentle swell and repeating amplitude, held chords | C4 |
| Lead: Mellow reed | Soft attack, delayed subtle vibrato, held tone | G4 |
| Lead: Muted brass | Scooped punchy accent, finite 380 ms decay | F4 |
| Lead: Blues bend | Approximately semitone scoop at G4, subtle vibrato | G4 |
| Lead: Arcade sparkle | Bright square attack, repeating tail and tiny pitch variation | C5 |
| Drum: Brush | Quiet shaped noise, 240 ms, noise period 15 | C4 |
| Drum: Rim click | Short woody tone + noise, 80 ms, noise period 5 | C5 |

Quick pairings: Upright + Mellow reed + Brush for a small jazz trio;
Upright + Blues bend + Rim click for blues; Picked + Arcade sparkle +
an existing PSG drum for retro action. For a chord, use up to three
tone voices and leave percussion out or play it between notes.
These are PSG approximations of instrumental character, not samples of
real instruments. Pitch curves are in period units rather than semitones;
the magnitude of a bend varies with the note's octave. Brush and Rim click
use different chip-wide noise periods, so don't overlap their audible
ticks. No real-time FM, extra voices or external audio are required.

The library item **Organ** is the supplied Organ_xyz instrument, distinct from
the simple built-in project Organ. Load it in Sound Designer; when saved into
a fresh project, Studio uses the name Organ (2) to avoid replacing the built-in
sound. Its three-voice audition can be used for sustained harmonies: the
30-point curve holds amplitude 4 after 600 ms.

These presets use one PSG voice per note. The longer piano sound decays
while a key is held; key release still stops the voice immediately (unless
MIDI sustain holds it). There is no separate release envelope yet. The tone
kick does not request noise; the open hat uses the chip-wide shared noise
period, so incompatible simultaneous noise voices are still rejected by the
normal compiler. The recommended preview keys are especially useful for
pitch-sweep sounds.

Sample amplitude arrays, signed offsets, tone/noise flags and sample loop
tails are exact copies from the supplied original module. The PT3.5 volume
table matches Studio's rounded relative-volume formula for all 256
level/volume combinations. Noise periods for hat/snare come from the original
authoring settings (they were not stored in the samples).

These are **editable sound presets, not a bit-identical PT3 player**. For
example the original PT3 E2 period is 1327, whereas Studio uses 1357 at its
default A440 tuning. Offset sweeps are the same in period units; the Studio
clamps to the legal hardware range instead of wrapping. Noise-only register
periods and disabled/silent mixer states can differ without sounding a tone.
Use the recommended low note for the pitch kick. Import the original
lVGM or PT3 for exact track playback, not these extracted presets.

No copyrighted third-party tunes, presets derived from Sleng Teng or private
game source are included.

## Game sound effects

Choose the **Game SFX** group in Sound Designer or Instrument Library.
These 20 original effects are ordinary editable presets, not recordings.
Their `SFX:` name prefix controls grouping, including local user presets.
Each uses a single PSG channel. The 17 one-shots end their volume curve at zero
and do not loop. Their duration includes the final silent tick; use full volume
and the recommended key for the authored pitch sweep.

| Effect | Key | Curve | Sound |
| --- | --- | ---: | --- |
| SFX: Menu tick | E5 | 80 ms | Dry high tick |
| SFX: Jump | C4 | 200 ms | Rising spring sweep |
| SFX: Landing | D2 | 120 ms | Low gritty thump |
| SFX: Pickup | A5 | 240 ms | Two bright ascending chirps |
| SFX: Confirm | C5 | 240 ms | Two rounded affirmative beeps |
| SFX: Denied | C3 | 240 ms | Two low buzzy pulses |
| SFX: Damage | B3 | 220 ms | Broken descending impact |
| SFX: Door mechanism | B2 | 320 ms | Grinding slide then clunk |
| SFX: Explosion | A2 | 480 ms | Broad low decaying noise |
| SFX: Splash | C4 | 320 ms | Bright irregular spray |
| SFX: Alarm pulse | C5 | 400 ms | Alternating interrupted pulses |
| SFX: Laser pulse | F#5 | 180 ms | Fast falling energy sweep |
| SFX: Switch click | D5 | 80 ms | Quick mechanical switch |
| SFX: Pipe travel | G3 | 320 ms | Hollow rising transport tone |
| SFX: Checkpoint | C5 | 280 ms | Two confirmation tones |
| SFX: Crate scrape | F2 | 260 ms | Low granular scrape |
| SFX: Fish breach | C4 | 260 ms | Short bright spray |

### Three ambient waterfalls

| Effect | Noise period | Entry ramp | Repeating loop | C data |
| --- | ---: | ---: | ---: | ---: |
| SFX: Waterfall gentle | 5 | 80 ms | 960 ms | 208 B |
| SFX: Waterfall heavy | 27 | 120 ms | 1,280 ms | 280 B |
| SFX: Waterfall turbulent | 14 | 100 ms | 1,600 ms | 340 B |

These are noise-only continuous sounds: fine spray, heavy low rush and
irregular foamy surges respectively. There is no silent gap or restart of
the noise generator at the repeat point. All three expose their editable
volume loop; the C table loops to its explicit LOOP_START. Stop playback
when leaving the waterfall area. Only one shared noise period is available
on the PSG, so music drums may require a mixer priority decision.

Select and load, edit the volume/period graph, and Use draft or Save
instrument as usual. **Hear SFX** plays a one-shot or three ambient cycles with one
click (MIDI monitor stops first; Start monitor to resume). **Export SFX…**
exports the selected library effect or the Designer's edited draft to a
fresh subfolder: editable preset, standalone lVGM (silent loop for a
one-shot, audible loop for ambient), bounded native WAV preview, small C
table and checksum metadata. Mixed/only-noise effects still
obey the hardware's shared noise rules. See [game effects](../../INSTRUMENTS.md#game-effects)
for the 4-byte-per-tick C table contract. There is no separate AYFX export.
