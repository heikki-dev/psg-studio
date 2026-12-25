# Architecture

```mermaid
flowchart LR
    GUI[Arrangement / piano roll] --> Model[Project JSON]
    Model --> Compiler[50 Hz PSG timeline]
    Import[PT3 / lVGM import] --> Compiler
    Compiler --> Audio[Ayumi renderer / transport]
    Compiler --> Export[lVGM / C header / WAV]
    Export --> Verify[Exact round-trip checks]
```

- `project.py`: versioned editable clips, notes and instrument settings.
- `timeline.py`: validates and compiles notes or imports exact register data.
- `codec/export-lvgm.py`: bounded MSXgl lVGM stream encoding/decoding.
- `audio.py`: native render, audio-clock playback, deterministic export.
- `native.c`: isolated native AY renderer and PT3 decoder; MIT dependencies.
- `main.py`: Tk editor and transport controls; `library.py` discovers local tracks.

The three physical PSG voices each have one tone period and volume. Noise
period and hardware envelope are chip-wide resources. All timing is quantized
to 20 ms frames; the note grid uses cumulative rational rounding. The editable
arrangement and lossless register project are distinct representations.

## MIDI input boundary

```mermaid
flowchart LR
    Keys[Casio / MIDI controller] --> OS[OS MIDI input]
    OS --> Backend[Mido / RtMidi]
    Backend --> Queue[Timestamped bounded queue]
    Queue --> Diagnostic[MIDI check / local log]
    Queue -. future .-> Recorder[Audition and recording controllers]
```

- `midi_input.py`: optional backend, enumeration, port lifecycle, monotonic
  receipt timestamps and bounded callback-to-main-thread queue.
  Callback does no Tk, audio, disk I/O or project writes. A new connection
  creates a new queue; late callbacks cannot leak into a later session.
- `midi_check.py`: standalone CLI, port selection, normalized note-off,
  paired-key checks, device disappearance polling and local diagnostic log.
  All logging and diagnostics occur on the consuming thread.
- Future audition/recording can drain the same input boundary and use the
  receipt clock. Transport synchronization, quantization and PSG synthesis
  belong to the recorder/audio layers, not to the device connection.
