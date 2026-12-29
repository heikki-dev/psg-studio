"""Free, bounded three-voice recording on the completed 50 Hz audio clock.

Capture is independent of clip selection, project tempo and bar count. The
raw observations are frozen on Stop and never modified by loop preparation.
A prepared arrangement is private until the UI explicitly applies it.
"""
from bisect import bisect_left
from copy import deepcopy
from dataclasses import dataclass

from project import Clip, Note, Project, PIANO_HIGH, PIANO_LOW, STEPS
from timeline import MAX_TICKS, compile_project, compile_region
from timing import Grid


@dataclass(frozen=True)
class PreparedLoop:
    project: Project
    start_tick: int
    end_tick: int
    suggested_bars: int
    note_count: int
    warnings: tuple


def _nearest(boundaries, tick):
    i = bisect_left(boundaries, tick)
    if i == 0:
        return 0
    if i == len(boundaries):
        return i-1
    # Match the existing recording grid's later-boundary tie rule.
    return i-1 if tick-boundaries[i-1] < boundaries[i]-tick else i


class FreeTake:
    """LiveMonitor take protocol with an explicit Stop instead of fixed bars."""
    polyphonic = True
    reject_overflow = True
    channels = (0, 1, 2)
    count_in = 0

    def __init__(self, project, instrument, max_ticks=MAX_TICKS):
        self.before = project.json_data()
        if instrument not in project.instruments:
            raise ValueError("Select a saved instrument")
        if type(max_ticks) is not int or not 1 <= max_ticks <= MAX_TICKS:
            raise ValueError("Invalid maximum capture duration")
        self.instrument = instrument
        self.ticks = max_ticks
        self.samples = []
        self.failure = None
        self.finished = False
        self.reached_limit = False
        self.overflows = 0

    @property
    def complete(self):
        return self.finished and self.failure is None

    def note_overflow(self):
        """The live monitor rejected an extra key instead of stealing a voice."""
        self.overflows += 1

    def capture(self, frame_index, active, underflow=False):
        if self.finished or self.failure:
            return
        if underflow:
            self.failure = "Audio underrun during free take; retry"
            return
        if frame_index != len(self.samples):
            self.failure = "Recording clock discontinuity"
            return
        if not isinstance(active, (tuple, list)) or len(active) != 3:
            self.failure = "Invalid three-voice frame observation"
            return
        normalized = []
        for sample in active:
            if sample is None:
                normalized.append(None)
                continue
            if (not isinstance(sample, (tuple, list)) or len(sample) != 3
                    or type(sample[0]) is not int or not PIANO_LOW <= sample[0] <= PIANO_HIGH
                    or type(sample[1]) is not int or not 0 <= sample[1] <= 15
                    or type(sample[2]) not in (int, bool) or sample[2] not in (0, 1)):
                self.failure = "Invalid live note observation"
                return
            normalized.append((sample[0], sample[1], bool(sample[2])))
        self.samples.append(tuple(normalized))
        if len(self.samples) >= self.ticks:
            self.reached_limit = True
            self.finish()

    def finish(self):
        """Called only after the audio worker stops, or by the worker at cap."""
        if not self.finished:
            self.samples = tuple(self.samples)
            self.finished = True

    def spans(self):
        """Per-voice (start tick, exclusive end, pitch, volume) sequences."""
        if not self.complete:
            raise ValueError(self.failure or "Stop recording before preparing the loop")
        lanes = [[], [], []]
        active = [None, None, None]
        starts = [0, 0, 0]
        for tick, samples in enumerate(self.samples + ((None, None, None),)):
            for ch, sample in enumerate(samples):
                key = sample[:2] if sample and sample[1] else None
                if key != active[ch] or (key is not None and sample[2]):
                    if active[ch] is not None:
                        lanes[ch].append((starts[ch], tick, *active[ch]))
                    starts[ch], active[ch] = tick, key
        if not any(lanes):
            raise ValueError("Empty take; existing project kept")
        return tuple(tuple(lane) for lane in lanes)

    def prepare(self, project, *, bpm=None, swing=None, quantum=1,
                start_tick=None, end_tick=None, bars=None, loop_start=0, loop_end=None):
        """Trim silence, quantize to one grid and suggest a whole-bar loop.

        BPM defaults to the current project's tempo: it is a user-adjustable
        reference, not a guessed beat. The raw sample range can be restored
        or narrowed on each preview. Extra trailing rests are allowed using
        a larger bar count. No note is silently dropped on grid collision.
        Applying a prepared project replaces the arrangement only by explicit
        UI action; the caller owns confirmation and one-step undo.
        """
        if project.json_data() != self.before:
            raise ValueError("Project changed during free take; record again")
        lanes = self.spans()
        first_sound = min(span[0] for lane in lanes for span in lane)
        last_sound = max(span[1] for lane in lanes for span in lane)
        start_tick = first_sound if start_tick is None else start_tick
        end_tick = last_sound if end_tick is None else end_tick
        if (type(start_tick) is not int or type(end_tick) is not int
                or not 0 <= start_tick < end_tick <= len(self.samples)):
            raise ValueError("Invalid raw take trim range")
        duration = end_tick-start_tick
        if type(quantum) is not int or quantum not in (1, 2, 4):
            raise ValueError("Quantize to sixteenth, eighth or quarter notes")
        bpm = project.bpm if bpm is None else bpm
        swing = project.swing if swing is None else swing
        grid = Grid(bpm, swing)
        bar_ticks = [grid.tick(b*STEPS) for b in range(129)]
        suggested = max(1, bisect_left(bar_ticks, duration))
        if suggested > 128:
            raise ValueError("Take exceeds 128 bars at this BPM; trim or choose a slower tempo")
        bars = suggested if bars is None else bars
        if type(bars) is not int or not suggested <= bars <= 128:
            raise ValueError(f"Use at least {suggested} bars for the selected take range")
        total_steps = bars*STEPS
        if grid.tick(total_steps) > MAX_TICKS:
            raise ValueError("Prepared loop is too long; trim or shorten the arrangement")
        boundaries = tuple(grid.tick(s) for s in range(0, total_steps+1, quantum))
        candidate = deepcopy(project)
        candidate.bpm, candidate.swing = bpm, swing
        candidate.bars = bars
        candidate.loop_start = loop_start
        candidate.loop_end = bars if loop_end is None else loop_end
        candidate.clips = []
        shortened = 0
        count = 0
        for ch, lane in enumerate(lanes):
            notes = []
            for start, end, pitch, volume in lane:
                start, end = max(start, start_tick), min(end, end_tick)
                if start >= end:
                    continue
                first = min(total_steps-quantum, quantum*_nearest(boundaries, start-start_tick))
                last = max(first+quantum, quantum*_nearest(boundaries, end-start_tick))
                if notes and first <= notes[-1].step:
                    raise ValueError(f"Two notes collapse on PSG {'ABC'[ch]}; choose a finer grid or faster BPM")
                if notes and notes[-1].step+notes[-1].length > first:
                    notes[-1].length = first-notes[-1].step
                    shortened += 1
                notes.append(Note(first, last-first, pitch, self.instrument, volume))
            if notes:
                candidate.clips.append(Clip(ch, 0, bars, f"Free piano {'ABC'[ch]}", notes))
                count += len(notes)
        if not count:
            raise ValueError("Selected trim range contains no notes")
        candidate.validate()
        compile_region(candidate, 0, bars)
        compile_project(candidate)
        warnings = []
        if self.overflows:
            warnings.append(f"{self.overflows} extra key(s) rejected: only three PSG voices")
        if self.reached_limit:
            warnings.append("Capture reached its maximum duration")
        if shortened:
            warnings.append(f"{shortened} quantized note tail(s) shortened")
        return PreparedLoop(candidate, start_tick, end_tick, suggested, count, tuple(warnings))
