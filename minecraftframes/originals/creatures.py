"""The people and the animals of Marea: Lumo and Nerea, the otters that trade, a woolly pig, a mist horse, the lantern manta that guards the fortress, and two fish.

A creature is a list of parts that hang from each other. Sizes are in sixteenths of a block, x to its left, y up, and it looks north (-z). Each cube says how it is painted, whole or by faces,
and its texture is laid out alone, with two texels for each sixteenth.
"""

from __future__ import annotations

import math
import zlib
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from minecraftframes import assets, molang
from minecraftframes.mobs import Model
from minecraftframes.originals.paint import Paint, bands, blend, drawn, edged, plain, spots
from minecraftframes.raster import CUTOUT, GLOW, TWOSIDED, Quads, Textures

DENSITY = 2


def cube(x, y, z, w, h, d, paint: Paint | str, *, glow: bool = False, turn=None, **faces) -> dict:
    """A box by its lowest corner and its size. faces: north, south, east, west, up, down with a paint of their own."""
    return {"origin": [x, y, z], "size": [w, h, d], "paint": paint, "faces": faces, "glow": glow, **({"rotation": list(turn)} if turn else {})}


def bone(name: str, pivot, *cubes: dict, parent: str | None = None, rotation=(0, 0, 0)) -> dict:
    return {"name": name, "pivot": list(pivot), "cubes": list(cubes), "rotation": list(rotation), **({"parent": parent} if parent else {})}


def mirrored(b: dict, name: str) -> dict:
    """The same part on the other side."""
    cubes = [{**c, "origin": [-c["origin"][0] - c["size"][0], *c["origin"][1:]], **({"rotation": [c["rotation"][0], -c["rotation"][1], -c["rotation"][2]]} if "rotation" in c else {})} for c in b["cubes"]]
    p, r = b["pivot"], b["rotation"]
    return {**b, "name": name, "pivot": [-p[0], p[1], p[2]], "rotation": [r[0], -r[1], -r[2]], "cubes": cubes}


@dataclass
class Creature:
    build: Callable[[str], list[dict]]
    about: str
    gait: str                                                                  # biped, trot, fish or manta
    looks: tuple[str, ...] = ("default",)
    seat: tuple[float, float] | None = None                                    # how high one sits on it, and how much ahead
    scale: float = 1.0
    names: tuple[str, ...] = field(default=())


# ------------------------------------------------------------------------------ people
def _face(skin: str, eye: str, brow: str, mouth: str, extra: dict[tuple[int, int], str] | None = None) -> Paint:
    rows = ["." * 18] * 5 + ["...bbb......bbb...", "." * 18, "...wke......ekw...", "...wke......ekw...", "...wee......eew...", "..r............r..", ".rr.....mm.....rr.", ".......m..m.......".replace("m..m", "mmmm"), "." * 18]
    rows = [list(x) for x in rows]
    for (y, x) in extra or {}:
        rows[y][x] = "f"
    return drawn(["".join(x) for x in rows], {"b": brow, "w": "#FFFDF4", "k": "#1C1830", "e": eye, "m": mouth, "r": _mix(skin, "#E8604C", 0.35), "f": next(iter((extra or {"": "#000000"}).values()))}, plain(skin, 3, 0.06))


def _mix(a: str, b: str, k: float) -> str:
    p, q = (np.array([int(c[i : i + 2], 16) for i in (1, 3, 5)]) for c in (a, b))
    return "#" + "".join(f"{int(v):02X}" for v in p * (1 - k) + q * k)


def _limbs(arm: dict, leg: dict) -> list[dict]:
    return [arm, mirrored(arm, "leftarm"), leg, mirrored(leg, "leftleg")]


