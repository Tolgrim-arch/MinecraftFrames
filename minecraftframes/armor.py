"""Armour and elytra over the body of who can wear them: the models, textures and poses of the game's own files."""

from __future__ import annotations

import math
from functools import lru_cache
from typing import ClassVar

import numpy as np

from minecraftframes import assets
from minecraftframes.mobs import Model, _hex, _rot, geometry
from minecraftframes.raster import CUTOUT, TWOSIDED, Quads, Textures

# those whose body has the measures of the armour of a player
WEARERS = {"player", "zombie", "husk", "drowned", "skeleton", "stray", "bogged", "wither_skeleton", "armor_stand"}
SLOTS = ("helmet", "chestplate", "leggings", "boots")
# material -> the start of the name of its textures
MATERIALS = {"leather": "leather", "chainmail": "chain", "iron": "iron", "golden": "gold", "diamond": "diamond", "netherite": "netherite", "copper": "copper"}
ALIASES = {"chain": "chainmail", "gold": "golden"}
LEATHER = "#A06540"
ELYTRA_BACK = 2.0               # sixteenths: the wings hang behind the back and not in the middle of the body


def piece(slot: str, value) -> str | None:
    """The name of what goes in a slot: a material, "elytra" or None. Accepts "diamond" and "diamond_helmet"."""
    if value is None or value == "none":
        return None
    name = str(value)
    if name == "elytra":
        if slot != "chestplate":
            raise ValueError(f'the elytra goes in the chest: chestplate="elytra", not {slot}="elytra"')
        return name
    if name in ("turtle", "turtle_helmet", "turtle_shell"):
        if slot != "helmet":
            raise ValueError('there is only a turtle helmet: helmet="turtle"')
        return "turtle"
    material, _, rest = name.partition("_")
    if rest and rest != slot:
        raise ValueError(f"{name!r} does not go in {slot}: use {slot}={material!r}")
    material = ALIASES.get(material, material)
    if material not in MATERIALS:
        raise ValueError(assets.suggest(material, [*MATERIALS, "turtle", "elytra"], "armor"))
    return material


def outfit(armor=None, **slots) -> dict[str, str | None]:
    """slot -> what changes in it. armor: the four pieces at once; a slot said by itself wins. Only the slots that were said."""
    out = {}
    if armor is not None:
        if armor in ("elytra", "turtle"):
            raise ValueError(f'"{armor}" is one piece: ' + ('chestplate="elytra"' if armor == "elytra" else 'helmet="turtle"'))
        out = {s: piece(s, armor) for s in SLOTS}
    out.update({s: piece(s, v) for s, v in slots.items() if v is not None})
    return out


def describe() -> str:
    """For `assets mobs player`: what it can wear."""
    return (f"armor: {', '.join(MATERIALS)} (the four pieces)\n"
            f"helmet, chestplate, leggings, boots: one piece each, or \"none\"; helmet also turtle, chestplate also elytra\n"
            "dye: the colour of the leather armor, such as \"red\" or #RRGGBB")


@lru_cache(maxsize=64)
def _picture(material: str, layer: int, dye: str | None) -> np.ndarray:
    if material == "turtle":
        return assets.image("textures/models/armor/turtle_1")
    im = assets.image(f"textures/models/armor/{MATERIALS[material]}_{layer}")
    if material != "leather":
        return im
    # in the leather, a full opacity is what takes the dye, and an opacity of 1 the straps, that keep their colour
    im = im.copy()
    dyed = im[..., 3] == 255
    im[dyed, :3] = (im[dyed, :3] * np.array(_hex(dye or LEATHER))).astype(np.uint8)
    im[im[..., 3] > 0, 3] = 255
    return im


def _quads(model: Model, tx: Textures, shape: str, key: tuple, im: np.ndarray, bones: dict | None = None) -> tuple[Quads, np.ndarray]:
    size, found = geometry(shape)
    index = {b: i for i, b in enumerate(model.order)}
    found = {b: v for b, v in (bones or found).items() if b in index}
    p, uv, own = model._cubes(found, size, (im.shape[1], im.shape[0]), index, False)
    return Quads.make(p, uv, tx.add(key, im), flag=TWOSIDED | CUTOUT), own


