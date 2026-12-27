"""Read-only, bounded isolated-note PCM analysis for PSG instrument fitting.

This is not a sample player or an instrument converter. It extracts timing and
level statistics at the PSG's 50 Hz clock, and a conservative pitch suggestion.
No source path, waveform or private recording bytes are stored in the result.
"""
import argparse
from array import array
from dataclasses import asdict, dataclass
import json
import io
import math
from pathlib import Path
import statistics
import struct
import sys
from typing import Optional, Tuple
import wave

from project import PIANO_LOW, PIANO_HIGH
from timing import RATE as TICK_HZ
from voice import MAX_CURVE_TICKS

MAX_SECONDS = 15
MAX_BYTES = 16 * 1024 * 1024
MIN_RATE, MAX_RATE = 8000, 96000
MIN_NOTE_TICKS = 3
MIN_PITCH_HZ, MAX_PITCH_HZ = 27.5, 2000.0


class WavAnalysisError(ValueError):
    """The input is not a supported, usable isolated-note recording."""


@dataclass(frozen=True)
class PCMRecording:
    sample_rate: int
    channels: int
    sample_width: int
    mono: array
    clipped_fraction: float
    warnings: Tuple[str, ...] = ()


@dataclass(frozen=True)
class FrameLevel:
    samples: int
    rms: float
    peak: float


@dataclass(frozen=True)
class PitchAnalysis:
    hz: Optional[float]
    periodicity: float
    confidence: float
    reliable: bool
    spread_cents: Optional[float]
    fundamental_ratio: float
    window_hz: Tuple[float, ...]
    windows_tested: int


@dataclass(frozen=True)
class NoteAnalysis:
    sample_rate: int
    channels: int
    sample_width: int
    source_samples: int
    onset_sample: int
    end_sample: int
    frames: Tuple[FrameLevel, ...]
    peak_rms: float
    clipped_fraction: float
    threshold_rms: float
    pitch: PitchAnalysis
    reference_midi: Optional[int]
    possible_multiple_notes: bool
    warnings: Tuple[str, ...]

    @property
    def duration_seconds(self):
        return (self.end_sample - self.onset_sample) / self.sample_rate



def _open_pcm(stream):
    """Use stdlib wave, with a bounded PCM-extensible fallback for Python 3.9."""
    try:
        return wave.open(stream, "rb")
    except wave.Error as original:
        # Python <3.12 rejects WAVE_FORMAT_EXTENSIBLE, even for integer PCM.
        # Only normalize a verified PCM subtype in a private memory buffer.
        stream.seek(0)
        raw = bytearray(stream.read(MAX_BYTES + 1))
        if len(raw) > MAX_BYTES or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
            raise original
        end = min(len(raw), 8 + int.from_bytes(raw[4:8], "little"))
        offset = 12
        while offset + 8 <= end:
            size = int.from_bytes(raw[offset + 4:offset + 8], "little")
            start = offset + 8
            if start + size > end:
                break
            if raw[offset:offset + 4] == b"fmt ":
                if size < 40 or raw[start:start + 2] != b"\xfe\xff":
                    break
                extension = int.from_bytes(raw[start + 16:start + 18], "little")
                valid_bits = int.from_bytes(raw[start + 18:start + 20], "little")
                bits = int.from_bytes(raw[start + 14:start + 16], "little")
                pcm_guid = bytes.fromhex("0100000000001000800000aa00389b71")
                if (extension < 22 or 18 + extension > size or valid_bits != bits
                        or bits not in (16, 24) or raw[start + 24:start + 40] != pcm_guid):
                    break
                raw[start:start + 2] = b"\x01\x00"
                return wave.open(io.BytesIO(raw), "rb")
            offset = start + size + (size & 1)
        raise original


