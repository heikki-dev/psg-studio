# Original Prisoner compositions

Included with the repository owner's permission. These files are exact
copies of the original music assets, without game code or artwork.

- **Below the Surface**: original 50 Hz PT3 module, readable original score
  and exact game lVGM stream with its metadata. The lVGM has a 21-tick cold
  intro and 1,707-tick (34.14 s) steady loop. The score is the original
  composition data. See the separate editable arrangement below.
- **Echoes in the Deep**: original companion PT3 module, not used by the
  current game ROM. Studio reads it at 50 Hz (2,048 loop ticks).

Open either module from the Track library. Original tracker patterns remain
editable in Vortex Tracker; Studio imports them as exact register timelines.
For the exact Below the Surface ROM sound, choose lVGM.

## Separate editable Below the Surface

`below_the_surface.editable.psgproj.json` is generated from the supplied
original score and six actual sample shapes in the instrument library. It
has three editable lanes, 16 bars, 112.5 BPM, 56.25% swing (9:7), 1,707
20 ms ticks = 34.14 s. Notes retain their original onsets and tracker
hold durations through any silent instrument tail. Rebuild/check:

```sh
python examples/prisoner/build_editable.py
python examples/prisoner/build_editable.py --check
```

All 257 grid boundaries match the original 60→50 Hz conversion. All 5,121
channel amplitude ticks and 1,845 audible mixer/noise checks match the
decoded original PT3. Tone tuning uses Studio's A440 period formula rather
than the original ASM/PSC table: for E2 1357 vs 1327 (about 39 cents), with
larger differences during the short pitch-swept kick. Silent mixer state also
differs. Thus the editable example is **not bit-identical audio** to the
original; the original register versions above remain exact. The editable
example exports a valid 1,705-byte lVGM. Ordinary Save prompts for your
own project copy.

Other tracks from personal collections may be opened locally using File /
Open or an ignored tracks directory. Only the original compositions above
are bundled; no third-party-derived tracks are included.
