# Architecture

```mermaid
flowchart LR
    GUI[Arrangement / piano roll] --> Model[Project JSON]
    Model --> Compiler[50 Hz PSG timeline]
    Voice[Shared 20 ms voice compiler] --> Compiler
    Voice --> Monitor
    Import[PT3 / lVGM import] --> Compiler
    Compiler --> Audio[Ayumi renderer / transport]
    MIDI[Optional MIDI input] --> Monitor[Selected instrument / live voice]
    MIDI --> CC[CC Learn / local mappings]
    CC --> Draft[Instrument draft]
    Draft -->|Next note| Monitor
    Draft -->|Explicit save| Model
    Compiler --> Mix[Reserve channel / mix registers]
    Monitor --> Mix
    Mix --> Audio
    Audio --> Take[Frame-clock take]
    Take -->|Explicit apply| Model
    Compiler --> Export[lVGM / C header / WAV]
    Export --> Verify[Exact round-trip checks]
```

- `project.py`: versioned editable clips, notes and validated optional instrument curves.
- `voice.py`: pure AY register encoding, legacy decay/sustain and optional
  bounded software volume and relative period curves; independent tail holds
  or loops. Offline, preview and live notes share this compiler. See
  [instrument schema](INSTRUMENTS.md).
- `instrument_designer.py`: shared draft-only Tk curve editor; no direct
  project mutation or separate live audio stream. Explicit parent save
  validates the arrangement and captures undo.
- `wav_analysis.py`: bounded read-only 16/24-bit PCM decode, exact 50 Hz
  RMS/peak levels and conservative isolated-note pitch suggestion. The
  analysis result contains derived metrics, not recording bytes or paths.
  Fitting and UI consume that result separately; no synthesis or project edit.
- `wav_fit.py`: deterministic isolated-note analysis → portable instrument
  preset, using the existing AY DAC levels, nominal MIDI pitch and bounded
  volume curve. Native preview comparison measures normalized RMS, not
  waveform similarity. No changes to the common playback compiler.
- `wav_import_dialog.py`: a bounded worker reads, analyzes, fits and renders
  local one-note samples; Tk polls a queue. The original source PCM remains
  private in the dialog and one-shot transport buffer only. Live monitoring
  stops before comparison and cannot restart until the dialog closes.
  Accepting a preset edits the existing designer draft, not the project.
- `instrument_library.py`: bounded per-instrument JSON, provenance, discovery
  and non-destructive export. `preset_picker.py`: compact draft browser with
  no additional playback stream. Group filtering uses the portable SFX:
  name prefix, without additional instrument schema or compiler changes.
- `game_sfx.py`: validate finite SFX volume curve, compile via normal
  audition voice, one-shot shared transport and explicit standalone export.
  The four-byte channel-relative row avoids full-chip writes in a future
  game-side mixer; isolated lVGM plays once then loops silent.
- `timing.py`: exact decimal tempo and sixteenth-pair swing, cumulative
  50 Hz boundaries (ties to even), inverse musical ruler interpolation.
  Compilation, region playback, backing clock and recording share this grid.
- `timeline.py`: validates and compiles notes or imports exact register data.
  `compile_region` renders only the requested absolute bar range, retaining
  instrument phase; optional channel exclusion happens before noise checks.
- `drums.py`: short-hit presets and validated, undoable one-channel edits;
  `drum_grid.py`: Tk grid and audition controls.
- `codec/export-lvgm.py`: bounded MSXgl lVGM stream encoding/decoding.
- `audio.py`: native render, audio-clock playback, deterministic export.
- `midi_input.py`: optional backend, bounded callback queue, monotonic timestamps.
  `midi_audition.py`: isolated Tk panel; draft edits and explicit save.
- `poly_voice.py`: deterministic A+B / A+B+C allocation, per-key instrument
  snapshots and age, pedal and lowest-channel noise arbitration. No Tk or
  extra audio renderer. `live_audio.py`: single-voice last-note priority or
  optional polyphonic allocator, velocity/sustain, dedicated audio
  worker. It shares the timeline compiler's per-voice register encoding and
  streams one frame at a time to the same Ayumi renderer. `LiveBacking` supplies
  a fixed absolute bar range excluding the live channel, mixes register frames
  before rendering and resolves shared noise in favor of backing.
  Completed audio writes drive the playhead and loop position. Recording
  observes the active note per assigned hardware channel at each completed
  frame, including
  sustained/retriggered keys; no project mutation
  or audio work in a MIDI callback; one sound stream at a time.
- `recording.py`: bounded single-pass take, nearest cumulative grid quantization,
  candidate replacement and noise validation. PolyTake coordinates two or
  three identical lane quantizers over one bar range; one validated candidate
  replaces/creates exactly aligned clips, and UI confirms/applies once with undo.
- `piano_roll.py`: absolute-step projection and transactional three-voice note
  edits over the existing project. No new schema or parallel score.
- `free_take.py`: bounded raw frame-clock capture independent of clip/bar
  length, reusable private loop preparation and explicit overflow reporting.
  The combined model and raw capture foundation are tested; the compact main
  window integration is the next iteration. See [Piano mode plan](PIANO_MODE_PLAN.md).
- `native.c`: offline and persistent streaming AY renderer; PT3 decoder; MIT dependencies.
- `note_editor.py`: transactional note edits, range/noise validation and isolated
  pitch preview using the shared voice compiler.
- `starter.py`: fresh in-memory diagnostic backing and empty MIDI target.
- `main.py`: Tk editor and transport controls; `library.py` discovers local tracks.

The three physical PSG voices each have one tone period and volume. MIDI
polyphony distributes notes across those same channels, never additional
voices; the supported piano range is MIDI 21–108 (A0–C8). Noise
period and hardware envelope are chip-wide resources. All timing is quantized
to 20 ms frames; the note grid uses cumulative rational rounding, with
optional fractional BPM and sixteenth swing. Musical bar positions remain
spatially uniform; the playhead maps actual frame time back to those positions. The editable
arrangement and lossless register project are distinct representations.


### MIDI controller boundary

`midi_controls.py` is a validated pure mapping model: input port, 1-based
MIDI channel and CC identify a source; one binding per target and source.
Absolute values scale to the parameter bounds; signed relative values
apply a bounded delta. Save uses local atomic JSON replacement.
`controller_panel.py` owns the temporary Learn UI; learning consumes one
eligible CC without applying it. `MidiAudition.handle_cc` routes safety
controls separately, changes draft inputs on the Tk thread (including the active unified
Sound Designer), and refuses sound/transport mappings while a take or
separate library modal is active.
Held notes keep their snapshots. The same optional fixed AY period
offset is validated in the project/preset model and compiled by
`voice.py` for live and offline playback. There is still one MIDI port,
one AY synthesizer, and no new hardware channels.


The unified Sound Designer owns scalar controls, curve drafts and optional
MIDI input velocity settings, and loads portable presets locally. It uses
the same per-note snapshot and compiler; explicit Use draft transfers
to its parent or Save validates/commits as one undoable action. Switching
mono channels stops the monitor before changing the reserved backing
channel. Voice assignments and PSG hardware are unchanged. Linear,
three-level and fixed velocity map at the MIDI boundary before
`voice.velocity_volume`; takes retain the resulting volume.

The audio worker publishes bounded onset-timing samples to the UI
instead of logging file I/O itself. The UI polls connected MIDI every
5 ms; the stream frame size remains 20 ms. Optional host-selected
PortAudio block size does not change PSG timing or register content.
