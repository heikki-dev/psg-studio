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
- Each curve holds its final value unless `volume_loop_start` or
  `period_loop_start` is set to a valid zero-based index into that
  array. The tail repeats from that point; null is the same as absent.
  Curves can have different lengths and loops.
- New notes/retriggers reset the curves. Note release is immediate;
  pedal sustain holds the note until released. There is no independent
  hardware envelope or extra release voice.

## Design a sound

1. Open **Instrument settings → Edit curves…** in a project, or
   **MIDI audition → Sound settings → Edit curves…** while monitoring.
2. Enable a curve, set its length in ticks and click **Resize**. Draw
   the shape on the graph, or enter a zero-based Tick and Value and click
   **Set point**. Dragging fills intervening samples. Exact entry supports
   the full period range; the drawing scales to the existing offsets.
3. **Loop from tick** repeats the tail from the selected index. **Hold last**
   disables that loop. Resizing extends with the previous final value;
   truncating away the loop start switches to hold. Reset restores a
   16-tick legacy volume shape or flat period; disable a curve to use
   normal decay/sustain or unmodified tone pitch.
4. **Hear C4** previews the draft using the normal PSG renderer, for at
   least one second or long enough to hear the entire curve. In MIDI mode
   play the connected keys or **Hold C4**: the next key uses current
   curve points, while held keys keep their note-on snapshot. Backing
   remains on the same one-chip stream, and nothing is recorded.
5. **Use draft** keeps edits in the parent dialog only. **Cancel** discards
   that editor session. **Apply** (project instrument settings) or
   **Save instrument** (MIDI) deliberately saves an undoable project edit.
   Recording requires a saved instrument. Conflicting shared-noise edits
   are rejected before changing the project.

Offline, backing, isolated note audition and live monitor use the same
per-frame voice compiler. Recording retains the note duration even through
silent curve ticks. In live backing mode backing noise wins, with a visible
conflict indication.
