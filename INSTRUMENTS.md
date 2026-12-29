# PSG instruments

An editable instrument is a named project preset. Its legacy fields are
unchanged: `tone`, `noise`, `noise_period` (1–31), `decay` (0–15 per tick)
and `sustain` (0–15). At most three physical PSG voices can sound, sharing
one noise period. The player or MIDI velocity selects each note's peak
volume (0–15).

## Optional software curves

The arrangement JSON remains version 1. Old presets need no migration.
This example is one isolated test pitch shape, not a song:

```json
{
  "tone": true,
  "noise": false,
  "noise_period": 1,
  "decay": 0,
  "sustain": 15,
  "volume_curve": [15, 11, 8, 5, 3, 0],
  "period_curve": [14, 6, 0, -2, 2],
  "period_loop_start": 3
}
```

- Each array contains 1–256 integer values, sampled every **20 ms**.
- `volume_curve`: relative level 0–15, multiplied by note volume and
  rounded to the closest PSG level. This replaces decay and sustain.
  A zero-volume tick disables the tone and noise request.
- `period_curve`: additive signed offset (−4094…4094) to the note's AY
  tone period. Lower periods raise pitch. The final period is clamped
  to the 1–4095 hardware range. No effect on noise-only instruments.
- Optional `period_offset` (−128…128, default 0) adds a constant to that
  period curve before the hardware clamp. Set manually or via MIDI CC.
  Zero/absent retains the legacy tuning. It is not a semitone transposition.
- Each curve holds its final value unless `volume_loop_start` or
  `period_loop_start` is set to a valid zero-based index into that
  array. The tail repeats from that point; null is the same as absent.
  Curves can have different lengths and loops.
- New notes/retriggers reset the curves. Note release is immediate;
  pedal sustain holds the note until released. There is no independent
  hardware envelope or extra release voice.

## Local WAV note analysis and fitting

Record a single note, ideally C4 (MIDI 60), held for 4–5 seconds and released
without pedal or other keys. Use 16/24-bit integer PCM WAV, mono or stereo,
8–96 kHz, at most 15 seconds and 16 MiB.

1. Open **MIDI audition → Sound designer → Fit WAV…** (also available
   under Instrument → Edit curves). Open a WAV; analysis runs in the
   background. The graph compares normalized source and native PSG RMS
   over the retained note span. Read the quality warnings.
2. If pitch is uncertain, enter the reference MIDI note (C4 = 60) and
   Refit. Adjust tail or smoothing if needed, then Refit. Suspected
   multiple notes require a cleaner recording.
3. **Hear source** and **Hear PSG** audition one at a time through the
   same PC audio output; source is trimmed and mono. The live MIDI monitor
   and backing stop during comparison. The input/output controls are
   locked while analyzing; Cancel remains available.
4. **Use draft** loads the fitted curve and pitch into Sound Designer only.
   Start monitor to test it on the keyboard. Edit if needed and Save
   instrument (or Use draft then Apply in the project dialog). Cancel
   leaves the project and previous draft unchanged. No WAV data is saved.

A diagnostic command is also available:

```bat
python wav_analysis.py "my-note.wav" --midi 60
```

Omit `--midi` for a conservative automatic pitch suggestion (about A0–B6;
explicit notes A0–C8 are accepted). The JSON report contains the audible
span in samples, 20 ms AC RMS/peak levels, estimated pitch and confidence,
and quality warnings. Uncertain pitch needs a manual reference. A chord,
separate notes, noise, clipping, or weak fundamental can make an estimate
unreliable; octave-related notes cannot always be distinguished. The end of
the audible sound is not necessarily the key-release time. A long sample
will need shortening for the 256-tick PSG curve.

Create a new editable instrument and compare its native PSG output:

```bat
python wav_fit.py "my-note.wav" --midi 60 --output suggested.psginst.json --compare
```

Open the file via **Library → Open preset…**, then Use draft/Save as
usual. No existing preset is overwritten. Without `--output`, the tool
only reports the suggested instrument. Omit `--midi` for reliable automatic
pitch, or specify the key yourself. If multiple notes are suspected, record
one clean note again. The fit normalizes relative RMS to the strongest
retained frame and selects the nearest of the actual 16 nonlinear AY
amplitude levels. Gentle smoothing preserves the attack (`--no-smooth`
disables it). Full note volume gives the closest shape; lower MIDI velocity
may quantize it differently. Maximum length is 256 ticks (5.12 s);
later frames are cropped, never sped up. Auto tail holds an unfinished
or cropped note at its final level while the key is held, and ends a
naturally finished note with silence. Override with `--tail silence`
or `--tail hold`. Releasing a key still stops the voice.

`--compare` measures average absolute error of the normalized 20 ms RMS
envelope in the actual native-rendered PSG preview, alongside source and
nominal PSG pitch. This is not a timbre or waveform similarity score.
The source recording is not stored, nor are its path or samples embedded
in the preset. The fit uses a single tonal square wave with normal keyboard
tuning; no harmonics, noise, pitch modulation, or release behavior are
inferred from one note. The desktop importer uses these same routines.

## Design a sound

1. Open **Instrument settings → Edit curves…** in a project, or
   **MIDI audition → Sound designer…** while monitoring. All scalar sound
   values and the large graphs are in that view; Load preset brings any
   of the 30 bundled sounds or a discovered local preset into the draft.
   Choose All sounds, Instruments, or Game SFX in the group dropdown.
   In mono you can select the physical PSG channel; switching stops
   the monitor so backing is not mixed against the wrong channel.