def lumo(look: str) -> list[dict]:
    """A raincoat too big for him, a crest of white hair and brass goggles."""
    skin, coat, dark = "#7A4A32", {"default": "#E9A820", "storm": "#4C6A8C"}[look], "#3B2A4A"
    coat2 = _mix(coat, "#5A2A10", 0.35)
    cloth, tuft, boot = plain(coat), blend("#FFFFFF", "#B9D3D0"), plain("#F0DFC0")
    front = drawn(["........cc........"] * 3 + ["........cc.k......", "........cc........", "........cc........"] * 5, {"c": coat2, "k": "#F6EFD8"}, cloth)
    arm = bone("rightarm", (-5, 21, 0), cube(-8.5, 12, -2, 4, 10, 4, edged(cloth, coat2, low=3)), cube(-8, 10, -1.5, 3, 2, 3, "#D9573F"), parent="body")
    leg = bone("rightleg", (-2.4, 9, 0), cube(-4.4, 3, -2, 4, 6, 4, dark), cube(-4.9, 0, -3.5, 5, 4, 6, edged(boot, "#C4552F", low=2)))
    return [
        bone("body", (0, 9, 0), cube(-4.5, 11, -2.5, 9, 11, 5, cloth, north=front), cube(-5.5, 7, -3.5, 11, 5, 7, edged(cloth, coat2, low=2), north=edged(front, coat2, low=2)), cube(-4, 17, 2.5, 8, 6, 3, coat2)),
        bone("scarf", (0, 22, 0), cube(-4, 21, -3.5, 8, 2.5, 7, bands("#D9573F", "#F0DFC0", each=2, across=True)), parent="body"),
        bone("scarftail", (2.5, 22, 3), cube(1, 13, 3, 3, 9, 1, bands("#D9573F", "#F0DFC0", each=3)), parent="scarf", rotation=(14, 0, 0)),
        bone("head", (0, 23, 0), cube(-4.5, 23, -4.5, 9, 8, 8.5, skin, north=_face(skin, "#2FA98C", "#D5DED4", "#54241C")),
             cube(-5, 29, -4, 10, 4, 9, tuft), cube(-5, 25, 1, 10, 5, 4, tuft), cube(-3.5, 32, -5.5, 6, 3, 8, tuft, turn=(-14, 0, 8)), cube(0, 33, -1, 4, 3, 6, tuft, turn=(18, 0, -14)), parent="body"),
        bone("goggles", (0, 30, -4), cube(-5.2, 29, -5, 10.4, 1.6, 9.8, "#4A3222"), cube(-4.2, 28.4, -5.9, 3.8, 3, 1.4, edged(plain("#79E0E0"), "#C9922E", 1, 1, 1)), cube(0.4, 28.4, -5.9, 3.8, 3, 1.4, edged(plain("#79E0E0"), "#C9922E", 1, 1, 1)), parent="head"),
        bone("lids", (0, 27.6, -4.6), cube(-3.1, 26, -4.62, 6.2, 1.7, 0.1, skin), parent="head"),
        *_limbs(arm, leg), bone("rightitem", (-6.5, 11, -0.5), parent="rightarm")]


def nerea(look: str) -> list[dict]:
    """A braid down to the waist, a striped jacket, wide trousers, and a shell in her hair."""
    skin, jacket, hair = "#E9B48C", {"default": "#8E6BC4", "reef": "#2D9C8A"}[look], "#28305E"
    cream, coral = "#F6E8CC", "#EE6A5B"
    cloth, lock = bands(jacket, jacket, cream, each=2), blend("#3D4A86", hair)
    arm = bone("rightarm", (-4, 21, 0), cube(-7, 15, -1.75, 3, 7, 3.5, cloth), cube(-6.8, 10, -1.5, 2.6, 5, 3, skin), parent="body")
    leg = bone("rightleg", (-2.2, 11, 0), cube(-4.6, 2.5, -2.5, 4.6, 8.5, 5, edged(plain(coral), "#B8433F", low=2)), cube(-3.8, 0, -3, 3.2, 2.6, 5, "#2D9C8A"))
    freckles = {(10, 5): "#B9764F", (11, 4): "#B9764F", (10, 12): "#B9764F", (11, 13): "#B9764F", (10, 8): "#B9764F"}
    return [
        bone("body", (0, 11, 0), cube(-4, 14, -2.25, 8, 8, 4.5, cloth), cube(-3.6, 11, -2, 7.2, 3, 4, skin), cube(-4.3, 10.4, -2.6, 8.6, 2, 5.2, cream, north=drawn([".......gg.......", ".......gg......."], {"g": "#E0A030"}, plain(cream)))),
        bone("head", (0, 22, 0), cube(-4.5, 22.5, -4, 9, 8, 8, skin, north=_face(skin, "#6A3FB0", hair, "#A83C40", freckles)),
             cube(-5, 28.5, -4.7, 10, 3.4, 9.6, lock), cube(-5, 22.5, 0, 10, 7, 5, lock), cube(-5.2, 27.4, -4.9, 5.4, 2.4, 1.2, lock, turn=(0, 0, 10)), cube(-5.3, 22, -4.2, 1.3, 7, 4, lock), cube(4, 24, -4.2, 1.3, 5, 4, lock), parent="body"),
        bone("shell", (4.6, 29, -2), cube(4.7, 27.6, -3.4, 1.4, 3.2, 3.6, bands("#FFC2B8", "#F58E86", each=2, across=True)), parent="head", rotation=(18, 0, 0)),
        bone("lids", (0, 27.1, -4.1), cube(-3.1, 25.5, -4.12, 6.2, 1.7, 0.1, skin), parent="head"),
        bone("braid1", (0, 26, 4.5), cube(-2, 20, 3.5, 4, 7, 3.4, lock), parent="head", rotation=(8, 0, 0)),
        bone("braid2", (0, 20.4, 5.2), cube(-1.8, 14.6, 3.7, 3.6, 6, 3, lock), cube(-2, 19.8, 3.5, 4, 1, 3.4, coral), parent="braid1"),
        bone("braid3", (0, 15, 5.2), cube(-1.5, 10, 4, 3, 5, 2.4, lock), cube(-1.8, 9, 3.7, 3.6, 1.4, 3, "#F0B53C"), parent="braid2"),
        *_limbs(arm, leg), bone("rightitem", (-5.5, 10.5, -0.5), parent="rightarm")]


