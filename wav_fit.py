"""Fit isolated-note analysis to one editable AY volume curve.

No audio samples are saved in the instrument, and no new playback path is
introduced. The fit is relative amplitude, not timbre reconstruction.
"""
import argparse
from array import array
from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
import sys
from typing import Optional, Tuple

from instrument_library import Preset, save_preset
from note_editor import audition_instrument
from timing import RATE
from voice import CLOCK, MAX_CURVE_TICKS, period
from wav_analysis import WavAnalysisError, analyze_wav, frame_levels

# One entry per software volume register value, matching the bundled AY
# (not YM) DAC table in vendor/ayumi/ayumi.c. Relative AC RMS of a steady
# square wave is proportional to its DAC amplitude, not to the integer level.
AY_LEVELS = (
    0.0, 0.00999465934234, 0.0144502937362, 0.0210574502174,
    0.0307011520562, 0.0455481803616, 0.0644998855573,
    0.107362478065, 0.126588845655, 0.20498970016, 0.292210269322,
    0.372838941024, 0.492530708782, 0.635324635691,
    0.805584802014, 1.0,
)
TAIL_MODES = ("auto", "silence", "hold")


class WavFitError(ValueError):
    """The recording is unsuitable for a single playable-note fit."""


@dataclass(frozen=True)
class FitMetrics:
    source_seconds: float
    source_ticks: int
    compared_ticks: int
    curve_ticks: int
    cropped_ticks: int
    tail_volume: int
    envelope_mae: float
    source_hz: Optional[float]
    psg_hz: float
    pitch_error_cents: Optional[float]


@dataclass(frozen=True)
class InstrumentFit:
    preset: Preset
    metrics: FitMetrics
    # Equal-length normalized envelope points, excluding added tail silence.
    source_levels: Tuple[float, ...]
    fitted_levels: Tuple[float, ...]
    warnings: Tuple[str, ...]

    @property
    def preview_ticks(self):
        return min(300, self.metrics.curve_ticks + 10)

    def timeline(self, channel=0):
        return audition_instrument(self.preset.instrument, channel,
                                   self.preset.pitch, 15, self.preview_ticks)


def _mean_error(a, b):
    if not a or len(a) != len(b):
        raise WavFitError("Envelope comparison requires equal nonempty spans.")
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def _nearest_level(value):
    return min(range(len(AY_LEVELS)), key=lambda level: abs(AY_LEVELS[level] - value))


