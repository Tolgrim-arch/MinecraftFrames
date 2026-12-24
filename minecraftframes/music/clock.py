"""Musical time for videos without a voice: every action is placed in beats, and the machine sets the tempo.

What six reference videos have in common, measured (`docs/research/PULSE.md`): the length is a whole number of bars, so picture and
music loop; sounds sit within 3 to 8 ms of the grid of sixteenths; and the slow-motion speeds are the real speed divided by powers of two, so
that one turn of the machine is a whole fraction of a beat. Each step of the ladder doubles the hits and raises them an octave.

`Clock` counts beats. `Spin` is a rotation whose turns fall on beats. Standard library only.
"""

from __future__ import annotations

import bisect
import itertools
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Clock:
    """bpm and bars of the whole video. Its length has to be a whole number of frames, or the loop would drift."""

    bpm: float
    bars: int
    per_bar: int = 4
    fps: int = 30

    def __post_init__(self) -> None:
        n = self.beats * 60 / self.bpm * self.fps
        if self.bpm <= 0 or self.bars <= 0:
            raise ValueError("Clock needs a positive bpm and at least one bar")
        if abs(n - round(n)) > 1e-6:
            near = sorted({60 * self.fps * self.beats / k for k in (math.floor(n), math.ceil(n))})
            raise ValueError(f"{self.bars} bars at {self.bpm:g} bpm are {n:.2f} frames, so the loop would jump. Use bpm "
                             + " or ".join(f"60*{self.fps}*{self.beats}/{round(60 * self.fps * self.beats / x)} (= {x:.4g})" for x in near))

    @property
    def beats(self) -> int:
        return self.bars * self.per_bar

    @property
    def beat(self) -> float:
        """Seconds of one beat."""
        return 60 / self.bpm

    @property
    def duration(self) -> float:
        return self.beats * self.beat

    @property
    def frames(self) -> int:
        return round(self.duration * self.fps)

    def at(self, beat: float) -> float:
        """Second in which a beat falls (the first is 0)."""
        return beat * self.beat

    def to_beat(self, t: float) -> float:
        return t / self.beat

    def bar(self, n: int, beat: float = 0) -> float:
        """Beat in which bar n begins (the first is 0), plus `beat`."""
        return n * self.per_bar + beat

    def every(self, step: float, start: float = 0, end: float | None = None) -> list[float]:
        """Beats from start to end, one each `step`."""
        n = math.ceil(((self.beats if end is None else end) - start) / step - 1e-9)
        return [start + i * step for i in range(max(0, n))]


def tempo_for(rpm: float, *, hits_per_turn: int = 1, low: float = 90, high: float = 140) -> tuple[float, int]:
    """(bpm, halvings): the tempo in which a machine at `rpm`, slowed 2**halvings times, gives exactly one hit per beat."""
    hits, k = rpm * hits_per_turn, 0
    while hits > high:
        hits, k = hits / 2, k + 1
    if hits < low:
        raise ValueError(f"{rpm:g} rpm x {hits_per_turn} hits cannot give a tempo between {low:g} and {high:g}: change hits_per_turn or the limits")
    return hits, k


