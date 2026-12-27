"""One real, continuously running AY chip for live monitoring.

No Tk calls from the audio worker. The same voice compiler and native
sample renderer are used for arrangement playback and instrument audition.
"""
from collections import OrderedDict
from copy import deepcopy
from contextlib import contextmanager
import logging
import subprocess
from threading import Event, Lock, Thread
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
    with sd.RawOutputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16",
                            latency="low", blocksize=SAMPLES_PER_TICK) as stream:
        LOG.info("Live audio open: device=%s rate=%s latency=%s block=%d",
                 getattr(stream,"device","default"),stream.samplerate,stream.latency,SAMPLES_PER_TICK)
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

    def note_on(self, pitch, velocity):
        with self.lock:
            return self.voice.note_on(pitch, velocity)

    def note_off(self, pitch):
        with self.lock:
            self.voice.note_off(pitch)

    def sustain(self, on):
        with self.lock:
            self.voice.sustain(on)

    def panic(self):
        with self.lock:
            self.voice.clear()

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
                        frame = self.voice.frame()
                        conflict = getattr(self.voice,"noise_conflict",False)
                        if self.backing is not None:
                            frame, conflict = self.backing.mix(frame, self.frames)
                    pcm = chip.render(frame)
                    underflow = write(pcm)
                    with self.lock:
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