def otter(look: str) -> list[dict]:
    """A trader: a straw hat, a poncho of the colour of its trade, and a bag."""
    main, trim = {"default": ("#3F63B8", "#F2C14E"), "saffron": ("#E58A1F", "#7A2E5A"), "moss": ("#5E8C3A", "#F3E3B5")}[look]
    fur, belly, straw = plain("#7B5236", 8), plain("#D9BC94", 6), bands("#E6C878", "#D3AE5C", each=1)
    poncho = edged(bands(main, main, main, trim, each=2), trim, low=1)
    face = drawn(["." * 18] * 4 + ["....kk......kk....", "....kh......hk....", "....kk......kk....", "." * 18], {"k": "#20140F", "h": "#FFFFFF"}, fur)
    arm = bone("rightarm", (-5, 16, 0), cube(-7.4, 7, -1.6, 3, 10, 3.2, fur), parent="body")
    leg = bone("rightleg", (-2.6, 4, 0), cube(-4.8, 0, -2, 4, 4, 4, fur), cube(-5, 0, -4.4, 4.4, 1.2, 3, "#5B3A26"))
    return [
        bone("body", (0, 4, 0), cube(-4.5, 3, -3.5, 9, 15, 7, fur, north=belly), cube(-5.5, 10, -4.5, 11, 8, 9, poncho), cube(4.6, 5, -2.5, 2.6, 5, 5, edged(plain("#8A4B2C"), "#E6C878", top=2, low=0))),
        bone("tail", (0, 5, 3), cube(-2.5, 3.4, 3, 5, 2.4, 7, fur), parent="body", rotation=(14, 0, 0)), bone("tailtip", (0, 4.6, 10), cube(-1.8, 3.7, 9.6, 3.6, 1.8, 6, fur), parent="tail", rotation=(-20, 0, 0)),
        bone("head", (0, 18, 0), cube(-4.5, 18, -4.5, 9, 7, 8, fur, north=face), cube(-2.8, 18.4, -6.6, 5.6, 3.4, 2.4, belly), cube(-1.1, 20.8, -7, 2.2, 1.4, 1, "#20140F"), cube(-5.6, 22, -0.5, 1.6, 2.4, 2.4, fur), cube(4, 22, -0.5, 1.6, 2.4, 2.4, fur),
             cube(-6.4, 19.6, -5.6, 4, 0.3, 0.3, "#F4EAD8"), cube(2.4, 19.6, -5.6, 4, 0.3, 0.3, "#F4EAD8"), parent="body"),
        bone("hat", (0, 25, 0), cube(-7.5, 24.6, -7.5, 15, 1, 15, straw), cube(-4, 25.4, -4, 8, 3.4, 8, edged(straw, main, low=3)), parent="head", rotation=(5, 0, 5)),
        *_limbs(arm, leg), bone("rightitem", (-5.9, 7.6, -0.8), parent="rightarm")]


