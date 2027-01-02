# Development log

## 2026-12-25 — standalone baseline

Extracted the existing Python studio and native renderer/decoder into a
standalone repository. Removed game-specific paths and bundled track
dependencies; the local track library and test fixtures use user-provided
files or diagnostic register data. Kept the 50 Hz timeline and lVGM codec.

Initial Linux check: native helper build, 11 passing Studio host tests,
3 passing Tk widget tests (Xvfb), and 5 passing codec tests. Windows
helper is the existing cross-built executable (not yet run on Windows).
Next: drum step editor with PSG-aware presets and audition.

## 2026-12-25 — original Prisoner tracks

Added owner-approved standalone library entries for Below the Surface
(exact lVGM, PT3 and original readable score) and Echoes in the Deep (PT3).
No game source, artwork, or third-party-derived track content. Original
music files are byte-for-byte copies. Local track directory remains supported.
All 17 Studio tests (including actual Tk selection) and 5 codec tests pass.
Both original PT3 modules and the actual lVGM import, render across two loops
and re-export with exact register round-trips. Windows listening not tested.


## 2026-12-26 00:00 Finland — drum grid and short previews

Added per-bar 16-step kick/snare/hat editing, protected melodic/long notes,
isolated preset audition and one-bar or selected-clip mixed previews with
absolute playhead position. Real hardware noise-period conflicts are rejected
before editing; no extra voices or synthetic layers. Editing is undoable and
stops playback until preview is restarted.

Verification: 23 Studio tests (including real Tk widgets and native AY
renderer, all passed without skips), and 5 codec tests passed. These include
exact register/PCM mixing and loop range tests. The user's Casio USB-MIDI
connection diagnostic passed on Windows; that diagnostic remains on its
feature branch. Live MIDI instrument audition and sequential recording are
next, not yet tested on physical hardware.

## 2026-12-26 01:00 Finland — live PSG MIDI audition

Added the isolated MIDI audition panel: selected real A/B/C channel, optional
USB input, draft tone/noise/volume-shape settings, velocity or fixed
velocity, sustain, last-note priority and all-notes-off. Connect and monitor
are separate from recording; only explicit Save instrument edits the project
and creates undo. A held C4 button works without MIDI.

The audio worker streams exact 50 Hz register frames to one persistent native
Ayumi chip. The original offline renderer and live stream now share sample
conversion; diagnostic PCM is byte-identical to old offline PCM and the live
stream, and the per-note register compiler is shared. 500 synthetic frames
took about 0.12 s on this cloud host (IPC/render only, not device latency).

Verification: 29 Studio tests, including actual Tk with injected MIDI and
a real native AY stream feeding a simulated sink, and 5 codec tests passed.
Queue overflow, note-on velocity zero, sustain, release, disconnect, preset
save/undo and unchanged backing clips are covered. Windows x64 helper was
cross-built (Zig 0.15.2) but not run on Windows. The separate USB diagnostic
branch stays unmerged; its input module and requirements are byte-identical.
No game sources or additional music tracks were published.

Next: shared-chip live backing playback with the armed channel replacing its
existing register voice; then quantized takes and sequential recording on
A/B/C. Physical Windows audio/latency and Casio audition still need user tests.

## 2026-12-26 02:00 Finland — live backing loops

Added Solo / Selected clip / Song loop to MIDI audition. Choose any one
real PSG channel for live keys; the other two play their compiled backing
loop even while no keys are down. Existing armed-channel notes are only
muted, not changed. The single native AY instance mixes registers rather
than audio layers. Shared noise conflicts preserve backing and suppress
the incompatible live noise with a visible status/count. Playhead and
loop counter follow 50 Hz audio writes. Stop to change the backing range
or live channel; saving a preset stops a running backing.

Verification: 33 Studio tests (including actual Tk, injected MIDI, native
renderer with simulated sink) and 5 codec tests passed. Exact mixed
registers and PCM equal a compiled arrangement on each of A/B/C over two
wraps, including fractional tempo and a nonzero bar origin. Tested
conflicting and compatible noise, released keys, restart on another channel,
scope and playhead, and unchanged project/dirty/undo state. Windows audio
and physical audition remain untested. No new music assets were published.

Next: capture one entire selected-channel clip take against the backing
transport clock, quantize to the sixteenth-note grid, explicit replacement
and one undoable commit; preserve other channels and test sequential takes.

## 2026-12-26 03:00 Finland — record clips from MIDI

Record a selected editable A/B/C clip against the other two channels,
with optional one-loop backing count-in. Capture the effective monophonic
voice against completed audio writes, including last-note priority, retrigger,
volume and sustain, then quantize to exact cumulative sixteenth-step
positions. Stop automatically after one pass. Apply replaces only the
selected clip as one undoable edit; Cancel/Discard leaves the project
unchanged. Empty/incomplete take, dropped MIDI, audio underrun, disconnected
input and invalid quantized noise combinations cannot overwrite the clip.

Verification: 39 Studio and five codec tests passed. Actual Tk with injected
MIDI and the native streaming renderer into a simulated sink exercised
count-in, sustain, cancel/disconnect, empty rejection, explicit apply/undo,
and three sequential A/B/C recordings. Verified both other channels'
registers during recording, unchanged JSON outside the target clip, exact
quantized timing at fractional tempo, save/reopen and two-loop export.
Windows sound and real Casio playing/latency still need a PC test.
No new tracks or game files published.

Next: improve piano-roll/arrangement editing ergonomics and make a short
start-to-finish PC trial guide. Consider actual window layout and regression
tests before declaring a PC-feedback release.

## 2026-12-26 04:00 Finland — piano roll usability

Pinned pitch keys and time ruler, isolated pitch/note audition, keyboard
move/transpose/resize/copy/delete, clip selection centers existing notes.
Reworked note edits as validated candidate transactions; failed note or
clip edits no longer dirty the project or consume undo. Compact transport,
settings and note rows, imported-range actions on a separate row.

Verification: 42 Studio and five codec tests passed, including actual
Tk scrolling, click audition and keyboard editing at 850×590, unchanged
project on rejected edits, exact voice register/PCM checks, and all prior
MIDI sequential takes and import/export regressions. Cloud Linux only.
The MIDI panel is about 477×650 on the Linux test display; next polish
its compact workflow, make a short PC trial guide and check release
readiness. No new tracks or game files published.

## 2026-12-26 05:00 Finland — PC trial workflow

Simplified MIDI panel into three compact steps; advanced sound settings
collapse by default. Previous USB input is preselected on reopen, never
auto-connected. New MIDI starter creates a fresh two-bar diagnostic
bass/drum backing with empty melody B, Organ selected; no existing score
file is overwritten. Added Windows run_midi.bat, short PC_QUICKSTART.md,
and useful local MIDI/audio startup logging.

Verification: 44 Studio and five codec tests passed, including actual
Tk collapsed/expanded layout (<480/<590 px high, <850 px wide),
starter creation, actual native-backed monitor with simulated MIDI,
remembered device and exact two-loop export. Prior sequential A/B/C
recording, piano-roll editing and original-track tests remain passing.
No new imported assets or game files published. Actual Windows audio
and recording still need the physical PC test.

Next: independent MSX export check, review the final release candidate,
then pause nightly development for human feedback if checks pass.

## 2026-12-26 06:00 Finland — PC-trial candidate verified

Rebuilt standalone from a clean checkout. Made the independent MSX
verification harness generate the pinned SDK configuration automatically;
default test includes the MIDI starter with a captured diagnostic note and
a hardware envelope trigger test. Optional --bundled adds both original
PT3 exports and identical original/re-encoded lVGM register streams.

