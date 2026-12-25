"""Small shapes of one colour, for what has no picture: the float and the line of a fishing rod."""

from __future__ import annotations

import numpy as np

from minecraftframes.blocks import linear
from minecraftframes.raster import NOSHADOW, TWOSIDED, Quads, Textures

_FACES = np.array([[(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], [(0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0)], [(1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0)], [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],
                   [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)], [(1, 0, 1), (1, 0, 0), (1, 1, 0), (1, 1, 1)]], float)


def _white(tx: Textures) -> int:
    return tx.add("plain white", np.full((16, 16, 4), 255, np.uint8))


def boxes(tx: Textures, parts: list[tuple]) -> Quads:
    """parts: (x, y, z, width, height, depth, colour) by the middle of each box, in sixteenths."""
    out = []
    for x, y, z, w, h, d, c in parts:
        p = (_FACES * (w, h, d) + (x - w / 2, y - h / 2, z - d / 2)) / 16
        out.append(Quads.make(p, ((0, 16), (16, 16), (16, 0), (0, 0)), _white(tx), tint=(*linear(c), 1)))
    return Quads.join(out)


def ribbon(tx: Textures, points: np.ndarray, colour: str, wide: float) -> Quads:
    """A thread through some points, as thick as `wide`, seen from every side."""
    a, b = points[:-1], points[1:]
    side = np.cross(b - a, (0.31, 0.11, 0.94))
    side *= wide / 2 / (np.linalg.norm(side, axis=1, keepdims=True) + 1e-9)
    up = np.cross(b - a, side)
    up *= wide / 2 / (np.linalg.norm(up, axis=1, keepdims=True) + 1e-9)
    q = np.concatenate([np.stack([a - s, b - s, b + s, a + s], 1) for s in (side, up)])
    return Quads.make(q, ((0, 0), (1, 0), (1, 1), (0, 1)), _white(tx), tint=(*linear(colour), 1), flag=TWOSIDED | NOSHADOW)
