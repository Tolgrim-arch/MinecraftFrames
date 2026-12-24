"""The blocks with a shape of their own: beds, lecterns, cauldrons, bells, sculk, candles... Their textures come with the assets, their shapes are inside the game: here they are.

`shape` answers None for any other block, and `blocks._model` draws it as usual. Sizes are sixteenths of a block; what has a front looks north and is turned afterwards.
"""

from __future__ import annotations

import math

from minecraftframes import assets
from minecraftframes.blocks import BLEND, CUTOUT, DOWN, EAST, FACING, FLAT, GLOW, NORTH, SOUTH, TWOSIDED, UP, WATER, WEST, Library, box, flip, linear, turn

DYES = {"white": "#F0F0F0", "light_gray": "#9D9D97", "gray": "#474F52", "black": "#1D1D21", "brown": "#835432", "red": "#B02E26", "orange": "#F9801D", "yellow": "#FED83D", "lime": "#80C71F", "green": "#5E7C16",
        "cyan": "#169C9C", "light_blue": "#3AB3DA", "blue": "#3C44AA", "purple": "#8932B8", "magenta": "#C74EBD", "pink": "#F38BAA"}
SIDES = (NORTH, SOUTH, WEST, EAST)
# the paintings of the classic sheet: corner and size, in pixels
PAINTINGS = {"kebab": (0, 0, 16, 16), "aztec": (16, 0, 16, 16), "alban": (32, 0, 16, 16), "bomb": (64, 0, 16, 16), "plant": (80, 0, 16, 16), "wasteland": (96, 0, 16, 16), "pool": (0, 32, 32, 16),
             "courbet": (32, 32, 32, 16), "sea": (64, 32, 32, 16), "sunset": (96, 32, 32, 16), "creebet": (128, 32, 32, 16), "wanderer": (0, 64, 16, 32), "graham": (16, 64, 16, 32),
             "fighters": (0, 96, 64, 32), "match": (0, 128, 32, 32), "bust": (32, 128, 32, 32), "stage": (64, 128, 32, 32), "void": (96, 128, 32, 32), "skull_and_roses": (128, 128, 32, 32),
             "wither": (160, 128, 32, 32), "pointer": (0, 192, 64, 64), "pigscene": (64, 192, 64, 64), "burning_skull": (128, 192, 64, 64)}


def choose(what: str, value: str, options) -> str:
    if value not in options:
        raise ValueError(f"{what}={value}: use {', '.join(options)}")
    return value


def tilted(quads: list, degrees: float, centre=(8, 8, 8), axis: int = 0) -> list:
    """Turned around an axis (0 x, 1 y, 2 z) that goes through a point."""
    a, (i, j) = math.radians(degrees), ((1, 2), (2, 0), (0, 1))[axis]
    c, s, o = math.cos(a), math.sin(a), [v / 16 for v in centre]

    def go(p):
        q = list(p)
        u, v = p[i] - o[i], p[j] - o[j]
        q[i], q[j] = o[i] + u * c - v * s, o[j] + u * s + v * c
        return tuple(q)

    return [(tuple(go(p) for p in q), *r) for q, *r in quads]


def moved(quads: list, x: float, y: float, z: float, k: float = 1.0) -> list:
    return [(tuple((a * k + x / 16, b * k + y / 16, c * k + z / 16) for a, b, c in q), *r) for q, *r in quads]


def sheet(corners, uv, tex: int, *, flag: int = CUTOUT | TWOSIDED, tint=(1, 1, 1, 1), face: int = UP) -> list:
    """One flat face, from its corners in sixteenths and its rectangle of the texture (u0, v0 above; u1, v1 below)."""
    u0, v0, u1, v1 = uv
    return [(tuple(tuple(v / 16 for v in p) for p in corners), ((u0, v1), (u1, v1), (u1, v0), (u0, v0)), tint, (tex, flag, -1, face))]