Final host suite: 44 Studio and 5 codec tests passed without skips;
all 26 Python files parse under the Python 3.9 grammar. OpenMSX 20.0,
C-BIOS 0.29a and MSXgl 1.6.0: six streams, two loops each, exact register
and envelope trace at MSX1/MSX2 50/60 Hz (59,760 decoded ticks, 65,726
physical frames including NTSC holds). An earlier eight-stream check
also passed every profile (91,528 decoded ticks). Windows x64 native
helper unchanged, verified PE binary and SHA256; not run on Windows.
Starter now resets Loop on. Quick-start explicitly switches to main.

Ready for physical PC/Casio feedback; no more routine changes until
the user tests the core workflow. Next improvements should follow their
feedback: audio/recording latency, fast editing, arrangement workflow,
then optional groove/overdub and PT3 export investigation. No game code
or new imported music was published.

## 2026-12-27 00:00 Finland — shared PSG instrument engine

The wired Casio recording workflow was confirmed by the user's Windows PC
trial. This iteration adds the common software voice engine, preserving the
old instrument definitions and project JSON version. Optional per-20 ms
volume curves scale note velocity/volume; signed tone-period curves support
pitch sweeps and vibrato. Each array independently holds its final sample
or repeats from a validated loop index. The engine clips tone periods to the
AY's actual range and claims shared noise only on audible ticks. Live notes
snapshot the instrument at key-down and release/reset deterministically;
recording preserves note durations across silent curve ticks.

Verification: 53 Studio tests and five codec tests passed without skips,
including real Tk, native PCM, sequential MIDI recording, a golden
register hash from previous main (all nine legacy presets), exact curve
register/PCM equivalence across A/B/C, JSON round-trip, clip-region age,
retrigger/release/sustain, shared-noise conflict behavior and preserving
curve fields during basic GUI preset edits. The independent MSXgl 1.6.0 /
openMSX harness now includes a 232-byte software-curve test; all four
MSX1/MSX2 50/60 Hz machine profiles verified 744 decoded ticks each across
three diagnostic streams with correct NTSC holds. All 28 Python files
parse with the Python 3.9 grammar; the Windows native helper is unchanged.
No user project, track data or game repository changed. New curves have
not yet been tested on the physical Casio or Windows audio device.

Next: compact graphical curve designer and easy draft preview/explicit
save. Current curve schema and tail behavior are in INSTRUMENTS.md.

## 2026-12-27 01:00 Finland — graphical PSG instrument designer

Added one compact editor shared by project instrument settings and the MIDI
audition panel. Draw or enter precise 20 ms samples for volume and tone
period; resize, reset, choose independent loop tails or hold the last sample.
The draft is audible with the existing isolated native preview or the
current one-chip MIDI/backing monitor. MIDI notes already held keep their
snapshot; the next note uses the points currently in the editor. No notes
are recorded and no project change is made until the explicit parent save.
Cancel restores the previous draft; saved changes have one undo step.
Instrument saves now validate the whole authored arrangement before mutation,
including a conflicting shared-noise request.

Actual Tk tests exercised graph mouse drawing, exact point entry and bounds,
draft preview register/PCM output, cancel, apply and undo, injected MIDI
while the modal is open (same live audio worker with backing), mouse C4
release, and rejection of an invalid instrument save. All 56 Studio and
five codec tests passed without skips, including sequential recording and
previous original track regressions. Designer requested size 680×509 on
Linux Tk; both designer and expanded MIDI panel fit the 850×590 test limit.
Test fixture collects old destroyed Tcl interpreters on the Tk thread to
avoid interpreter cleanup on the audio worker in multi-window test runs.
All 29 Python files parse with the Python 3.9 grammar. No change to register
compiler/native audio code or music assets; prior MSX register tests remain
applicable and the end-of-night independent harness will be rerun. Physical
Windows display, audio and live Casio tuning remain to be tested.

Next: reusable standalone editable instrument presets/library.

## 2026-12-27 02:00 Finland — reusable instrument library

Added portable version-1 `*.psginst.json` files (one sound, no notes), a compact
library browser in both project Instrument and MIDI Sound settings, local
folder discovery, explicit open/export of a draft, and optional source and
preview-key metadata retained with the editable project. Selecting a library
sound only changes audition; with MIDI/backing it uses the next key on the
existing one-chip worker. Use draft copies the sound to the parent dialog;
Apply/Save adds it with undo, and a conflicting name gets a numbered copy.
Existing files are not overwritten on export.

Eight bundled editable sounds: six actual Below the Surface 50 Hz PT3
samples (rounded bass, muted pluck, pitch-swept kick, closed hat, dry snare,
quiet reply), plus original generic piano-like and organ-like shapes. Source
verification reads the six original user-authorized sample tables and checks
amplitude, signed offsets, tone/noise flags, loop tail and noise periods.
The original PT3.5 volume table matches Studio rounding for all 256 amplitude
combinations. First four ticks of each sample in the original decoded PT3
also match amplitude and relative pitch sweep. PT3's original tuning table
differs from Studio (E2 period 1327 vs 1357); these are editable sound shapes,
not bit-identical pitch or full-song reconstruction. The original module and
lVGM remain unchanged. No private game code or new music track copied.

61 Studio + 5 codec tests passed without skips, twice with real Tk and native
PCM, including portable preset round-trip, bad files, name protection,
explicit export, original sample comparison, live/offline voice equivalence,
GUI preview/cancel/save/undo and changed-name MIDI audition on the same
backing worker. Both library windows meet the 850×590 test limit. All 32 Python
files parse under Python 3.9 grammar. Physical Windows audio remains untested.

Next: fractional tempo and swing shared by compilation, recording and preview;
if feasible, a separate editable Below the Surface project using the already
authorized score. Preserve the exact PT3/lVGM reference and label tuning
and register differences clearly.

## 2026-12-27 03:00 Finland — fractional tempo, swing and editable original

Added one rational cumulative 50 Hz timing grid for 30–240 BPM and 50–75%
sixteenth-pair swing, each with up to two decimals. Even boundaries retain
the straight timing; odd ones move within the pair. Old straight projects
keep their existing JSON and exact half-even rounded register schedule.
Compile, bar/clip preview, drum preview, backing, MIDI quantization and
playhead use the same absolute grid. The editor's evenly spaced musical
ruler maps real frame time to the correct swung step. Timing edits are
validated before committing and are undoable.

Added separate owner-authorized editable Below the Surface example generated
from the already supplied score and six actual sample definitions. At 112.5
BPM and 56.25% (9:7) swing all 257 cumulative boundaries exactly match the
original 50 Hz tracker conversion, 16 bars / 1,707 ticks / 34.14s. All note
events match; all 5,121 PSG channel amplitude ticks and 1,845 audible
tone/noise mixer checks match, with original noise periods. The 1,467 audible
tone periods differ because Studio's A440 note table differs from PT3;
E2 1357 versus 1327 (about 39 cents), larger deviation in the kick sweep.
Silent mixer states also differ. This is editable, not exact PT3 PCM. The
original PT3/lVGM files are unchanged; the original register versions remain
available in the library. Editable export is 1,705 bytes lVGM, checked
through three wraps; ordinary Save creates a separate project file.

Host verification: 67 Studio + 5 codec tests passed without skips, including
actual Tk, exact old register hash, swing/decimal validation and exact inverse
playhead, real injected-MIDI swing take with backing, compiled/live
equivalence, all original track regressions and reproducible editable example.
35 Python files parse under 3.9 grammar. Independent MSXgl 1.6.0/openMSX 20.0
harness with 9 streams × two loops, including new fractional-swing diagnostic
and separate editable original, passed all 4 MSX1/2 PAL/NTSC profiles:
19,087 decoded ticks each (76,348 total), 19,087 PAL or 22,897 NTSC
physical frames each (83,968 total); all 14 masked PSG registers and
envelope trigger/NTSC hold checks passed. No physical Windows test.