def worn(model: Model, tx: Textures, slot: str, name: str, dye: str | None, m: np.ndarray, matrices: np.ndarray) -> Quads:
    """One piece of armour, in the world. m: where the body stands. matrices: those of its bones now."""
    layer = 2 if slot == "leggings" else 1
    dye = dye if name == "leather" else None
    q, own = _quads(model, tx, f"geometry.player.armor.{slot}", ("armor", name, layer, dye), _picture(name, layer, dye))
    b = matrices.copy()
    b[:, :3, 3] /= 16
    all_ = m @ b
    return q.with_(p=(np.einsum("nij,nkj->nki", all_[own][:, :3, :3], q.p) + all_[own][:, None, :3, 3]).astype(np.float32))


# rotation, position of the left wing in the poses of animation.elytra.*; the right one is its mirror
_REST = ((15.0, 0.0, -13.0), (4.5, 4.0, -2.0))
_SNEAK = ((20.0, -15.0, -45.0), (2.0, 3.0, -2.0))
_SWIM = ((0.0, 0.0, -15.0), (5.0, 2.0, -2.0))
# open, the wings come from the shoulders and meet over the back: with the position of the game, mirrored as here, ten sixteenths of body showed between them
_OPEN = (-3.0, 0.0, -2.0)


def wings(glide: float = 0.0, ratio: float = 1.0, sneak: float = 0.0, swim: float = 0.0) -> tuple[tuple, tuple]:
    """(rotation, position) of the left wing. glide, sneak, swim: how much of each pose, 0..1. ratio: 1 gliding level, 0 diving straight down."""
    open_ = ((15.0 + 5.0 * ratio, 0.0, -15.0 - 75.0 * ratio), _OPEN)
    rot, pos = _REST
    for (r, p), k in ((_SNEAK, sneak), (_SWIM, swim), (open_, glide)):
        rot = tuple(a + (b - a) * k for a, b in zip(rot, r, strict=True))
        pos = tuple(a + (b - a) * k for a, b in zip(pos, p, strict=True))
    return rot, pos


def elytra(tx: Textures, m: np.ndarray, body: np.ndarray, rot: tuple, pos: tuple) -> Quads:
    """The two wings. body: the matrix of the bone of the body. rot, pos: of the left wing."""
    size, bones = geometry("geometry.elytra")
    im = assets.image("textures/models/armor/elytra")
    tex = tx.add(("armor", "elytra"), im)
    pivot = np.array([0.0, 24.0, 0.0])
    grown = np.diag([1.067, 1.067, 1.067, 1.0])
    grown[:3, 3] = pivot - grown[:3, :3] @ pivot
    out = []
    for side, s in (("left_wing", 1), ("right_wing", -1)):
        p, uv, _ = Model._cubes(_Bare, {side: bones[side]}, size, (im.shape[1], im.shape[0]), {side: 0}, False)
        w = np.eye(4)
        w[:3, :3] = _rot(rot[0], rot[1] * s, rot[2] * s) * (1.0, 1.0, 2.0)
        w[:3, 3] = pivot + np.array([-pos[0] * s, pos[1], pos[2] + ELYTRA_BACK]) - w[:3, :3] @ pivot
        full = body @ grown @ w
        full[:3, 3] /= 16
        full = m @ full
        q = Quads.make(p, uv, tex, flag=TWOSIDED | CUTOUT)
        out.append(q.with_(p=(q.p @ full[:3, :3].T + full[:3, 3]).astype(np.float32)))
    return Quads.join(out)


class _Bare:
    """What Model._cubes needs of a model that is only cubes."""

    name = "elytra"
    pivot: ClassVar[dict] = {}
    _pivot = staticmethod(Model._pivot)


def descent(direction) -> float:
    """How open the wings are for a direction of flight: 1 level or climbing, less the steeper it dives."""
    d = np.asarray(direction, float)
    n = float(np.linalg.norm(d))
    if n < 1e-6 or d[1] >= 0:
        return 1.0
    return 1.0 - math.pow(min(1.0, -d[1] / n), 1.5)
