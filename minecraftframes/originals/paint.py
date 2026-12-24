"""Textures painted by code. An image is an array (height, width, 4) of uint8. A paint is a function (width, height, random) -> image, so that one paint serves for faces of any size."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

Paint = Callable[[int, int, np.random.Generator], np.ndarray]


def rgb(c: str) -> np.ndarray:
    return np.array([int(c[i : i + 2], 16) for i in (1, 3, 5)], float)


def _image(a: np.ndarray, alpha=255) -> np.ndarray:
    out = np.empty((*a.shape[:2], 4), np.uint8)
    out[..., :3], out[..., 3] = np.clip(a, 0, 255), alpha
    return out


def soft(w: int, h: int, r: np.random.Generator, cell: int = 4) -> np.ndarray:
    """Smooth noise that repeats at the edges, about -1..1."""
    ny, nx = max(1, round(h / cell)), max(1, round(w / cell))
    g = r.uniform(-1, 1, (ny, nx))
    y, x = np.arange(h) * ny / h, np.arange(w) * nx / w
    i, j = y.astype(int), x.astype(int)
    f, k = (y - i)[:, None], (x - j)[None]
    f, k = f * f * (3 - 2 * f), k * k * (3 - 2 * k)
    a, b = np.ix_(i % ny, j % nx), np.ix_((i + 1) % ny, j % nx)
    c, d = np.ix_(i % ny, (j + 1) % nx), np.ix_((i + 1) % ny, (j + 1) % nx)
    return (g[a] * (1 - f) + g[b] * f) * (1 - k) + (g[c] * (1 - f) + g[d] * f) * k


def plain(colour: str, grain: float = 5, shade: float = 0.10) -> Paint:
    """One colour with a little life in it, darker towards its lower edge."""
    def f(w, h, r):
        a = np.ones((h, w, 1)) * rgb(colour) * (1 - shade * np.linspace(-0.5, 1, h)[:, None, None])
        return _image(a + soft(w, h, r, 3)[..., None] * grain + r.uniform(-1, 1, (h, w, 1)) * grain * 0.6)

    return f


def blend(top: str, low: str, grain: float = 5) -> Paint:
    def f(w, h, r):
        k = np.linspace(0, 1, h)[:, None, None]
        return _image(np.ones((h, w, 1)) * (rgb(top) * (1 - k) + rgb(low) * k) + r.uniform(-1, 1, (h, w, 1)) * grain)

    return f


def spots(base: str, mark: str, share: float = 0.35, cell: int = 7, grain: float = 5) -> Paint:
    """Patches with an uneven edge, as in the coat of an animal."""
    def f(w, h, r):
        out = plain(base, grain)(w, h, r)
        n = soft(w, h, r, cell) + r.uniform(-0.12, 0.12, (h, w))
        on = n > np.quantile(n, 1 - share)
        out[on] = plain(mark, grain)(w, h, r)[on]
        return out

    return f


def bands(*colours: str, each: int = 2, across: bool = False, grain: float = 4) -> Paint:
    def f(w, h, r):
        i = (np.arange(w if across else h) // each) % len(colours)
        a = np.array([rgb(c) for c in colours])[i]
        return _image((a[None] if across else a[:, None]) * np.ones((h, w, 1)) + r.uniform(-1, 1, (h, w, 1)) * grain)

    return f


def edged(inside: Paint, edge: str, top: int = 0, low: int = 1, sides: int = 0) -> Paint:
    """A hem of another colour."""
    def f(w, h, r):
        out, e = inside(w, h, r), plain(edge, 4, 0)(w, h, r)
        for part in (np.s_[: min(top, h)], np.s_[h - min(low, h) :], np.s_[:, : min(sides, w)], np.s_[:, w - min(sides, w) :]):
            out[part] = e[part]
        return out

    return f


def drawn(rows: list[str], key: dict[str, str], under: Paint) -> Paint:
    """Pixels written with letters over a paint; "." leaves what is under. They are centred, from the top."""
    def f(w, h, r):
        out = under(w, h, r)
        x0 = (w - max(map(len, rows))) // 2
        for y, row in enumerate(rows[:h]):
            for x, ch in enumerate(row):
                if ch != "." and 0 <= x + x0 < w:
                    out[y, x + x0] = (*rgb(key[ch]).astype(int), 255)
        return out

    return f
