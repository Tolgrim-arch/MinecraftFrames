"""The tempo of a recording: its beats per minute, the second of its first beat, and how far to trust it.

It listens for the attacks (how much each band of the sound grows), looks for the step with which they repeat, and then for the grid of beats on which
most of them fall. It expects a steady tempo, as nearly all produced music has. What it cannot know is which beat of the four opens the bar.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

HOP, WINDOW = 256, 1024
SLOWEST, FASTEST = 60.0, 200.0
VERSION = 1                                                                    # of the method: another one forgets what was measured before


@dataclass(frozen=True)
class Tempo:
    bpm: float
    first: float                                                               # second of the file in which its first beat falls
    seconds: float                                                             # how long the file lasts
    trust: float                                                               # 0..1: how much of the song falls on this grid; music with a steady beat gives 0.35 or more
    other: float                                                               # the tempo at half or double speed, which some would count

    @property
    def sure(self) -> bool:
        return self.trust >= 0.3

    def __str__(self) -> str:
        return f"{self.bpm:.2f} bpm, first beat at {self.first:.2f} s"


def attacks(x: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray, float]:
    """(attacks of the whole sound, attacks of the low notes, steps a second)."""
    n = max(0, (len(x) - WINDOW) // HOP + 1)
    if n < 8:
        return np.zeros(0), np.zeros(0), sr / HOP
    f = np.fft.rfftfreq(WINDOW, 1 / sr)
    edges = np.unique(np.searchsorted(f, np.geomspace(40, 12000, 25)))
    look, bands = np.hanning(WINDOW), np.empty((n, len(edges) - 1))
    frames = np.lib.stride_tricks.sliding_window_view(x, WINDOW)[::HOP][:n]
    for i in range(0, n, 2048):                                                # by pieces: a whole song does not fit well in memory
        s = np.abs(np.fft.rfft(frames[i : i + 2048] * look, axis=1))
        bands[i : i + 2048] = np.add.reduceat(s, edges[:-1], axis=1)[:, : len(edges) - 1]
    bands = np.log1p(100 * bands / (bands.max() + 1e-12))
    grow = np.maximum(np.diff(bands, axis=0, prepend=bands[:1]), 0)
    out = []
    for e in (grow.mean(1), grow[:, f[edges[:-1]] < 160].mean(1)):
        k = int(0.4 * sr / HOP) | 1
        e = np.maximum(e - np.convolve(np.pad(e, k // 2, mode="edge"), np.ones(k) / k, "valid"), 0)
        out.append(e / (e.std() + 1e-12))
    return out[0], out[1], sr / HOP


def _grid(e: np.ndarray, t: np.ndarray, bpm: np.ndarray) -> np.ndarray:
    """How well the attacks fall on a grid of each tempo, on its beats and on its halves and quarters."""
    out = np.zeros(len(bpm))
    for k, w in ((1, 1.0), (2, 0.7), (4, 0.5)):
        for i in range(0, len(bpm), 64):
            out[i : i + 64] += w * np.abs(np.exp(-2j * np.pi * np.outer(bpm[i : i + 64] / 60 * k, t)) @ e)
    return out / (e.sum() + 1e-12)


def _fold(e: np.ndarray, t: np.ndarray, beat: float, n: int = 96) -> np.ndarray:
    """The attacks of all the beats, one over the other."""
    h = np.bincount((t / beat * n).round().astype(int) % n, e, n)
    k = np.exp(-0.5 * (np.minimum(np.arange(n), n - np.arange(n)) * beat / n / 0.018) ** 2)
    return np.fft.irfft(np.fft.rfft(h) * np.fft.rfft(k), n)


def measure(x: np.ndarray, sr: int, bpm: float | None = None) -> Tempo:
    """x: (n,) or (n, channels). bpm: if it is known, only the first beat is looked for."""
    x = np.asarray(x, float)
    x = x.mean(1) if x.ndim == 2 else x
    seconds = len(x) / sr
    e, low, rate = attacks(x, sr)
    if seconds < 4 or not e.any():
        raise RuntimeError("no tempo can be heard: the music is silent or lasts less than 4 s")
    t = (np.arange(len(e)) * HOP + WINDOW / 2) / sr
    if bpm is None:
        m = 2 ** int(np.ceil(np.log2(2 * len(e))))
        ac = np.fft.irfft(np.abs(np.fft.rfft(e - e.mean(), m)) ** 2)[: len(e)]
        ac /= ac[0] * (1 - np.arange(len(e)) / len(e) * 0.999)
        tries = np.geomspace(SLOWEST, FASTEST, 600)
        lag = 60 / tries * rate
        step = np.arange(len(ac))
        score = sum(w * np.interp(lag * k, step, ac) for k, w in ((1, 1.0), (2, 0.8), (4, 0.8), (0.5, 0.3)))
        score = score * np.exp(-0.5 * (np.log2(tries / 118) / 0.75) ** 2)      # of two that fit, the one a person would tap
        best = (0.0, 0.0)
        peaks = [i for i in range(1, len(tries) - 1) if score[i - 1] < score[i] >= score[i + 1]]
        for i in sorted(peaks, key=lambda i: -score[i])[:5]:                   # the repetitions that stand out: which has the sharpest grid?
            near = tries[i] * np.arange(0.97, 1.03, 60 / tries[i] / seconds / 10)
            c = float(near[int(_grid(e, t, near).argmax())])
            fine = c + np.linspace(-1, 1, 41) * 6 / seconds
            g = _grid(e, t, fine)
            worth = float(g.max()) * float(score[i])                          # sharp, and repeating, and at a speed that is tapped
            if worth > best[0]:
                best = (worth, float(fine[int(g.argmax())]))
        bpm = best[1] / 2 if best[1] > 170 else best[1]                        # over that, people count half
        if abs(bpm - round(bpm)) < min(0.05, 3 / seconds):                     # nearly all are written in whole numbers
            bpm = float(round(bpm))
    beat = 60 / bpm
    both = e + 1.5 * low
    fold = _fold(both, t, beat)
    loud = np.sqrt(np.convolve(x**2, np.ones(HOP) / HOP, "same")[::HOP])
    begins = float(np.argmax(loud > loud.max() * 0.03)) * HOP / sr
    n = len(fold)
    around = (round(begins / beat * n) + np.arange(-int(0.05 / beat * n), int(0.05 / beat * n) + 1)) % n
    top = int(around[int(fold[around].argmax())])
    # in some styles the off-beat sounds as strong as the beat: a song nearly always begins on a beat, so that decides
    phase = (top if fold[top] >= 0.4 * fold.max() else int(fold.argmax())) / n * beat
    agree = []
    for a in np.arange(0, max(seconds - 6, 1), 6):                             # each stretch by itself: does it have its beats in the same place?
        here = (t >= a) & (t < a + 8)
        g = _fold(both[here], t[here], beat)
        if g.max() > 1e-6:
            off = abs((int(g.argmax()) / len(g) * beat - phase + beat / 2) % beat - beat / 2)
            half = abs(off - beat / 2)
            agree.append((off < 0.045 or half < 0.045) * min(1.0, max(0.0, g.max() / g.mean() - 1.3) / 1.2))
    q = beat / 4                                                               # and how many of the attacks fall on the sixteenths, over what chance would put there
    on = np.abs((t - phase + q / 2) % q - q / 2) < 0.025
    near = max(0.0, (e[on].sum() / e.sum() - on.mean()) / (1 - on.mean()))
    trust = round(float(np.mean(agree) * near), 2) if agree else 0.0
    first = max(0.0, phase + np.ceil((begins - 0.05 - phase) / beat) * beat)     # the first one that the music reaches
    return Tempo(round(bpm, 3), round(first, 4), round(seconds, 3), trust, round(bpm / 2 if bpm > 118 else bpm * 2, 3))


def of_file(file: Path, bpm: float | None = None, memory: Path | None = None) -> Tempo:
    """The tempo of a file. memory: a JSON that keeps it until the file changes."""
    from minecraftframes.sound import SR, read_audio

    key = f"{VERSION}-{hashlib.sha1(file.read_bytes()).hexdigest()[:16]}-{bpm or 'heard'}"
    known = json.loads(memory.read_text(encoding="utf-8")) if memory and memory.is_file() else {}
    if key not in known:
        known[key] = asdict(measure(read_audio(file), SR, bpm))
        if memory:
            memory.parent.mkdir(parents=True, exist_ok=True)
            memory.write_text(json.dumps(known), encoding="utf-8")
    return Tempo(**known[key])
