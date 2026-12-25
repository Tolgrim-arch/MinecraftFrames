"""How the game holds things, in third person. No value here is adjusted by eye.

The "display" transforms are those of the item models of Minecraft Java Edition 1.21.1 (assets/minecraft/models/item/*.json
and block/block.json), and the way from the arm to the item is that of its layer of held items: from the pivot of the arm,
turn -90 on x and 180 on y, then move (1, 2, -10) sixteenths. The Bedrock resource pack that `setup` downloads has neither.
"""

from __future__ import annotations

import math

import numpy as np

# kind -> the right hand, and the left one when the file gives its own: (rotation in degrees, translation in sixteenths, scale)
_GENERATED = ((0, 0, 0), (0, 3, 1), 0.55)
_HANDHELD = ((0, -90, 55), (0, 4, 0.5), 0.85)
DISPLAY = {
    "generated": (_GENERATED, None),
    "handheld": (_HANDHELD, ((0, 90, -55), (0, 4, 0.5), 0.85)),
    "rod": (((0, 90, 55), (0, 4, 2.5), 0.85), ((0, -90, -55), (0, 4, 2.5), 0.85)),
    "bow": (((-80, 260, -40), (-1, -2, 2.5), 0.9), ((-80, -280, 40), (-1, -2, 2.5), 0.9)),
    "crossbow": (((-90, 0, -60), (2, 0.1, -3), 0.9), ((-90, 0, 30), (2, 0.1, -3), 0.9)),
    "block": (((75, 45, 0), (0, 2.5, 0), 0.375), None),
    "shield": (((0, 90, 0), (10, 6, -4), 1.0), ((0, 90, 0), (10, 6, 12), 1.0)),
    "shield_blocking": (((45, 155, 0), (-3.49, 11, -2), 1.0), ((45, 155, 0), (11.51, 7, 2.5), 1.0)),
    "trident": (((0, 60, 0), (11, 17, -2), 1.0), ((0, 60, 0), (3, 17, 12), 1.0)),
    "trident_throwing": (((0, 90, 180), (8, -17, 9), 1.0), ((0, 90, 180), (8, -17, -7), 1.0)),
}
_HANDHELD_NAMES = ("_sword", "_pickaxe", "_axe", "_shovel", "_hoe")
_RODS = ("fishing_rod", "carrot_on_a_stick", "warped_fungus_on_a_stick")


def kind_of(item: str) -> str:
    """Which of the transforms a flat item uses."""
    if item in ("bow", "crossbow"):
        return item
    if item in _RODS:
        return "rod"
    if item.endswith(_HANDHELD_NAMES) or item in ("stick", "bone", "blaze_rod", "breeze_rod", "bamboo", "mace"):
        return "handheld"
    return "generated"


def _turn(axis: int, degrees: float) -> np.ndarray:
    a = math.radians(degrees)
    i, j = (axis + 1) % 3, (axis + 2) % 3
    r = np.eye(4)
    r[i, i] = r[j, j] = math.cos(a)
    r[i, j], r[j, i] = -math.sin(a), math.sin(a)
    return r


def _move(x: float, y: float, z: float) -> np.ndarray:
    r = np.eye(4)
    r[:3, 3] = (x, y, z)
    return r


def display(kind: str, left: bool) -> np.ndarray:
    """From the model of an item (one block, centred) to the hand, as its file says."""
    right, own = DISPLAY[kind]
    (rx, ry, rz), (tx, ty, tz), scale = (own or right) if left else right
    if left:                                                                   # the game mirrors what the left hand reads
        ry, rz, tx = -ry, -rz, -tx
    return _move(tx / 16, ty / 16, tz / 16) @ _turn(0, rx) @ _turn(1, ry) @ _turn(2, rz) @ np.diag([scale, scale, scale, 1.0])


def held(model, bone: str, kind: str) -> np.ndarray:
    """From the model of an item to the model of who holds it, at rest: the matrix of `bone` moves it from there."""
    left = bone.startswith("left")
    side = -1 if left else 1
    name = "left" if left else "right"
    if f"{name}item" in model.pivot:                                           # on a player, this is the pivot of the arm
        pivot = model.pivot[f"{name}item"] - (side, -7, 1)
    elif f"{name}arm" in model.pivot:
        pivot = model.pivot[f"{name}arm"].copy()
    else:                                                                      # crossed arms: in the middle
        pivot = model.pivot[bone] - (1, 0, 0)
    if model.slim:
        pivot = pivot - (side * 0.5, 0, 0)
    ours = np.diag([-1.0, -1.0, 1.0, 1.0])                                     # Java's models have x and y the other way
    return _move(*(pivot / 16)) @ ours @ _turn(0, -90) @ _turn(1, 180) @ _move(side / 16, 2 / 16, -10 / 16) @ display(kind, left)
