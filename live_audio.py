"""One real, continuously running AY chip for live monitoring.

No Tk calls from the audio worker. The same voice compiler and native
sample renderer are used for arrangement playback and instrument audition.
"""
from collections import OrderedDict, deque
from copy import deepcopy
from contextlib import contextmanager
import logging
import os
import subprocess
from threading import Event, Lock, Thread
from time import monotonic_ns
from project import PRESETS, STEPS, validate_instrument, PIANO_LOW, PIANO_HIGH
from timeline import compile_region, native_path
from voice import apply_voice, velocity_volume
from poly_voice import PolyVoice
from audio import SAMPLE_RATE, SAMPLES_PER_TICK

LOG = logging.getLogger("psg_studio.midi")
PCM_BYTES = SAMPLES_PER_TICK * 2


class LiveVoice:
    """Last-note priority, deterministic release and sustain, one voice only.

    The note-on stores the current draft instrumental settings so changes
    are audible from the next key. The remaining held note retriggers.
    """
    def __init__(self):
        self.channel = 0
        self.instrument = dict(PRESETS["Tone"])
        self.limit = 15
        self.held = OrderedDict()
        self.sustained = set()
        self.pedal = False
        self.age = 0

    def configure(self, channel, instrument, limit):
        if channel not in range(3) or type(limit) is not int or not 0 <= limit <= 15:
            raise ValueError("Select PSG channel A/B/C and volume 0–15")
        inst = validate_instrument(instrument)
        if channel != self.channel:
            self.clear()
        self.channel, self.instrument, self.limit = channel, inst, limit

    def note_on(self, pitch, velocity):
        if not PIANO_LOW <= pitch <= PIANO_HIGH:
            return False
        if velocity == 0:
            self.note_off(pitch)
            return True
        vol = velocity_volume(velocity, self.limit)
        self.held.pop(pitch, None)
        self.sustained.discard(pitch)
        self.held[pitch] = (vol, deepcopy(self.instrument))
        self.age = 0
        return True

    def _active(self):
        return next(reversed(self.held), None)

    def note_off(self, pitch):
        if pitch not in self.held:
            return
        if self.pedal:
            self.sustained.add(pitch)
            return
        previous = self._active()
        self.held.pop(pitch)
        self.sustained.discard(pitch)
        if previous != self._active():
            self.age = 0

    def sustain(self, on):
        self.pedal = bool(on)
        if not on:
            previous = self._active()
            for pitch in self.sustained:
                self.held.pop(pitch, None)
            self.sustained.clear()
            if previous != self._active():
                self.age = 0

    def clear(self):
        self.held.clear()
        self.sustained.clear()
        self.pedal = False
        self.age = 0

    def capture_state(self,reset=False):
        pitch=self._active()
        if pitch is None:
            return None
        if reset:self.age=0
        return pitch,self.held[pitch][0],self.age==0

    def frame(self):
        r = [0]*14
        r[7] = 63
        pitch = self._active()
        if pitch is not None:
            vol, inst = self.held[pitch]
            r[6] = apply_voice(r, self.channel, pitch, vol, inst, self.age) or 0
            self.age += 1
        return 0, tuple(r)


class LiveBacking:
    """Immutable editable-project loop with the live PSG channel reserved.

    Mix registers, not PCM. Backing voices keep their tone, mixer and volume
    data. On incompatible shared noise requests, backing has priority:
    suppress live noise only, or mute a noise-only live voice for that tick.
    """
    def __init__(self, project, channel, first_bar, end_bar):
        if channel not in range(3):
            raise ValueError("Select PSG channel A/B/C")
        self.channel = channel
        self.first_bar = first_bar
        self.end_bar = end_bar
        self.bpm = project.bpm
        self.grid = project.grid()
        self.start_tick = self.grid[first_bar*STEPS]
        self.timeline = compile_region(project, first_bar, end_bar, exclude=(channel,))
        self.frames = tuple(self.timeline.frames)

    @property
    def ticks(self):
        return len(self.frames)

    def mix(self, live_frame, tick):
        trigger, base = self.frames[tick % self.ticks]
        _, live = live_frame
        ch = self.channel
        r = list(base)
        r[2*ch:2*ch+2] = live[2*ch:2*ch+2]
        r[8+ch] = live[8+ch]
        mask = (1<<ch) | (1<<(ch+3))
        r[7] = (base[7] & ~mask) | (live[7] & mask)
        live_noise = live[8+ch] and not (live[7] & (1<<(ch+3)))
        backing_noise = any(base[8+c] and not (base[7] & (1<<(c+3)))
                            for c in range(3) if c != ch)
        conflict = bool(live_noise and backing_noise and live[6] != base[6])
        if conflict:
            r[7] |= 1<<(ch+3)
            if r[7] & (1<<ch):
                r[8+ch] = 0
        elif live_noise:
            r[6] = live[6]
        return (trigger, tuple(r)), conflict


