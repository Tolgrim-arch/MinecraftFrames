"""Sounds and instruments made of arithmetic, for `Song` and for the events of the picture. Needs numpy. Deterministic.

Each sound is `f(hz, seconds, rng) -> mono array` at 48 kHz with a peak near 1. `hz` tunes it: an event in the key of the music sounds like part of it.
"""

from __future__ import annotations

import math

import numpy as np

SR = 48000


def _t(sec: float) -> np.ndarray:
    return np.arange(max(8, int(sec * SR))) / SR


def _env(n: int, attack: float, fall: float, hold: float = 0.0) -> np.ndarray:
    """Exponential fall (seconds to fall 60 dB), after a short attack; its end never clicks."""
    t = np.arange(n) / SR
    e = np.where(t < hold, 1.0, np.exp(-6.9 * np.maximum(t - hold, 0) / max(fall, 1e-3)))
    a = max(1, int(attack * SR))
    e[:a] *= np.linspace(0, 1, a, endpoint=False)[: len(e[:a])]
    z = min(n, int(0.004 * SR))
    e[-z:] *= np.linspace(1, 0, z)
    return e


def band(x: np.ndarray, low: float = 0, high: float = 0, soft: float = 0.35) -> np.ndarray:
    """Keep what is between two frequencies (0 = no limit), with soft edges."""
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.ones_like(f)
    if high:
        g /= 1 + (f / high) ** (2 / soft)
    if low:
        g *= 1 - 1 / (1 + (f / low) ** (2 / soft))
    return np.fft.irfft(np.fft.rfft(x) * g, n)