# ------------------------------------------------------------------------------ mounts
def woolly_pig(look: str) -> list[dict]:
    """Cream with caramel patches, a mane of wool, hanging ears, small tusks and a quilted seat."""
    base, mark = {"default": ("#F1DDBB", "#A8622E"), "ink": ("#C9C2CF", "#3A3148")}[look]
    coat, wool, quilt = spots(base, mark, 0.36), spots("#FFF8E8", "#E8D3AC", 0.4, 3), edged(bands("#1F8A84", "#1F8A84", "#F4D06F", each=3, across=True), "#F4D06F", low=2)
    nose = drawn(["............", ".kk......kk.".replace("......", "...."), ".kk....kk.", "." * 10], {"k": "#7A3430"}, plain("#E58C82"))
    face = drawn(["." * 20] * 4 + ["...kk..........kk...", "...kh..........hk...", "...kk..........kk..."], {"k": "#2A1712", "h": "#FFFFFF"}, spots(base, mark, 0.25))
    legs = []
    for name, x, z in (("rightfrontleg", -5, -6), ("rightbackleg", -5, 6)):
        b = bone(name, (x + 1.8, 7, z), cube(x, 1.6, z - 1.8, 3.6, 6, 3.6, coat), cube(x - 0.2, 0, z - 2, 4, 1.8, 4, "#4A2E26"))
        legs += [b, mirrored(b, name.replace("right", "left"))]
    ear = bone("rightear", (-3.6, 17, -11), cube(-7, 12.4, -12, 3.4, 5, 1.2, mark, turn=(0, 0, -16)), parent="head")
    return [
        bone("body", (0, 10, 0), cube(-6, 6, -9, 12, 10.5, 18, coat), cube(-6.8, 7, -10.5, 13.6, 11, 5.5, wool), cube(-3.5, 17, -10, 7, 2.4, 5, wool)),
        bone("saddle", (0, 16, 1), cube(-6.6, 9.5, -3.5, 13.2, 7.6, 9.5, quilt, up=quilt), cube(-3.6, 16.6, -2.5, 7.2, 1.6, 7.5, "#7C3B24"), cube(-3.6, 17.6, 4, 7.2, 2, 1.4, "#7C3B24"), cube(6.4, 7.5, 0, 2.4, 5, 5, edged(plain("#B06A35"), "#F4D06F", top=2)), parent="body"),
        bone("head", (0, 12.5, -9.5), cube(-5, 8.5, -17, 10, 9, 7.5, spots(base, mark, 0.25), north=face), cube(-2.5, 9.2, -20, 5, 4.4, 3.2, "#E58C82", north=nose), cube(-3.8, 9, -19, 1.1, 2.6, 1.1, "#FFFBEA"), cube(2.7, 9, -19, 1.1, 2.6, 1.1, "#FFFBEA"), cube(-3, 17, -15, 6, 2, 5, wool), parent="body"),
        ear, mirrored(ear, "leftear"),
        bone("tail", (0, 14, 9), cube(-0.7, 13, 9, 1.4, 1.4, 3, mark), cube(-0.7, 14, 11, 1.4, 3, 1.4, mark), cube(-0.7, 16, 9.4, 1.4, 1.4, 2, mark), parent="body"), *legs]


