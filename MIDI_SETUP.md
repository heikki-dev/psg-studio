# Casio / USB-MIDI connection check

This is a **connection diagnostic**, not PSG instrument playback or
recording yet. It reads MIDI input only and does not change any song or
settings on the piano.

## Windows quick test (Casio Privia PX-S7000)

1. Turn the piano off. Connect its square **USB Type-B** port to the PC
   using a data cable (USB-A/B or USB-C/B). Do not use the piano's USB-A
   accessory port. Turn the piano on before starting the software.
2. Open Command Prompt or PowerShell in the PSG Studio repository and run:

   ```bat
   midi_check.bat --list
   ```

   In PowerShell, use `.\midi_check.bat --list`.
   The launcher uses the local .venv if present, otherwise Python on PATH.
   It installs the optional Mido/RtMidi packages if missing.
3. Look for CASIO USB-MIDI (the exact device name may vary). Then run:

   ```bat
   midi_check.bat --port CASIO --seconds 30
   ```

   Or choose the number from the list, e.g. `--port 1`. Without --port,
   a single Casio input or a single available input is selected automatically.
   For continuous monitoring use `--seconds 0` and stop with Ctrl+C.
4. Play and release a few individual keys, both softly and firmly, then try
   pressing/releasing the sustain pedal. End with all keys released.

Expected console lines (illustrative, not measured hardware output):

```text
note_on channel=1 note=60 velocity=82 key=C4
note_off channel=1 note=60 velocity=0 key=C4
control_change channel=1 control=64 value=127
control_change channel=1 control=64 value=0
PASS: MIDI note-on and matching note-off received.
```

The check logs UTC times, elapsed milliseconds measured at MIDI callback
receipt (not hardware latency), port names, backend versions, key/pedal
events, matched releases, queue overflow and errors. A note-on with
velocity zero is treated as note-off.

**Send the newest `logs/midi_check-*.log` if anything fails.** Logs are local
and ignored by Git; the diagnostic does not upload them.

## Troubleshooting

- No Casio port: check the USB-B cable, power and Windows Device Manager.
  Try another data-capable PC USB port; close other MIDI apps.
- Port detected but no key events: verify the selected input; play in normal
  keyboard mode and check the piano MIDI transmit settings.
- No PASS: release every key before stopping; try another 30-second check.
- Enumeration/open error: share the log, including the exception and
  package versions. The exit code is 0 for a matched key pair (or successful
  list), 1 for setup/backend error, 2 for no ports/complete key pair, 3 for
  missing/unpaired events, overflow or a detected unplug.

The WU-BT10 wireless adapter is a separate Bluetooth LE MIDI path; this
initial test targets the wired USB MIDI port. Bluetooth audio is not MIDI.
Do not connect USB-A to USB-A. See
[Casio PX-S7000 specs](https://www.casio.com/intl/electronic-musical-instruments/product.PX-S7000BK/).
No need to disable local piano sound for this diagnostic.

## Linux/macOS or running Python directly

```sh
python -m pip install -r requirements-midi.txt
python midi_check.py --list
python midi_check.py --port CASIO --seconds 30
```

[Architecture](ARCHITECTURE.md) | [Verification](VERIFICATION.md)