def read_pcm(path):
    """Decode a local 16/24-bit integer PCM WAV to bounded, normalized mono."""
    path = Path(path)
    try:
        if path.stat().st_size > MAX_BYTES:
            raise WavAnalysisError("WAV exceeds the 16 MiB analysis limit.")
        with path.open("rb") as stream, _open_pcm(stream) as wav:
            channels, width, rate, count, compression, _ = wav.getparams()
            if compression != "NONE" or width not in (2, 3) or channels not in (1, 2):
                raise WavAnalysisError("Use mono or stereo 16/24-bit integer PCM WAV.")
            if not MIN_RATE <= rate <= MAX_RATE:
                raise WavAnalysisError("Sample rate must be 8–96 kHz.")
            if count > rate * MAX_SECONDS:
                raise WavAnalysisError("Use a recording of one note, at most 15 seconds.")
            if count < rate * MIN_NOTE_TICKS // TICK_HZ:
                raise WavAnalysisError("Recording is too short (minimum 60 ms).")
            raw = wav.readframes(count)
    except (OSError, EOFError, wave.Error, struct.error) as exc:
        raise WavAnalysisError("Cannot read integer PCM WAV: {}".format(exc)) from exc

    if len(raw) != count * channels * width:
        raise WavAnalysisError("Truncated WAV sample data.")
    if width == 2:
        integers = array("h")
        integers.frombytes(raw)
        if sys.byteorder != "little":
            integers.byteswap()
    else:
        integers = array("i", (int.from_bytes(raw[i:i + 3], "little", signed=True)
                               for i in range(0, len(raw), 3)))
    scale = 1 << (width * 8 - 1)
    clipped = sum(abs(value) >= scale - 1 for value in integers) / len(integers)
    warnings = []
    if channels == 1:
        mono = array("f", (value / scale for value in integers))
    else:
        left, right = integers[::2], integers[1::2]
        mono = array("f", ((a + b) / (2 * scale) for a, b in zip(left, right)))
        mono_power = sum(value * value for value in mono)
        left_power = sum(value * value for value in left) / (scale * scale)
        right_power = sum(value * value for value in right) / (scale * scale)
        # A phase-inverted stereo capture can cancel the note in a downmix.
        if mono_power < 0.12 * max(left_power, right_power):
            strongest = left if left_power >= right_power else right
            mono = array("f", (value / scale for value in strongest))
            warnings.append("Stereo downmix cancellation; analyzed the louder channel.")
    if clipped:
        warnings.append("Clipped or full-scale samples ({:.2%}); re-record more quietly if possible.".format(clipped))
    return PCMRecording(rate, channels, width, mono, clipped, tuple(warnings))


