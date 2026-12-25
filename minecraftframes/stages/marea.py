"""The places of Marea, our own world: the fortress under the sea and the cove. Everything in them is original: blocks, plants, sky and inhabitants (see `originals/`)."""

from __future__ import annotations

import math

import numpy as np

from minecraftframes.stages import Stage, stage
from minecraftframes.world import World, _noise


def _disc(w: World, x: float, y: int, z: float, radius: float, block: str, inner: float = -1.0) -> None:
    """A round slab, or a ring if it has an inner radius."""
    r = math.ceil(radius)
    for i in range(math.floor(x) - r, math.floor(x) + r + 1):
        for k in range(math.floor(z) - r, math.floor(z) + r + 1):
            d = math.hypot(i + 0.5 - x, k + 0.5 - z)
            if inner <= d < radius:
                w.set((i, y, k), block)


def _conch(w: World, x: float, y: int, z: float, radius: float, high: int, turns: float = 2.0) -> None:
    """A spire as the shell of a snail: each floor is smaller, off its centre, and a rib climbs around it."""
    for j in range(high):
        u = j / high
        a = u * turns * math.tau
        r = radius * (1 - u) ** 0.8 + 0.6
        cx, cz = x + math.cos(a) * r * 0.10, z + math.sin(a) * r * 0.10
        _disc(w, cx, y + j, cz, r, "shell_tile" if (j // 2) % 3 else "pearl_stone")
        for k in range(2):
            b = a + k * 0.2
            w.set((cx + math.cos(b) * (r + 0.1), y + j, cz + math.sin(b) * (r + 0.1)), "rib_stone")
    w.set((x, y + high, z), "amber_lamp")


def _garden(w: World, r: np.random.Generator, spots, floor, share: float) -> None:
    """Weeds, fans and lights on the bottom of the sea."""
    for x, z in spots:
        if r.random() > share:
            continue
        y, u = floor(x, z), r.random()
        if u < 0.5:
            for j in range(int(r.integers(1, 5))):
                w.set((x, y + j, z), "frond")
        else:
            w.set((x, y, z), "fan_rose" if u < 0.70 else "fan_gold" if u < 0.87 else "glow_bulb")


@stage("sea_fortress", "fortaleza_submarina", "bastion_de_nacar", "bastión_de_nácar", time="noon")
def sea_fortress(p: Stage) -> None:
    """The Pearl Bastion: an original fortress at the bottom of the sea. A round keep with a dome of violet glass, spires like sea shells, bridges of ribs and a moon gate, with its guardian,
    the lantern manta, and shoals of fish. All of it is under the water: people move here with swim()."""
    s, r = p.scene, p.rng
    s.own_art, s.water_colour, s.water_far, s.under_water = True, "#1D6F8C", (16.0, 82.0), True
    size, top = 104, 44
    g = np.arange(size) - size // 2 + 0.5
    xx, zz = np.meshgrid(g, g, indexing="ij")
    far = np.hypot(xx, zz + 14)
    h = np.round((_noise(size, p.seed + 3, (26, 11), (1.0, 0.5)) * 4 + 3) * np.clip((far - 24) / 14, 0, 1)).astype(int)
    h[(zz > -2) & (abs(xx) < 26)] = 0
    w = p.land(h, "silt", "silt", "reef_rock", "ocean", height=top, depth=5)
    yy = np.arange(top + 5)[None, :, None] - 5
    w.base[yy >= h[:, None, :]] = w._number("tide")
    cx, cz = 0.5, -14.5
    # the terrace, with its steps to the south
    _disc(w, cx, 0, cz, 15.5, "dusk_brick")
    _disc(w, cx, 1, cz, 14.5, "dusk_scale")
    for a, b, block in ((9.6, 10.6, "pearl_stone"), (12.4, 13.4, "shell_tile"), (13.6, 14.5, "rib_stone")):
        _disc(w, cx, 1, cz, b, block, a)
    w.fill((-2, 0, 0), (2, 0, 2), "rib_stone").fill((-2, 1, -1), (2, 1, 0), "pearl_stone").fill((-2, 1, 1), (2, 1, 1), "pearl_stone[cut=low]").fill((-2, 0, 3), (2, 0, 3), "rib_stone[cut=low]")
    # the keep: a drum with ribs, windows and lamps
    for y in range(2, 14):
        _disc(w, cx, y, cz, 8.5, "dusk_scale" if y % 6 == 1 else "dusk_brick", 7.2)
    for i in range(12):
        a = (i + 0.5) / 12 * math.tau
        x, z = cx + math.cos(a) * 8.6, cz + math.sin(a) * 8.6
        for y in range(2, 15):
            w.set((x, y, z), "rib_stone")
        w.set((x, 15, z), "amber_lamp")
        a = i / 12 * math.tau
        x, z = cx + math.cos(a) * 7.9, cz + math.sin(a) * 7.9
        for y in range(6, 11):
            w.set((x, y, z), "sea_glass" if y < 10 else "amber_lamp")
    _disc(w, cx, 14, cz, 9.4, "pearl_stone", 7.0)
    for x in range(-9, 11):                                                    # the dome: glass between ribs
        for z in range(-24, -4):
            for y in range(15, 24):
                d = math.dist((x + 0.5, (y - 14.5) * 1.05, z + 0.5), (cx, 0, cz))
                if 6.9 <= d < 7.9:
                    a = math.atan2(z + 0.5 - cz, x + 0.5 - cx) / math.tau * 8
                    w.set((x, y, z), "pearl_stone" if abs(a - round(a)) * d < 0.55 else "sea_glass")
    _disc(w, cx, 21, cz, 3.2, "pearl_stone")
    _conch(w, cx, 22, cz, 3.0, 13, 2.5)
    _disc(w, cx, 2, cz, 2.4, "amber_lamp")                                      # what shines inside
    for y in range(3, 14):
        w.set((cx, y, cz), "amber_lamp" if y % 3 == 0 else "pearl_stone")
    # the moon gate
    for x in range(-6, 8):
        for y in range(1, 13):
            d = math.hypot(x + 0.5 - cx, y - 5.4)
            for z in range(-9, -3):
                if d < 3.5 and y >= 2:
                    w.set((x, y, z), "tide")
                elif d < 5.3 and y >= 2 and z > -8:
                    w.set((x, y, z), "amber_lamp" if z == -4 and 4.1 < d < 4.8 and (abs(x) + y) % 3 == 0 else "shell_tile" if d > 4.6 else "pearl_stone")
    # five towers around it, joined by bridges of ribs
    for i, (deg, dist, rad, tall, spire) in enumerate(((38, 17, 3.2, 8, 9), (142, 17, 3.2, 11, 10), (-20, 19, 2.8, 13, 9), (200, 19, 2.8, 9, 8), (270, 18, 3.4, 16, 11))):
        a = math.radians(deg)
        x, z = cx + math.cos(a) * dist, cz + math.sin(a) * dist
        for y in range(tall):
            _disc(w, x, y, z, rad + (0.9 if y < 2 else 0), "dusk_brick" if y % 4 else "rib_stone")
        _disc(w, x, tall, z, rad + 1.0, "pearl_stone")
        for k in range(4):
            b = a + k * math.tau / 4 + 0.6
            w.set((x + math.cos(b) * (rad + 0.2), tall - 3, z + math.sin(b) * (rad + 0.2)), "amber_lamp")
        _conch(w, x, tall + 1, z, rad, spire, 1.5 + 0.3 * i)
        for k in np.linspace(0, 1, 40):
            d = 8.8 + (dist - 8.8) * k
            y = round(11 + (tall - 2 - 11) * k + 3.0 * math.sin(k * math.pi))
            for j in (-0.4, 0.4):
                w.set((cx + math.cos(a) * d - math.sin(a) * j, y, cz + math.sin(a) * d + math.cos(a) * j), "rib_stone")
    # the way to the gate, and the garden
    for z in range(4, 30, 5):
        for x in (-4, 4):
            w.fill((x, 0, z), (x, 2, z), "rib_stone").set((x, 3, z), "amber_lamp").set((x, 4, z), "pearl_stone[cut=low]")
    for z in range(4, 32):
        for x in range(-1, 2):
            if r.random() < 0.72:
                w.set((x, -1, z), "pearl_stone" if r.random() < 0.4 else "dusk_brick")
    ring = [(int(x), int(z)) for x, z in r.integers(-46, 47, (1500, 2)) if math.hypot(x - cx, z - cz) > 17 and not (abs(x) < 6 and z > 0) and not (3 < x < 22 and z > 14)]
    _garden(w, r, [q for q in ring if w.get((*q[:1], int(h[q[0] + size // 2, q[1] + size // 2]), q[1])) == "tide"], lambda x, z: int(h[x + size // 2, z + size // 2]), 0.75)
    for x, z, k in ((-10, 9, 2.4), (11, 12, 3.0), (-15, 17, 3.4), (17, 3, 2.6), (-20, 2, 2.2)):
        for y in range(3):
            _disc(w, x, y, z, k - y * 0.8, "reef_rock")
        w.set((x, 3 if k > 2.5 else 2, z), "fan_rose")
    w.version += 1
    p.spot("gate", (0.5, 2, -1.5))
    p.spot("path", (0.5, 0, 8.5), "north")
    p.spot("terrace", (7.5, 2, -4.5))
    p.look("wide", (15.5, 6.5, 32), (0.5, 12.0, -14), 66)
    p.look("gate", (3.2, 3.4, 13.5), (0.5, 6.6, -8), 58)
    p.look("above", (-26, 33, 20), (0.5, 9, -14), 58)
    p.look("spires", (-19, 3, 9), (-1, 18, -15), 64)
    m = p.live("guardian", "lantern_manta", (13, 17, 3), face=70)
    if m:
        t, lap = -4.0, 15.0
        m.path.start = _ring(0.0)
        while t < s.seconds:                                                   # around the keep, for ever
            m.swim(*(_ring((i + 1) / 20) for i in range(20)), at=t, seconds=lap)
            t += lap
    for i in range(16):
        kind = "lamp_fish" if i % 2 else "sail_fish"
        look = (("default", "rose", "lime") if i % 2 else ("default", "coral", "violet"))[i // 2 % 3]
        x, y, z = float(r.uniform(-9, 11)), float(r.uniform(2.5, 11)), float(r.uniform(2, 18))
        f = p.live(f"fish{i + 1}", kind, (x, y, z), variant=look, scale=float(r.uniform(1.0, 1.7)))
        if f:
            d = 1 if i % 3 else -1
            f.swim((x + d * 7, y + 0.6, z - 2), (x + d * 12, y, z + 1), at=0, speed=float(r.uniform(0.9, 1.7)))
    p.air("bubble", (0.5, 5, 6), 26, spread=(12, 5, 12))
    s.light((0.5, 6, -5), "#FFB45A", 3.0, 16)


def _ring(u: float) -> tuple[float, float, float]:
    """The round of the guardian, before and above the keep."""
    a = u * math.tau + 0.55
    return 0.5 + 19 * math.cos(a), 18.5 + 2.5 * math.sin(a * 2), -9 + 13 * math.sin(a)


@stage("cove", "cala", "playa_de_marea", "mercado_de_nutrias", time="morning")
def cove(p: Stage) -> None:
    """An original cove: a warm beach with palms, a pier to fish from, the stall of the otters that trade, a meadow with a trail to ride, and a clear sea with a reef where one swims over and under the water,
    whose surface is at y = -0.1."""
    s, r = p.scene, p.rng
    s.own_art, s.water_colour, s.water_far = True, "#2A9DB4", (7.0, 58.0)
    size = 120
    c = size // 2
    g = np.arange(size) - c + 0.5
    xx, zz = np.meshgrid(g, g, indexing="ij")
    n = _noise(size, p.seed + 8, (30, 13, 6), (1.0, 0.45, 0.2))
    shore = zz + 2.0 * np.sin(xx / 11) + n * 1.0                               # to the south it goes down into the sea
    h = np.interp(shore, [-4, 1, 6, 15, 26], [0, -0.6, -3.6, -8.6, -10])
    h += np.where(shore > 8, n * 1.6, 0)
    back = np.clip((-zz - 29) / 26, 0, 1)
    h = np.where(zz < -4, back * (6 + n * 6), h)
    h = np.round(h).astype(int)
    w = p.land(h, "clover_turf", "loam", "reef_rock", "ocean", height=30, depth=14)
    yy = np.arange(44)[None, :, None] - 14
    H = h[:, None, :]
    sandy = (zz > -9 + n * 1.5)[:, None, :] & (yy < H) & (yy >= H - 3)
    w.base[sandy] = w._number("silt")
    w.base[(yy >= H) & (yy < 0)] = w._number("tide")
    trail = (abs(zz + 17 - 1.3 * np.sin(xx / 9)) < 1.9)[:, None, :] & (yy == H - 1)
    w.base[trail] = w._number("trail")
    floor = lambda x, z: int(h[x + c, z + c])
    # the reef
    for _ in range(46):
        x, z = int(r.integers(-40, 41)), int(r.integers(12, 46))
        k = float(r.uniform(1.4, 3.4))
        if abs(x) < 7 and z < 30:
            continue
        for y in range(int(k) + 1):
            _disc(w, x, floor(x, z) + y - 1, z, k - y * 0.8, "reef_rock")
        w.set((x, floor(x, z) + int(k), z), "fan_rose" if r.random() < 0.5 else "fan_gold")
    under = [(int(x), int(z)) for x, z in zip(r.integers(-44, 45, 1500), r.integers(5, 48, 1500), strict=True) if floor(int(x), int(z)) < -3]
    _garden(w, r, [q for q in under if w.get((q[0], floor(*q), q[1])) == "tide"], floor, 0.6)
    w.base[(np.arange(44)[None, :, None] - 14 >= 0) & (zz > 2)[:, None, :]] = 0     # no weed comes out of the water
    # palms
    for x, z, tall in ((-14, -7, 7), (-17, -11, 8), (14, -8, 8), (18, -6, 6), (-24, -8, 7), (25, -10, 8), (-7, -25, 7), (12, -24, 8), (-16, -24, 9), (-29, -20, 7), (31, -22, 8)):
        y = floor(x, z)
        for j in range(tall):
            w.set((x + 1, y + j, z), "palm_trunk")
        x, y = x + 1, y + tall
        w.set((x, y, z), "palm_leaf")
        for i, k in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            for j in range(1, 5 if i * k == 0 else 3):
                w.set((x + i * j, y - (j > 2) - (j > 3) - (j > 1 and i * k != 0), z + k * j), "palm_leaf")
    # the pier
    w.fill((5, 0, -5), (8, 0, 10), "air").fill((5, 0, -5), (8, 0, 10), "driftwood[cut=low]")
    for z in range(-4, 11, 4):
        for x in (4, 9):
            w.fill((x, floor(x, z), z), (x, 1, z), "driftwood_post")
    for x in (4, 9):
        w.set((x, 2, 8), "amber_lamp")
    w.ground((5, -5), (8, 10), 1)
    w.set((8, 0, -1), "crate").set((8, 0, 0), "fruit_crate")
    # the stall
    x0, z0 = -10, -9
    for x in (x0, x0 + 6):
        for z in (z0, z0 + 3):
            w.fill((x, 0, z), (x, 3, z), "driftwood_post")
    for i in range(-1, 8):
        for k in range(-1, 5):
            w.set((x0 + i, 5 if 1 <= k <= 2 else 4, z0 + k), "awning_coral" if i % 2 else "awning_teal")
    w.fill((x0 + 1, 0, z0 + 3), (x0 + 5, 0, z0 + 3), "driftwood")
    w.set((x0 + 1, 1, z0 + 3), "fruit_crate[cut=low]").set((x0 + 5, 1, z0 + 3), "pearl_crate[cut=low]")
    w.set((x0 + 7, 0, z0 + 2), "crate").set((x0 + 7, 1, z0 + 2), "fruit_crate").set((x0 + 8, 0, z0 + 2), "pearl_crate").set((x0 - 1, 0, z0 + 2), "crate").set((x0 - 1, 0, z0 + 1), "crate").set((x0 - 1, 1, z0 + 1), "amber_lamp")
    w.fill((x0 + 1, 0, z0), (x0 + 5, 0, z0 + 2), "driftwood[cut=low]")
    w.ground((x0 - 1, z0 - 1), (x0 + 7, z0 + 4), 0)
    # the meadow
    for x, z in zip(r.integers(-56, 57, 2300), r.integers(-56, -9, 2300), strict=True):
        x, z = int(x), int(z)
        y = floor(x, z)
        if w.get((x, y, z)) == "air" and w.get((x, y - 1, z)) == "clover_turf" and not (z > -15 and abs(x) < 12 and r.random() < 0.7):
            w.set((x, y, z), "meadow_bloom" if r.random() < 0.28 else "wisp_grass")
    w.version += 1
    p.spot("beach", (0.5, -5.5))
    p.spot("pier", (6.5, 9.5))
    p.spot("stall", (-6.5, -4.4), "north")
    p.spot("trail", (0.5, -16.5), "east")
    p.blocks |= {"lamp": (4, 2, 8), "crate": (8, 0, -1)}
    p.look("wide", (15, 9, 25), (-1, 0.5, -7), 58)
    p.look("surface", (1.5, 1.7, 22), (-1.5, 0.5, 8), 54)
    p.look("under", (2.5, -5.4, 24), (-1.5, -4.4, 9), 64)
    p.look("pier", (13.2, 2.4, 17.5), (6.4, 1.0, 8), 52)
    p.look("stall", (-3.2, 2.5, 1.2), (-7.4, 1.5, -6), 54)
    p.look("trail", (4.5, 2.4, -8.2), (0.5, 1.4, -17), 56)
    p.live("trader", "otter", (-6.5, -7.5))
    p.live("trader2", "otter", (-1.2, -8.2), variant="saffron", face=20)
    for i in range(12):
        kind, looks = ("lamp_fish", ("default", "rose", "lime")) if i % 2 else ("sail_fish", ("default", "coral", "violet"))
        x, y, z = float(r.uniform(-9, 8)), float(r.uniform(-6.6, -3.2)), float(r.uniform(12, 19))
        f = p.live(f"fish{i + 1}", kind, (x, y, z), variant=looks[i // 2 % 3], scale=float(r.uniform(0.9, 1.5)))
        if f:
            d = 1 if i % 3 else -1
            f.swim((x + d * 6, y, z + 1), (x + d * 11, y + 0.3, z - 0.5), at=0, speed=float(r.uniform(0.7, 1.4)))
