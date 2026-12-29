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
Each `.psgproj.json` is the editable arrangement; `.lvgm` is the matching
MSXgl-ready music byte stream and `.lvgm.json` records provenance, hashes and
loop timing. Each stream fits in one ASCII8 music segment (8,173-byte
payload limit). Use the normal Studio Export for a C header and WAV preview.
No game repository is modified. For standalone playback on MSX, decode at
50 Hz (skip every sixth audio update on 60 Hz MSX).