class NativeChip:
    """Persistent binary stdin/stdout stream; no per-note process spawn."""
    def __init__(self, path=None):
        self.proc = subprocess.Popen([str(path or native_path()), "stream"],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def render(self, frame):
        trigger, regs = frame
        self.proc.stdin.write(bytes([*regs[:13], regs[13] if trigger else 255]))
        self.proc.stdin.flush()
        pcm = self.proc.stdout.read(PCM_BYTES)
        if len(pcm) != PCM_BYTES:
            raise RuntimeError("Native live renderer stopped; rebuild/update the helper")
        return pcm

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=1)
        except (BrokenPipeError, OSError, subprocess.TimeoutExpired):
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait(timeout=1)
        finally:
            self.proc.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


@contextmanager
def audio_output():
    try:
        import sounddevice as sd
    except ImportError as exc:
        raise RuntimeError("Install requirements.txt for PC playback") from exc
    # Optional device trial: let PortAudio choose its own blocking-stream
    # granularity. We still render/write exactly one 20 ms PSG frame.
    # Fixed granularity remains the tested default; host behavior varies.
    blocksize = 0 if os.environ.get("PSG_STUDIO_AUDIO_HOST_BLOCK") == "1" else SAMPLES_PER_TICK
    with sd.RawOutputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16",
                            latency="low", blocksize=blocksize) as stream:
        LOG.info("Live audio open: device=%s rate=%s latency_s=%s host_block=%d requested_block=%d write_samples=%d",
                 getattr(stream,"device","default"),stream.samplerate,stream.latency,
                 getattr(stream,"blocksize",blocksize),blocksize,SAMPLES_PER_TICK)
        yield stream.write


