# PSG Studio

A small Ableton-inspired desktop editor for the MSX AY-3-8910 PSG.
Compose with three hardware channels, preview through an AY emulator, and
export real 50 Hz register streams for retro games.

## Run

Windows (Python 3.9+ with Tk):

```bat
run.bat
```

The launcher uses a local .venv if present, installs sounddevice if needed,
and opens the GUI. A Windows x64 native helper is included; its sources
and third-party licenses are in [vendor](vendor/README.md).

Linux/macOS (install Tk, PortAudio and GCC or Clang first):

```sh
python3 -m pip install -r requirements.txt
python3 build_native.py
python3 main.py
```

## MIDI keyboard (connection check)

Connect a USB MIDI keyboard and run `midi_check.bat --list` on Windows.
Then monitor key presses/releases with `midi_check.bat --port CASIO`.
See [simple MIDI setup guide](MIDI_SETUP.md). Live PSG audition and recording
are planned separately; the diagnostic does not modify songs.

## Compose

1. Set BPM, bars and inclusive loop bar range; Apply.
2. Double-click empty space on channel A/B/C to add a clip.
3. Select a clip and click/drag on the piano roll to draw notes. Drag notes
   to move them; right-click to remove them. Select an instrument, volume
   (0–15) and length in sixteenth-note steps.
4. Move/duplicate clips, play/stop with Space, preview mute/solo and save.
5. Export the editable JSON, lVGM, C header, metadata and steady loop PCM.

There are exactly three monophonic PSG channels. Noise is shared; conflicting
noise periods are rejected. No FM, SCC or extra virtual hardware voices.

## Import your own tracks

Open a trusted local PT3, lVGM or PSG Studio project JSON. The Track library includes two original Prisoner compositions:
Below the Surface (lVGM and PT3) and Echoes in the Deep (PT3).
To add your own tracks to the selector, put your files in the ignored `tracks/` directory
or set `PSG_STUDIO_TRACKS` to a directory before launch. The list is scanned
at startup. See [example music notes](examples/prisoner/README.md).

Imported PT3/lVGM files have an exact register view, including noise and
envelope data. You can play, mute, trim, repeat ranges, transpose selected
channel ranges and export losslessly when the loop is stable. This is not a
PT3-to-editable-note transcription. PT3 export is not implemented.

## Export and verify

Export creates a new bundle in an empty destination folder, without changing
the source: `*.psgproj.json`, `*.lvgm`, `*_lvgm.h`, `*.lvgm.json`,
and `*.wav.gz`. lVGM uses the single-bank 8173-byte limit. PCM is 44.1 kHz
mono 16-bit, steady loop without fade; lVGM retains the cold intro.
The target player should decode at 50 Hz (on 60 Hz MSX, skip every sixth
audio update, not gameplay). The app checks exact loop register equivalence.

```sh
python verify_export.py path/to/track.lvgm.json
python -m unittest discover -s tests -v
python codec/test-export-lvgm.py
```

See [architecture](ARCHITECTURE.md), [roadmap](ROADMAP.md),
and [verification](VERIFICATION.md).
