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

File editing works now. The existing basic instrument dialogs preserve
these fields when changing or copying a preset; a graphical curve
designer is the next iteration. MIDI always uses a snapshot of the
instrument at note-on. Offline, backing, isolated note audition and
live monitor use the same per-frame voice compiler. Recording retains
the note duration even through silent ticks of its envelope. Noise
period conflicts are still rejected for arrangements; in live backing
mode the backing noise wins, with a visible conflict indication.
