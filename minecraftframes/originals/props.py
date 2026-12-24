"""What is held, given and fished in Marea: a rod, coins, pearls, fruit. They are small models made of boxes, so they need no picture."""

from __future__ import annotations

import math

import numpy as np

from minecraftframes.blocks import linear
from minecraftframes.raster import GLOW, Quads, Textures

_FACES = np.array([[(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], [(0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0)], [(1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0)], [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],
                   [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)], [(1, 0, 1), (1, 0, 0), (1, 1, 0), (1, 1, 1)]], float)


def white(tx: Textures) -> int:
    return tx.add("own white", np.full((16, 16, 4), 255, np.uint8))


def boxes(tx: Textures, parts: list[tuple]) -> Quads:
    """parts: (x, y, z, width, height, depth, colour) by the middle of each box, in sixteenths. A colour that ends in "!" shines."""
    out = []
    for x, y, z, w, h, d, c in parts:
        p = (_FACES * (w, h, d) + (x - w / 2, y - h / 2, z - d / 2)) / 16
        out.append(Quads.make(p, ((0, 16), (16, 16), (16, 0), (0, 0)), white(tx), tint=(*linear(c.rstrip("!")), 1), flag=GLOW if c.endswith("!") else 0))
    return Quads.join(out)


def _disc(r: float, thick: float, colour: str, z: float = 0.0) -> list[tuple]:
    """A round plate that looks south, by rows."""
    return [(0, y + 0.5, z, 2 * math.sqrt(max(r * r - (y + 0.5) ** 2, 0.2)), 1, thick, colour) for y in range(-math.floor(r), math.floor(r))]


def _ball(r: float, colour: str) -> list[tuple]:
    return [(0, y + 0.5, 0, 2 * k, 1, 2 * k, colour) for y in range(-math.floor(r), math.floor(r)) if (k := math.sqrt(max(r * r - (y + 0.5) ** 2, 0.2)))]


ROD = 25.0                                                                     # how long it is, in sixteenths
PROPS: dict[str, tuple[str, list[tuple]]] = {
    "reed_rod": ("caña de pescar", [(0, 0, 0, 1.5, 1.5, 7, "#7C3B24"), (0, 0, -9, 1.1, 1.1, 11, "#C9A24E"), (0, 0, -18, 0.7, 0.7, 10, "#E2C478"), (0, -1.5, -2.6, 1.4, 1.8, 1.8, "#EE6A5B"), (0, 0.6, -ROD + 2.4, 0.9, 0.9, 0.9, "#1F9A92")]),
    "shell_coin": ("moneda con forma de concha", [*_disc(4, 1.4, "#E9A93A"), *_disc(3, 2.0, "#FFD978"), *[(x, 0.3, 0, 0.6, 4, 2.4, "#C47F22") for x in (-1.6, 0, 1.6)]]),
    "glow_pearl": ("perla que brilla", [*_ball(3.4, "#D77FA6!"), (-1.2, 1.4, 2.2, 1.4, 1.4, 2.2, "#FFF0F6!"), (1.2, 1.4, -2.2, 1.4, 1.4, 2.2, "#FFF0F6!")]),
    "sea_melon": ("fruta de mar", [*_ball(4, "#EE6A5B"), *[(x, 0, 0, 0.8, 7, 7.4, "#FFD978") for x in (-2.2, 0, 2.2)], (0, 5, 0, 1, 2.4, 1, "#348A62"), (1.6, 5.4, 0, 3, 0.7, 1.6, "#58BC80")]),
}


def shape(tx: Textures, name: str) -> Quads:
    return boxes(tx, PROPS[name][1])


def ribbon(tx: Textures, points: np.ndarray, colour: str, wide: float) -> Quads:
    """A thread through some points, as thick as `wide`, seen from every side."""
    a, b = points[:-1], points[1:]
    side = np.cross(b - a, (0.31, 0.11, 0.94))
    side *= wide / 2 / (np.linalg.norm(side, axis=1, keepdims=True) + 1e-9)
    up = np.cross(b - a, side)
    up *= wide / 2 / (np.linalg.norm(up, axis=1, keepdims=True) + 1e-9)
    from minecraftframes.raster import NOSHADOW, TWOSIDED

    q = np.concatenate([np.stack([a - s, b - s, b + s, a + s], 1) for s in (side, up)])
    return Quads.make(q, ((0, 0), (1, 0), (1, 1), (0, 1)), white(tx), tint=(*linear(colour), 1), flag=TWOSIDED | NOSHADOW)
