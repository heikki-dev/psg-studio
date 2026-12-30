# PC trial (Windows + Casio / Axiom)

From the PSG Studio repository directory, update your working copy and run:

```bat
git switch main
git pull --ff-only
run_midi.bat
```

This uses the local `.venv` if present (otherwise `python`) and installs the
missing MIDI/audio packages. Use `run.bat` for the editor without MIDI.

**New free piano mode:** Select Piano, choose your instrument, Scan/select
CASIO, Record free, Stop, Preview loop, Apply take, Save.
[Detailed free-recording steps](#free-piano-recording-no-clips-or-midi-dialog).

## Quick test

1. **Track library** at the top of Studio: select an existing editable
   project or import your own trusted local PSG project. Click **Play**
   with **Loop** checked. **Save** creates a personal copy; **Export**
   produces lVGM, C header, WAV and editable source in a fresh folder.
2. **Your organ:** MIDI audition → Connect MIDI → Sound designer →
   select **Organ** from the preset library → Load preset → Save
   instrument → Voices 3 (Solo) → Start monitor. In a fresh project
   the name may become Organ (2), to preserve the built-in Organ.
   Try long left-hand notes plus one/two right-hand notes.
3. **Three waterfall sounds:** Sound Designer → Game SFX → load
   Waterfall gentle/heavy/turbulent → **Hear SFX**. Export SFX… if desired.
   Preview plays three cycles; exported ambient data loops until the game
   stops it. Start monitor again for normal MIDI audition.

[Current original auditions](examples/originals/README.md) |
[Instrument and SFX library](examples/instruments/README.md).

For deeper tests, use fresh test projects:


- **Sound design:** MIDI starter → MIDI audition → Connect MIDI → Start
  monitor. Open Sound designer → load Below: Rounded bass, then Piano: Long warm. Draw a
  volume curve, play a key, and check that cancelling an edit restores
  the draft. Backing and original notes should be unchanged.
- **Game effects:** select the Game SFX group in Sound Designer or Library.
  Load Jump, Damage or Door mechanism, then **Hear SFX** for an entire
  one-click preview (Start monitor again to resume MIDI). Edit curves and
  save as usual. **Export SFX…** creates a fresh subfolder with editable
  preset, lVGM/WAV, C table and metadata. Designer exports the edited
  draft; Library exports the selected preset. Try **Waterfall gentle**,
  **Waterfall heavy** and **Waterfall turbulent**: Hear SFX previews three
  cycles; their lVGM and C data loop while the game requests the sound.
  The 20 C tables total 1,676 data bytes; the game still needs its own mixer/player.
- **WAV instrument:** record one C4 key for 4–5 seconds, then release
  (no pedal, no other keys); save 16/24-bit PCM WAV. Sound Designer →
  **Fit WAV… → Open WAV…**. Hear source, Hear PSG, then Use draft.
  Start monitor again and play; Save instrument when happy or Cancel.
  If needed, enter reference 60 and Refit. A fitted curve lasts at most
  5.12 seconds and matches relative loudness, not sampled piano harmonics.
  A separate piano-style release envelope is not yet implemented.
- **Three-note piano:** in a blank project with a selected clip, save the
  Soft piano preset, choose Voices 3 and Solo, and test three keys plus the
  sustain pedal. Record ABC, Apply take and Undo. All three lanes should
  change together, and pedal-up should silence released notes.
- **Axiom knobs:** disconnect the Casio input and select the Axiom input.
  CC Learn → Volume limit → Learn → move a working knob. Play a new key
  after each turn. Try Pitch period offset, and Start/Stop monitor using
  the transport buttons. Reopen MIDI audition; learned mappings should
  still work. Choose Relative ± instead of Absolute if the encoder sends
  signed increments.

For any failure, note the input name, MIDI channel, feature and what you
heard/saw; `logs/midi_audition.log` records raw CC and note activity.
Only one input is active at a time; no pad setup is necessary.

## Play before recording

1. Plug the Casio PX-S7000 into the PC via USB-B. Use the PC speakers/headphones
   for PSG sound (mute the Casio's own sound if needed, or use Local Control Off).
2. In Studio, click **MIDI starter**. This creates a fresh editable test loop:
   A = bass, B = empty melody, C = drums. B is already selected.
3. Click **MIDI audition…**. Select **CASIO USB-MIDI 0** (or the detected Casio),
   then **Connect MIDI**. MIDI Ch 1, PSG B, Organ, Selected clip are defaults.
4. **Sound designer…** opens the complete tuning view. Pick **Piano: Long
   warm**, **Organ: Tremolo**, **Bass: Deep**, or any of the 30 instruments,
   then **Load preset**. Play the connected keys or hold **Hold test note**.
   Try **Bass: Upright**, **Keys: Jazz comp**, **Lead: Blues bend**, or
   **Keys: Dream pad** for the new style palette. The Instrument Library
   displays the recommended preview pitch for each patch.
   Start monitor directly in this view; with backing selected it plays
   the other two PSG channels.
5. Adjust Tone/Noise, Noise period, Pitch period offset, decay, sustain,
   Volume limit and the curves. Choose Volume, Pitch or Both; resize the
   window for more graph space. Enable Volume, draw or set points, choose
   Hold last or Loop from tick. A note uses the current sound when pressed.
6. Velocity: Linear is normal. Choose **3 levels** to map incoming
   1–42, 43–84, 85–127 to 42, 84, 127. Fixed velocity instead always uses
   127 (volume limit still applies). These are input settings; captured
   notes store their resulting PSG peak volume. Existing notes are untouched.
7. Save instrument directly, Use draft to keep editing later, or Cancel.
   A saved instrument with active backing stops that backing and must
   be restarted. The starter notes should still be unchanged.
   For exporting/opening individual files, use Library… in the original
   Sound settings row.

## Record and export

1. In the same window, click **Record clip**. Listen to the first backing
   loop (count-in); play during REC. It stops automatically after one pass.
2. **Apply take**. The melody appears in channel B; A and C are unchanged.
   Use Discard for a retry, or Undo in the main window after applying.
3. Close the MIDI panel; select an A or C clip and reopen MIDI audition to
   record another channel (select its instrument), or use **Drum grid…** for drums.
4. Play, Save as your own project JSON, reopen and play again.
5. Export to an empty folder. The export contains editable JSON, lVGM,
   MSX C header, metadata and WAV.gz:

```bat
python verify_export.py path\to\export.lvgm.json
```

Use the actual metadata filename; use the venv interpreter if applicable.

## Try the combined piano editor

1. New blank project, click **Piano** (top toolbar). Leave Voice = Auto.
2. Select a saved piano instrument and Steps = 4. Click C4, E4 and G4 at
   the same bar/beat. The three notes have different A/B/C colors.
3. Try a fourth overlapping note: it should be rejected. Drag a note to
   a new pitch or time; drag its right edge to change length. Right-click
   removes it. Undo restores the previous score.
4. For a unison, explicitly select A/B/C to place each voice, then select
   Auto to click the separate colored stripes.
5. Play the chord, switch **Tracks** and back to **Piano**, Save and reopen.
   The same three-channel project and export are used in both modes.

## Try 3-note piano playing and recording

1. Open a blank project and create one clip to define the recording range.
2. MIDI audition → Connect MIDI → Sound designer → **Piano: Long warm**
   → Load preset → Save instrument. Stop monitor, choose Voices **3**.
3. Start monitor. Play three simultaneous keys, release while holding the
   sustain pedal, then pedal-up: all sound should stop. Test lowest/highest
   piano keys too. The screen shows which keys use A/B/C.
4. Record ABC, optionally use visual count-in; play chords during REC.
   Apply take, confirm and then play the arrangement. It creates/replaces
   aligned clips on all three PSG channels; Undo reverts all three together.
   Quantization is the project sixteenth grid (not free-timing).
5. Stop monitor and choose Voices 1 to return to bass/drums backing mode.

## Try the original editable Prisoner track

Choose **Track library → Prisoner: Below the Surface (editable)**. The track
has 112.5 BPM, 56.25% swing and separate Bass, Pluck/reply and PSG drums
clips. Select any clip to view/edit its notes and audition its instruments.
Save makes a separate project; choose the original PT3 or lVGM for exact
original playback. The editable version matches the original timing, levels
and audible mixer/noise but uses the Studio pitch table.

## If something fails

- No Casio: click Refresh, check the USB cable and close other MIDI apps.
- No sound: check Windows output device, try **Hold C4** or the main **Play**
  button; note the exact error shown.
- Notes late or recording interrupted: note the device/tempo and whether
  backing was playing. No latency compensation is implemented yet.
- Send the relevant local `logs\midi_audition.log` and the error description
  if you want help debugging. It logs MIDI input activity and audio startup.
  Keep private notes/projects out of public issues unless you intend to share.

USB MIDI, original recording and three-voice audition were confirmed by
the user on Windows. The December 29 candidate passed the clean-checkout automated tests
and independent MSX1/MSX2 50/60 Hz register verification; see
[verification results](VERIFICATION.md). The WAV fitting was tested on
original synthetic single notes, not a Casio recording. Physical Windows
audio, the new tracks/effects and Casio sound approximation still need this trial.

## Tune PSG sounds with MIDI knobs

1. Connect the Axiom (or another CC controller) as the MIDI input in
   **MIDI audition**, choose its MIDI channel, then click **CC Learn…**.
2. Choose a target (e.g. Volume limit, Noise period or Pitch period offset).
   For a normal 0–127 knob use **Absolute**. For a signed relative encoder
   sending 1 for up and 127 for down use **Relative ±**. Click **Learn** and
   move the knob once. The first CC assigns it without changing sound.
3. Repeat for other knobs. Start/Stop monitor and All notes off can be
   learned from CC buttons (value 64–127 triggers, lower values ignored).
   Sustain and channel mode CCs remain reserved. Close with Done.
4. Start monitor, turn a knob, then play another key. Draft parameters
   apply to new notes (including in Voices 2/3); an already held key
   sounds as before. Decay/sustain are bypassed when a volume curve is
   active. Pitch offset adds to the curve in AY period units, not semitones.
5. **Save instrument** only when happy; volume limit and fixed velocity
   are audition/record-input settings, not part of an instrument preset.
   During recording or while a take awaits Apply/Discard, all learned
   controls are frozen except the usual MIDI sustain/all-notes-off.
   The same CC mappings also work inside Sound Designer and update only
   its draft until saved; CC Learn is available there.
   Remove a row or Clear this input/ch to reset learned mappings.

Mappings are saved only on this PC in `logs/midi_controls.json`, separately
for each input name and MIDI channel. One MIDI input is active at a time:
use the Axiom keys and knobs together, or the Casio. Concurrent Casio
plus a second Axiom input is not implemented. Relative encoder modes
vary; try Absolute or Relative ± based on actual controller messages.
No pad mappings are required. The new CC feature was tested with injected
MIDI through the real GUI; physical Axiom knob/transport testing is next.


## Test MIDI latency (optional)

The input queue is polled every 5 ms while connected instead of 10 ms.
The PSG frame remains 20 ms, using one continuous chip and exact 50 Hz
recording clock. The default audio stream already requests low latency.
Open the MIDI log after a short isolated note test and look for
`MIDI onset`: queue_ms, frame_wait_ms, render_ms, receive_to_write_ms
and write_call_ms. The audio open line also reports device latency.
These are PC-side measurements, **not** physical speaker latency.

Optional Windows comparison from Command Prompt, if latency is noticeable:

```bat
set PSG_STUDIO_AUDIO_HOST_BLOCK=1
run_midi.bat
```

This lets the host choose audio block granularity, while Studio still
renders/writes 882 samples per PSG tick. Check for clean audio and
underflows; host/device behavior varies. Reset with
`set PSG_STUDIO_AUDIO_HOST_BLOCK=` and restart to use the tested default.

### Free piano recording (no clips or MIDI dialog)

1. Select **Piano** in the main window. Select a saved **Instrument** and
   volume (1–15) below the roll.
2. Connect your Casio (USB MIDI), click **Scan**, choose the input and MIDI
   channel (normally 1). The selection is remembered in this session.
3. Click **Record free**, play normally (up to three keys; sustain pedal
   works), then **Stop**. No bar count, count-in or clip selection is needed.
4. The take is trimmed to the first/last sounding note, with internal rests
   retained. The proposed notes appear on the shared keyboard (read-only).
   **Preview loop** plays continuously with a moving playhead; Stop ends
   the preview. Adjust BPM, grid, trim and loop if needed; Preview again
   after changes. Trim values
   are 50 Hz ticks (50 = one second), with an exclusive end; Auto bars
   rounds up to whole bars. BPM is your current project tempo, not a
   guessed tempo. Auto loop end uses the last bar.
5. **Apply take** puts the notes on the shared keyboard roll. If you already
   have a score, confirm its replacement. Edit and Save as usual. **Undo**
   restores the previous score. **Discard & retry** immediately starts
   another recording with the same MIDI settings. **Discard take** returns
   to the original score.

A fourth simultaneous note is rejected and counted, never substituted
silently. A coarse grid can collapse two successive notes: choose 1/16 or
adjust BPM. A stopped raw take is retained while experimenting with
settings, until applied or discarded. The existing MIDI audition and
fixed-length Record ABC workflow are still available.
