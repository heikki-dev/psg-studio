# First PC test (Windows + Casio)

From the PSG Studio repository directory, update your working copy and run:

```bat
git switch main
git pull --ff-only
run_midi.bat
```

This uses the local `.venv` if present (otherwise `python`) and installs the
missing MIDI/audio packages. Use `run.bat` for the editor without MIDI.

## Play before recording

1. Plug the Casio PX-S7000 into the PC via USB-B. Use the PC speakers/headphones
   for PSG sound (mute the Casio's own sound if needed, or use Local Control Off).
2. In Studio, click **MIDI starter**. This creates a fresh editable test loop:
   A = bass, B = empty melody, C = drums. B is already selected.
3. Click **MIDI audition…**. Select **CASIO USB-MIDI 0** (or the detected Casio),
   then **Connect MIDI**. MIDI Ch 1, PSG B, Organ, Selected clip are defaults.
4. **Start monitor**. Play the keys and release them; you should hear the
   backing and one PSG melody voice. Try the sustain pedal.
   Open **Sound settings** to adjust the draft sound; **Save instrument**
   keeps it and stops backing if running. Start monitor again to audition.
5. To shape a sound, open **Sound settings → Edit curves…**. Enable Volume,
   draw a shape, and play a key again (or Hold C4). Set exact tick values
   with the controls below the graph; use **Loop from tick** or **Hold last**.
   Choose **Use draft**, then **Save instrument** only when happy.
6. Open **Sound settings → Library…**. Select e.g. Below: Rounded bass
   or Soft piano. Play the keys (or Hold test note). Try different presets
   without changing the project. Use draft, then Save instrument to keep one.
   Export draft saves your current sound to an individual preset file.
7. Stop monitor. The starter notes should still be unchanged.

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

## Try 3-note piano playing and recording

1. Open a blank project and create one clip to define the recording range.
2. MIDI audition → Connect MIDI → Sound settings → Library… → **Soft piano**
   → Use draft → Save instrument. Stop monitor, choose Voices **3**.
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

The USB MIDI connection was verified on the user's actual Windows PC; the
original recording workflow was also confirmed by the user. The new curve
designer has passed automated Linux/Tk/native tests with simulated MIDI and
audio output; its physical Windows audio behavior still needs a PC trial.