def mist_horse(look: str) -> list[dict]:
    """Blue as the fog, with a mane that ends in light, wide feathered hooves and a crescent on its brow."""
    base, dark = {"default": ("#7F9DB8", "#26345C"), "ember": ("#C98A62", "#5A1F2C")}[look]
    pale = _mix(base, "#FFFFFF", 0.55)
    coat, mane, cloth = spots(base, _mix(base, "#FFFFFF", 0.3), 0.3, 4), blend(dark, _mix(dark, "#8FF0E0", 0.6)), edged(bands("#F2B632", "#F2B632", "#C8412F", each=4), "#C8412F", low=2)
    brow = drawn(["....cc....", "...cc.....", "...cc.....", "....cc...."], {"c": "#FFF7D8"}, coat)
    side = drawn(["." * 14] * 3 + ["....kkk.......", "....khk......."], {"k": "#141428", "h": "#FFFFFF"}, coat)
    legs = []
    for name, x, z in (("rightfrontleg", -4.6, -8), ("rightbackleg", -4.6, 8.5)):
        b = bone(name, (x + 1.8, 13, z), cube(x, 6, z - 2.2, 3.8, 8, 4.4, coat))
        low = bone(name + "low", (x + 1.8, 7, z), cube(x + 0.3, 1.6, z - 1.6, 3.2, 5.4, 3.2, base), cube(x - 0.6, 1.2, z - 2.4, 5, 3.4, 4.8, blend(pale, "#FFFFFF")), cube(x - 0.2, 0, z - 2, 4.2, 1.4, 4, dark), parent=name)
        legs += [b, low, mirrored(b, name.replace("right", "left")), {**mirrored(low, name.replace("right", "left") + "low"), "parent": name.replace("right", "left")}]
    return [
        bone("body", (0, 17, 0), cube(-5, 12, -11, 10, 10.5, 22, coat)),
        bone("saddle", (0, 22, 1), cube(-5.6, 14, -4.5, 11.2, 9, 11, cloth), cube(-3.4, 22.6, -3, 6.8, 1.8, 8.5, "#6B2E1E"), cube(-3.4, 23.6, 4.4, 6.8, 2.2, 1.4, "#6B2E1E"), cube(-1, 23.6, -3.2, 2, 2.2, 1.6, "#6B2E1E"), parent="body"),
        bone("neck", (0, 19, -9), cube(-2.6, 17, -13, 5.2, 15, 7, coat), cube(-1.2, 19, -6.6, 2.4, 14.6, 3.4, mane), cube(-3.3, 22, -8, 1.2, 9, 4, mane), parent="body", rotation=(24, 0, 0)),
        bone("head", (0, 30, -10), cube(-3.2, 28, -14.5, 6.4, 6.4, 8, coat, west=side, east=side, north=brow), cube(-2.4, 28, -20.5, 4.8, 4.8, 6.4, spots(base, pale, 0.45)), cube(-2.6, 27.8, -21.4, 5.2, 3.6, 2, pale), cube(-2.7, 28.4, -18, 5.4, 4.8, 1, "#C8412F"),
             cube(-3, 34, -9.5, 1.8, 3.6, 1.2, coat), cube(1.2, 34, -9.5, 1.8, 3.6, 1.2, coat), cube(-1.4, 34, -13.4, 2.8, 1.6, 6, mane), parent="neck", rotation=(-6, 0, 0)),
        bone("tail", (0, 21, 11), cube(-1.8, 12.5, 10.5, 3.6, 9, 3.4, mane), parent="body", rotation=(24, 0, 0)), bone("tailtip", (0, 13, 12), cube(-1.4, 5.5, 10.8, 2.8, 8, 2.8, blend(_mix(dark, "#8FF0E0", 0.6), "#C9FFF2")), parent="tail"), *legs]


# ------------------------------------------------------------------------------ the sea
def lantern_manta(look: str) -> list[dict]:
    """The guardian of the fortress: a manta in plates of shell, with four amber eyes and a lantern at the end of its tail."""
    hide, plate, belly = spots("#4B3A86", "#6A56B4", 0.3, 5), edged(bands("#F1D9C6", "#E2B6AC", each=3), "#B87A86", low=1), plain("#E9DDF0")
    amber = plain("#FFB52E", 3, 0)
    out = [bone("body", (0, 0, 0), cube(-7, -3, -11, 14, 6, 22, hide, down=belly), cube(-5.5, 2.6, -9, 11, 2, 7, plate), cube(-5, 3, -2.4, 10, 2, 6.4, plate), cube(-4, 2.6, 3.6, 8, 2, 6, plate)),
           bone("head", (0, 0, -11), cube(-5.5, -2.4, -16, 11, 5, 5.4, hide, down=belly), cube(-3.4, 2.2, -15, 6.8, 1.6, 4.6, plate), *(cube(x, 0.2, -16.5, 1.7, 1.7, 0.9, amber, glow=True) for x in (-4.9, -2.3, 0.6, 3.2)), parent="body")]
    horn = bone("righthorn", (-4.6, 0, -15), cube(-6, -1.6, -20.5, 2.2, 3, 6, plate), cube(-5.4, -1.2, -22.6, 2, 2, 2.6, "#F1D9C6"), parent="head", rotation=(12, 0, 0))
    out += [horn, mirrored(horn, "lefthorn")]
    x, parent = -7.0, "body"
    for i, (w, z, d, h) in enumerate(((9, -9, 17, 4), (8, -6, 13, 3), (7, -2, 8, 2)), 1):
        b = bone(f"rightwing{i}", (x, 0, 0), cube(x - w, -h / 2, z, w, h, d, hide, down=belly), cube(x - w + 0.6, h / 2 - 0.3, z + 1.4, w - 1.2, 1, d * 0.34, plate), cube(x - w + 0.8, -h / 2 - 0.25, z + d * 0.62, w - 1.6, 0.4, 1.2, "#7CF0D8", glow=True), parent=parent)
        out += [b, {**mirrored(b, f"leftwing{i}"), "parent": parent.replace("right", "left")}]
        x, parent = x - w, f"rightwing{i}"
    z, parent = 11.0, "body"
    for i in range(1, 7):
        w = 3.6 - i * 0.4
        out.append(bone(f"tail{i}", (0, 0, z), cube(-w / 2, -w / 2, z - 0.4, w, w, 7.4, hide), cube(-w / 4, w / 2 - 0.2, z + 2, w / 2, 1.6, 2, plate), parent=parent))
        z, parent = z + 7, f"tail{i}"
    return [*out, bone("lamp", (0, 0, z), cube(-2.6, -2.6, z - 0.5, 5.2, 5.2, 5.2, edged(plain("#FFD36B", 4, 0), "#FF9A2E", 2, 2, 2), glow=True), cube(-3.2, 2.4, z - 1, 6.4, 1, 6.2, plate), cube(-3.2, -3.4, z - 1, 6.4, 1, 6.2, plate), parent=parent)]