def level(y: float, a: float, b: float, tex: int, uv=None, **k) -> list:
    """A horizontal square from a to b, at the height y."""
    return sheet(((a, y, b), (b, y, b), (b, y, a), (a, y, a)), uv or (a, a, b, b), tex, **k)


def basin(side, top: int, inner: int, bottom: int, wall: float, low: float, deep: float) -> list:
    """A box without a lid: a cauldron, a composter, a hopper. low: where its sides begin; deep: where its floor is."""
    b = 16 - wall
    q = [x for a in ((0, low, 0, wall, 16, 16), (b, low, 0, 16, 16, 16), (wall, low, 0, b, 16, wall), (wall, low, b, b, 16, 16)) for x in box(*a, [bottom, top, *[side] * 4], flag=CUTOUT, cull=False)]
    return q + box(wall, low, wall, b, deep, b, [bottom, *[inner] * 5], skip=SIDES)


def bed(lib: Library, colour: str, head: bool) -> list:
    """Half a bed, whose pillow is to the north."""
    choose("colour", colour, DYES)
    t = lib.tx.add(("bed", colour), assets.image(f"textures/entity/bed/{'silver' if colour == 'light_gray' else colour}"))
    v = 6 if head else 22
    q = {x[3][3]: x for x in box(0, 3, 0, 16, 9, 16, t, uv={UP: (6, v, 22, v + 16), DOWN: (28, v, 44, v + 16), SOUTH: (22, 0, 38, 6), NORTH: (6, 0, 22, 6)}, cull=False)}
    q.pop(SOUTH if head else NORTH)                                             # where the halves meet
    strip = {WEST: ((0, v), (0, v + 16), (6, v + 16), (6, v)), EAST: ((28, v + 16), (28, v), (22, v), (22, v + 16)), NORTH: ((22, 0), (6, 0), (6, 6), (22, 6)), SOUTH: ((22, 0), (38, 0), (38, 6), (22, 6))}
    out = [(x[0], strip.get(k, x[1]), *x[2:]) for k, x in q.items()]
    z, wood = 0 if head else 13, lib.tex("planks_oak")
    return out + [x for a in (0, 13) for x in box(a, 0, z, a + 3, 3, z + 3, wood, cull=False)]


def book(lib: Library, open_: float = 1.0) -> list:
    """The open book, lying: its spine goes north, 10 long, in the middle of the block and at y = 0."""
    t = lib.tx.add("enchanting_book", assets.image("textures/entity/enchanting_table_book"))
    out = []
    for side in (-1, 1):
        u = 0 if side < 0 else 16
        cover = box(2, 0, 3, 8, 0.4, 13, t, uv={DOWN: (u, 0, u + 6, 10), UP: (u, 0, u + 6, 10), **{k: (u, 0, u + 6, 1) for k in SIDES}}, cull=False)
        pages = box(3, 0.4, 4, 8, 1.4, 12, t, uv={UP: (1, 11, 6, 19), **{k: (1, 11, 6, 12) for k in SIDES}}, skip=(DOWN,), cull=False)
        half = cover + pages
        if side > 0:
            half = turn(half, 2)
        out += tilted(half, (-side) * -14 * open_, (8, 0, 8), 2)
    return out


def flame(lib: Library, x: float, y: float, z: float) -> list:
    t = lib.tex("torch_on")
    uv = (7, 6, 9, 8)
    f = GLOW | TWOSIDED | FLAT
    return sheet(((x - 0.7, y, z), (x + 0.7, y, z), (x + 0.7, y + 2, z), (x - 0.7, y + 2, z)), uv, t, flag=f) + sheet(((x, y, z - 0.7), (x, y, z + 0.7), (x, y + 2, z + 0.7), (x, y + 2, z - 0.7)), uv, t, flag=f)


