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

**PC trial candidate — 2026-12-30.** Piano mode combines all three PSG
voices on one roll. Free recording captures your USB-MIDI performance
without a preselected clip, then prepares a previewable editable loop.
Seven new original auditions (arcade, dream piano and boss themes) are
available in Track library; older instruments, effects and approved
tracks remain unchanged. See the [free recording PC guide](PC_QUICKSTART.md#free-piano-recording-no-clips-or-midi-dialog)
and [audition list](examples/originals/README.md).
The new workflow has passed automated desktop and PSG emulator checks;
physical Windows/Casio recording and listening are still pending.

For a quick Casio/USB workflow, run `run_midi.bat` and follow the short
[PC quick-start](PC_QUICKSTART.md). **MIDI starter** creates a fresh diagnostic
bass/drum loop with an empty melody clip; no existing project is overwritten.

## Piano mode

Select **Piano** beside **Tracks** in the top toolbar. All A/B/C notes share
one keyboard and an absolute bar/beat timeline. No clip is required to start:
click/drag empty space and **Auto** assigns an available PSG voice. Select A,
B or C to place on that voice, including unisons; return to Auto to select
any note. Colors identify hardware voices, and overlapping unisons have
individually selectable stripes. Drag a note to move, its right edge to resize,
or use arrows / Shift+Left/Right; right-click deletes. Use **Apply note** to
change voice, length, instrument or volume. A fourth simultaneous voice is
rejected without changing the score. **Play** previews the full mix; click a
bar in the ruler and **Preview bar** to hear it. Use **Tracks** to return to
the original clip editor; project, undo, save and export are shared.
Existing **MIDI audition** and Record ABC remain available.

## Compose

1. Set BPM (30–240, up to two decimals), Swing % (50 = straight, 56.25 =
   9:7, up to 75), bars and inclusive loop bar range; Apply. The musical
   grid stays evenly spaced; the audio clock and playhead follow the swung
   20 ms boundaries.
2. Double-click empty space on channel A/B/C to add a clip.
3. Select a clip and click/drag on the piano roll to draw notes. Drag notes
   to move them; right-click to remove them. Select an instrument, volume
   (0–15) and length in sixteenth-note steps. Pitch labels and the time ruler
   remain visible when scrolling. Click a piano key or **Hear note** for a
   short isolated PSG audition (no edit).
4. Move/duplicate clips, play/stop with Space, preview mute/solo and save.
5. Export the editable JSON, lVGM, C header, metadata and steady loop PCM.

With a note selected and the piano roll focused:

| Key | Action |
| --- | --- |
| Left / Right | Move by one sixteenth |
| Up / Down | Transpose one semitone |
| Shift + Left / Right | Shorten / lengthen by one step |
| Shift + Up / Down | Transpose one octave |
| Ctrl + D or Copy note | Copy immediately after selected note |
| Delete | Remove selected note only |

Edits that overlap another monophonic note, exceed the clip, or conflict
with the shared noise generator are rejected without changing the score
or undo history.

Editable presets support graphical 20 ms volume and period curves. Open
**Instrument settings → Edit curves…** to draw or set points. Focus on the
large Volume or Pitch graph, or show Both; the window is resizable. Choose
a loop or hold the final value, and hear a draft before applying. See
[instrument settings](INSTRUMENTS.md). Open **Library…** in instrument
settings for 30 instruments (including six original Below the Surface
PSG sample shapes) and 20 original game sound effects. Select **Game SFX**
in the Sound Designer/Library group dropdown. **Hear SFX** plays an entire
one-shot or a bounded three-cycle waterfall preview; **Export SFX…** writes its editable preset, standalone lVGM/WAV and
compact channel-relative C table. See [effect export](INSTRUMENTS.md#game-effects).
Old projects remain unchanged.

In **Sound Designer → Fit WAV…**, open a local recording of one note,
compare the source and PSG envelope, hear both, then Use draft and Save
instrument. The sound remains an editable AY tone rather than sampled
audio. The MIDI monitor stops during comparison; restart it to play.
See [WAV fitting](INSTRUMENTS.md#local-wav-note-analysis-and-fitting) for
limits and the equivalent diagnostic CLI.

For external knobs, **MIDI audition → CC Learn…** maps absolute or signed
relative MIDI CCs to draft sound settings, or buttons to monitor start/stop
and panic. Learnings stay local per input/channel; see the
[PC quick-start](PC_QUICKSTART.md#tune-psg-sounds-with-midi-knobs).

There are exactly three monophonic PSG channels. The MIDI keyboard can use
one, two or three of them (full 88-key A0–C8 range); a chord uses several
real channels rather than extra voices. Noise is shared; conflicting
noise periods are rejected. No FM, SCC or extra virtual hardware voices.

## Drum loops and phrase preview

Select a clip on A, B or C, then open **Drum grid**. Choose its bar and
click any of the 16 steps in the Kick/Snare/Hat rows. Clicking the same
hit removes it; clicking another replaces that short hit. Existing melodic
or long notes are protected. **Hear** auditions the instrument without
editing or recording; shared-noise conflicts are explained when an edit
would exceed the chip's capabilities.

**Preview bar** and **Preview clip** listen to the selected scope, including
the other unmuted channels. Use Loop to repeat it. Editing stops playback;
press Preview again to hear changes.

## Play your MIDI keyboard

Install the optional MIDI input packages once, using the same interpreter
as PSG Studio:

```bat
python -m pip install -r requirements-midi.txt
```

If using a local virtual environment, run
`.venv\Scripts\python.exe -m pip install -r requirements-midi.txt` instead.
Connect the Casio PX-S7000 by USB, open an editable project, and select
**MIDI audition…**.

1. Select the MIDI input (e.g. CASIO USB-MIDI 0), click **Connect MIDI**.
2. Select PSG channel A/B/C and an instrument. For backing, choose **Solo**,
   **Selected clip** (its bar range) or **Song loop**. Start monitor.
3. Open **Sound designer…**: all tone/noise, period, decay, sustain, volume
   limit, velocity and curve controls are visible together. Select a bundled
   or local preset and click **Load preset**; then play MIDI or hold the
   recommended test note. Try **Piano: Long warm** for a longer piano decay.
   Knob changes update this draft and the next played note. Choose Volume,
   Pitch or Both; resize the graph as needed.
4. Use **Start monitor**, **Hold test note**, learned CCs or **All notes off**
   directly in the designer. Select PSG A/B/C in mono; the monitor stops
   before changing the reserved channel, and can restart from this view.
   Choose Linear, **3 levels** (velocity 1–42 → 42, 43–84 → 84, 85–127 → 127)
   or enable Fixed velocity (127). Volume limit still caps PSG level 0–15.
5. **Save instrument** makes an undoable project edit directly. **Use draft**
   keeps the changes in the audition panel; Cancel discards them.
   Close to stop audition. The separate Library… dialog still allows
   opening and exporting individual preset files.

The monitor uses a continuous native AY chip with exact 50 Hz register
frames. With **Voices = 1**, one key sounds at a time (last key priority);
note release and sustain pedal are supported. Select Voices 2 or 3 for
polyphonic solo playing as described below. MIDI input is optional, and diagnostics are
written locally to `logs/midi_audition.log`. Project playback is stopped
when the panel opens. With backing enabled, the other two physical channels
loop while the selected channel is reserved for your keyboard, even when
no keys are down. Existing notes are not deleted. The playhead and loop
counter follow completed audio writes. Stop monitor to change the channel
or backing range. Saving an instrument stops backing so it can be recompiled
on restart.

If two channels need different noise periods, backing has priority: the
live noise is suppressed only on conflicting ticks (a noise-only live
instrument falls silent there), and the panel reports the conflict. No
fourth channel, extra noise generator, or PCM layer is used. Physical
Windows audio latency has not yet been measured. MIDI input polling is now
5 ms while connected (formerly 10 ms). The log measures callback-to-PCM
write timing, not speaker latency. See the [PC guide](PC_QUICKSTART.md).

## Play or record chords (2 / 3 real voices)

1. Stop the monitor. In MIDI audition choose **Voices = 2 or 3**.
   This switches to Solo and reserves A+B or A+B+C; backing is unavailable
   and the same instrument is used across the assigned channels.
2. Select a saved instrument (try Soft piano from Library…), Start monitor
   and play chords. The status shows the physical channel and its key.
   All 88 piano MIDI pitches A0–C8 are supported.
3. For recording, select/create one clip first; it defines the bar range.
   Other clips on assigned channels must have exactly the same range or
   be absent. Click **Record AB / ABC**, optionally use the visual solo
   count-in, and play. The audio clock records one pass to separate lanes.
4. **Apply take** and confirm the replacement. The selected range on all
   assigned channels is replaced or created, including empty captured
   lanes. Other bars and unassigned channels remain intact; one Undo
   restores the entire previous arrangement. Discard or Cancel leaves it
   unchanged. A partial overlap, dropout, incomplete/empty take or
   invalid shared-noise arrangement is rejected.

Allocation uses the lowest free channel. With no free channel, the oldest
pedal-held released key is stolen first, otherwise the oldest pressed key.
A stolen key does not return on its own. Repeated note-on retriggers the
same channel. Sustain release frees released notes; All notes off and
disconnect clear every voice. Noise conflicts favor the lowest audible
channel in solo audition; a conflicting polyphonic take is rejected. The
notes are quantized to the current (possibly swung) sixteenth grid, so
very close rolled notes may quantize to the same onset. No free-time
recording, virtual voices or extra sound chips.

Set Voices back to 1 to restore the single-channel backing workflow.

## Record one PSG channel at a time

1. Create/select an editable clip on the channel to record, e.g. B for melody.
   Put bass and drums in clips on the other two channels over the same bars.
2. Open **MIDI audition…**, connect the Casio, choose a saved instrument and
   the same PSG channel as the selected clip. Save draft instrument changes
   before recording. The target is shown at the bottom of the panel.
3. Click **Record clip**. Optional **1 loop count-in** plays the backing once
   before recording a full clip pass (uncheck to start immediately).
   The REC timer follows the 50 Hz audio transport. Play one note at a time;
   overlapping keys use last-note priority and sustain is supported.
4. At the end playback stops. **Apply take** explicitly replaces the selected
   clip's notes with quantized sixteenth-note notes (including volume).
   **Discard** keeps the original; Undo reverts one applied take.
5. Close the panel, select another channel's clip and repeat. Save the project
   and export normally. The two other channels are not modified.

The complete take is captured from the active voice at each audio tick,
not from piano sound or a separate wall clock. A short note may be rounded
to one step; later notes win if quantization collides. Holding a note over
the end truncates it at the clip boundary. Empty/incomplete takes, input
loss, audio underruns and shared-noise conflicts cannot overwrite existing
notes. No overdub or latency compensation yet; MIDI/Tk and device buffering
can shift the heard timing by a few ticks on real hardware.

## Import your own tracks

Open a trusted local PT3, lVGM or PSG Studio project JSON. The Track library includes two original Prisoner compositions:
Below the Surface (lVGM, PT3, and a separate editable arrangement) and
Echoes in the Deep (PT3). Select **Below the Surface (editable)** to edit
its notes and presets or use it for MIDI backing. Save creates your own
project file. The editable source matches the timing and amplitude shapes
but uses Studio tuning, not the exact PT3 pitch table.
[Original PSG audition projects](examples/originals/README.md) are
added to the same selector when ready; the eight prior genre studies
have been retired from the active library. All existing Prisoner
tracks and instrument/effect presets are retained.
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

Optional independent MSX player verification (requires MSXgl 1.6.0, Node,
openMSX and C-BIOS machine definitions):

```sh
python tests/check_openmsx.py --sdk ../MSXgl-1.6.0 --bundled --new-sounds
```

The new-sounds option checks all 12 actual standalone game SFX exports and
single-/three-channel diagnostics from a fresh synthetic isolated-note WAV fit.

See [architecture](ARCHITECTURE.md), [roadmap](ROADMAP.md),
and [verification](VERIFICATION.md).

In **Piano** mode, **Scan → Record free → Stop → Preview loop → Apply take**
records directly from a MIDI keyboard without a selected clip or section.
See [Free piano recording](PC_QUICKSTART.md#free-piano-recording-no-clips-or-midi-dialog).