Next: optional three-real-voice MIDI polyphonic audition (and atomic
polyphonic capture only if verified). Retain existing one-channel backing
and take workflow.

## 2026-12-27 04:00 Finland — polyphonic keyboard and atomic recording

Added optional Voices 2 (A+B) or 3 (A+B+C) solo modes in the compact MIDI
panel. Voices 1 retains the existing selected-channel backing and recording.
The polyphonic allocator uses the lowest free physical channel, then the
oldest released pedal-held note, otherwise oldest pressed note. A stolen
note never resurrects automatically; repeat key-on retriggers its same
channel. Each key snapshots its instrument and age, with deterministic
pedal/release/all-notes-off and disconnect behavior. Display shows A/B/C
and their current keys. There is still just one native AY chip and one
shared noise generator; lower channel wins noise conflict in live solo
audition and an incompatible capture is rejected.

Expanded MIDI, note editor, preview and piano roll to all 88 standard piano
keys, A0–C8 (MIDI 21–108). Added PolyTake for an atomic two/three-channel
solo recording over a selected clip's bar range. One audio-clock pass,
optional visual count-in (no backing), per-lane existing sixteenth quantizer
with swing, including independent note starts/releases. Exactly matching
clips are replaced, absent clips created, partial overlaps rejected. Apply
shows an explicit confirmation, including the fact that unused recorded
lanes become empty clips; Cancel/Discard, empty or incomplete captures,
input loss/underrun, changed project and shared-noise conflicts leave the
project untouched. Unreserved channels/other bars stay unchanged and one
Undo reverts all targeted clips. No unquantized or rolled-chord guarantee.

Verification: 77 Studio and 5 codec tests passed without skips, twice with
real Tk and native PCM. Tests include all 88 pitches, exact three-key
register/PCM equality to compiled score with independent curves, repeated
keys/stealing/held-note snapshots, pedal, shared-noise conflicts, exact
swung polyphonic quantization, preserving unreserved clips, rejection cases,
injected-MIDI actual GUI polyphonic chord and capture, confirm refusal,
atomic apply/undo, disconnect while recording, mode-switch back to
mono+backing, and compact 850×590 MIDI panel. All 37 Python files parse
under Python 3.9 grammar. Independent MSXgl 1.6.0/openMSX 20.0 default
harness now includes a captured three-channel chord spanning A0–C8;
5 streams × two loops passed all four MSX1/2 50/60 Hz profiles (1,647 decoded
ticks per profile, 6,588 total; 1,647 PAL and 1,972 NTSC frame checks each,
7,238 total). Original music files unchanged. Actual Windows audio and
Casio polyphonic behavior still need physical testing.

Next: generic MIDI CC Learn for the working Axiom encoders, no new
multi-pad feature. Prioritize safely editable next-note parameters and
document one-port/held-note limitations. Existing mono/poly recording
must stay non-destructive while controls are frozen.

## 2026-12-27 05:00 Finland — MIDI controller learn

Added compact CC Learn panel, eight sound/input destinations (volume limit,
decay, sustain, noise period, fixed signed pitch-period offset, tone/noise
enable, fixed velocity), and three learned CC transport controls
(start/stop monitor and all notes off). Each mapping is local per actual
input name + MIDI channel; no assumed knob order or fixed CC numbers.
Choose absolute scaling or explicit signed relative convention (1…63 up,
65…127 down, 0/64 neutral). Learning consumes one eligible event without
applying it; CCs assigned to a different target are rejected until removed, safety
CCs are reserved, and clear/remove is persisted atomically. No pad support,
no second MIDI input, no automatic record/apply. Raw CC and applied values
are logged locally in the bounded MIDI log. Knobs update drafts on the
next note; held keys keep snapshots. While a recording or pending take
exists, mapped changes are frozen, with regular sustain/panic intact.
Other sound modals retain their own drafts.

Optional signed period_offset (−128…128) composes with the per-tick curve,
is editable in both sound dialogs and preset files, and is shared by
live/offline voice rendering. Absolute CC center 64 yields zero offset.
Legacy instruments without it and original source tracks are unchanged.

Verification: 82 Studio + 5 codec tests, actual Tk/native PCM, no skips;
40 Python files parse under 3.9 grammar. Added explicit CC input isolation,
reserved/control conflict and persistence, absolute/relative bounds,
all eight sound targets, modal and recording safety, mono/poly coexistence,
next-note register offset and held-note snapshot, transport and disconnect,
GUI layout within 850×590, and exact saved-preset/live/compiled output.
Independent MSXgl 1.6.0/openMSX 20.0 default harness includes the additive
period offset plus software curve; all four MSX1/2 50/60 Hz profiles passed
1,647 decoded ticks each, 6,588 total / 7,238 physical frame checks.
No physical Axiom or Windows test. Next: final clean-checkout bundled
regression and concise PC handoff.

## 2026-12-27 06:00 Finland — PC trial candidate

Final clean checkout of main ef1ca9c, rebuilt Linux native helper and
ran the full regression without modifying production code. 82 Studio
tests (actual Tk/Xvfb and native PCM, injected MIDI/audio device) and
5 codec tests passed without skips. All 40 Python files pass Python 3.9
grammar; test runtime CPython 3.12.16 on Linux. Main GUI entry point
opened and stayed running until a controlled three-second smoke-test
timeout. Windows x64 helper is unchanged from the previous PC-tested
candidate; all requirements resolved to Python 3.9 Windows x64-compatible
wheels (Mido 1.3.3, RtMidi 1.5.8, sounddevice 0.5.6 and dependencies).
This is a wheel-resolution and PE binary check, not a Windows execution
or a physical keyboard/audio/latency test.

Independent MSXgl 1.6.0 (1cef53f) / openMSX 20.0 final bundled test:
10 streams × two loops, each of MSX1 and MSX2 at 50 and 60 Hz. All four
profiles decoded 19,457 ticks exactly: 77,828 total decoded ticks;
19,457 physical PAL and 23,340 physical NTSC checks per machine,
85,594 total physical checks. All 14 masked PSG registers, envelope
triggers and every-sixth-NTSC-frame holds matched. Includes the original
approved PT3/lVGM imports, original editable track and isolated tests
for envelope, swing, static period offset, software curves and captured
polyphonic chord. Editable example rebuild check passes (1,707 ticks,
112.5 BPM, 56.25% swing). Original PT3, lVGM, original score, vendor
sources, native binary and codec are byte-for-byte unchanged relative
to the previous PC candidate 50a1615; the editable example and builder
are separate additions. No game repository changes.

All planned night slices are implemented. Updated README, architecture,
roadmap and PC_QUICKSTART with a short test checklist. Next milestone:
physical PC feedback on sound curves/presets, three-note piano and
Axiom CC Learn. One MIDI input at a time; learned knob changes affect
next notes, not held notes, freeze during takes; no multi-pad support,
no unquantized recording or overdub, no PT3 export. Pause nightly
development after the morning report; resume only once user feedback
or a new goal warrants another iteration.

## 2026-12-27 afternoon — larger instrument curves

PC feedback: the user confirmed three-note MIDI piano playback works,
then asked for longer piano sound and a larger curve graph. The curve
editor now defaults to a focused Volume graph (720×280 requested canvas
instead of 650×105), with Pitch and Both views and resizable window.
The canvas expands in both dimensions; larger volume plots show all
16 hardware levels and intermediate time labels. Tail mode uses visible
selected radio buttons for Loop from tick / Hold last. Switching views
preserves both drafts, selected sample, independent loop mode and the
same preview/save/cancel/undo path. No new note-release or synthesis
behavior; existing presets and register streams are unchanged.