def candles(lib: Library, name: str, n: int, lit: bool) -> list:
    t = lib.tex(name)
    out = []
    for x, z, h in (((8, 8, 6),), ((6, 9, 6), (10, 7, 5)), ((6, 9, 5), (10, 6, 6), (9, 11, 3)), ((6, 9, 5), (10, 5, 6), (10, 10, 5), (6, 5, 3)))[min(max(n, 1), 4) - 1]:
        out += box(x - 1, 0, z - 1, x + 1, h, z + 1, t, uv={UP: (0, 6, 2, 8), **{k: (0, 8, 2, 8 + h) for k in SIDES}}, skip=(DOWN,), cull=False)
        out += sheet(((x - 0.5, h, z), (x + 0.5, h, z), (x + 0.5, h + 1, z), (x - 0.5, h + 1, z)), (0, 5, 1, 6), t)
        out += flame(lib, x, h + 0.8, z) if lit else []
    return out


def painting(lib: Library, art: str) -> list:
    """Hung on the block to the north of its lowest left cell; it goes on to the right and upwards."""
    x, y, w, h = PAINTINGS[choose("art", art, PAINTINGS)]
    t = lib.tx.add("paintings", assets.image("textures/painting/kz"))
    return box(0, 0, 0, w, h, 1, t, uv={SOUTH: (x, y, x + w, y + h), UP: (x, y, x + w, y + 1), DOWN: (x, y + h - 1, x + w, y + h), WEST: (x, y, x + 1, y + h), EAST: (x + w - 1, y, x + w, y + h)}, skip=(NORTH,), cull=False)