FISH = {"default": ("#FF9838", "#6B3FA0"), "rose": ("#FF7F9C", "#FFE9B0"), "lime": ("#B7E04A", "#1F7A6D")}


def lamp_fish(look: str) -> list[dict]:
    """Small and round, with a light over its nose."""
    a, b = FISH[look]
    skin, fin = blend(a, _mix(a, "#FFFFFF", 0.5)), bands(b, _mix(b, "#FFFFFF", 0.25), each=1, across=True)
    side = drawn(["." * 14] * 2 + [".kk...bb...bb.", ".kh...bb...bb."] + ["......bb...bb."] * 3, {"k": "#1A1430", "h": "#FFFFFF", "b": b}, skin)
    other = drawn(["." * 14] * 2 + [".bb...bb...kk.", ".bb...bb...hk."] + [".bb...bb......"] * 3, {"k": "#1A1430", "h": "#FFFFFF", "b": b}, skin)
    return [bone("body", (0, 3, 0), cube(-1.8, 0.6, -3.5, 3.6, 5, 7, skin, west=side, east=other), cube(-0.3, 5.4, -1.6, 0.6, 1.8, 4.4, fin), cube(-0.25, 5, -4, 0.5, 2.2, 0.5, b), cube(-0.6, 7, -5, 1.2, 1.2, 1.2, "#FFF2A0", glow=True)),
            bone("tail", (0, 3, 3.4), cube(-0.3, 0.8, 3.2, 0.6, 4.6, 3.4, fin), parent="body"),
            bone("rightfin", (-1.8, 2.4, -0.6), cube(-4, 2.2, -1, 2.4, 0.4, 2.2, fin), parent="body"), bone("leftfin", (1.8, 2.4, -0.6), cube(1.6, 2.2, -1, 2.4, 0.4, 2.2, fin), parent="body")]


def sail_fish(look: str) -> list[dict]:
    """Thin and tall, with a sail on its back."""
    a, b = {"default": ("#3FA7F0", "#FFE04A"), "coral": ("#FF6F61", "#FFFFFF"), "violet": ("#A66BE0", "#7CF0D8")}[look]
    skin = bands(a, a, a, b, each=2, across=True)
    return [bone("body", (0, 4, 0), cube(-1, 0.5, -4, 2, 7, 7, skin), cube(-0.8, 2, -5.6, 1.6, 2.6, 1.8, b), cube(-1.15, 4, -3.4, 2.3, 1.2, 1.2, "#141428"), cube(-0.25, 7.4, -3, 0.5, 4.6, 6, blend(b, a)), cube(-0.25, -1.6, -1, 0.5, 2.2, 3, b)),
            bone("tail", (0, 4, 3), cube(-0.3, 1, 2.8, 0.6, 6, 3, blend(b, a)), parent="body")]


