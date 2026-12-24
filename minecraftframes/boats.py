"""Boats and rafts. The assets have their textures but not their shape, which is inside the game: here it is, piece by piece.

Each piece: name, where it is joined (x, y down, z), how it is turned (degrees), and its boxes (corner, size, texel).
"""

from __future__ import annotations

import math

HULL = [
    ("bottom", (0, 3, 1), (90, 0, 0), [((-14, -9, -3), (28, 16, 3), (0, 0))]),
    ("back", (-15, 4, 4), (0, 270, 0), [((-13, -7, -1), (18, 6, 2), (0, 19))]),
    ("front", (15, 4, 0), (0, 90, 0), [((-8, -7, -1), (16, 6, 2), (0, 27))]),
    ("right", (0, 4, -9), (0, 180, 0), [((-14, -7, -1), (28, 6, 2), (0, 35))]),
    ("left", (0, 4, 9), (0, 0, 0), [((-14, -7, -1), (28, 6, 2), (0, 43))]),
]
RAFT = [("bottom", (0, -2.1, 1), (90, 0, 0), [((-14, -11, -4), (28, 20, 4), (0, 0)), ((-14, -9, -8), (28, 16, 4), (0, 0))])]


def _paddles(left: tuple[int, int], right: tuple[int, int], y: float) -> list:
    boxes = lambda uv: [((-1, 0, -5), (2, 2, 18), uv), ((-1.001, -3, 8), (1, 6, 7), uv)]
    return [("paddle_left", (3, y, 9), (0, 0, 11.25), boxes(left)), ("paddle_right", (3, y, -9), (0, 180, 11.25), boxes(right))]


def _chest(up: float) -> list:
    return [("chest", (-2, -5 - up, -6), (0, -90, 0), [((0, 0, 0), (12, 8, 12), (0, 76))]), ("lid", (-2, -9 - up, -6), (0, -90, 0), [((0, 0, 0), (12, 4, 12), (0, 59))]),
            ("lock", (-1, -6 - up, -1), (0, -90, 0), [((0, 0, 0), (2, 4, 1), (0, 59))])]


def shape(raft: bool, chest: bool) -> tuple[tuple[int, int], dict[str, dict]]:
    """(texture size, bones), as `mobs.geometry` gives them. Its bow looks north, like the face of a mob, and its bottom is at 0."""
    parts = (RAFT + _paddles((0, 24), (40, 24), -4) if raft else HULL + _paddles((62, 0), (62, 20), -5)) + (_chest(5.1 if raft else 0) if chest else [])
    low = 5.9 if raft else 6.0
    bones: dict[str, dict] = {"boat": {"name": "boat", "pivot": [0, 0, 0], "rotation": [0, 90, 0]}}
    for name, (px, py, pz), turn, boxes in parts:
        cubes = [{"origin": [px + a, low - (py + b) - h, pz + c], "size": [w, h, d], "uv": list(uv)} for (a, b, c), (w, h, d), uv in boxes]
        bones[name] = {"name": name, "parent": "boat", "pivot": [px, low - py, pz], "rotation": list(turn), "cubes": cubes}
    return (128, 128 if chest else 64), bones


def row(far: float) -> dict[str, dict]:
    """The turn of the paddles after going `far` (it is counted as the steps of a mob)."""
    a = far * 0.5
    x, y = -37.5 + 22.5 * math.sin(a), 45 * math.sin(a + 1)
    return {"paddle_left": {"rotation": (x, y, 0)}, "paddle_right": {"rotation": (x, -y, 0)}}
