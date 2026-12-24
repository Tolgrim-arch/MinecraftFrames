"""The dragon of the End. Its file only has loose pieces (one vertebra, one wing, one leg): the game assembles them in its own code, and this does the same.

Coordinates of the models here: sixteenths of a block, x mirrored, y up.
"""

from __future__ import annotations

import math

import numpy as np

NECK, TAIL = 5, 12
LIFT = 20.0                                                                    # so that its feet, when it glides, are over its position


def assemble(bones: dict) -> dict:
    """The bones it really has: neck and tail repeat one vertebra, and the left side repeats the right one."""
    out = {b: {k: v for k, v in bones[b].items() if k != "parent"} for b in ("body", "head", "jaw")}
    for i in range(NECK):
        out[f"neck{i}"] = bones["neck"]
    for i in range(TAIL):
        out[f"tail{i}"] = bones["neck"]
    for b in ("wing", "wingtip", "frontleg", "frontlegtip", "frontfoot", "rearleg", "rearlegtip", "rearfoot"):
        out[b] = bones[b]
        out[f"left_{b}"] = bones[b]
    return out


def _at(x: float, y: float, z: float, rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> np.ndarray:
    """A joint as the game writes it, with y down and radians."""
    a, b, c = -rx, -ry, rz
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    m = np.eye(4)
    m[:3, :3] = np.array([[cc * cb, cc * sb * sa - sc * ca, cc * sb * ca + sc * sa], [sc * cb, sc * sb * sa + cc * ca, sc * sb * ca - cc * sa], [-sb, cb * sa, cb * ca]])
    m[:3, 3] = -x, -y, z
    return m


def matrices(order: list[str], pivot: dict, flap: float, t: float, look: tuple[float, float] = (0.0, 0.0), roar: float = 0.0) -> dict[str, np.ndarray]:
    """flap: beats of the wings. look: the turn of the head, in degrees (down, to its right). roar: 0..1, how open the mouth is."""
    f = flap * math.tau
    y = math.sin(f - 1) + 1
    y = (y * y + y * 2) * 0.05
    base = _at(0, (y - 2) * 16 - LIFT, -48, math.radians(y * 2))
    joint: dict[str, np.ndarray] = {}
    py, pz, px = 20.0, -12.0, 0.0
    for i in range(NECK):
        rx = math.cos(i * 0.45 + f) * 0.15 + math.radians(look[0]) * 0.12
        ry = math.radians(look[1]) * i / NECK * 0.6
        joint[f"neck{i}"] = base @ _at(px, py, pz, rx, ry)
        py += math.sin(rx) * 10
        pz -= math.cos(ry) * math.cos(rx) * 10
        px -= math.sin(ry) * math.cos(rx) * 10
    joint["head"] = base @ _at(px, py, pz, math.radians(look[0]) * 0.8, math.radians(look[1]) * 0.8)
    joint["jaw"] = joint["head"] @ _at(0, 4, -8, max((math.sin(f) + 1) * 0.12, roar * 0.75))
    body = base @ _at(0, 16, 0)
    joint["body"] = body @ _at(0, 4, 8)
    mirror = np.diag([-1.0, 1, 1, 1])
    for side, m in (("", np.eye(4)), ("left_", mirror)):
        w = body @ m @ _at(-12, 5, 2, 0.125 - math.cos(f) * 0.2, 0.25, (math.sin(f) + 0.125) * 0.8)
        joint[f"{side}wing"] = w
        joint[f"{side}wingtip"] = w @ _at(-56, 0, 0, 0, 0, -(math.sin(f + 2) + 0.5) * 0.75)
        a = body @ m @ _at(-12, 20, 2, 1.3 + y * 0.1)
        joint[f"{side}frontleg"] = a
        joint[f"{side}frontlegtip"] = a @ _at(0, 20, -1, -0.5 - y * 0.1)
        joint[f"{side}frontfoot"] = joint[f"{side}frontlegtip"] @ _at(0, 23, 0, 0.75 + y * 0.1)
        a = body @ m @ _at(-16, 16, 42, 1.0 + y * 0.1)
        joint[f"{side}rearleg"] = a
        joint[f"{side}rearlegtip"] = a @ _at(0, 32, -4, 0.5 + y * 0.1)
        joint[f"{side}rearfoot"] = joint[f"{side}rearlegtip"] @ _at(0, 31, 4, 0.75 + y * 0.1)
    py, pz, px, bend = 26.0, 60.0, 0.0, 0.0
    for i in range(TAIL):
        bend += math.sin(i * 0.45 + f) * 0.05
        ry = math.pi + math.sin(t * 0.9 - i * 0.25) * 0.035 * i
        joint[f"tail{i}"] = base @ _at(px, py, pz, bend, ry)
        py += math.sin(bend) * 10
        pz -= math.cos(ry) * math.cos(bend) * 10
        px -= math.sin(ry) * math.cos(bend) * 10
    out = {}
    for b in order:
        back = np.eye(4)
        back[:3, 3] = -np.asarray(pivot[b], float)
        out[b] = joint[b] @ back
    return out