def wave(shape: str, phase: np.ndarray, top: float) -> np.ndarray:
    """Periodic wave from a phase in turns, made of harmonics so that it never folds back. top: harmonics that fit."""
    k = max(1, min(int(top), 40))
    out = np.zeros_like(phase)
    for h in range(1, k + 1):
        a = {"saw": 0.6 / h, "square": (1.1 / h if h % 2 else 0), "triangle": (0.8 * (-1) ** (h // 2) / h**2 if h % 2 else 0), "pulse": 1.2 * math.sin(math.pi * h * 0.25) / h,
             "sine": 1.0 if h == 1 else 0}[shape]
        if a:
            out += a * np.sin(math.tau * h * phase)
    return out


def tone(shape: str, hz: float, sec: float, bright: float = 9000) -> np.ndarray:
    return wave(shape, hz * _t(sec), bright / hz)


def _norm(x: np.ndarray, peak: float = 0.95) -> np.ndarray:
    m = np.abs(x).max()
    return x * (peak / m) if m > 1e-9 else x


def _noise(n: int, rng) -> np.ndarray:
    return rng.uniform(-1, 1, n)


# ----------------------------------------------------------------------------- drums
def kick(hz, sec, rng):
    t = _t(0.34)
    f = 46 + 130 * np.exp(-t * 42)
    x = np.sin(math.tau * np.cumsum(f) / SR) * _env(len(t), 0.001, 0.36, 0.03)
    x += 0.35 * band(_noise(len(t), rng), 1800, 7000) * _env(len(t), 0.0003, 0.012)
    return _norm(np.tanh(1.9 * x))


def snare(hz, sec, rng):
    t = _t(0.22)
    x = 0.9 * band(_noise(len(t), rng), 1100, 9000) * _env(len(t), 0.0005, 0.19)
    x += 0.7 * np.sin(math.tau * (190 * t + 5 * (1 - np.exp(-t * 60)))) * _env(len(t), 0.0005, 0.1)
    return _norm(np.tanh(1.3 * x))


def clap(hz, sec, rng):
    n = len(_t(0.26))
    x = np.zeros(n)
    for d in (0, 0.011, 0.021, 0.032):
        k = int(d * SR)
        x[k:] += _env(n - k, 0.0004, 0.02 if d < 0.03 else 0.2) * (0.7 if d < 0.03 else 1)
    return _norm(band(_noise(n, rng), 900, 6500) * x)


def hat(hz, sec, rng):
    t = _t(0.055)
    m = sum(np.sign(np.sin(math.tau * f * t)) for f in (3170, 4210, 5390, 6830, 8230))
    return _norm(band(m + 3 * _noise(len(t), rng), 7500, 15000) * _env(len(t), 0.0003, 0.05))


def open_hat(hz, sec, rng):
    t = _t(0.24)
    m = sum(np.sign(np.sin(math.tau * f * t)) for f in (3170, 4210, 5390, 6830, 8230))
    return _norm(band(m + 4 * _noise(len(t), rng), 7000, 14000) * _env(len(t), 0.0005, 0.26))


def shaker(hz, sec, rng):
    n = len(_t(0.08))
    return _norm(band(_noise(n, rng), 5000, 11000) * _env(n, 0.018, 0.06))


# ----------------------------------------------------------------------------- instruments
def bass(hz, sec, rng, bright: float = 900):
    t = _t(sec + 0.03)
    x = wave("saw", hz * t, 2200 / hz) + 0.6 * wave("square", hz * 1.003 * t, 1500 / hz)
    a, b = band(x, 0, bright * 1.8), band(x, 0, bright * 0.45)
    m = np.exp(-t * 11)
    x = a * m + b * (1 - m) + 0.8 * np.sin(math.tau * hz * t)
    return _norm(np.tanh(1.5 * _norm(x))) * _env(len(t), 0.002, 0.9, max(0, sec - 0.02))


def pluck(hz, sec, rng, shape: str = "pulse"):
    t = _t(min(sec * 1.5, 0.5) + 0.08)
    x = wave(shape, hz * t, 9000 / hz) + 0.12 * band(_noise(len(t), rng), 2000, 6000) * np.exp(-t * 300)
    m = np.exp(-t * 13)
    return _norm(x * m + band(x, 0, hz * 3) * (1 - m)) * _env(len(t), 0.001, 0.34)


def bell(hz, sec, rng):
    t = _t(0.9)
    x = np.sin(math.tau * hz * t + 1.6 * np.exp(-t * 9) * np.sin(math.tau * hz * 3.5 * t)) + 0.3 * np.sin(math.tau * hz * 2 * t) * np.exp(-t * 6)
    return _norm(x) * _env(len(t), 0.001, 0.85)


def lead(hz, sec, rng):
    t = _t(sec + 0.05)
    vib = 0.004 * np.sin(math.tau * 5.6 * t) * np.clip((t - 0.12) * 6, 0, 1)
    ph = np.cumsum(hz * (1 + vib)) / SR
    return _norm(wave("square", ph, 6500 / hz) + 0.5 * wave("triangle", ph * 1.002, 5000 / hz)) * _env(len(t), 0.004, 0.5, sec * 0.7)


def pad(hz, sec, rng):
    t = _t(sec)
    x = sum(wave("saw", hz * d * t + rng.uniform(), 1800 / hz) for d in (0.994, 1.0, 1.007))
    e = np.minimum(np.clip(t / 0.18, 0, 1), np.clip((sec - t) / 0.2, 0, 1))
    return _norm(band(x, 0, 1300)) * e


# ----------------------------------------------------------------------------- what happens in the picture
def tick(hz, sec, rng):
    """A tooth, a cell, a letter: very short and dry."""
    t = _t(0.035)
    return _norm(np.sin(math.tau * max(hz, 900) * t) * _env(len(t), 0.0002, 0.018) + 0.5 * band(_noise(len(t), rng), 2500, 9000) * _env(len(t), 0.0002, 0.008))


def clack(hz, sec, rng):
    """Two hard pieces that meet: a latch, a key, a relay."""
    t = _t(0.12)
    x = band(_noise(len(t), rng), 900, 5200) * _env(len(t), 0.0003, 0.03) + 0.8 * np.sin(math.tau * 310 * t) * _env(len(t), 0.0003, 0.06)
    k = int(0.028 * SR)
    x[k:] += 0.5 * x[:-k]
    return _norm(np.tanh(1.6 * x))


def clank(hz, sec, rng):
    """Metal that rings, in tune."""
    t = _t(0.5)
    x = sum(a * np.sin(math.tau * hz * r * t) * np.exp(-t * d) for r, a, d in ((1, 1, 9), (2.76, 0.7, 13), (5.4, 0.45, 20), (8.93, 0.25, 32)))
    return _norm(x + 0.4 * band(_noise(len(t), rng), 2500, 8000) * _env(len(t), 0.0003, 0.02)) * _env(len(t), 0.0004, 0.5)


def thump(hz, sec, rng):
    """A weight that lands: it is heard on a phone because it also has a middle."""
    t = _t(0.26)
    x = np.sin(math.tau * np.cumsum(58 + 190 * np.exp(-t * 34)) / SR) * _env(len(t), 0.001, 0.27)
    x += 0.5 * np.sin(math.tau * np.cumsum(220 + 160 * np.exp(-t * 60)) / SR) * _env(len(t), 0.001, 0.07)
    return _norm(np.tanh(1.7 * x + 0.3 * band(_noise(len(t), rng), 300, 2600) * _env(len(t), 0.0005, 0.03)))


def boom(hz, sec, rng):
    """The hit of a new part: low, wide and long."""
    t = _t(1.5)
    x = np.sin(math.tau * np.cumsum(38 + 120 * np.exp(-t * 15)) / SR) * _env(len(t), 0.001, 1.3)
    x += 0.55 * band(_noise(len(t), rng), 120, 2400) * _env(len(t), 0.001, 0.5) + 0.25 * band(_noise(len(t), rng), 3500, 11000) * _env(len(t), 0.002, 1.1)
    return _norm(np.tanh(1.8 * x))


def pop(hz, sec, rng):
    """Something small appears."""
    t = _t(0.09)
    return _norm(np.sin(math.tau * np.cumsum(hz * (0.6 + 0.9 * np.clip(t / 0.035, 0, 1))) / SR) * _env(len(t), 0.001, 0.08))


def blip(hz, sec, rng):
    """A step of a menu: two notes of a chip."""
    a, b = tone("pulse", hz, 0.045), tone("pulse", hz * 1.5, 0.09)
    x = np.concatenate([a, b])
    return _norm(x) * _env(len(x), 0.001, 0.16)


def coin(hz, sec, rng):
    """A reward."""
    a, b = tone("square", hz * 1.5, 0.06), tone("square", hz * 2, 0.36)
    x = np.concatenate([a * 0.8, b * _env(len(b), 0.001, 0.34)])
    return _norm(x)


def zap(hz, sec, rng):
    """Electricity: a spark that falls."""
    t = _t(0.2)
    f = 180 + 2600 * np.exp(-t * 22)
    x = wave("saw", np.cumsum(f) / SR, 6) * (0.55 + 0.45 * np.sign(np.sin(math.tau * 97 * t))) + 0.35 * band(_noise(len(t), rng), 3000, 10000) * np.exp(-t * 26)
    return _norm(x) * _env(len(t), 0.0005, 0.19)


def whoosh(hz, sec, rng):
    """A camera or a piece that travels. Its loudest moment is at 70 % of its length."""
    t = _t(max(sec, 0.18))
    u = t / t[-1]
    e = np.where(u < 0.7, (u / 0.7) ** 2.4, ((1 - u) / 0.3) ** 1.5)
    n = _noise(len(t), rng)
    lo, hi = band(n, 250, 1100), band(n, 1400, 6000)
    return _norm((lo * (1 - e) + hi * e) * e)


def swell(hz, sec, rng):
    """Tension that ends exactly on the hit: place it with `ends`."""
    t = _t(max(sec, 0.3))
    u = t / t[-1]
    x = 0.6 * wave("saw", np.cumsum(hz * 2 ** (u * 1.0)) / SR, 12) + 0.9 * band(_noise(len(t), rng), 1200, 9000) * u
    e = u**2.2
    e[-int(0.006 * SR):] *= np.linspace(1, 0, int(0.006 * SR))
    return _norm(x * e)


def snip(hz, sec, rng):
    """Blades, a cut."""
    t = _t(0.09)
    x = band(_noise(len(t), rng), 3200, 12000)
    e = _env(len(t), 0.012, 0.03) + 1.2 * np.roll(_env(len(t), 0.0004, 0.03), int(0.03 * SR)) * (t > 0.03)
    return _norm(x * e)


def servo(hz, sec, rng):
    """A small motor that travels and stops: the arm of a disc, a robot."""
    t = _t(max(sec, 0.06))
    u = t / t[-1]
    f = hz * (1 + 1.1 * np.sin(math.pi * u) ** 0.7)
    x = wave("pulse", np.cumsum(f) / SR, 7000 / hz) * 0.7 + 0.25 * band(_noise(len(t), rng), 1500, 5000)
    return _norm(x * np.sin(math.pi * np.clip(u, 0, 1)) ** 0.4)


def scratch(hz, sec, rng):
    """Something that rubs: dirt, sand, a pencil."""
    t = _t(max(sec, 0.12))
    return _norm(band(_noise(len(t), rng), 1800, 7500) * (0.55 + 0.45 * np.sin(math.tau * 38 * t)) * np.sin(math.pi * t / t[-1]) ** 0.6)


def bubble(hz, sec, rng):
    """A drop, a bubble, something alive and small."""
    t = _t(0.13)
    return _norm(np.sin(math.tau * np.cumsum(hz * (0.8 + 1.4 * (t / t[-1]) ** 2)) / SR) * _env(len(t), 0.004, 0.13))


def wrong(hz, sec, rng):
    """An error, a no."""
    t = _t(0.3)
    x = wave("square", hz / 2 * t, 20) + wave("square", hz / 2 * 1.06 * t, 20)
    return _norm(x * (np.sin(math.tau * 7 * t) > -0.2)) * _env(len(t), 0.002, 0.6, 0.18)


def bang(hz, sec, rng):
    """A small explosion shut in metal: the cylinder of an engine, a popgun."""
    t = _t(0.24)
    x = np.sin(math.tau * np.cumsum(82 + 260 * np.exp(-t * 48)) / SR) * _env(len(t), 0.0006, 0.2)
    x += 0.8 * band(_noise(len(t), rng), 380, 3600) * _env(len(t), 0.0004, 0.07) + 0.35 * np.sin(math.tau * 640 * t) * _env(len(t), 0.0004, 0.05)
    return _norm(np.tanh(2.2 * x))


def chop(hz, sec, rng):
    """Wood that gives way: a hollow knock and three fibres that break after it."""
    t = _t(0.16)
    x = sum(a * np.sin(math.tau * f * t) * np.exp(-t * d) for f, a, d in ((420, 1, 48), (905, 0.7, 62), (1610, 0.4, 85)))
    for at, a in ((0.0, 0.9), (0.019, 0.55), (0.034, 0.4), (0.055, 0.25)):
        k = int(at * SR)
        x[k:] += a * band(_noise(len(t) - k, rng), 1300, 8000) * _env(len(t) - k, 0.0003, 0.02)
    return _norm(np.tanh(1.5 * x))


def splash(hz, sec, rng):
    """Something that falls into water: the body, and its drops."""
    t = _t(0.42)
    x = band(_noise(len(t), rng), 700, 6500) * _env(len(t), 0.006, 0.26)
    for _ in range(7):
        k = int(rng.uniform(0.03, 0.26) * SR)
        u = t[: len(t) - k]
        x[k:] += 0.3 * np.sin(math.tau * np.cumsum(rng.uniform(700, 1500) * (1 + 5 * u)) / SR) * _env(len(u), 0.002, 0.05)
    return _norm(x)


def crack(hz, sec, rng):
    """The tab of a can: the lid that gives way, two clicks of tin, and the gas that escapes."""
    t = _t(max(sec, 0.55))
    x = 0.55 * band(_noise(len(t), rng), 2600, 12000) * np.where(t < 0.02, 0, np.exp(-(t - 0.02) * 7)) * np.clip((t - 0.02) / 0.006, 0, 1)
    for at, a in ((0.0, 1.0), (0.05, 0.6)):
        k = int(at * SR)
        u = t[: len(t) - k]
        x[k:] += a * (np.sin(math.tau * 1850 * u) * np.exp(-u * 95) + 0.7 * np.sin(math.tau * 3270 * u) * np.exp(-u * 130) + 0.9 * np.sin(math.tau * np.cumsum(170 + 420 * np.exp(-u * 90)) / SR) * np.exp(-u * 38))
    return _norm(np.tanh(1.5 * x)) * _env(len(t), 0.0004, 3 * t[-1])


def fizz(hz, sec, rng):
    """A drink that has just been poured: thin hiss and hundreds of bubbles that burst, fewer and fewer."""
    t = _t(max(sec, 0.3))
    fade = np.exp(-2.6 * t / t[-1])
    x = 0.32 * band(_noise(len(t), rng), 5200, 15000) * fade
    for at in t[-1] * rng.beta(1.0, 1.9, int(150 * t[-1]) + 20):
        k = int(at * SR)
        u = t[: min(int(0.012 * SR), len(t) - k)]
        if len(u) > 8:
            x[k : k + len(u)] += rng.uniform(0.15, 0.6) * np.sin(math.tau * rng.uniform(2600, 7600) * u) * np.exp(-u * 520)
    return _norm(x) * _env(len(t), 0.008, 5 * t[-1])


def gulp(hz, sec, rng):
    """A swallow, in tune: a throat is a tube that closes and opens."""
    t = _t(0.2)
    f = hz / 2 * (0.75 + 0.75 * np.clip(t / 0.09, 0, 1) ** 2 - 0.3 * np.clip((t - 0.1) / 0.1, 0, 1))
    x = np.sin(math.tau * np.cumsum(f) / SR) + 0.35 * np.sin(math.tau * np.cumsum(2.7 * f) / SR)
    return _norm(x + 0.12 * band(_noise(len(t), rng), 300, 1500)) * _env(len(t), 0.012, 0.24, 0.06)


def ice(hz, sec, rng):
    """A cube that touches the glass, in tune."""
    t = _t(0.55)
    x = sum(a * np.sin(math.tau * hz * 2 * r * t) * np.exp(-t * d) for r, a, d in ((1, 1, 13), (2.32, 0.6, 18), (4.25, 0.35, 26)) if hz * 2 * r < 16000)
    k = int(0.055 * SR)
    x[k:] += 0.4 * x[:-k]
    return _norm(x + 0.3 * band(_noise(len(t), rng), 3500, 11000) * _env(len(t), 0.0003, 0.02)) * _env(len(t), 0.0005, 0.6)


def pour(hz, sec, rng):
    """A liquid that fills something: the note climbs while there is less air left."""
    t = _t(max(sec, 0.4))
    u = t / t[-1]
    x = 0.5 * band(_noise(len(t), rng), 500, 3800) + 0.25 * band(_noise(len(t), rng), 4500, 12000) * u
    for at in rng.uniform(0, t[-1] - 0.08, int(26 * t[-1]) + 4):
        k = int(at * SR)
        w = t[: int(0.07 * SR)]
        f = (330 + 620 * at / t[-1]) * rng.uniform(0.85, 1.2)
        x[k : k + len(w)] += 0.6 * np.sin(math.tau * np.cumsum(f * (1 + 4 * w)) / SR) * np.exp(-w * 52) * np.clip(w / 0.004, 0, 1)
    return _norm(x * np.clip(t / 0.05, 0, 1) * np.clip((t[-1] - t) / 0.08, 0, 1))


DRUMS = {f.__name__: f for f in (kick, snare, clap, hat, open_hat, shaker)}
EVENTS = {f.__name__: f for f in (tick, clack, clank, thump, boom, pop, blip, coin, zap, whoosh, swell, snip, servo, scratch, bubble, wrong, bang, chop, splash, crack, fizz, gulp, ice, pour, bell, pluck, kick, snare, clap, hat)}
ENDS = {"whoosh": 0.7, "swell": 1.0}                         # share of the sound that comes before the instant it belongs to


class Track:
    """A stereo recording that closes on itself: what rings after the end is heard at the beginning, so the loop has no seam."""

    def __init__(self, seconds: float) -> None:
        self.n = round(seconds * SR)
        self.a = np.zeros((self.n, 2))

    def put(self, x: np.ndarray, t: float, gain: float = 1.0, pan: float = 0.0) -> None:
        i = np.arange(len(x)) + round(t * SR)
        g = np.array([math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)]) * math.sqrt(2) * gain
        if len(x) <= self.n:
            self.a[i % self.n] += x[:, None] * g
        else:
            np.add.at(self.a, i % self.n, x[:, None] * g)

    def echo(self, seconds: float, amount: float, times: int = 3) -> None:
        """Repeats that jump from side to side and lose their highs."""
        dry, k = self.a.copy(), round(seconds * SR)
        for j in range(1, times + 1):
            w = np.roll(dry[:, ::-1] if j % 2 else dry, k * j, axis=0)
            self.a += np.stack([band(w[:, c], 250, 3500) for c in (0, 1)], 1) * amount**j

    def room(self, amount: float, seconds: float = 0.9, seed: int = 5) -> None:
        """A small reverberation, also circular."""
        r = np.random.default_rng(seed)
        m = min(self.n, int(seconds * SR))
        e = np.exp(-6.9 * np.arange(m) / m)
        out = np.zeros_like(self.a)
        for c in (0, 1):
            ir = np.zeros(self.n)
            ir[:m] = r.standard_normal(m) * e
            ir = band(ir, 300, 5500)
            ir /= math.sqrt((ir**2).sum())
            out[:, c] = np.fft.irfft(np.fft.rfft(self.a[:, c]) * np.fft.rfft(ir), self.n)
        self.a += out * amount


__all__ = ["DRUMS", "ENDS", "EVENTS", "SR", "Track", "band", "tone", "wave"]
