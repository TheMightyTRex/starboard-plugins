"""The seeded random numbers and slot arithmetic a schedule is built from (moved out of the TV plug-in's schedule.py,
DASH-872, so Radio's clock gives the same answers). Nothing here reads the time or stores anything: the same inputs
give the same outputs on every computer.
"""
import hashlib
import math

MASK = (1 << 64) - 1


# A small random number generator of our own (SplitMix64), so a shuffle is the same on every computer and every
# Python version, which random.Random does not promise.
class Rng:
    def __init__(self, seed):
        self.state = int(seed) & MASK

    def next(self):
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        return z ^ (z >> 31)

    def below(self, n):
        return self.next() % n if n > 0 else 0


def seed_of(*parts):
    """A 64-bit number from any values, the same everywhere."""
    h = hashlib.sha256("\x1f".join(str(p) for p in parts).encode()).digest()
    return int.from_bytes(h[:8], "big")


def shuffled(items, seed):
    out = list(items)
    rng = Rng(seed)
    for i in range(len(out) - 1, 0, -1):
        j = rng.below(i + 1)
        out[i], out[j] = out[j], out[i]
    return out


def slot_length(duration, start_on, break_seconds=0):
    """How long a programme's slot is. Back to back (start_on 0): the programme and the break after it. On the
    quarter, half or whole hour (15, 30 or 60): rounded up to the next one, and the break fills the rest."""
    need = max(1.0, float(duration)) + max(0, int(break_seconds or 0))
    if not start_on:
        return need
    grid = int(start_on) * 60
    return float(math.ceil(need / grid - 1e-9) * grid)


def floor_to(t, start_on):
    if not start_on:
        return float(int(t))
    grid = int(start_on) * 60
    return float(int(t // grid) * grid)