CREATURES: dict[str, Creature] = {
    "lumo": Creature(lumo, "protagonista: impermeable mostaza, pelo blanco y gafas de latón", "biped", ("default", "storm")),
    "nerea": Creature(nerea, "protagonista: trenza azul, chaqueta a rayas y pantalón coral", "biped", ("default", "reef")),
    "otter": Creature(otter, "nutria mercader con sombrero de paja y poncho", "biped", ("default", "saffron", "moss"), names=("nutria",)),
    "woolly_pig": Creature(woolly_pig, "cerdo lanudo con montura", "trot", ("default", "ink"), (1.14, 0.0), names=("cerdo_lanudo",)),
    "mist_horse": Creature(mist_horse, "caballo de niebla con montura", "trot", ("default", "ember"), (1.52, 0.0), names=("caballo_de_niebla",)),
    "lantern_manta": Creature(lantern_manta, "guardián de la fortaleza: mantarraya con coraza y farol", "manta", scale=3.0, names=("guardian_farol",)),
    "lamp_fish": Creature(lamp_fish, "pez farol, el que se pesca", "fish", tuple(FISH), names=("pez_farol",)),
    "sail_fish": Creature(sail_fish, "pez vela, delgado y de aleta alta", "fish", ("default", "coral", "violet"), names=("pez_vela",)),
}
SWIM = {k for k, c in CREATURES.items() if c.gait in ("fish", "manta")}


def find(name: str) -> str | None:
    return name if name in CREATURES else next((k for k, c in CREATURES.items() if name in c.names), None)


class OwnModel(Model):
    """A creature of ours, with what the rest of the tool asks of a `Model`."""

    def __init__(self, textures: Textures, name: str, *, variant: str = "default", baby: bool = False, **more) -> None:
        self.name = find(name)
        self.kind = c = CREATURES[self.name]
        if variant not in c.looks:
            raise ValueError(f"{self.name} has no variant {variant!r}: it has {', '.join(c.looks)}")
        for k in ("skin", "dye", "profession", "markings", "armor"):
            if more.get(k):
                raise ValueError(f"{self.name} has no {k}: only variant ({', '.join(c.looks)}), baby and scale")
        self.about, self.baby, self.small, self.saddle = {}, baby, 0.55 if baby else 1.0, bool(c.seat)
        self.bones = {b["name"]: b for b in c.build(variant)}
        size, im, glow = _unfold(self.bones, zlib.crc32(f"{self.name} {variant}".encode()))
        self.order = self._sorted()
        index = {b: i for i, b in enumerate(self.order)}
        self.pivot = {b: self._pivot(self.bones[b]["pivot"]) for b in self.order}
        p, uv, self.own = self._cubes(self.bones, size, (im.shape[1], im.shape[0]), index, baby)
        self.quads = Quads.make(p, uv, textures.add(("own", self.name, variant), im), flag=np.where(glow, CUTOUT | TWOSIDED | GLOW, CUTOUT | TWOSIDED))
        self.eyes, self.wide, self.moving, self.has = None, {}, [], set(self.order)
        self.scale = c.scale * self.small
        self.height, self.reach = float(self.quads.p[..., 1].max()) * self.scale, float(np.abs(self.quads.p[..., [0, 2]]).max()) * self.scale
        self.env0 = molang.Env()

    def motion(self, t: float, far: float, v: float) -> dict[str, dict[str, tuple]]:
        """What each part does by itself at the second t. far: how much it has walked, as the game counts it. v: how fast it goes, 0..1."""
        w = lambda speed, late=0.0: math.sin(t * speed - late)
        out: dict[str, dict[str, tuple]] = {}
        turn = lambda b, *r: out.__setitem__(b, {"rotation": r})
        gait = self.kind.gait
        if gait == "fish":
            turn("body", 0, 7 * w(9, -0.8), 0)
            turn("tail", 0, 30 * w(9), 0)
            turn("rightfin", 0, 0, 25 * w(7))
            turn("leftfin", 0, 0, -25 * w(7))
        elif gait == "manta":
            for i in range(1, 4):
                a = (13 + 5 * i) * w(1.9, i * 0.75)
                turn(f"rightwing{i}", 0, 0, a)
                turn(f"leftwing{i}", 0, 0, -a)
            for i in range(1, 7):
                turn(f"tail{i}", 5 * w(1.9, i * 0.6), 9 * w(1.3, i * 0.7), 0)
            turn("body", 3 * w(1.9, 1.2), 0, 0)
        elif gait == "trot":
            s = math.radians(far * 34)
            fast = v > 0.85 and self.name == "mist_horse"                      # at a gallop the front legs go together, and then the back ones
            for b, late in (("rightfrontleg", 0.0), ("leftfrontleg", 0.5 if fast else math.pi), ("rightbackleg", math.pi if not fast else 2.6), ("leftbackleg", 0.0 if not fast else 3.1)):
                turn(b, math.sin(s - late) * (52 if fast else 40) * v, 0, 0)
                if b + "low" in self.has:
                    turn(b + "low", max(0.0, math.cos(s - late)) * 62 * v, 0, 0)
            turn("tail", 10 * v + 5 * w(2.1), 9 * w(3.1), 0)
            if "neck" in self.has:
                turn("neck", 5 * v * math.sin(s * 2 if not fast else s) + 1.5 * w(1.3), 0, 0)
                turn("tailtip", 14 * v + 7 * w(2.1, 0.8), 7 * w(3.1, 0.7), 0)
            for side, k in (("rightear", 1), ("leftear", -1)):
                turn(side, 0, 0, k * (9 * v * abs(math.sin(s)) + 3 * w(1.7)))
            if fast:
                turn("body", 4 * v * math.sin(s), 0, 0)
        else:
            swing = v * math.sin(math.radians(far * 38.17) * 2)
            for b, k in (("scarftail", 1.0), ("braid1", 0.3), ("braid2", 0.7), ("braid3", 1.0), ("tail", 0.5), ("tailtip", 1.0)):
                if b in self.has:
                    turn(b, (10 * v + 4 * w(1.8) + 5 * swing) * k, 6 * w(1.4, k) * k, 0)
        if "lids" in self.has:                                                 # it blinks
            out["lids"] = {"scale": (1.0, 1.0 if (t + 0.9) % 3.1 < 0.13 else 0.001, 1.0)}
        return out

    def bounce(self, far: float, v: float) -> float:
        """How much the back of a mount rises while it goes, in blocks."""
        return abs(math.sin(math.radians(far * 34))) * v * (0.16 if self.name == "mist_horse" else 0.07) if self.kind.gait == "trot" else 0.0