class LiveMonitor:
    """Worker owns the chip and blocking audio stream; Tk submits only state.

    One 20 ms register frame per audio write. No queue of prerendered notes.
    Optional immutable backing provides the other two physical channels.
    """
    def __init__(self, chip_factory=NativeChip, output_factory=audio_output):
        self.voice = LiveVoice()
        self.voices = 1
        self.lock = Lock()
        self.halt = Event()
        self.worker = None
        self.error = None
        self.running = False
        self.chip_factory = chip_factory
        self.output_factory = output_factory
        self.underflows = 0
        self.frames = 0
        self.backing = None
        self.conflicts = 0
        self.conflict = False
        self.take = None
        self._onset_times = {}  # Pending measured MIDI note-ons; bounded by keyboard pitches.
        self._onset_samples = deque(maxlen=256)  # Worker -> UI, never file I/O in audio thread.

    def configure(self, channel, instrument, limit, voices=1):
        with self.lock:
            if voices not in (1,2,3):
                raise ValueError("Select one, two or three voices")
            if self.running and voices!=self.voices:
                raise ValueError("Stop monitor before changing voice count")
            if self.running and self.backing is not None and channel != self.backing.channel:
                raise ValueError("Stop monitor before changing the backing channel")
            if voices!=self.voices:
                candidate=LiveVoice() if voices==1 else PolyVoice(voices)
                candidate.configure(channel,instrument,limit)
                self.voice.clear()
                self.voice=candidate
                self.voices=voices
            else:
                self.voice.configure(channel, instrument, limit)

    def note_on(self, pitch, velocity, received_ns=None):
        with self.lock:
            # Free recording preserves the three sounding keys instead of
            # silently stealing an older note. Legacy audition/takes retain
            # their established allocator and last-note priority behavior.
            if (self.running and getattr(self.take, "reject_overflow", False)
                    and velocity and PIANO_LOW <= pitch <= PIANO_HIGH
                    and pitch not in self.voice.held and len(self.voice.held) >= self.voices):
                self.take.note_overflow()
                return False
            accepted = self.voice.note_on(pitch, velocity)
            if accepted and velocity:
                self._onset_times.pop(pitch, None)
                if received_ns is not None:
                    self._onset_times[pitch] = (received_ns, monotonic_ns())
            return accepted

    def note_off(self, pitch):
        with self.lock:
            self.voice.note_off(pitch)

    def sustain(self, on):
        with self.lock:
            self.voice.sustain(on)

    def panic(self):
        with self.lock:
            self.voice.clear()
            self._onset_times.clear()

    def start(self, backing=None, take=None):
        if self.worker and self.worker.is_alive():
            return
        if backing is not None and (self.voices!=1 or backing.channel!=self.voice.channel):
            raise ValueError("Backing requires one selected live channel")
        if take is not None:
            if getattr(take,"polyphonic",False):
                if backing is not None or take.channels!=tuple(range(self.voices)) or self.voices==1:
                    raise ValueError("Polyphonic take needs matching solo voices")
            elif self.voices!=1 or backing is None or take.channel!=backing.channel or take.ticks!=backing.ticks:
                raise ValueError("Take needs its matching clip backing")
        self.panic()
        self.take = take
        self.backing = backing
        self.error = None
        self.underflows = self.frames = self.conflicts = 0
        self.conflict = False
        self.halt.clear()
        self.running = True
        self.worker = Thread(target=self._run, name="PSG-live-audio", daemon=True)
        self.worker.start()

    def _run(self):
        try:
            with self.chip_factory() as chip, self.output_factory() as write:
                while not self.halt.is_set():
                    with self.lock:
                        active = None
                        if self.take is not None:
                            active=self.voice.capture_state(reset=self.frames==self.take.count_in)
                        # Snapshot only when note timing is pending (or recording).
                        # capture_state without reset does not alter the voice.
                        samples = self.voice.capture_state() if self._onset_times else None
                        frame = self.voice.frame()
                        conflict = getattr(self.voice,"noise_conflict",False)
                        if self.backing is not None:
                            frame, conflict = self.backing.mix(frame, self.frames)
                        onsets = []
                        if self._onset_times:
                            sampled_ns = monotonic_ns()
                            state = samples if self.voices > 1 else (
                                samples if ch == self.voice.channel else None for ch in range(3))
                            for ch, sample in enumerate(state):
                                # A zero-volume attack, stolen voice or conflicting
                                # noise-only note isn't counted as an audible frame.
                                if sample and sample[0] in self._onset_times and frame[1][8+ch]:
                                    received, submitted = self._onset_times.pop(sample[0])
                                    onsets.append((sample[0], received, submitted, sampled_ns))
                            for pitch in list(self._onset_times):
                                if pitch not in self.voice.held:
                                    del self._onset_times[pitch]
                    pcm = chip.render(frame)
                    write_ns = monotonic_ns() if onsets else None
                    underflow = write(pcm)
                    returned_ns = monotonic_ns() if onsets else None
                    with self.lock:
                        for pitch, received, submitted, sampled in onsets:
                            self._onset_samples.append((pitch, received, submitted, sampled,
                                                        write_ns, returned_ns, bool(underflow)))
                        self.underflows += bool(underflow)
                        if self.take is not None:
                            if getattr(self.take,"polyphonic",False) and conflict:
                                self.take.failure="Shared noise conflict during polyphonic take; retry"
                            self.take.capture(self.frames,active,underflow)
                        self.frames += 1
                        self.conflict = conflict
                        self.conflicts += conflict
                        if self.take is not None and (self.take.failure or self.take.complete):
                            break
        except Exception as exc:
            self.error = str(exc)
            if self.take is not None:
                self.take.failure = self.error
            LOG.exception("Live audio failed")
        finally:
            self.panic()
            self.running = False

    def log_onset_timings(self):
        """Drain diagnostic timing samples on the owning/UI thread."""
        with self.lock:
            samples = tuple(self._onset_samples)
            self._onset_samples.clear()
        for pitch, received, submitted, sampled, write_ns, returned_ns, underflow in samples:
            LOG.info("MIDI onset pitch=%d queue_ms=%.2f frame_wait_ms=%.2f render_ms=%.2f "
                     "receive_to_write_ms=%.2f write_call_ms=%.2f underflow=%s (not speaker latency)",
                     pitch,(submitted-received)/1e6,(sampled-submitted)/1e6,
                     (write_ns-sampled)/1e6,(write_ns-received)/1e6,
                     (returned_ns-write_ns)/1e6,underflow)
        return len(samples)

    def sounding_count(self):
        with self.lock:
            return len(self.voice.held) if self.voices>1 else int(bool(self.voice.held))

    def poly_pitches(self):
        with self.lock:
            if self.voices==1:
                return ()
            state=self.voice.capture_state()
            return tuple(sample[0] if sample else None for sample in state[:self.voices])

    def playback_state(self):
        """Completed audio writes, current conflict, cumulative conflict ticks."""
        with self.lock:
            return self.frames, self.conflict, self.conflicts

    def stop(self):
        self.halt.set()
        self.panic()
        if self.worker:
            self.worker.join(timeout=1)
        if self.worker and self.worker.is_alive():
            raise RuntimeError("Audio output did not stop; close Studio before restarting")
        self.worker = None
        self.running = False
        self.log_onset_timings()
