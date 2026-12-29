# Original PSG library

New original compositions for three AY/PSG hardware channels at 50 Hz.
No sampled music, extra voices or FM. Each song's displayed clips contain
the editable notes and its instrument snapshots. Select it from **Track
library**, click Play with Loop enabled, or edit notes and Save to keep
your own version. MIDI audition can use the arrangement as backing.

| Track | Style | Tempo | Loop | lVGM |
|---|---|---:|---:|---:|
| After Hours Window | Lounge jazz | 112 BPM | 51.42 s | 6,823 B |
| Cellblock Shuffle | G blues shuffle | 94 BPM | 61.28 s | 5,317 B |
| Last Train Hop | Dance-band swing | 144 BPM | 40.00 s | 6,115 B |
| Keys After Curfew | 8-bit gameplay / dub pulse | 104 BPM | 55.38 s | 6,726 B |
| Pixel Skylines | Classic chiptune / adventure | 132 BPM | 43.64 s | 7,172 B |
| Moon Through Bars | Dream organ / nocturne | 58 BPM | 66.20 s | 1,732 B |
| Quiet Blue Morning | Dream organ / warm | 66 BPM | 58.18 s | 1,756 B |
| Weightless Corridor | Dream organ / ambient | 54 BPM | 71.12 s | 1,031 B |

After Hours Window: walking upright bass (A), melodic reed with muted brass
bridge (B), dry chord-tone stabs and brushed noise (C). Three 8-bar sections:
hook, bridge, hook return/turnaround. The final A7 leads to Dm again.

Cellblock Shuffle: boogie bass (A), bent-note blues calls and brass replies
(B), sparse rim and brush backbeats (C). Two 12-bar choruses, final dominant
pickup to G. Dotted rhythmic figures complement Studio's sixteenth-grid swing;
these are not a separate triplet-grid feature.

Last Train Hop: brisk major-key horn riff (B), two-beat and walking
upright bass (A), short harmony stabs and rim/brush accents (C). A four-bar
stop-time introduction, eight-bar refrain, four-bar reed break and eight-bar
varied reprise. A compact, upbeat counterpart to the lounge and blues.

Keys After Curfew: E-minor hook with a deep pulsing bass, bright square-wave
lead, contrasting organ bridge and sparse pitched kick/noise rim/hat accents.
Four-bar introduction, eight-bar hook, four-bar bridge, eight-bar reprise.
The B7 turnaround returns to Em with the beat intact.

Pixel Skylines: fast D-major adventure hook, darker B-minor middle and a
return to the main tune. Bass (A), bright/legato lead (B), arpeggiated
countervoice interleaved with noise percussion (C). Three eight-bar sections.
The A-dominant pickup returns to D.

## Slow organ trilogy

All three use the exact user-supplied [Organ_xyz instrument](../instruments/organ_xyz.psginst.json)
on all three channels. None has drums. A is the left hand (one bass note
per bar or two-bar held note); B and C are the lower and upper right hand.
The right hand uses one or two notes, never more, with gentle staggered
attacks and long held chords. The original 30-point volume curve and its
held level 4, period offset 3, and tone/noise settings are not changed.
Only per-note volume and timing differ.

- **Moon Through Bars**: D-minor nocturne, a melancholy opening with
  a relative-major reflection and a soft dominant return.
- **Quiet Blue Morning**: E-major and C-sharp minor, brighter and more
  hopeful; a broad melodic rise and descending answer.
- **Weightless Corridor**: A Dorian, slow two-bar bass pedals, sparse
  overlapping upper tones and almost weightless movement.

All are original genre compositions made for this repository. No existing
song melody, recording or third-party score was used. The programmatic
score and generated project are both provided.

## Reproduce

From the repository root:

```sh
python examples/originals/build_tracks.py --check
python examples/originals/build_tracks.py
```

The second command regenerates the shipped templates, not user copies.
JSON uses canonical LF (CRLF checkouts are accepted by --check); binary
lVGM files are compared byte for byte. To check the actual MSX player:

```sh
python tests/check_openmsx.py --sdk ../MSXgl-1.6.0 --originals --new-sounds
```

This runs the eight originals in ROM-sized batches, then the effect library.
Each `.psgproj.json` is the editable arrangement; `.lvgm` is the matching
MSXgl-ready music byte stream and `.lvgm.json` records provenance, hashes and
loop timing. Each stream fits in one ASCII8 music segment (8,173-byte
payload limit). Use the normal Studio Export for a C header and WAV preview.
No game repository is modified. For standalone playback on MSX, decode at
50 Hz (skip every sixth audio update on 60 Hz MSX).