def _unfold(bones: dict[str, dict], seed: int) -> tuple[tuple[float, float], np.ndarray, np.ndarray]:
    """Paint every face and lay them in one image. Returns (its size in sixteenths, the image, which quads shine), and leaves in each cube where its faces are."""
    faces, r = [], np.random.default_rng(seed)
    for b in bones.values():
        for c in b["cubes"]:
            w, h, d = c["size"]
            c["uv"] = {}
            for f, (a, k) in {"north": (w, h), "south": (w, h), "east": (d, h), "west": (d, h), "up": (w, d), "down": (w, d)}.items():
                p = c["faces"].get(f, c["paint"])
                p = plain(p) if isinstance(p, str) else p
                faces.append((c, f, p(max(1, round(a * DENSITY)), max(1, round(k * DENSITY)), r)))
    wide = 256
    x = y = row = 0
    spots_ = {}
    for i in sorted(range(len(faces)), key=lambda i: -faces[i][2].shape[0]):
        h, w = faces[i][2].shape[:2]
        if x + w > wide:
            x, y, row = 0, y + row, 0
        spots_[i] = (x, y)
        x, row = x + w, max(row, h)
    im = np.zeros((math.ceil((y + row) / 16) * 16, wide, 4), np.uint8)
    glow = []
    for i, (c, f, a) in enumerate(faces):
        (x, y), (h, w) = spots_[i], a.shape[:2]
        im[y : y + h, x : x + w] = a
        c["uv"][f] = {"uv": [x / DENSITY, y / DENSITY], "uv_size": [w / DENSITY, h / DENSITY]}
        glow.append(c["glow"])
    return (wide / DENSITY, im.shape[0] / DENSITY), im, np.array(glow)


def tell(name: str) -> str:
    k = find(name)
    if k is None:
        raise ValueError(assets.suggest(name, CREATURES, "creature"))
    c = CREATURES[k]
    return f"{c.about}\nvariant: {', '.join(c.looks)}\nbaby: True" + ("\nsit_on: sí, ya trae montura" if c.seat else "")
