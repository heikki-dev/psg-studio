"""Pure per-tick AY voice compiler, shared by every editable playback path.

Curves are sampled once per 20 ms while a note is held. They do not create
extra hardware voices or use the chip-wide hardware envelope. The caller
owns note age and shared-noise arbitration, as before.
"""
CLOCK = 1789773
MAX_CURVE_TICKS = 256
PERIOD_MAX = 4095


def velocity_volume(velocity, limit):
    if not 0 <= velocity <= 127 or not 0 <= limit <= 15:
        raise ValueError("Invalid velocity or PSG volume")
    return min(limit, max(1 if velocity and limit else 0, (velocity * limit + 63) // 127))


def period(pitch):
    return min(PERIOD_MAX, max(1, round(CLOCK / (16 * 440 * 2 ** ((pitch - 69) / 12)))))


def curve_value(instrument, key, age):
    """Sample an optional curve, holding its last point unless it loops."""
    values = instrument.get(key + "_curve")
    if values is None:
        return None
    if age < len(values):
        return values[age]
    loop = instrument.get(key + "_loop_start")
    if loop is None:
        return values[-1]
    return values[loop + (age - loop) % (len(values) - loop)]


def voice_volume(volume, instrument, age):
    level = curve_value(instrument, "volume", age)
    if level is not None:
        # A value of 15 preserves note volume; 0 is silent. Round to
        # nearest integer using the same volume for live and offline notes.
        return (volume * level + 7) // 15
    # Keep the original presets and all curve-free projects bit-identical.
    return max(min(volume, instrument["sustain"]), volume - instrument["decay"] * age)


def voice_period(pitch, instrument, age):
    offset = curve_value(instrument, "period", age)
    return min(PERIOD_MAX, max(1, period(pitch) + instrument.get("period_offset",0) + (offset if offset is not None else 0)))


def apply_voice(regs, channel, pitch, volume, instrument, age):
    """Apply one validated software-envelope voice; return its noise request.

    Start with muted channel registers. A silent tick claims neither tone
    nor shared noise, including gaps in repeating volume curves.
    """
    vol = voice_volume(volume, instrument, age)
    if vol <= 0:
        return None
    regs[8 + channel] = vol
    if instrument["tone"]:
        p = voice_period(pitch, instrument, age)
        regs[2 * channel] = p & 255
        regs[2 * channel + 1] = p >> 8
        regs[7] &= ~(1 << channel)
    if instrument["noise"]:
        regs[7] &= ~(1 << (channel + 3))
        return instrument["noise_period"]
    return None