Verification: 83 Studio and 5 codec tests passed without skips, actual
Tk/native PCM. New test confirms focus, window resizing to 1000×700,
visible graph growth, both-view restoration, tail state and atomic
draft apply. Existing MIDI live preview/cancel and golden registers
pass; Python 3.9 grammar passes. No physical Windows test of this UI
revision yet.

## 2026-12-27 afternoon — unified Sound Designer / presets / MIDI input

Physical feedback: the user confirmed three-note piano audition works,
wanted a longer piano, all sound parameters together, easier preset
loading, three-level velocity response and lower input/output latency.
The MIDI panel now opens **Sound designer…** directly. Tone/noise, noise
period, pitch offset, decay, sustain, volume limit, fixed velocity and
velocity map are visible above the large Volume/Pitch/Both graph. The
preset list loads into the draft; play MIDI or Hold test note, Start/Stop
monitor, CC Learn and All notes off without leaving the designer.
In mono, select A/B/C in the view (monitor stops before switching; restart
explicitly). Poly still uses the same patch on real assigned voices.
CCs now change the designer draft, not the parent; Cancel discards them.
Use draft transfers settings, or Save instrument validates and saves as
one undoable edit. No instrument change or extra audio stream on audition.

10 original generic sounds added (18 total, previous eight unchanged):
Piano: Long warm (4.36 s held envelope), Piano: Bright, Pluck: Crisp,
Bass: Deep, Bass: Bounce, Organ: Tremolo, Lead: Vibrato, Bell: Soft,
Drum: Tone kick, Drum: Open hat. Note release remains immediate unless
sustained; WAV fitting and optional release-tail design are future work.
Velocity response Linear (unchanged), 3 levels (1–42/43–84/85–127 map to
42/84/127) or Fixed (127, overrides map); volume limit caps final 0–15
amplitude. Both mono and poly captures store effective PSG volume, not
raw MIDI or an extra voice. During a take, controls remain frozen.

Input poll while connected is 5 ms (previous 10 ms), reducing nominal
queue wait by up to 5 ms. The audio worker publishes bounded onset
timing samples; GUI drains them into the local MIDI log. Queue wait,
frame wait, render, PCM-write handoff/return and underflow are measured,
not physical speaker latency. Actual native 882-sample stream IPC render
benchmark in Linux cloud: median 0.224 ms, p95 0.298 ms, max 0.535 ms
(200 frames after 10 warmups); this excludes MIDI/device output.
Default low-latency audio path unchanged; optional host block-size
experiment via PSG_STUDIO_AUDIO_HOST_BLOCK=1, still exactly 20 ms per
render/write. See PC_QUICKSTART.md; actual Windows latency not yet measured.

Verification: 91 Studio + 5 codec tests passed without skips, actual
Tk/native PCM and simulated MIDI, twice. Added GUI load/save/cancel,
preset layout and tone preview, CC Learn routing inside designer, safe
channel change/restart, fixed/three-level playback and recorded volume
tests. Unified window 750×589 with 720×280 default graph under Linux
Tk; resizable. New presets validate, native PCM audible, exact live
versus offline register equality and lVGM round-trip for every preset.
Existing 50 Hz compiler, golden register stream, installed Windows
helper, original libraries and approved tracks remain unchanged.

## 2026-12-28 00:00 Finland — isolated WAV analysis foundation