2. Choose **Volume**, **Pitch** or **Both** at the top. A single graph
   opens large by default; resize the window to make it larger. Both drafts
   are retained when switching views. Enable a curve, set its length in
   ticks and click **Resize**. Draw
   the shape on the graph, or enter a zero-based Tick and Value and click
   **Set point**. Dragging fills intervening samples. Exact entry supports
   the full period range; the drawing scales to the existing offsets.
3. The selected **Tail** radio button shows the active mode. **Loop from
   tick** repeats from the selected index; **Hold last** disables the loop
   and repeats the final value. Resizing extends with the previous final value;
   truncating away the loop start switches to hold. Reset restores a
   16-tick legacy volume shape or flat period; disable a curve to use
   normal decay/sustain or the base tone pitch plus optional fixed offset.
4. **Hear test note** previews the draft using the normal PSG renderer, for at
   least one second or long enough to hear the entire curve. In MIDI mode
   play the connected keys or **Hold test note**: the next key uses current
   curve points, while held keys keep their note-on snapshot. Backing
   remains on the same one-chip stream, and nothing is recorded.
5. **Use draft** keeps edits in the parent dialog only. **Cancel** discards
   that editor session. **Save instrument** saves directly in the MIDI
   designer (or use Apply in the project instrument dialog) as one undoable
   project edit. Learned CCs edit the designer draft, not the saved preset.
   Recording requires a saved instrument. Conflicting shared-noise edits
   are rejected before changing the project.

Offline, backing, isolated note audition and live monitor use the same
per-frame voice compiler. Recording retains the note duration even through
silent curve ticks. In live backing mode backing noise wins, with a visible
conflict indication.


## Reuse a sound in another project

Open **Library…** from the project Instrument dialog or MIDI Sound settings.
Select one of the bundled sounds, or **Open preset…** for a local
`*.psginst.json` file. Hear the recommended test note; in MIDI mode the
selected sound is also available on the next keyboard note with the same
backing stream. Browsing does not record or change the current draft.
**Use draft** copies the selected sound into the parent dialog. If its name
already belongs to a different project sound, a numbered name is chosen.
Then Apply or Save instrument to add it to the project. Cancel restores the
previous draft.

To reuse your own edited instrument, open Library… and choose **Export draft…**.
This exports the parent dialog's current instrument, independent of the
highlighted library item, without changing the project or overwriting another
file. Save under the default local `instruments/` directory (ignored by Git)
or choose any new file. The library scans that folder each time it opens.
Set `PSG_STUDIO_INSTRUMENTS` to choose another folder.

The portable JSON contains version 1, kind `instrument`, a name and a single
validated instrument object. Optional `provenance` (source text) and
`preview_pitch` (MIDI key) are kept in the editable project and on export.
No song or note data is required. Existing projects and instruments remain
unchanged. See [the bundled sounds](examples/instruments/README.md) for the
six Below the Surface sample shapes, the supplied Organ, 23 original
generic instruments, 20 original game sound effects, and the tuning
differences from exact PT3 playback.

### Game effects

Choose **Game SFX** in Sound Designer or Library for 20 original one-channel
effects: 17 short one-shots (80–480 ms) and three looping waterfalls. Load and edit any effect just like an
instrument. **Hear SFX** plays an entire one-shot, or the ambient entry ramp plus three loop cycles
at its recommended pitch and full volume. MIDI monitor/backing stops so the preview owns the
one audio output; Start monitor again to audition with the keyboard.
Hold test note remains available for live backing. Changing/removing the
draft or Cancel stops the isolated preview.

**Export SFX…** in Library exports the selected effect; in Designer it
exports the current edited SFX draft, without saving it into the project.
A one-shot volume curve must be audible and end at zero (Hold last).
For ambient sound, choose Loop from tick and keep the repeating portion
audible. If tone is enabled, the pitch curve must settle by loop start or
repeat in phase with the volume cycle; incompatible loops are rejected.
Export creates a fresh effect-named subfolder containing:

- `*.psginst.json`: the reusable editable sound.
- `*.lvgm`: isolated full-chip stream, plays a one-shot then loops silence,
  or loops the authored ambient range indefinitely.
  Do not play this full-chip stream on top of existing music.
- `*.wav`: one complete one-shot, or entry plus three ambient loops,
  with 80 ms quiet tail.
- `*_sfx.h`: small channel-relative C array, **4 bytes per 20 ms tick**,
  including the final mute row for one-shots. For ambient effects,
  the header defines LOOP_START; the game wraps there after TICKS.
- `*.sfx.json`: lengths, sample rate and SHA-256 hashes for reproducibility.
  Version 1 remains the one-shot format; version 2 explicitly identifies
  ambient loop position and WAV preview cycle count.

The table contains period low, period high, volume and flags. Flags bit 0
enables tone, bit 1 enables noise, bits 2–6 hold the shared noise period.
Use the designated hardware channel's tone and volume registers and update
only its corresponding mixer bits. If the effect requests noise, the games'
sound engine must decide whether to override or preserve the music's shared
noise generator. On the last one-shot row, or when stopping ambient playback, mute
the assigned channel and return control to the music engine. The caller advances at 50 Hz (5 out of 6 frames
on 60 Hz MSX if needed). The table is not an AYFX export or a ready-made
game player. The 20 bundled tables total 1,676 data bytes (828 for the three waterfalls), excluding any
game-side playback code; integration into a game remains separate.

Equivalent CLI for reproducible exports to an existing directory:

```bat
python game_sfx.py examples/instruments/sfx_jump.psginst.json --output out
```

Create `out` first. Existing bundles are never overwritten.
See [effect list](examples/instruments/README.md#game-sound-effects).
