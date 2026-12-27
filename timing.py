"""One exact 50 Hz musical grid for compile, preview, recording and display."""
from bisect import bisect_right
from fractions import Fraction
import re

RATE = 50
STEPS = 16
DECIMAL = re.compile(r"[0-9]{1,3}(?:\.[0-9]{1,2})?")

def decimal_value(value, low, high, label):
    """JSON numbers only, with at most two decimal places. Reject NaN/bool."""
    if type(value) not in (int,float) or not DECIMAL.fullmatch(str(value)) or not low<=value<=high:
        raise ValueError(f"{label}: expected {low}–{high}, up to two decimals")
    return Fraction(str(value))

def parse_decimal(text,low,high,label):
    text=text.strip()
    if not DECIMAL.fullmatch(text):
        raise ValueError(f"{label}: expected {low}–{high}, up to two decimals")
    n=Fraction(text)
    if not low<=n<=high:
        raise ValueError(f"{label}: expected {low}–{high}")
    # JSON representation preserves the decimal exactly on round trip.
    return int(n) if n.denominator==1 else float(n)

class Grid:
    """Absolute cumulative boundaries, with sixteenth swing within each pair.

    Even steps are straight; odd steps fall at swing percent of their pair.
    Rounding is to the nearest 20 ms tick, ties to even as in legacy Studio.
    """
    def __init__(self,bpm,swing=50):
        tempo=decimal_value(bpm,30,240,"BPM")
        percent=decimal_value(swing,50,75,"Swing %")
        self.step_duration=Fraction(60*RATE,4)/tempo
        self.odd_delay=2*percent/100

    def tick(self,step):
        return round((step-step%2+(self.odd_delay if step%2 else 0))*self.step_duration)

    def boundaries(self,steps):
        return tuple(self.tick(s) for s in range(steps+1))

def step_tick(step,bpm,swing=50):
    """Compatibility helper for a single absolute grid boundary."""
    return Grid(bpm,swing).tick(step)

def step_position(tick,boundaries):
    """Map real frame time to the equally spaced musical ruler, including swing."""
    if not boundaries:
        return 0
    i=bisect_right(boundaries,tick)-1
    if i<0:
        return 0
    if i>=len(boundaries)-1:
        return len(boundaries)-1
    return i+(tick-boundaries[i])/(boundaries[i+1]-boundaries[i])