def frame_levels(samples, rate):
    """AC RMS and absolute peak over cumulative 20 ms boundaries.

    Fractional samples per tick (e.g. at 11025 Hz) are handled without drift.
    The final partial frame is reported using its actual sample count.
    """
    if type(rate) is not int or not MIN_RATE <= rate <= MAX_RATE:
        raise WavAnalysisError("Sample rate must be 8–96 kHz.")
    result = []
    start = 0
    tick = 1
    while start < len(samples):
        end = min(len(samples), tick * rate // TICK_HZ)
        values = samples[start:end]
        n = len(values)
        mean = sum(values) / n
        rms = math.sqrt(max(0.0, sum(v * v for v in values) / n - mean * mean))
        result.append(FrameLevel(n, rms, max(abs(v) for v in values)))
        start = end
        tick += 1
    return tuple(result)


def _cents_between(a, b):
    return 1200 * math.log2(a / b)


def _harmonic_strength(values, rate, frequency):
    """Relative fundamental magnitude; a weak one may indicate octave/chord ambiguity."""
    n = len(values)
    window = [v * (0.5 - 0.5 * math.cos(2 * math.pi * i / max(1, n - 1)))
              for i, v in enumerate(values)]

    def amplitude(hz):
        coeff = 2 * math.cos(2 * math.pi * hz / rate)
        a = b = 0.0
        for value in window:
            a, b = value + coeff * a - b, a
        return math.sqrt(max(0.0, a * a + b * b - coeff * a * b))

    strengths = [amplitude(frequency * harmonic) for harmonic in range(1, 17)
                 if frequency * harmonic < rate * 0.48]
    return strengths[0] / max(strengths) if strengths and max(strengths) else 0.0


def _pitch_window(samples, rate):
    """Normalized autocorrelation on a bounded, box-filtered window."""
    stride = max(1, rate // 10000)
    rate = rate / stride
    n = len(samples) // stride
    if n < rate * 0.05:
        return None
    values = [sum(samples[i:i + stride]) / stride for i in range(0, n * stride, stride)]
    mean = sum(values) / n
    values = [v - mean for v in values]
    energies = [0.0]
    for v in values:
        energies.append(energies[-1] + v * v)
    if energies[-1] < n * 1e-10:
        return None

    # Compare overlapping samples, normalizing the two energies independently.
    low = max(2, int(rate / MAX_PITCH_HZ))
    high = min(math.ceil(rate / MIN_PITCH_HZ), n // 3)
    if high <= low:
        return None
    corr = {}
    for lag in range(low - 1, high + 2):
        denominator = math.sqrt(energies[n - lag] * (energies[n] - energies[lag]))
        if not denominator:
            corr[lag] = 0.0
            continue
        corr[lag] = max(-1.0, min(1.0, sum(a * b for a, b in
                                          zip(values[:-lag], values[lag:])) / denominator))
    peaks = [lag for lag in range(low, high + 1)
             if corr[lag] >= corr[lag - 1] and corr[lag] > corr[lag + 1]]
    if not peaks:
        return None
    strongest = max(corr[lag] for lag in peaks)
    if strongest < 0.65:
        return None
    # Prefer the first peak close to the global maximum rather than a later
    # harmonic repetition. A weak fundamental is flagged below, not guessed away.
    lag = next(p for p in peaks if corr[p] >= max(0.65, strongest - 0.065))
    previous, current, following = corr[lag - 1], corr[lag], corr[lag + 1]
    curvature = previous - 2 * current + following
    shift = max(-0.5, min(0.5, 0.5 * (previous - following) / curvature)) if curvature else 0.0
    hz = rate / (lag + shift)
    return hz, current, _harmonic_strength(values, rate, hz)


def _estimate_pitch(recording, levels, start_tick, end_tick, peak):
    """Sample several energetic windows; inconsistent or ambiguous pitches are not trusted."""
    rate, samples = recording.sample_rate, recording.mono
    active = [tick for tick in range(start_tick, end_tick)
              if levels[tick].rms >= peak * 0.075]
    if not active:
        return PitchAnalysis(None, 0.0, 0.0, False, None, 0.0, (), 0)
    # 240 ms covers >6 periods at A0. For a short note use the available
    # duration; fewer independent windows means lower confidence.
    first, last = active[0] * rate // TICK_HZ, min(len(samples), (active[-1] + 1) * rate // TICK_HZ)
    length = min(rate * 24 // 100, last - first)
    if length <= 0:
        return PitchAnalysis(None, 0.0, 0.0, False, None, 0.0, (), 0)
    span = last - first - length
    count = min(5, 1 + span // max(1, length // 2))
    offsets = [first + (span * i // (count - 1) if count > 1 else span // 2)
               for i in range(count)]
    estimates = [value for offset in offsets
                 for value in [_pitch_window(samples[offset:offset + length], rate)]
                 if value is not None]
    if not estimates:
        return PitchAnalysis(None, 0.0, 0.0, False, None, 0.0, (), count)
    hz = statistics.median(v[0] for v in estimates)
    periodicity = statistics.median(v[1] for v in estimates)
    strength = statistics.median(v[2] for v in estimates)
    spread = _cents_between(max(v[0] for v in estimates), min(v[0] for v in estimates))
    confidence = periodicity * len(estimates) / count
    if strength < 0.12 or spread > 65:
        confidence *= 0.5
    if count == 1:
        confidence = min(confidence, 0.72)
    reliable = (confidence >= 0.75 and periodicity >= 0.78 and spread <= 65 and
                strength >= 0.12 and len(estimates) >= 2)
    return PitchAnalysis(hz, periodicity, confidence, reliable, spread, strength,
                         tuple(v[0] for v in estimates), count)


def analyze_pcm(recording, midi_note=None):
    """Analyze the audible span; a supplied MIDI reference never changes the estimate."""
    if midi_note is not None and (type(midi_note) is not int or not PIANO_LOW <= midi_note <= PIANO_HIGH):
        raise WavAnalysisError("Reference MIDI note must be an integer from 21 to 108 (A0–C8).")
    if len(recording.mono) > recording.sample_rate * MAX_SECONDS:
        raise WavAnalysisError("Use a recording of one note, at most 15 seconds.")
    levels = frame_levels(recording.mono, recording.sample_rate)
    if not levels:
        raise WavAnalysisError("Empty PCM recording.")
    peak = max(frame.rms for frame in levels)
    if peak < 0.0005:
        raise WavAnalysisError("Recording is silent or too quiet for reliable analysis.")
    # Use quietest frames only when they genuinely look like a noise floor.
    floor = sorted(frame.rms for frame in levels)[len(levels) // 10]
    threshold = max(0.0003, peak * 0.012)
    if floor < peak * 0.05:
        threshold = max(threshold, min(floor * 4, peak * 0.08))
    active = [i for i, frame in enumerate(levels) if frame.rms >= threshold]
    if not active or active[-1] - active[0] + 1 < MIN_NOTE_TICKS:
        raise WavAnalysisError("Audible note is too short (minimum three 20 ms frames).")
    start, end = active[0], active[-1] + 1
    rate = recording.sample_rate
    onset, finish = start * rate // TICK_HZ, min(len(recording.mono), end * rate // TICK_HZ)
    warnings = list(recording.warnings)
    if peak < 0.01:
        warnings.append("Quiet recording; background noise may affect the envelope.")
    separated = any(b - a >= 4 for a, b in zip(active, active[1:]))
    if separated:
        warnings.append("Separated audible regions; recording may contain multiple notes.")
    if end - start > MAX_CURVE_TICKS:
        warnings.append("Audible span exceeds the {}-tick ({:.2f} s) PSG curve; fitting must shorten it.".format(
            MAX_CURVE_TICKS, MAX_CURVE_TICKS / TICK_HZ))
    pitch = _estimate_pitch(recording, levels, start, end, peak)
    if not pitch.reliable:
        warnings.append("Pitch is uncertain; possible noise, multiple notes, weak fundamental or short sample. Set the reference note manually.")
    changing_pitch = pitch.spread_cents is not None and pitch.spread_cents > 65
    weak_fundamental = pitch.hz is not None and pitch.fundamental_ratio < 0.12
    if changing_pitch:
        warnings.append("Pitch changes between windows; recording may contain multiple notes.")
    if weak_fundamental:
        warnings.append("Weak fundamental; a chord or octave ambiguity is possible.")
    if midi_note is None and pitch.reliable and not separated:
        candidate = round(69 + 12 * math.log2(pitch.hz / 440))
        midi_note = candidate if PIANO_LOW <= candidate <= PIANO_HIGH else None
    elif midi_note is not None and pitch.reliable:
        expected = 440 * 2 ** ((midi_note - 69) / 12)
        if abs(_cents_between(pitch.hz, expected)) > 75:
            warnings.append("Estimated pitch differs from the selected reference note.")
    return NoteAnalysis(rate, recording.channels, recording.sample_width, len(recording.mono),
                        onset, finish, levels[start:end], peak, recording.clipped_fraction,
                        threshold, pitch, midi_note, bool(separated or changing_pitch or weak_fundamental),
                        tuple(warnings))


def analyze_wav(path, midi_note=None):
    return analyze_pcm(read_pcm(path), midi_note)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path, help="Local isolated-note PCM WAV")
    parser.add_argument("--midi", type=int, help="Known reference note, e.g. C4 = 60")
    args = parser.parse_args(argv)
    try:
        analysis = analyze_wav(args.wav, args.midi)
    except WavAnalysisError as exc:
        parser.exit(2, "WAV analysis: {}\n".format(exc))
    result = asdict(analysis)
    result["duration_seconds"] = analysis.duration_seconds
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