No actual Casio piano recording was supplied for this iteration; synthetic
single-note PCM diagnostics are used, not sampled Casio data or melodies.
Added `wav_analysis.py`, an independent standard-library reader and analyzer:
16/24-bit integer PCM, mono/stereo, 8–96 kHz, 15 s / 16 MiB cap; bounded
WAVE_FORMAT_EXTENSIBLE PCM fallback for Python 3.9 (tested by emulating the
older wave reader's rejection). Truncated, malformed, silent, DC-only,
too-short, unsupported and excessive input fail safely. Stereo phase
cancellation falls back to the louder channel with a warning.

AC RMS and absolute peak use exact cumulative 50 Hz sample boundaries,
including fractional samples per tick and the actual final partial tick.
Trim is based on a relative and bounded adaptive silence threshold;
onset/end are approximate audible positions, not key events. A longer
than 256-tick span is explicitly warned, not silently discarded.
Up to five bounded 240 ms windows use filtered normalized autocorrelation,
peak interpolation, pitch agreement and relative fundamental strength.
Confidence is a heuristic, not a probability; untrusted estimates and
separated audible regions do not select a reference note automatically.
Report clipping, weak fundamental/chord ambiguity, separate notes or pitch
changes. Explicit MIDI reference is independent of observed pitch.

Synthetic C4: 261.627 Hz (MIDI 60), onset 0.200 s, audible span 2.360 s /
118 ticks; cloud analysis 0.257 s. Six-second 24-bit 96 kHz stereo
diagnostic: 261.623 Hz, 300 ticks, 0.787 s analysis, curve-length warning.
These are analysis measurements, not sound-alike or physical hardware
evidence. The result carries derived metrics only. No path or PCM data
is written in the repository; the CLI prints a diagnostic JSON report.
Next: quantize/smooth the measured envelope to a real editable AY preset,
compare metrics, then add draft-only GUI import and original game SFX.

Verification: 103 Studio tests (including 12 new analysis tests, actual
Tk/native render for existing workflows) and 5 codec tests passed without
skips. All 44 Python files parse under Python 3.9 grammar. No compiler,
playback, native helper, existing presets or music asset changes.

## 2026-12-28 01:00 Finland — playable WAV-derived preset

Added a deterministic amplitude fit to actual AY DAC levels, with a
bounded 20 ms software volume curve, nominal MIDI pitch, conservative
ambiguity rejection, and explicit auto/hold/silence tail policy. Long
captures crop after 256 ticks; time is never rescaled. The CLI can save a
normal editable preset without touching the source or an existing file.
The native preview comparator uses normalized RMS, not timbre similarity.
An original synthetic harmonic C4 diagnostic measured 2.36 s / 118 ticks,
119 curve points with silent tail, model envelope MAE 0.0246 and measured
native envelope MAE 0.0245 (normalized 0–1 scale). PSG tone frequency
261.357 Hz versus source 261.627 Hz (−1.79 cents). No Casio recording
was available; this is a loudness approximation, not an instrument clone.

Next: connect fit and source/PSG comparison to the existing draft editor.

Full verification: 113 Studio + 5 codec tests passed, including actual
Tk and native AY. Python 3.9 grammar check passed for 46 files.

## 2026-12-28 02:00 Finland — WAV comparison in Sound Designer

Added Fit WAV… to both project and MIDI Sound Designer. The local worker
reads a single PCM note, estimates pitch, fits the editable envelope and
renders the real PSG result; Tk remains responsive. Source and native PSG
are compared in a 680×235 relative-RMS graph and heard separately via the
existing one-shot transport. Reference, tail and smoothing can be changed
and refitted. Warnings and normalized envelope error are visible. The
MIDI monitor/backing stops during comparison; mapped transport controls
cannot restart it until the dialog closes. Use draft loads only the
designer's editable instrument; normal Save/Apply and undo remain intact.
Cancel and invalid WAVs do not change the project. Original source PCM
is not saved; the one-shot buffer and dialog result are released on close.

Actual 700×573 Tk dialog checked with a synthetic C4: 2.36 s source,
2.38 s PSG curve with silent tail, native normalized RMS MAE 0.024.
No Casio sample available; physical Windows listening still needed.
Next: original short game SFX presets and quick audition.

Full verification: 121 Studio + 5 codec tests passed; all 48 Python
files parse under Python 3.9 grammar.

## 2026-12-28 03:00 Finland — original game effect catalog

Added 12 independent original PSG effects: Jump, Landing, Pickup, Menu
tick, Confirm, Denied, Damage, Door mechanism, Explosion, Splash, Alarm
pulse and Laser pulse. Each is an editable v1 instrument with a short
80–480 ms software volume curve ending in zero, recommended key, and
tone/noise/period settings. No loops, extra channels or external audio.
The existing 18 instrument assets remain byte-for-byte unchanged. Group
filter (All sounds / Instruments / Game SFX) in both Sound Designer and
Library uses the portable SFX: name prefix, including user presets.
Changing group never changes the loaded draft; an imported preset outside
the current filter becomes visible under All sounds.

Verified all 12 effect shapes on physical PSG channels A/B/C in the
compiler, live voice and native AY renderer: exact lVGM round-trip across
two loops, distinct register and PCM signatures, no clipping, silent
tail. Native peaks ranged 4,001–11,133 signed PCM16 counts. Actual Tk
tested category selection, complete project preview, cancel, edit/save,
undo and local preset import outside the filter. 125 Studio + 5 codec
tests passed without skips; 49 Python files parse in Python 3.9 grammar.
No sound device or physical MSX tested. Next: one-click complete
audition while connected to MIDI and practical standalone effect export.

## 2026-12-28 04:00 Finland — complete effect audition and export

Added Hear SFX and Export SFX to Sound Designer and Library. Preview runs
the exact 50 Hz effect at recommended pitch/full volume, through the
single existing transport; MIDI monitor/backing stops first. Restart
monitor to resume; start/stop, selection and cancel do not introduce a
second audio stream. Export uses the selected library preset or loaded
edited designer draft, without editing the project. It refuses a looping
or non-silent-tail volume curve; the output is a fresh subfolder with
editable JSON, complete cold WAV, isolated lVGM (effect then silent loop),
4-byte-per-20-ms channel-relative C table and SHA-256 metadata. A simple
CLI provides the same export. All twelve table payloads total 608 bytes,
individual lVGM streams 37–94 bytes. C header is data for a game-side
mixer, not an AYFX file or automatically integrated game player.

Verification: 131 Studio + 5 codec tests passed without skips, actual
Tk/native AY and simulated devices. All 51 Python files parse under
Python 3.9 grammar. All 12 generated headers compile under C99 and exact
channel-relative rows reconstruct the normal PSG register frames.

## 2026-12-28 05:00 Finland — independent MSX PSG verification

Extended the existing independent MSXgl 1.6.0/openMSX harness with
`--new-sounds`: all 12 actual standalone lVGM effects emitted by the
normal exporter, plus a fresh original isolated-note WAV fit audition
on C and three held notes on A/B/C. Expected frames come from the
compiler before decoding, not from the exported bytes. No recording is
stored. The prior 10 diagnostics and owner-approved bundled tracks
remain in the suite. A 32 KB standalone test ROM built from 24 streams
(12,168 bytes of stream payload) passed all four C-BIOS MSX1/MSX2
50/60 Hz machine profiles using SDK commit
1cef53f497796635db4e09feeb26c0da3199f6ab and openMSX 20.0.
All 81,212 decoded ticks and 89,298 physical VBlank checks matched,
including each silent loop and held sixth NTSC interrupt. This verifies
register playback/timing, not physical audio fidelity or integration into
Prisoner. Six focused export tests pass, including the new fixture path.
Next: final clean-checkout desktop regression and PC checklist.

## 2026-12-28 06:00 Finland — PC trial candidate

Fresh clone of main at 927955b9d9ac9cb429a0ea9e2a1c200cad5a6d35. Built
the native renderer with GCC 14.2.0 and ran actual Tk/Xvfb and native PCM
on Python 3.12.16: **132 Studio + 5 codec tests passed without skips**,
all 51 Python files parse under Python 3.9 grammar. Independent MSX
results in the previous iteration remain valid; this final commit is
documentation only. Compared assets and playback sources against
d49ddf726566156ae66334f5f3feff9a24325c96: original tracks, 18 existing
presets, native helper, voice/timeline unchanged; only the 12 SFX preset
files and their guide were added to the asset paths. Updated the Windows
trial checklist for the complete WAV and SFX workflow. No Casio sample
was received, so no exact sound match or separate piano release envelope
is claimed. Paused hourly development pending the user's PC feedback.

## 2026-12-29 00:00 Finland — supplied organ preset

Added the owner-supplied 508-byte Organ_xyz instrument as a separate bundled
library item, named **Organ**, leaving the original built-in and all existing preset
files unchanged. Preserved all 30 volume points, period offset 3, tone/noise
settings, decay and sustain; the final volume level 4 holds while the key is
held. The existing collision-safe naming assigns Organ (2) when saving to a
fresh project with the built-in Organ. Native live and project audition match
register-for-register on A/B/C, including the held tail and note-off; exact
lVGM round-trip and exclusive preset save tested. Actual Tk MIDI Sound Designer
loads the library item without modifying the project. Regression: 128 Studio
tests and 5 codec tests passed, including real Tk and native PCM, Python 3.9
grammar across 51 files. Five existing song-specific tests intentionally
omitted in this isolated sound-only checkout; no existing song files changed.
19 instrument presets, 12 game effects. Next: expand original instrument palette.

## 2026-12-29 01:00 Finland — expanded musical palette

Added eleven original portable sound presets: Upright and Picked bass,
Jazz comp, Glass mallet, Dream pad, Mellow reed, Muted brass, Blues bend,
Arcade sparkle, Brush and Rim click. The library now contains 30 instruments
and 12 game effects. These are native 50 Hz software-envelope PSG voices,
not samples or extra hardware channels. Each has a recommended MIDI key
and provenance. The reed, pad and arcade lead have intentional repeating
tails; the others decay to silence. Brush and Rim click obey the shared
noise period rule. The preset guide includes practical trios and chord use.

Each patch passed live/offline register parity on all three channels at
three velocity levels, native PCM audibility, exact loop/export and
portable round-trip checks. All eleven register signatures are distinct
at the same pitch. Also checked a real three-voice chord and single-noise
percussion passage; actual Tk MIDI Designer selected the new lead with no
project mutation. 131 Studio tests + 5 codec tests passed without skips;
51 Python files parse under Python 3.9 grammar. As at midnight, the five
existing original-song-only cases were omitted from the sound-only
checkout; all existing track and preset blobs remain unchanged. Next:
expand the game effect library with the three waterfall variants.

## 2026-12-29 02:00 Finland — room ambience and game effects

Added five original one-shots (Switch click, Pipe travel, Checkpoint,
Crate scrape and Fish breach) and exactly three continuous noise-only
waterfalls: gentle/fine spray (period 5, 960 ms loop), heavy/low rush
(period 27, 1,280 ms loop), and turbulent/foamy surges (period 14,
1,600 ms loop). Each has a short entry ramp, nonzero loop and matching
first/last loop amplitude. These are native PSG patches, not recordings.
20 effects total; their channel-relative C tables total 1,676 bytes,
of which the three waterfalls occupy 828 bytes.

Extended the existing finite SFX export to support an explicit editable
volume loop, keeping all one-shot data and behavior unchanged. The ambient
lVGM has no silent gap, while Hear SFX and WAV export give a bounded entry
plus three-cycle preview with quiet tail. Ambient C header includes
LOOP_START and version-2 metadata; one-shots retain version 1. Incompatible
tone/volume loop periods are rejected. Standalone lVGM owns the full PSG;
overlay requires game-side mixing and noise-priority arbitration, and
ambient stop must release/mute the selected channel when leaving a room.

133 Studio tests and five codec tests passed without skips, then focused
export regression passed after version-2 metadata clarification. Real Tk
library and MIDI preview, three-channel native/live loop parity, exact
lVGM/C-table reconstruction, all 20 C99 headers and Python 3.9 grammar
verified. Five existing song-only cases remain excluded in the sound-only
checkout. Independent MSXgl 1.6.0/openMSX: 27 streams, two loops each on
C-BIOS MSX1 and MSX2 at both 50 and 60 Hz: 11,988 decoded ticks and 13,148
physical frames matched exactly. No existing track or preset blobs changed.
Next: original jazz and blues arrangements.

## 2026-12-29 03:00 Finland — original jazz and blues

Historical record: the eight original tracks from the 03:00–07:00
iterations were retired on December 30 at the owner's request.

Added two original, editable 24-bar compositions to the Track library.
After Hours Window (112 BPM, 51.42 s, 6,823-byte lVGM): walking upright
bass, mellow reed, muted-brass bridge and sparse chord-tone/brush responses.
Cellblock Shuffle (94 BPM, 61.28 s, 5,317-byte lVGM): two 12-bar G blues
choruses with boogie bass, original bent-note calls and rim backbeat.
Both have a musical turnaround to the first bar, use only A/B/C, and
fit an ASCII8 music segment. The separate score builder, editable
instrument snapshots, lVGM files, provenance and SHA-256 metadata are
under examples/originals. Rebuild with build_tracks.py, or --check for
byte-exact reproducibility. The existing tracks remain unchanged.

136 Studio tests and 5 codec tests passed without skips (five existing
song-specific tests omitted in the isolated checkout); real Tk selected
both editable templates without altering their source files. Native PSG
PCM covers both loop seams and all lanes, with no clipped samples.
Python 3.9 grammar checked across 53 files. Independent MSXgl 1.6.0
playback checked each original stream plus its re-encoding and 5
diagnostic streams, two loops per stream, in separate test ROMs:
25,834 decoded ticks per profile, 113,648 physical frames in total
across C-BIOS MSX1/MSX2 50/60 Hz, exact PSG register/cadence match.
Windows physical playback and musical taste remain for user audition.
Next: a contrasting swing arrangement.

## 2026-12-29 04:00 Finland — original uptempo swing

Added Last Train Hop (144 BPM, 24 bars, 40.00-second loop, 6,115 bytes).
A bright original F-major dance-band riff with two-beat/walking bass,
syncopated horn and comp stabs, a contrasting reed break and a varied
reprise. The third voice alternates harmony and sparse percussion rather
than requiring additional PSG channels. The original loop returns cleanly
to the main figure; the score is editable, bundled, and reproducible.
The preceding jazz/blues assets and all prior sounds remain unchanged.

137 Studio + 5 codec tests passed, including three distinct editable
songs in the actual Tk selector, explicit swing refrain/variation and
voice-sharing checks, native PCM without clipping and exact lVGM
round-trip. 53 source files pass Python 3.9 parsing. Five existing
song-specific tests excluded in the music-sparse checkout.
Independent MSXgl 1.6.0/openMSX: Last Train Hop and its re-encoding plus
5 diagnostic streams, two loops per stream, each of four MSX1/MSX2
50/60 Hz profiles matched every register and cadence; 9,647 decoded
ticks per profile, 42,434 physical frames total. Next: two original
retro gameplay/chiptune compositions.

## 2026-12-29 05:00 Finland — two original retro tracks

Added Keys After Curfew (104 BPM, 24 bars, 55.38 s, 6,726-byte lVGM):
an original E-minor gameplay hook, deep bass pulse, square lead, sparse
pitched/noise percussion, short organ bridge and B7 turnaround. Also
Pixel Skylines (132 BPM, 24 bars, 43.64 s, 7,172 bytes): bright D-major
adventure hook, B-minor middle, short countervoice arpeggios interleaved
with PSG rim/hat, and a return to the opening melody. Both loop naturally,
use only the three built-in PSG channels, and fit the single music-bank
payload limit. They use entirely original note sequences, not imported
game music. Five new original tracks now in the editable library,
alongside the unchanged existing examples.

138 Studio + 5 codec tests passed without skips, including actual Tk
selection of all five compositions, exact editable/lVGM reproducibility,
distinct melodies, recurring hooks and contrasting patches. Native PCM
was rendered through the full loops with no clipped samples; checked
all three active lanes. Five existing song-specific tests omitted in
the music-sparse checkout; 53 files parse as Python 3.9. Independent
MSXgl 1.6.0/openMSX: each new stream and its re-encoding plus five
diagnostics, two loops, on four C-BIOS MSX1/MSX2 50/60 Hz profiles.
All 23,098 decoded ticks per profile and 101,608 physical frames in
total matched the expected registers and 50 Hz cadence. Previous track
bytes unchanged. Next: three slow organ pieces using the exact supplied
Organ_xyz instrument.

## 2026-12-29 06:00 Finland — three slow organ pieces

Composed three contrasting original, quiet two-hand arrangements using
the exact owner-supplied Organ_xyz sound on every channel, without changing
any preset parameters. Moon Through Bars (58 BPM, D minor, 66.20 s,
1,732 bytes); Quiet Blue Morning (66 BPM, E major/C-sharp minor,
58.18 s, 1,756 bytes); Weightless Corridor (54 BPM, A Dorian,
71.12 s, 1,031 bytes). A is one sustained left-hand bass note, B/C
are sparse one- or two-note right-hand harmonies and melody. The third
piece uses two-bar long bass notes. All have deliberate staggered
attacks, no drums, natural held tails, and a return to the opening.
The score and GUI clip names distinguish left/right hand. All three are
editable in the Track library, with matching 50 Hz lVGM and metadata.

All eight new original pieces total 447.22 seconds and 36,672 raw lVGM
bytes. All fit a single ASCII8 music payload individually. 139 Studio
+ 5 codec tests passed without skips, including exact owner preset
snapshot, one/two-note right-hand textures and native PCM, reproducible
files, 3-channel/no-noise test, stable held tail and real Tk selection of
all eight. No clipped native samples in the three new organ loops.
Five existing song-only cases remain excluded in the music-sparse
checkout; 53 files parse under Python 3.9 grammar. Independent MSXgl
1.6.0/openMSX: three organ streams and their re-encodings, five diagnostics,
two loops each on four C-BIOS MSX1/MSX2 50/60 Hz profiles. All 40,747 decoded
ticks per profile and 179,270 physical frames matched exactly.
All earlier music and instrument assets unchanged. Next: clean-checkout
end-to-end verification and concise PC quickstart.

## 2026-12-29 07:00 Finland — final clean-checkout verification

All requested assets are in main: exact Organ_xyz + eleven new musical
patches (30 instruments total), eight new game effects (five one-shots,
three waterfall loops; 20 total), eight original editable tracks
(447.22 seconds, 36,672 raw lVGM bytes total). Added a one-command
independent MSX suite, --originals --new-sounds, to test the original
project-compiled registers against the shipped streams in ROM-sized
batches, then SFX and WAV-fit exports. It passed all four MSX1/MSX2
50/60 Hz profiles, 35 distinct streams / 50 entries across four ROMs,
two loops each, 210,640 decoded ticks / 231,628 physical frames.
142 Studio tests and five codec tests passed without skips; all eight
full normal export bundles verified (JSON, lVGM, C, WAV.gz, hashes).
Five old song-specific cases omitted in the music-sparse checkout;
previous assets and codec/compiler/vendor files are blob-identical to
the prior baseline. 53 files pass Python 3.9 parsing.

Added canonical LF Git attributes and CRLF-tolerant JSON-only checks
to avoid false stale-source failures on Windows; binary lVGM remains
byte-exact. Updated PC_QUICKSTART.md with the track selector, exact
Organ_xyz three-voice audition and three waterfall previews first.
No Prisoner or MSX2 repository changes. Physical PC listening and
Casio trial still pending. Final report at 08:00 Finland; no further
nightly iterations scheduled after that report.

## 2026-12-30 00:00 Finland — retire rejected tracks and piano foundation

Retired exactly the eight December 29 genre-study compositions at the
owner's request: 24 track/project/metadata files, their builder functions
and selector entries. Prior history, all Prisoner tracks, 30 instruments
including Organ_xyz and 20 game effects are preserved. Reusable composition,
export, and regression infrastructure remains; synthetic test-only score
checks replace the retired song-specific assertions.

Implemented the Tk-independent combined piano model (absolute note view,
transactional three-voice assignment, clip-boundary edits, validation) and
the free recording foundation. It captures unmodified completed 50 Hz
audio frames without selecting a clip, freezes on Stop, prepares a
private trimmed/quantized whole-bar project, rejects fourth held keys
explicitly and preserves the original until acceptance. Current BPM is
an adjustable reference, not a fictional detected tempo. Added tests
for collision, unison, movement between voices, clip merge, sustain,
empty/long captures, grid collisions, reprepare, exact codec, and live
worker capture with gated audio output. Detailed next-step
main-window integration is in PIANO_MODE_PLAN.md.

150 Studio host tests passed (154 run, four original-library-only tests
temporarily skipped while no auditions are registered); five old
song-specific tests excluded in the music-sparse checkout. Five codec
tests passed. All 57 Python files parse under 3.9 grammar.
Independent target player check with --piano --new-sounds: 29 synthetic
and sound-effect streams, two loops per stream, 3,623 decoded ticks per
profile exactly matching all 14 masked PSG registers and cadence across
C-BIOS MSX1/MSX2 50/60 Hz (15,900 physical frames total).
No physical Windows MIDI test. Next: combined piano view and editing in
the main window, then compact free-record transport and loop preview/apply.

## 2026-12-30 01:00 — unified Piano editor

Implemented the full main-window Piano mode: one absolute musical timeline
for all three physical channels, color-coded notes and independently
selectable unison slices. Auto or explicit A/B/C assignment, no clip
prerequisite, click/drag creation, move, right-edge resize, arrows, copy,
delete, volume/patch/voice change, undo and save/reopen all use the same
project. Fourth voice errors preserve the score. The clip editor, register
view and mixed preview retain their existing behavior. The compact mode
hides the arrangement to gain vertical editing space, with mute/solo and
saved instrument audition retained. Checked actual UI at 850×590 and
1140×700. Free-record transport is the next iteration.

154 host tests passed (158 run, four intentionally skipped since the
rejected original library is empty; five legacy music-only tests excluded
from this sparse checkout). Five codec tests and 58 Python 3.9 grammar
checks passed. The four new actual Tk tests verify canvas clicks, drags,
unison selection, rejection of a fourth voice, cross-bar movement/resize,
mixed preview and exact native WAV/lVGM export/reopen. The compiler/codec
is unchanged from 00:00's independent four-profile emulator verification.
No physical Windows MIDI test.

### 2026-12-30 02:00 — free MIDI transport

Added the main-window Piano mode recording strip. No preselected clip,
section or count-in. Capture uses the native 50 Hz audio clock, preserves
the raw take for repeatable loop preparation, rejects extra simultaneous
keys, supports sustain and velocity mapping, and only replaces the score
on explicit one-step-undoable Apply. Existing recordings and library
assets remain unchanged.

### 2026-12-30 03:00 — free take review and robustness

Display the proposed score and loop range on the shared piano keyboard
before Apply, with its own playback cursor. Stop stale audio when the
loop settings change. Add one-click Discard & retry, test replacement
cancellation, overflow and capture cap, and trim a full ten-minute raw take.

### 2026-12-30 04:00 — Pixel Escape

New original 16-bar, 132 BPM D-minor arcade beeper audition with a
short answered hook, lifted bridge, repeat and dominant-to-tonic
turnaround. Native three-channel project and reproducible lVGM
(1,589 bytes, 29.10 s). No game integration or changes to older tracks.

### 2026-12-30 05:00 — three new dream keys auditions

Window Above the Yard (92 BPM, E major, Piano: Long warm), Lantern Drift
(84 BPM, D Dorian, 57% swing, exact Organ_xyz) and Glass Stair (104 BPM,
F major, Piano: Bright, 3+3+2 pulse). Twelve bars each, one sustained
left-hand note and no more than two simultaneous right-hand notes.
Reproducibly generated 50 Hz lVGM: 778, 1,759 and 1,024 bytes.
Each has a distinct motif, contrasting bridge and returning cadence;
all three open and edit in the combined Piano roll.

### 2026-12-30 06:00 — three distinctive boss auditions

Iron Warden (108 BPM, E-centered mechanical march), Red Alarm
(156 BPM, B minor pursuit) and Pressure Chamber (96 BPM, A minor
dub-tension groove). Distinct opening motifs, contrasting middle
sections, return and harmonic loop turnarounds. The third PSG voice
time-shares tonal stabs and percussion, with no extra hardware or
imported melody. Iron Warden revised to use a longer bass tail to
keep its weight; all three are below a single 8 KiB music bank.

### 2026-12-30 07:00 — final nightly verification and previews

Final combined regression: 168 desktop tests, five codec tests,
64 Python 3.9 grammar checks, original builder check and independent
MSX1/MSX2 50/60 Hz playback suites (125,886 physical frames). Added
a reproducible WAV/MP3 audition exporter with six seconds past each
loop seam, no changes to scores or existing library assets. Updated
the PC trial guide to lead with direct free piano recording. Seven
new auditions and the unified piano/free-capture workflow are ready
for PC feedback. The eight rejected originals are removed only from
active files, preserved in history. See VERIFICATION.md.

### 2027-01-02 00:00 Finland — hard-dance audition 1

Added **Voltage Bloom**, a new original euphoric hardstyle track (F♯ minor,
160 BPM, 24 bars, 36.00 s, 1,800 ticks, 6,720 B lVGM). Its kick and reverse
bass alternate on A, lead on B, and noise percussion/tonal replies on C;
the air break drops the kick, then builds back into the higher reprise.
All source patches are embedded in the editable project, and the original
score is reproducible with the existing builder. No current tracks retired
or replaced.

Verified all eight registered original projects against exact generated
JSON/lVGM and three decoded loops, normal export bundles, native PCM
rendering, actual Tk library selection, and a dedicated hard-dance
regression. The 42-second native preview (36-second seam + six seconds)
has zero clipped samples; MP3 duration 42.03 s including codec padding.
MSXgl 1.6.0/openMSX C-BIOS MSX1 and MSX2 at 50/60 Hz confirmed the new
editable score over two loops per profile plus five synthetic diagnostics
(23,076 physical VBlank samples, 15,840 for Voltage Bloom). No existing
Prisoner audio was read; physical listening/Windows testing remains pending.

### 2027-01-02 01:00 Finland — hard-dance audition 2

Added **Servo Riot**, a darker original industrial/rawstyle track
(C minor with chromatic D♭/G♭ tension, 174 BPM, 24 bars, 33.10 s,
1,655 ticks, 7,807 B lVGM). Unlike Voltage Bloom, it emphasizes a low
tritone call and gated kick/bass tail, then a half-time siren break and
two distinct syncopated kick groups on the final drop. All new sounds
are built from PSG pitch/volume/noise at 50 Hz, no extra voices.
Existing eight original projects and exports are unchanged.

All nine original projects reproduce byte-for-byte; three-loop decode,
normal export, native PCM, distinct hook/groove tests and live Tk
library selection pass (13 focused tests including GUI). Rendered the
39.10 s preview, no fade, zero clipped samples; MP3 duration 39.13 s
including encoder padding. Two-loop independent MSXgl 1.6.0/openMSX
register trace passed on MSX1/MSX2 50/60 Hz (21,800 physical samples
including five diagnostics). No existing Prisoner recording was read.
Physical listening/Windows testing remains pending.

### 2027-01-02 02:00 Finland — hard-dance audition 3

Added **Neon Pinball**, bright original happy-hardcore / playful
Japanese-style hard dance (A major, 192 BPM, 24 bars, 30.00 s,
1,500 ticks, 6,521 B lVGM). Introduces the hook immediately,
then skips between short kick/bass pulses, a broken-beat melodic
relay and a sustained singalong before the four-beat return.
Contrasts the euphoric Voltage Bloom and darker Servo Riot rather
than reusing either melody or groove. Three native hardware voices,
no FM, samples or overdubs. All previous nine source/stream pairs
remain byte-identical.

All ten registered original scores and exports reproduce exactly.
Fourteen focused tests including actual Tk library selection, three-loop
lVGM decode, normal export and native PCM pass. The 36-second seam
preview has zero clipped samples; MP3 duration 36.05 s including codec
padding. Independent MSXgl 1.6.0/openMSX testing on MSX1 and MSX2 at
50/60 Hz compares two loops of the editable new score plus five
synthetic diagnostics (20,436 physical VBlank samples). Physical
listening/Windows testing remains pending. Next: contrasting original
futuristic experiments, then boss themes.

### 2027-01-02 03:00 Finland — futuristic audition 1

Added **Fractal Relay** (D Dorian, brief F♯ bridge color, 120 BPM,
20 bars, 40.00 s, 2,000 ticks, 4,129 B lVGM). Its repeating five-step
bass orbit moves against the 4/4 grid, with accent every seven pulses
inside a five-bar phrase. The melodic hook passes between two PSG
channels, then coalesces; the aperture uses controlled detuned square
waves for interference rather than an extra chorus voice. Four
distinct sections and the suspended turnaround retain musical
direction. Original composition, no imported melody or recording.

Eleven original projects and exports regenerate exactly; earlier
ten are unchanged. Fifteen focused tests pass including the real
Tk library selector, phase and detuning assertions, native PCM,
three-loop lVGM decode and normal export. The 46-second seam
preview has zero clipped samples; MP3 duration 46.03 s including
codec padding. Independent MSXgl 1.6.0/openMSX testing matches
24,836 physical VBlank samples (MSX1/MSX2 50/60 Hz, new score
and five diagnostics, two loops each). Physical listening/Windows
testing remains pending.

### 2027-01-02 04:00 Finland — futuristic audition 2

Added **Memory of Rain** (B minor / D major, 90 BPM, 16 bars,
42.66 s, 2,133 ticks, 6,979 B lVGM). Unlike Fractal Relay's
shifting rhythmic orbit, this is a quietly evolving soundscape:
fragmented signals recover a sustained melody, with breathing
bass, staggered fading replies, little tone-plus-noise rain
particles and a broad contrary-motion middle section. Original
three-channel music with no imported tune, samples, or processing.

All twelve registered originals and exports reproduce exactly;
the previous eleven are untouched. Sixteen focused tests pass
including live Tk selection, signal/echo and mixer assertions,
three-loop decoding, PCM and exported bundle checks. The seam
preview is 48.66 s with no clipped samples; MP3 duration 48.69 s
including encoder padding. MSXgl 1.6.0/openMSX independent MSX1
and MSX2 register traces at 50/60 Hz match 26,008 physical
VBlank samples, including five diagnostics and two loops per
stream. Actual listening and Windows checks remain pending.

### 2027-01-02 05:00 Finland — boss audition 1

Added **Six Green Lights**, a timed AI puzzle boss theme (E minor
with bright major release, 100 BPM, 18 bars, 43.20 s, 2,160 ticks,
2,513 B lVGM). Its nine-beat phrase takes 5.4 seconds, inspired by
the conceptual nine-state AI lamp sequence: five tense searching
beats, two clear harmonic beats, two beats of tightening tension.
The musical opening is not a synchronized game cue; there are no
Prisoner code or map changes. Repeated original question/answer
and a varied second section emphasize puzzle tension rather than
a fast action march. All three native PSG channels, no extras.

All thirteen registered originals regenerate exactly, earlier
twelve remain untouched. Seventeen focused tests including actual
Tk library selection, nine-beat structure and noise-free opening,
PCM, exact lVGM three-loop decode and normal export passed. The
49.20 s seam preview has zero clipped samples; MP3 duration
49.24 s with padding. Independent MSXgl 1.6.0/openMSX checks
matched 26,244 physical VBlank samples (MSX1/MSX2 50/60 Hz,
two loops per stream, including five diagnostics). Actual
listening and Windows checks remain pending.

### 2027-01-02 06:00 Finland — boss audition 2

Added **The Last Lock** (G harmonic minor, 160 BPM Studio grid /
106.7 BPM dotted pulse, 24 bars, 36.00 s, 1,800 ticks, 4,810 B
lVGM). Its original lyrical minor horn call drives a genuine
six-eight gallop, with bass accents every six sixteenths, a
relative-major bridge and an upper-octave reprise. Different from
Six Green Lights' puzzle tension and from the previous boss
marches; no imported melody or recording, only native PSG voices.

All fourteen original projects and exports regenerate exactly;
previous thirteen remain byte-identical. Eighteen focused tests
including real Tk library selection, six-eight groove and hook
reprise, normal export, PCM and three-loop decode pass. The
42-second seam preview has zero clipped samples; MP3 duration
42.03 s including padding. Independent MSXgl 1.6.0/openMSX
checks match 23,076 physical VBlank samples (four MSX1/MSX2
50/60 Hz profiles, new score plus five diagnostics, two loops).
No game changed. Physical listening/Windows checks pending.

### 2027-01-02 07:00 Finland — final audition verification

Completed seven new original compositions (three hard-dance, two
experimental futuristic, two boss), preserving every previously
registered track and all game repositories. All fourteen originals
regenerate byte-for-byte, including 42 project/stream/metadata files.
The new seven total 260.96 seconds of loops and 39,479 lVGM bytes;
each fits an 8 KiB music bank. Each native preview has exactly six
seconds beyond the loop seam, zero clipped samples, no added gain or
fade. All seven MP3s decode successfully and their measured durations
differ from the exact PCM length by less than 0.1 s (codec padding).

Added repeatable `--track SLUG` and optional `--include-projects`
to the preview exporter: select and order a subset of the original
library, render MP3/WAV, and bundle exact editable scores, lVGM and
provenance metadata. The default all-tracks behavior remains;
invalid selection is rejected before creating the destination.
The README now lists each loop's ROM byte size as well as seam time.

Final regression on Linux: 177 desktop/GUI/engine tests pass, five
source-specific Prisoner tests intentionally not run because their
original music source files were not fetched; five codec tests,
65 Python 3.9 syntax checks pass. The independent all-original
MSXgl 1.6.0/openMSX suite passes three ROM batches, four machine
profiles each (MSX1/MSX2 50/60 Hz): 226,124 physical VBlank samples,
including repeated diagnostic streams and two loops per composition.
The 50 Hz decoder cadence and held sixth NTSC frames matched exactly.
No physical MSX, Windows MIDI, or subjective listening test has
been performed. Auditions are ready for owner review.
