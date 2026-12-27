# Editable sound library

Each `*.psginst.json` contains one instrument only, with an optional recommended
preview key and provenance. Six sounds come from the owner-authorized original
[Below the Surface PT3](../prisoner/below_the_surface.pt3), by reading the
actual 50 Hz sample definitions 1–6 (not the melody or rhythm). The two other
sounds are original generic Studio presets.

| Preset | Source | Preview |
| --- | --- | --- |
| Below: Rounded bass | Sample 1, 10 ticks | E2 |
| Below: Muted pluck | Sample 2, 14 ticks | B3 |
| Below: Pitch kick | Sample 3, 7 ticks, signed period sweep | E2 |
| Below: Closed hat | Sample 4, 4 ticks, noise period 3 | C4 |
| Below: Dry snare | Sample 5, 7 ticks, noise period 14 | C4 |
| Below: Quiet reply | Sample 6, 6 ticks | A3 |
| Soft piano | Generic software amplitude curve | C4 |
| Short organ | Generic short attack / decay | C4 |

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