class Spin:
    """A rotation in slow motion whose turns fall on the beat.

    steps: (beat, divider) pairs: from that beat on, the machine is seen `divider` times slower than `rpm`.
    glide: beats that a change of speed takes. 0 is a jump; a list gives one per step (the first is ignored).
    The phase at each step is corrected to a whole `1/grid` of a turn, so hits stay on the beat after any change.
    """

    def __init__(self, clock: Clock, rpm: float, steps: list[tuple[float, float]], *, glide: float | list[float] = 0.0, grid: int = 1) -> None:
        if not steps or steps[0][0] != 0:
            raise ValueError("the first step of a Spin starts at beat 0")
        self.clock, self.rpm, self.steps, self.grid = clock, rpm, list(steps), grid
        g = list(glide) if isinstance(glide, list | tuple) else [glide] * len(steps)
        self._t, self._p, phase = [0.0], [0.0], 0.0
        self._speed: list[tuple[float, float, float, float]] = []          # start, end, speed at each end (turns per second)
        for i, (b, div) in enumerate(steps):
            a, z = clock.at(b), clock.at(steps[i + 1][0] if i + 1 < len(steps) else clock.beats)
            if z <= a:
                raise ValueError(f"step {i + 1} of the Spin does not come after the one before")
            now, before = rpm / 60 / div, rpm / 60 / (steps[i - 1][1] if i else div)
            cut = a + min(clock.at(g[i]), z - a) if i else a
            for lo, hi, v0, v1 in ((a, cut, before, now), (cut, z, now, now)):
                if hi - lo < 1e-9:
                    continue
                n = max(1, math.ceil((hi - lo) * 240)) if v0 != v1 else 1
                xs = [lo + (hi - lo) * k / n for k in range(1, n + 1)]
                ps, q = [], 0.0
                for k in range(n):
                    u = (k + 0.5) / n
                    q += v0 * (v1 / v0) ** u * (hi - lo) / n               # speeds are heard and seen in octaves
                    ps.append(q)
                want = max(1 / grid, round((phase + q) * grid) / grid - phase) if abs((phase + q) * grid - round((phase + q) * grid)) > 1e-6 else q
                self._t += xs
                self._p += [phase + x * want / q for x in ps]
                phase += want
                self._speed.append((lo, hi, v0, v1))

    def turns(self, t: float) -> float:
        """Turns made at second t, continuous and never going back."""
        t = min(max(t, 0.0), self._t[-1])
        i = min(max(bisect.bisect_right(self._t, t), 1), len(self._t) - 1)
        a, b = self._t[i - 1], self._t[i]
        return self._p[i - 1] + (self._p[i] - self._p[i - 1]) * (t - a) / (b - a)

    def angle(self, t: float) -> float:
        """The same in radians."""
        return self.turns(t) * math.tau

    def shown_rpm(self, t: float) -> float:
        """The speed that is on screen, for a counter."""
        for a, z, v0, v1 in self._speed:
            if t < z:
                return 60 * v0 * (v1 / v0) ** ((t - a) / (z - a))
        return 60 * self._speed[-1][3]

    def divider(self, t: float) -> float:
        """How many times slower than reality the current step is."""
        i = max(k for k, (b, _) in enumerate(self.steps) if self.clock.at(b) <= t + 1e-9)
        return self.steps[i][1]

    def hits(self, per_turn: int = 1, offset: float = 0.0) -> list[float]:
        """Seconds in which the machine passes each 1/per_turn of a turn (offset in turns): what is heard is what is seen."""
        out, k = [], math.ceil((0 - offset) * per_turn - 1e-9)
        while (p := k / per_turn + offset) < self._p[-1] - 1e-9:
            i = min(max(bisect.bisect_left(self._p, p - 1e-9), 1), len(self._p) - 1)
            a, b = self._p[i - 1], self._p[i]
            out.append(self._t[i - 1] + (self._t[i] - self._t[i - 1]) * max(0.0, p - a) / (b - a))
            k += 1
        return out

    @property
    def loops(self) -> bool:
        """Whether the last frame continues in the first one."""
        return abs(self._p[-1] - round(self._p[-1])) < 1e-6 and self.steps[0][1] == self.steps[-1][1]


# ----------------------------------------------------------------------------- movement on the beat
def out(u: float, power: float = 4) -> float:
    """0 to 1, arriving fast and settling: what lands on a beat leaves just before it."""
    u = min(max(u, 0.0), 1.0)
    return 1 - (1 - u) ** power


def back(u: float, over: float = 1.7) -> float:
    """Like `out`, passing the target a little and returning."""
    u = min(max(u, 0.0), 1.0)
    return 1 + (over + 1) * (u - 1) ** 3 + over * (u - 1) ** 2


def smooth(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return u * u * u * (u * (6 * u - 15) + 10)


def track(t: float, keys: list[tuple[float, object]], *, ease=smooth, over: float = 1.0):
    """Value of a camera or a position in keys (time, value). It travels in the last `over` units of time before each key and ARRIVES on it.

    Values are numbers or tuples of numbers. Use beats or seconds, the same for all.
    """
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in itertools.pairwise(keys):
        if t < t1:
            start = max(t0, t1 - over)
            u = ease((t - start) / (t1 - start)) if t > start else 0.0
            if isinstance(v0, tuple):
                return tuple(a + (b - a) * u for a, b in zip(v0, v1, strict=True))
            return v0 + (v1 - v0) * u
    return keys[-1][1]


def step(turns: float, per_turn: int = 1, snap: float = 0.35) -> float:
    """A rotation that waits and jumps: it completes each 1/per_turn in the last `snap` of its time, landing on the beat."""
    x = turns * per_turn
    k = math.floor(x)
    return (k + smooth((x - k - 1 + snap) / snap)) / per_turn


__all__ = ["Clock", "Spin", "back", "out", "smooth", "step", "tempo_for", "track"]
