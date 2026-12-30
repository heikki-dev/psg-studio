# Combined piano mode and free MIDI take

## Goal

One editable piano keyboard and absolute musical ruler for all three real
PSG channels. Play a new piece freely on the Casio, stop, preview a suggested
whole-bar loop, adjust it, then apply/save. No preselected clip, no extra
hardware voice, no project-format migration.

## Foundation (implemented)

- `piano_roll.py` projects ordinary clips/notes into absolute sixteenth
  steps, retaining clip/note indices, voice, pitch, duration, instrument and
  volume. `edit_piano_note()` returns a private candidate plus selected
  clip/note indices. Auto prefers the prior voice then the lowest free voice;
  explicit A/B/C never steals notes. A fourth overlapping voice is a clear
  error. A note spanning clip boundaries joins only the touched sections while
  preserving their existing absolute notes and other channels. It validates
  the resulting project and affected 50 Hz shared-noise region.
- `free_take.py` implements the existing LiveMonitor take protocol with an
  explicit Stop, no selected clip, no count-in and three physical voices.
  Raw completed 20 ms frames preserve audible notes, velocity, sustained
  keys, rests and retriggers. `finish()` freezes the raw tuple after the
  audio worker joins; the capture limit is 30,000 frames (10 minutes).
  `prepare()` never edits the live project. It trims only the edges by
  default, quantizes on a shared grid, rejects collapsed notes, and suggests
  the minimum complete bars at the selected tempo. Current BPM is a starting
  reference, not a purported beat estimate. Users can restore raw edges,
  adjust BPM/swing, grid, length and loop start/end. All three instrument
  lanes compile through the unchanged exporter. A fourth MIDI key is
  rejected during this take (not silently stolen); preparation discloses the
  count. Existing MIDI audition and fixed-length PolyTake keep their
  established allocation behavior.
- Both modules are independent of Tk. Tested with synthetic note arrangements,
  sustain/raw capture and the actual NativeChip worker using gated test audio
  writes. The eight rejected library compositions are retired; existing tracks
  and instruments/effects are untouched.

## Next UI iterations

### 1. Unified main-window editor

Add a single Tracks/Piano switch for editable arrangements only. Keep the
existing arrangement overview and note controls; in Piano mode the lower
canvas shows the whole project with one pinned keyboard and absolute bar/beat
labels. Hide irrelevant clip editing controls when appropriate. Keep the three
channel colors; coincident notes on one pitch need distinguishable colored
bands and unambiguous selection (selected voice or cycle hits), not erased
overlaps. Auto/A/B/C is the only new note-assignment control.

Route placement, drag/resize, keyboard arrows and property edits through
`edit_piano_note()` using absolute steps. Existing `Studio.clip` and
`Studio.note` can still hold the actual selected objects; refresh/reselect
from candidate indices after one `Studio.snapshot()`, retaining scroll and
viewport. Use existing deletion and audition helpers. Normal Tracks mode and
exact register import view must behave as before. Undo remains one transaction
and save/reopen needs no additional schema fields.

### 2. Free recording transport

A compact Piano-mode strip: MIDI device/channel (remembered in the existing
Studio session), Record free, Stop, elapsed time/status. Use a small controller
module owned by Studio; reuse `MidiInput`, `LiveMonitor` with three solo
voices, velocity mapping and CC64 sustain. No second renderer, no MIDI I/O
in a Tk callback beyond the existing bounded drain, no music file import.
Close or stop the existing MIDI audition before opening a second MIDI/audio
stream; stop normal playback before recording. While recording, guard changes
to score and instrument and file/undo actions; cancel safely on mode/window
exit or device loss. Test factories permit fake MIDI and gated audio.

Start with selected saved instrument and project tempo reference.
`monitor.start(None, free_take)` starts immediately. On Stop, join
`monitor.stop()`, then `take.finish()`; if the capture auto-reaches the cap,
finish and prepare similarly. Any MIDI queue overflow, disconnect, audio
underrun, or shared-noise conflict invalidates the take without score edits.
Show rejected fourth-key count live and in the result. Existing recording
window and fixed-length Mono/ABC capture remain available.

### 3. Preview and accept

After Stop display a compact editable loop strip: BPM, 1/16 or 1/8 (and
1/4) grid, start/end raw trim, minimum whole-bar count, loop from/to, Preview,
Apply, Retry/Discard. Use `FreeTake.prepare()` afresh from the frozen
samples whenever settings change. Default trim starts at first audible note
and ends at last sounding tick; internal silence, held/pedal notes remain.
Allow choosing a longer loop or restoring intentional leading/trailing
silence. The sixteenth-grid project cannot represent arbitrary sub-grid
timing; explicitly request finer grid or faster tempo when two notes would
collapse rather than silently deleting them. Use existing transport to
audition the private prepared project's compiled loop, including the seam;
no preview edit to Studio's score. Applying replaces the three-channel
arrangement (tempo affects all bars), so nonempty projects need explicit
confirmation, then one undo snapshot. New project save/export unchanged.
Keep the raw take until accept/discard.

## Verification gates

- Actual Tk canvas in both modes: add, move, resize, delete, copy, check
  visible unisons and explicit/Auto assignment, reject fourth voice, inspect
  unchanged clips and instrument settings, undo, save/reopen/export.
- MIDI controller: record without selected clip, pedal, varied timings,
  chords, fourth key, long/empty take, retry, trim, BPM and length changes,
  preview/stop, apply/undo, device loss and underflow; no silent overwrite.
- Legacy tests and exact 50 Hz register/lVGM export across new original/synthetic
  examples. Physical Windows/Casio latency and feel require user testing later.

### 01:00 implementation status

The main-window Tracks/Piano switch and all editing interactions are now
implemented. Piano hides the clip arrangement and uses the existing canvas
for one absolute ruler; Auto/A/B/C, colored unison slices, mute/solo, pitch
audition, drag, edge resize, arrows, copy/delete, undo and save/reopen all
operate on the original project. Reference tracks force the exact register
view. Keep the compact piano tools and use the existing preview transport
for the next free-record integration. Add a dedicated embedded free-record
controller rather than mixing its capture state into the fixed-length modal.

## Main-window free recording implementation (02:00)

- `FreeRecording` is a Tk controller for device selection, live three-voice
  monitoring, raw take lifecycle and loop preparation. It invokes the
  existing `MidiInput`, `LiveMonitor` and `FreeTake` boundaries; no second
  project/recording format or clock is introduced.
- While a take is open, ordinary main-window score edits and competing
  preview transports are blocked. Stop joins the worker, freezes raw
  50 Hz observations, releases the MIDI device and exposes adjustable
  loop preparation. The selected MIDI port/channel is reused next time.
- Preview a candidate without editing the score. Apply is one undoable
  replacement, with explicit confirmation for existing clips. Failed,
  empty or discarded takes never overwrite the score.
- Initial native AY + fake MIDI Tk integration verifies the direct
  controls, pedal, 4th-note rejection, wrong channel, loop preview,
  apply/undo/save/reopen, device removal and underrun paths.

## 03:00 workflow refinement

The pending arrangement is rendered read-only in the same piano roll,
with the loop range indicated on the ruler and a playhead using the
candidate's own tempo grid. It does not replace the original project.
Editing preparation fields stops stale preview audio and clearly marks
the previous proposal until Preview/Apply. Discard restores the editable
score; Discard & retry starts another take with the remembered device.
Drawing unisons now uses a bounded overlap sweep rather than scanning
every note at the same pitch for every rectangle.
