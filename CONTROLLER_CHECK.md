# MIDI controller hardware check (Axiom 25)

The M-Audio Axiom 25 has 25 keys, eight encoders and eight pads, pitch/mod
wheels and six transport buttons. Tests use received MIDI, not a particular
factory preset: assignments can differ. Nothing is sent to the controller;
no drivers, presets or firmware are changed.

1. Connect the controller via USB data cable directly to the PC, power it on,
   and close Studio/other MIDI applications.
2. From the PSG Studio directory in Command Prompt:

   ```bat
   controller_check.bat --list
   controller_check.bat --port AXIOM --seconds 30
   controller_check.bat --port AXIOM
   ```

The first lists ports. The second is a free monitor: press keys, tap pads,
turn knobs. The third is a guided checklist: do each action, then press
Enter on the PC. Type `s` to skip, `q` to finish (Ctrl+C also stops).
One step sweeps all 25 keys, then each encoder/pad/button separately. Keep
the default octave during the sweep; optionally specify `--lowest 48`
if you independently know the first key sends MIDI note 48. Without this,
a missing extreme key cannot be localized with certainty.
Follow pad numbering on your unit. Optionally test aftertouch and sustain.

If the OS lists a different name, use it after `--port`, e.g.
`controller_check.bat --port "USB Audio Device"`. All matching ports are
opened and recorded separately; this covers alternate USB MIDI ports.
Do not reset the controller just to get a particular mapping.

Results:
- PASS: expected note pairs/range or wheel/pedal behavior observed.
- OBSERVED: messages from that individual control, not a proof of mechanical
  health. Encoder may send relative values rather than 0–127.
- CHECK / NOT SEEN: repeat the action alone and check assignment/port; not
  conclusive proof of broken hardware. Transport and pads may send CC,
  note or MMC SysEx. Octave buttons may change internal settings only.
- RETRY: queue lost events; test cannot judge that step.

Share the newest `logs\controller_check-*.json` and `.log` if diagnosis is
needed. They contain message type, port, channel, note/velocity, CC/value,
pitch wheel, SysEx payload, timestamps and per-control summaries.
No audio or music files are recorded. The script exit indicates whether
connection/activity was verified, not whether every physical control passed.

If no port appears, check Windows Device Manager, use a known data cable and
another USB port. See [M-Audio USB troubleshooting](https://support.m-audio.com/en/support/solutions/articles/69000809440-how-to-troubleshoot-your-class-compliant-midi-keyboard-or-controller-connection).
Try the built-in Windows MIDI driver first; the exact legacy hardware and
Windows 11 compatibility still require a physical test.
