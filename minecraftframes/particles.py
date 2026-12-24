"""Bits, smoke, flames, hearts, rain. Each particle is a formula of time, so any frame can be drawn on its own."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from minecraftframes import assets
from minecraftframes.raster import BLEND, CUTOUT, FLAT, GLOW, NOSHADOW, TWOSIDED, Quads, Textures

SHEET = "textures/particle/particles"


@dataclass
class Burst:
    """n particles: born, pos, vel, life, size are arrays; tex: (key, image, x, y, w, h) of each frame of its life, or of each particle."""

    kind: str
    born: np.ndarray
    pos: np.ndarray
    vel: np.ndarray
    life: np.ndarray
    size: np.ndarray
    cells: list
    gravity: float = 0.0
    drag: float = 0.0
    colour: tuple = (1.0, 1.0, 1.0)
    flag: int = CUTOUT
    floor: float = -1e9
    by_life: bool = True
    fade: bool = False
    spin: float = 0.0
    wobble: float = 0.0
    image: str | tuple = SHEET
    follow: object = None

    def quads(self, t: float, tx: Textures, right: np.ndarray, up: np.ndarray) -> Quads:
        age = t - self.born
        on = (age >= 0) & (age < self.life)
        if not on.any():
            return Quads.empty()
        a, n = age[on], int(on.sum())
        k = (1 - np.exp(-self.drag * a)) / self.drag if self.drag else a
        p = self.pos[on] + self.vel[on] * k[:, None]
        p[:, 1] -= 0.5 * self.gravity * a * a
        if self.wobble:
            ph = np.arange(len(age))[on] * 2.4
            p[:, 0] += np.sin(a * 2.2 + ph) * self.wobble
            p[:, 2] += np.cos(a * 1.7 + ph) * self.wobble
        s = self.size[on]
        p[:, 1] = np.maximum(p[:, 1], self.floor + s * 0.5)
        if self.follow is not None:
            p = p + self.follow(t)
        u = a / self.life[on]
        cells = np.array(self.cells, float)
        c = cells[np.minimum((u * len(cells)).astype(int), len(cells) - 1)] if self.by_life else cells[np.arange(len(age))[on] % len(cells)]
        s = s * np.minimum(1, (1 - u) * 4) if self.kind == "shrink" else s
        r, w = right * (s / 2)[:, None], up * (s / 2)[:, None]
        quad = np.stack([p - r - w, p + r - w, p + r + w, p - r + w], 1)
        x, y, ww, hh = c.T
        e = 0.01
        uv = np.stack([np.stack([x + e, y + hh - e], 1), np.stack([x + ww - e, y + hh - e], 1), np.stack([x + ww - e, y + e], 1), np.stack([x + e, y + e], 1)], 1)
        tint = np.ones((n, 4))
        tint[:, :3] = self.colour
        if self.fade:
            tint[:, 3] = np.minimum(1, (1 - u) * 2.5)
        key = self.image if isinstance(self.image, str) else self.image[0]
        tex = tx.names.get(key)
        if tex is None:
            tex = tx.add(key, assets.image(key) if isinstance(self.image, str) else self.image[1])
        return Quads.make(quad, uv, tex, tint=tint, flag=self.flag | TWOSIDED | FLAT | NOSHADOW, light=(0.95, 0.2, 1.0))


def _cells(row: int, cols) -> list:
    return [(c * 8, row * 8, 8, 8) for c in cols]


SMOKE = _cells(0, range(7, -1, -1))
KINDS = {
    "smoke": {"cells": SMOKE, "life": (0.8, 1.6), "speed": 0.35, "up": 0.7, "size": (0.25, 0.5), "colour": (0.13, 0.13, 0.13), "drag": 1.0},
    "poof": {"cells": SMOKE, "life": (0.5, 1.0), "speed": 1.4, "up": 0.3, "size": (0.3, 0.6), "colour": (0.5, 0.5, 0.5), "drag": 3.0},
    "flame": {"cells": _cells(3, [0]), "life": (0.5, 1.0), "speed": 0.2, "up": 0.6, "size": (0.12, 0.25), "flag": CUTOUT | GLOW, "kind": "shrink"},
    "soul": {"cells": _cells(3, [2]), "life": (0.5, 1.0), "speed": 0.2, "up": 0.6, "size": (0.12, 0.25), "flag": CUTOUT | GLOW, "kind": "shrink"},
    "lava": {"cells": _cells(3, [1]), "life": (0.7, 1.4), "speed": 1.8, "up": 3.0, "size": (0.1, 0.2), "gravity": 9.0, "flag": CUTOUT | GLOW},
    "heart": {"cells": _cells(5, [0]), "life": (0.9, 1.5), "speed": 0.35, "up": 0.9, "size": (0.25, 0.4), "drag": 1.0, "flag": CUTOUT | GLOW},
    "angry": {"cells": _cells(5, [1]), "life": (0.9, 1.4), "speed": 0.2, "up": 0.6, "size": (0.3, 0.4), "flag": CUTOUT | GLOW},
    "happy": {"cells": _cells(5, [2]), "life": (0.7, 1.4), "speed": 0.25, "up": 0.25, "size": (0.15, 0.28), "flag": CUTOUT | GLOW},
    "crit": {"cells": _cells(4, [1]), "life": (0.3, 0.7), "speed": 3.0, "up": 1.0, "size": (0.12, 0.25), "drag": 3.0, "gravity": 3.0, "flag": CUTOUT | GLOW},
    "spark": {"cells": _cells(9, range(7, -1, -1)), "life": (0.4, 1.1), "speed": 5.0, "up": 1.0, "size": (0.15, 0.3), "drag": 2.5, "gravity": 2.0, "flag": CUTOUT | GLOW},
    "star": {"cells": _cells(6, [2]), "life": (0.5, 1.2), "speed": 1.6, "up": 0.7, "size": (0.15, 0.4), "drag": 2.0, "flag": CUTOUT | GLOW, "kind": "shrink"},
    "bubble": {"cells": _cells(2, [0]), "life": (0.9, 1.8), "speed": 0.15, "up": 1.3, "size": (0.1, 0.25)},
    "portal": {"cells": SMOKE, "life": (0.7, 1.5), "speed": 0.9, "up": 0.2, "size": (0.08, 0.2), "colour": (0.55, 0.12, 0.85), "flag": CUTOUT | GLOW, "drag": 0.8},
    "redstone": {"cells": SMOKE, "life": (0.5, 1.2), "speed": 0.25, "up": 0.2, "size": (0.12, 0.25), "colour": (1.0, 0.03, 0.02), "flag": CUTOUT | GLOW},
    "note": {"cells": _cells(4, [0]), "life": (0.8, 1.2), "speed": 0.3, "up": 1.4, "size": (0.35, 0.45), "colour": (0.35, 1.0, 0.3), "flag": CUTOUT | GLOW},
    "magic": {"cells": _cells(8, range(7, -1, -1)), "life": (0.7, 1.4), "speed": 0.4, "up": 0.7, "size": (0.2, 0.4), "colour": (0.7, 0.3, 1.0), "flag": CUTOUT | GLOW},
    "glyph": {"cells": _cells(14, range(1, 16)) + _cells(15, range(1, 11)), "life": (1.1, 2.0), "speed": 0.15, "up": 0.0, "size": (0.14, 0.24), "colour": (0.75, 0.7, 1.0), "flag": CUTOUT | GLOW, "by_life": False, "kind": "shrink"},
    "spore": {"cells": _cells(0, [1, 2]), "life": (3.0, 6.0), "speed": 0.25, "up": 0.05, "size": (0.05, 0.12), "colour": (0.9, 0.25, 0.2), "flag": CUTOUT | GLOW, "by_life": False},
    "splash": {"cells": _cells(1, [3, 4, 5, 6]), "life": (0.4, 0.8), "speed": 1.6, "up": 3.0, "size": (0.15, 0.3), "gravity": 12.0, "by_life": False},
}


def burst(kind: str, pos, at: float, *, count: int = 20, spread: float = 0.4, seconds: float = 0.0, seed: int = 1, colour=None, size: float = 1.0, speed: float = 1.0, floor: float = -1e9,
          follow=None, to=None) -> Burst:
    """A cloud of particles. seconds: they keep being born during that time (0 = all at once). spread: a number, or one for each axis. to: they fly to this point."""
    if kind not in KINDS:
        raise ValueError(assets.suggest(kind, KINDS, "particle"))
    k = KINDS[kind]
    r = np.random.default_rng(seed + int(abs(at) * 1000))
    d = r.normal(size=(count, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    v = d * k["speed"] * r.uniform(0.4, 1.0, (count, 1)) * speed
    v[:, 1] += k["up"] * r.uniform(0.6, 1.2, count) * speed
    life, p = r.uniform(*k["life"], count), np.asarray(pos, float) + r.uniform(-1, 1, (count, 3)) * spread
    drag = k.get("drag", 0.0) if to is None else 0.0
    if to is not None:
        v = (np.asarray(to, float) - p) / life[:, None]
    return Burst(k.get("kind", kind), at + r.uniform(0, 1, count) * seconds, p, v, life, r.uniform(*k["size"], count) * size,
                 k["cells"], k.get("gravity", 0.0), drag, tuple(colour or k.get("colour", (1, 1, 1))), k.get("flag", CUTOUT), floor, k.get("by_life", True), follow=follow)


def bits(image_path: str | tuple, pos, at: float, *, count: int = 30, tint=(1, 1, 1), seed: int = 1, power: float = 1.0, floor: float = -1e9) -> Burst:
    """Pieces of a block that breaks: small squares of its own texture."""
    r = np.random.default_rng(seed + int(at * 1000))
    v = r.uniform(-1, 1, (count, 3)) * (1.7 * power, 0.9 * power, 1.7 * power)
    v[:, 1] += 1.7 * power
    cells = [(int(x), int(y), 4, 4) for x, y in r.integers(0, 12, (16, 2))]
    return Burst("bits", np.full(count, at), np.asarray(pos, float) + r.uniform(-0.45, 0.45, (count, 3)), v, r.uniform(0.5, 1.2, count), r.uniform(0.09, 0.2, count), cells, 16.0, 0.4, tuple(tint[:3]),
                 CUTOUT, floor, False, image=image_path)


def explosion(pos, at: float, power: float = 3.0, seed: int = 1) -> list[Burst]:
    r = np.random.default_rng(seed)
    n = int(9 * power)
    p = np.asarray(pos, float) + r.normal(0, power * 0.33, (n, 3))
    g = r.uniform(0.55, 1.0, n)
    puffs = Burst("explosion", at + r.uniform(0, 0.28, n), p, np.zeros((n, 3)), r.uniform(0.4, 0.75, n), r.uniform(1.4, 3.0, n) * power / 3, _cells(10, range(16)), colour=(0.8, 0.76, 0.72), flag=BLEND | GLOW)
    puffs.size *= g
    return [puffs, burst("smoke", pos, at + 0.05, count=int(26 * power), spread=power * 0.45, seed=seed, size=2.0, speed=2.2, colour=(0.2, 0.2, 0.2)),
            burst("poof", pos, at, count=int(18 * power), spread=power * 0.3, seed=seed + 1, size=1.7, speed=3.0), burst("lava", pos, at, count=int(6 * power), spread=0.4, seed=seed, speed=1.8)]


def weather(kind: str, centre, t: float, tx: Textures, right: np.ndarray, strength: float = 1.0) -> Quads:
    """Rain or snow around the camera."""
    if strength <= 0:
        return Quads.empty()
    n = int(900 * strength)
    r = np.random.default_rng(7)
    box = np.array([26.0, 16.0, 26.0])
    p0, sp = r.uniform(0, 1, (n, 3)) * box, r.uniform(0.85, 1.15, n)
    fall = 19.0 if kind == "rain" else 2.3
    p = p0.copy()
    p[:, 1] -= t * fall * sp
    if kind == "snow":
        p[:, 0] += np.sin(t * 1.3 + p0[:, 2]) * 0.5
    c = np.asarray(centre, float)
    p = (p - c) % box - box / 2 + c
    w, h = (0.035, 0.85) if kind == "rain" else (0.09, 0.09)
    a, b = right * w / 2, np.array([0, h / 2, 0])
    quad = np.stack([p - a - b, p + a - b, p + a + b, p - a + b], 1)
    tex = tx.add("white", np.full((16, 16, 4), 255, np.uint8))
    tint = (0.35, 0.5, 0.9, 0.42) if kind == "rain" else (1, 1, 1, 0.9)
    near = np.linalg.norm(p - c, axis=1) > 1.6
    return Quads.make(quad[near], ((0, 1), (1, 1), (1, 0), (0, 0)), tex, tint=tint, flag=BLEND | FLAT | TWOSIDED | NOSHADOW, light=(0.9, 0.1, 1.0))


__all__ = ["KINDS", "SHEET", "Burst", "bits", "burst", "explosion", "weather"]