def shape(lib: Library, name: str, st: dict, keys: list[str]) -> list | None:
    """The quads of a block of this file, already turned, or None."""
    q = FACING.get(st.get("facing", "south"), 0)
    T = lib.tex
    if name == "bed":                                                          # facing: where its pillow is, as in Java
        return turn(bed(lib, st.get("colour", "red"), st.get("part", "foot") == "head"), q)
    if name == "painting":                                                     # facing: where it looks
        return turn(painting(lib, st.get("art", "kebab")), q + 2)
    if name == "flower_pot":
        t = T("flower_pot")
        out = box(5, 0, 5, 11, 6, 11, t, flag=CUTOUT, cull=False) + level(4, 6, 10, T("dirt"), flag=0)
        if plant := st.get("plant"):
            quads = lib.models[lib.id(plant)]
            out += moved(quads, 0, 4, 0) if plant != "cactus" else box(6, 4, 6, 10, 16, 10, T("cactus_side"), cull=False)
        return out
    if name == "bell":
        side, top, low, stone, wood = T("bell_side"), T("bell_top"), T("bell_bottom"), T(keys[4]), T(keys[5])
        out = box(5, 6, 5, 11, 13, 11, [low, top, *[side] * 4], uv={UP: (1, 1, 7, 7), **{k: (1, 0, 7, 7) for k in SIDES}}, cull=False)
        out += box(4, 4, 4, 12, 6, 12, [low, top, *[side] * 4], uv={UP: (0, 0, 8, 8), DOWN: (0, 0, 8, 8), **{k: (0, 7, 8, 9) for k in SIDES}}, cull=False)
        return turn(out + box(0, 0, 6, 2, 16, 10, stone) + box(14, 0, 6, 16, 16, 10, stone) + box(2, 13, 7, 14, 15, 9, wood), q)
    if name == "brewing_stand":
        t, base = T("brewing_stand"), T("brewing_stand_base")
        out = [x for a in ((9, 5), (2, 1), (2, 9)) for x in box(a[0], 0, a[1], a[0] + 6, 2, a[1] + 6, base, cull=False)]
        out += box(7, 0, 7, 9, 14, 9, t, uv={UP: (7, 2, 9, 4), **{k: (7, 2, 9, 16) for k in SIDES}}, cull=False)
        for a in (0, 135, 225):
            out += tilted(sheet(((8, 0, 8), (16, 0, 8), (16, 16, 8), (8, 16, 8)), (8, 0, 0, 16), t), a, axis=1)
        return out
    if name == "cauldron":
        side = T("cauldron_side")
        out = basin(side, T("cauldron_top"), T("cauldron_inner"), T("cauldron_bottom"), 2, 3, 4) + [x for a in (0, 12) for c in (0, 12) for x in box(a, 0, c, a + 4, 3, c + 4, side, cull=False)]
        what, n = st.get("liquid", "water"), min(int(st.get("level", 0)), 3)
        if n:
            if what == "lava":
                out += level(6 + 3 * n, 2, 14, T("still_lava"), flag=GLOW)
            else:                                                              # water, or a potion of any dye
                tint = linear(lib.water) if what == "water" else linear(DYES[choose("liquid", what, {"water": 0, "lava": 0, **DYES})])
                out += level(6 + 3 * n, 2, 14, T("still_water_grey"), flag=BLEND | WATER if what == "water" else BLEND | GLOW, tint=(*(v * 0.8 for v in tint), 0.85))
        return out
    if name == "composter":
        out = basin(T("composter_side"), T("composter_top"), T("composter_side"), T("composter_bottom"), 2, 0, 2)
        n = int(st.get("level", 0))
        return out + (level(2 + 1.6 * n, 2, 14, T("compost_ready" if n >= 8 else "compost"), flag=0) if n else [])
    if name == "hopper":
        side, inner = T("hopper_outside"), T("hopper_inside")
        return basin(side, T("hopper_top"), inner, side, 2, 10, 11) + box(4, 4, 4, 12, 10, 12, side, cull=False) + box(6, 0, 6, 10, 4, 10, side, cull=False)
    if name == "lectern":                                                      # facing: where the reader is
        base, front, side, top, low = T("lectern_base"), T("lectern_front"), T("lectern_sides"), T("lectern_top"), T("lectern_bottom")
        out = box(0, 0, 0, 16, 2, 16, [low, *[base] * 5], uv={k: (0, 14, 16, 16) for k in SIDES})
        out += box(4, 2, 4, 12, 15, 12, [low, top, front, front, side, side], uv={NORTH: (0, 0, 8, 13), SOUTH: (8, 3, 16, 16), WEST: (2, 8, 10, 16), EAST: (2, 8, 10, 16)}, skip=(DOWN, UP), cull=False)
        plate = box(0, 12, 3, 16, 16, 16, [low, top, *[side] * 4], uv={UP: (0, 1, 16, 14), NORTH: (0, 0, 16, 4), SOUTH: (0, 4, 16, 8), WEST: (0, 4, 13, 8), EAST: (0, 4, 13, 8)}, cull=False)
        if st.get("book") == "true":
            plate += moved(book(lib, 0.4), 0, 16.2, 1.5)
        return turn(out + tilted(plate, -22.5), q)
    if name == "enchanting_table":                                             # its book floats open, towards the reader
        return box(0, 0, 0, 16, 12, 16, [T(k) for k in keys]) + turn(tilted(moved(book(lib), 0, 16, 0), -28, (8, 16, 8)), q)
    if name in ("sculk_sensor", "calibrated_sculk_sensor"):
        lit = st.get("active") == "true"
        out = box(0, 0, 0, 16, 8, 16, [T(k) for k in keys])
        t = T(f"sculk_sensor_tendril_{'active' if lit else 'inactive'}")
        for x, z, a in ((3, 3, 45), (13, 3, -45), (3, 13, -45), (13, 13, 45)):
            out += tilted(sheet(((x - 4, 8, z), (x + 4, 8, z), (x + 4, 16, z), (x - 4, 16, z)), (4, 8, 12, 16), t, flag=CUTOUT | TWOSIDED | (GLOW if lit else 0)), a, (x, 8, z), 1)
        return out
    if name == "sculk_shrieker":
        side, inner = T("sculk_shrieker_side"), T("sculk_shrieker_can_summon_inner_top")
        out = box(0, 0, 0, 16, 8, 16, [T("sculk_shrieker_bottom"), inner, *[side] * 4], uv={k: (0, 8, 16, 16) for k in SIDES})
        return out + box(1, 8, 1, 15, 15, 15, [side, T("sculk_shrieker_top"), *[side] * 4], uv={k: (1, 1, 15, 8) for k in SIDES}, flag=CUTOUT | TWOSIDED, skip=(DOWN,), cull=False)
    if name == "candle" or name.endswith("_candle"):
        return candles(lib, keys[2], int(st.get("candles", 1)), st.get("lit") == "true")
    if name == "pointed_dripstone":                                            # thickness: tip, frustum, middle, base; direction: down (hangs) or up
        thick = choose("thickness", st.get("thickness", "tip"), ("tip", "frustum", "middle", "base", "merge"))
        t = T(f"pointed_dripstone_{thick}")
        out = [x for a in (45, -45) for x in tilted(sheet(((0, 0, 8), (16, 0, 8), (16, 16, 8), (0, 16, 8)), (0, 0, 16, 16), t), a, axis=1)]
        return out if st.get("direction", "down") == "down" else flip(out)
    if name in ("chain", "copper_chain"):
        a, b = T(keys[0]), T(keys[2])
        out = tilted(sheet(((6.5, 0, 8), (9.5, 0, 8), (9.5, 16, 8), (6.5, 16, 8)), (0, 0, 3, 16), a) + sheet(((8, 0, 6.5), (8, 0, 9.5), (8, 16, 9.5), (8, 16, 6.5)), (0, 0, 3, 16), b), 45, axis=1)
        axis = st.get("axis", "y")
        return out if axis == "y" else tilted(out, 90, axis=0 if axis == "z" else 2)
    if name == "scaffolding":
        t = T("scaffolding_side")
        return box(0, 0, 0, 16, 14, 16, t, skip=(UP, DOWN), flag=CUTOUT | TWOSIDED, cull=False) + box(0, 14, 0, 16, 16, 16, [T("scaffolding_top"), T("scaffolding_top"), *[t] * 4], flag=CUTOUT | TWOSIDED, cull=False)
    if name == "grindstone":
        wheel, side, pivot, leg = T("grindstone_round"), T("grindstone_side"), T("grindstone_pivot"), T(keys[0])
        out = box(4, 4, 2, 12, 16, 14, [wheel, wheel, wheel, wheel, side, side], uv={WEST: (0, 0, 12, 12), EAST: (0, 0, 12, 12), **{k: (0, 0, 8, 12) for k in (0, 1, 2, 3)}}, cull=False)
        for x in (2, 12):
            out += box(x, 7, 5, x + 2, 13, 11, pivot, uv={k: (0, 0, 6, 6) for k in range(6)}, cull=False) + box(x, 0, 6, x + 2, 7, 10, leg, cull=False)
        return turn(out, q)
    if name == "stonecutter_block":
        side, saw = T("stonecutter2_side"), T("stonecutter2_saw")
        blade = sheet(((1, 9, 8), (15, 9, 8), (15, 16, 8), (1, 16, 8)), (1, 9, 15, 16), saw)
        return turn(box(0, 0, 0, 16, 9, 16, [T("stonecutter2_bottom"), T("stonecutter2_top"), *[side] * 4]) + blade, q)
    if name == "dragon_egg":
        t = T("dragon_egg")
        rows = ((0, 1, 5), (1, 3, 6), (3, 8, 7), (8, 11, 6), (11, 13, 5), (13, 14, 4), (14, 15, 3), (15, 16, 2))
        return [x for a, b, r in rows for x in box(8 - r, a, 8 - r, 8 + r, b, 8 + r, t, cull=False)]
    return None


NAMES = {"bed", "painting", "flower_pot", "bell", "brewing_stand", "cauldron", "composter", "hopper", "lectern", "enchanting_table", "sculk_sensor", "calibrated_sculk_sensor", "sculk_shrieker", "candle",
         "pointed_dripstone", "chain", "copper_chain", "scaffolding", "grindstone", "stonecutter_block", "dragon_egg"}
