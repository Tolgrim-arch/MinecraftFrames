"""The light of each hour and of each dimension, and the last touch of the picture: exposure, glow and colour."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from numba import njit, prange

from minecraftframes.raster import Sky

HOURS = {"dawn": 6.3, "morning": 8.0, "day": 10.0, "noon": 12.0, "afternoon": 15.5, "sunset": 17.9, "dusk": 18.8, "night": 22.5, "midnight": 24.0}
DIMENSIONS = ("overworld", "nether", "end", "cave", "void")

_N = {"sun": (0.16, 0.22, 0.40), "ambient": (0.085, 0.12, 0.24), "zenith": (0.004, 0.008, 0.028), "horizon": (0.018, 0.032, 0.085), "fog": (0.018, 0.032, 0.085), "stars": 1.0, "clouds": 0.35}
_D = {"sun": (2.75, 2.4, 1.95), "ambient": (0.62, 0.78, 1.05), "zenith": (0.10, 0.27, 0.82), "horizon": (0.50, 0.72, 1.0), "fog": (0.50, 0.70, 0.98), "stars": 0.0, "clouds": 0.8}
_S = {"sun": (2.9, 1.35, 0.5), "ambient": (0.50, 0.44, 0.62), "zenith": (0.10, 0.13, 0.42), "horizon": (1.15, 0.45, 0.16), "fog": (0.75, 0.36, 0.22), "stars": 0.1, "clouds": 0.8}
_KEYS = [(0, _N), (5.3, _N), (6.3, _S), (7.6, _D), (16.2, _D), (17.9, _S), (18.8, {**_N, "horizon": (0.20, 0.10, 0.16), "fog": (0.10, 0.07, 0.13), "ambient": (0.17, 0.17, 0.32)}), (19.8, _N), (24, _N)]


def hour(value) -> float:
    if isinstance(value, str):
        if value not in HOURS:
            raise ValueError(f"no time of day {value!r}: use an hour from 0 to 24, or {', '.join(HOURS)}")
        return HOURS[value]
    return float(value)


def sky(h: float, *, dimension: str = "overworld", fog: tuple[float, float] | None = None, sun_from: float = 35.0) -> Sky:
    """sun_from: compass degrees that the sun is turned towards the camera; positive lights what looks south."""
    if dimension not in DIMENSIONS:
        raise ValueError(f"no dimension {dimension!r}: use {', '.join(DIMENSIONS)}")
    near, far = fog or {"overworld": (55, 150), "nether": (14, 62), "end": (45, 140), "cave": (18, 60), "void": (400, 900)}[dimension]
    if dimension == "nether":
        c = (0.21, 0.035, 0.02)
        return Sky((0.2, 1, 0.3), (0.55, 0.22, 0.12), (0.62, 0.30, 0.22), c, c, (2.3, 1.05, 0.38), (0.13, 0.055, 0.045), c, near, far, 0, 0, 0, 60, 0.6, 1.0)
    if dimension == "end":
        c = (0.085, 0.052, 0.125)                                              # not black: the dragon is, and it has to be seen against it
        return Sky((0.3, 1, 0.5), (0.75, 0.70, 0.95), (0.42, 0.36, 0.58), (0.045, 0.026, 0.07), c, (1.9, 1.1, 1.4), (0.10, 0.09, 0.13), c, near, far, 0.35, 0, 0, 60, 0.7, 0.0)
    if dimension == "cave":
        c = (0.004, 0.005, 0.009)
        return Sky((0.3, 1, 0.5), (0.30, 0.34, 0.5), (0.10, 0.12, 0.2), c, c, (2.3, 1.2, 0.48), (0.030, 0.034, 0.050), c, near, far, 0, 0, 0, 60, 1.0, 1.0)
    h %= 24
    i = max(k for k, (a, _) in enumerate(_KEYS[:-1]) if a <= h)
    (a, p), (b, q) = _KEYS[i], _KEYS[i + 1]
    u = (h - a) / (b - a)
    u = u * u * (3 - 2 * u)
    mix = lambda k: tuple(x + (y - x) * u for x, y in zip(p[k], q[k], strict=True)) if isinstance(p[k], tuple) else p[k] + (q[k] - p[k]) * u
    day = 5.9 < h < 18.4
    ang = math.radians((h - 6) / 12 * 180) if day else math.radians((((h - 18) % 24) / 12) * 180)
    ang = min(max(ang, math.radians(9)), math.radians(171))
    t = math.radians(sun_from)
    d = (-math.cos(ang) * math.cos(t), math.sin(ang) * 0.85, math.cos(ang) * 0.0 + math.sin(t) * (0.55 + 0.45 * math.sin(ang)))
    s = Sky(d, mix("sun"), mix("ambient"), mix("zenith"), mix("horizon"), fog=mix("fog"), fog_start=near, fog_end=far, stars=mix("stars"), clouds=mix("clouds"), disc=1.0 if day else -1.0)
    if dimension == "void":
        s = replace(s, clouds=0.0, stars=0.0, under=1.0, shadow=0.8)
    return s


def underwater(s: Sky, colour: tuple[float, float, float] | None = None, far: tuple[float, float] | None = None) -> Sky:
    """colour (linear) and far (where the water begins to hide things, and where nothing is seen): those of a river, unless they are given."""
    c, (near, end) = colour or (0.02, 0.10, 0.24), far or (2.0, 34.0)
    return replace(s, fog=c, zenith=c if colour else s.zenith, horizon=c if colour else s.horizon, fog_start=near, fog_end=end, under=1.0, sun=tuple(a * b for a, b in zip(s.sun, (0.35, 0.6, 0.8), strict=True)), ambient=tuple(a * b for a, b in zip(s.ambient, (0.5, 0.8, 1.0), strict=True)))


@njit(cache=True, parallel=True)
def _finish(img, exposure, contrast, saturation, vignette, bloom, flash, fr, fg, fb, seed, out):
    H, W = img.shape[:2]
    k = 6
    h, w = H // k, W // k
    small = np.zeros((h, w, 3), np.float32)
    if bloom > 0:
        for y in prange(h):
            for x in range(w):
                for c in range(3):
                    s = 0.0
                    for j in range(0, k, 2):
                        for i in range(0, k, 2):
                            s += min(max(img[y * k + j, x * k + i, c] * exposure - 1.05, 0.0), 2.0)
                    small[y, x, c] = s / 9
        R = 9
        g = np.exp(-0.5 * (np.arange(-R, R + 1) / 3.6) ** 2)
        g /= g.sum()
        tmp = np.zeros_like(small)
        for y in prange(h):
            for x in range(w):
                for i in range(-R, R + 1):
                    xx = min(max(x + i, 0), w - 1)
                    for c in range(3):
                        tmp[y, x, c] += small[y, xx, c] * g[i + R]
        for y in prange(h):
            for x in range(w):
                for c in range(3):
                    s = 0.0
                    for i in range(-R, R + 1):
                        s += tmp[min(max(y + i, 0), h - 1), x, c] * g[i + R]
                    small[y, x, c] = s
    for y in prange(H):
        for x in range(W):
            r, g_, b = img[y, x, 0] * exposure, img[y, x, 1] * exposure, img[y, x, 2] * exposure
            if bloom > 0:
                fy, fx = min(max((y + 0.5) / k - 0.5, 0.0), h - 1.001), min(max((x + 0.5) / k - 0.5, 0.0), w - 1.001)
                iy, ix = int(fy), int(fx)
                ay, ax = fy - iy, fx - ix
                r += ((small[iy, ix, 0] * (1 - ax) + small[iy, ix + 1, 0] * ax) * (1 - ay) + (small[iy + 1, ix, 0] * (1 - ax) + small[iy + 1, ix + 1, 0] * ax) * ay) * bloom
                g_ += ((small[iy, ix, 1] * (1 - ax) + small[iy, ix + 1, 1] * ax) * (1 - ay) + (small[iy + 1, ix, 1] * (1 - ax) + small[iy + 1, ix + 1, 1] * ax) * ay) * bloom
                b += ((small[iy, ix, 2] * (1 - ax) + small[iy, ix + 1, 2] * ax) * (1 - ay) + (small[iy + 1, ix, 2] * (1 - ax) + small[iy + 1, ix + 1, 2] * ax) * ay) * bloom
            u, v = (x + 0.5) / W - 0.5, (y + 0.5) / H - 0.5
            vig = 1 - vignette * min(1.0, (u * u * 1.2 + v * v) * 2.4) ** 1.5
            m = 0.2126 * r + 0.7152 * g_ + 0.0722 * b
            n = ((y * 73856093) ^ (x * 19349663) ^ seed) & 255
            for c in range(3):
                a = (r if c == 0 else g_ if c == 1 else b)
                a = max(m + (a - m) * saturation, 0.0) * vig
                a = a * (2.51 * a + 0.03) / (a * (2.43 * a + 0.59) + 0.14)
                a = min(max(a, 0.0), 1.0) ** (1 / 2.2)
                a = a + contrast * (a - 0.5) * 4 * a * (1 - a)
                a += ((fr if c == 0 else fg if c == 1 else fb) - a) * flash
                out[y, x, c] = int(min(max(a * 255 + n / 255, 0.0), 255.0))


def finish(img: np.ndarray, *, exposure: float = 0.64, contrast: float = 0.06, saturation: float = 0.92, vignette: float = 0.22, bloom: float = 0.55, flash: float = 0.0,
           flash_colour=(1.0, 1.0, 1.0), seed: int = 0) -> np.ndarray:
    """Linear light to the picture that is seen (uint8)."""
    out = np.empty(img.shape, np.uint8)
    _finish(img, exposure, contrast, saturation, vignette, bloom, flash, *flash_colour, seed, out)
    return out