def fit_note(analysis, name="WAV: Suggested instrument", tail="auto", smooth=True):
    """Fit at 50 Hz; cap at 256 points without rescaling time.

    A confirmed/manual reference may rescue uncertain pitch, but suspected
    multiple notes require a cleaner recording. The nominal MIDI tuning is
    retained on *all* keys rather than copying an additive period offset that
    would have a different cents effect at another pitch.
    """
    if analysis.possible_multiple_notes:
        raise WavFitError("Possible multiple notes. Record one clean isolated note.")
    if analysis.reference_midi is None:
        raise WavFitError("Pitch uncertain. Set a reference MIDI note and analyze again.")
    if tail not in TAIL_MODES:
        raise WavFitError("Tail must be auto, silence or hold.")
    retained = analysis.frames[:MAX_CURVE_TICKS]
    levels = tuple(frame.rms for frame in retained)
    peak = max(levels, default=0.0)
    if peak <= 0 or not math.isfinite(peak):
        raise WavFitError("No usable amplitude in the first 256 frames.")
    source = tuple(value / peak for value in levels)
    # A gentle three-point filter reduces frame-to-frame beating while
    # preserving the attack (first three points) and the peak and last point.
    shape = list(source)
    if smooth:
        for i in range(3, len(shape) - 1):
            if source[i] < 1:
                shape[i] = (source[i-1] + 2 * source[i] + source[i+1]) / 4
    curve = [_nearest_level(value) for value in shape]
    cropped = len(analysis.frames) - len(retained)
    messages = list(analysis.warnings)
    if cropped:
        messages.append("Curve keeps the first 256 ticks (5.12 s); later audio is not fitted.")
    # A finite note with observed quiet after its end or a near-silent final
    # level can end at zero naturally. A loud recording cutoff or crop must
    # not be mistaken for a release; retain its last level while a key is held.
    ended = (not cropped and
             (analysis.source_samples - analysis.end_sample >= analysis.sample_rate // RATE
              or source[-1] <= 0.025))
    silence = tail == "silence" or (tail == "auto" and ended)
    if silence and curve[-1] != 0:
        if len(curve) < MAX_CURVE_TICKS:
            curve.append(0)
        else:
            curve[-1] = 0
            messages.append("Last curve tick set to zero to fit the selected silent tail.")
    if not silence and curve[-1] > 0:
        messages.append("Final level holds while a key is held; key release still stops the voice.")
    if not analysis.pitch.reliable:
        messages.append("Fitting loudness only at the selected pitch; source pitch is uncertain.")
    messages.append("Approximation of relative loudness only: square-wave tone, no sampled harmonics or inferred noise.")
    source_pitch = analysis.pitch.hz if analysis.pitch.reliable else None
    target_pitch = CLOCK / (16 * period(analysis.reference_midi))
    cents = 1200 * math.log2(target_pitch / source_pitch) if source_pitch else None
    fitted = tuple(AY_LEVELS[level] for level in curve[:len(source)])
    preset = Preset(name, dict(tone=True, noise=False, noise_period=1, decay=0,
                               sustain=0, volume_curve=curve,
                               preview_pitch=analysis.reference_midi,
                               provenance="Local isolated-note WAV: relative AY loudness approximation; "
                                          "nominal MIDI tuning, no source audio.")).validated()
    metrics = FitMetrics(analysis.duration_seconds, len(analysis.frames), len(source),
                         len(curve), cropped, curve[-1], _mean_error(source, fitted),
                         source_pitch, target_pitch, cents)
    return InstrumentFit(preset, metrics, source, fitted, tuple(messages))


def compare_rendered(fit, pcm):
    """Measure native-rendered normalized AC RMS over the same source span.

    Input is the ordinary PSG preview's signed little-endian PCM16 mono
    at 44.1 kHz, not the source WAV. Extra audition/tail silence is ignored.
    Returns (normalized envelope, mean absolute error). This is not a
    waveform, spectral or perceived-sound similarity score.
    """
    from audio import SAMPLE_RATE
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    count = fit.metrics.compared_ticks * SAMPLE_RATE // RATE
    if len(samples) < count:
        raise WavFitError("PSG render is shorter than the compared span.")
    frames = frame_levels(samples[:count], SAMPLE_RATE)
    peak = max(frame.rms for frame in frames)
    if peak <= 0:
        raise WavFitError("PSG render is silent.")
    rms = tuple(frame.rms / peak for frame in frames)
    return rms, _mean_error(fit.source_levels, rms)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path, help="Local isolated-note PCM WAV")
    parser.add_argument("--midi", type=int, help="Known reference note, e.g. C4 = 60")
    parser.add_argument("--name", default="WAV: Suggested instrument")
    parser.add_argument("--tail", choices=TAIL_MODES, default="auto")
    parser.add_argument("--no-smooth", action="store_true")
    parser.add_argument("--output", type=Path, help="New .psginst.json file (never overwritten)")
    parser.add_argument("--compare", action="store_true", help="Also measure the native PSG preview")
    args = parser.parse_args(argv)
    try:
        fit = fit_note(analyze_wav(args.wav, args.midi), args.name, args.tail,
                       not args.no_smooth)
        report = {"preset": fit.preset.data(), "metrics": asdict(fit.metrics),
                  "warnings": fit.warnings}
        if args.compare:
            from audio import render
            _, error = compare_rendered(fit, render(fit.timeline(), 1))
            report["native_envelope_mae"] = error
        if args.output:
            save_preset(args.output, fit.preset)
    except (WavAnalysisError, ValueError, OSError, RuntimeError) as exc:
        parser.exit(2, "WAV fit: {}\n".format(exc))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
