"""Stages of the other dimensions, and of the deep: the portal, the Nether, the ancient city of the Warden and the End."""

from __future__ import annotations

import math

import numpy as np

from minecraftframes.stages import Pen, Stage, hills, stage
from minecraftframes.stages.outdoors import trees
from minecraftframes.world import World, _noise


@stage("portal", "portal_del_nether", "nether_portal", time=18.6)
def portal(p: Stage, lit: bool = True) -> None:
    """A Nether portal at dusk: obsidian frame on a ruined platform, with netherrack that burns around it, magma, gold, a chest and a dark forest behind. lit=False leaves it off (`place.light_up(at)` turns it on)."""
    size = 96
    h = hills(size, p.seed + 7, 8, lambda x, z: (np.hypot(x, z + 3) - 12) / 14)
    w = p.land(h, "grass", "dirt", "stone", "dark_forest")
    r = p.rng
    cz = -5                                                                    # where the frame is
    for x in range(-11, 13):                                                   # the Nether spreads over the grass
        for z in range(cz - 10, cz + 10):
            d = math.hypot((x - 0.5) * 0.9, z - cz) + r.uniform(-2.2, 2.2)
            if d < 8 and h[x + size // 2, z + size // 2] == 0:
                u = r.random()
                w.set((x, -1, z), "magma" if u < 0.10 else "netherrack" if u < 0.72 else "blackstone" if u < 0.86 else "crimson_nylium")
                if d < 7 and u > 0.12 and r.random() < 0.05 and (abs(x) > 3 or z < cz - 1):
                    w.set((x, -1, z), "netherrack").set((x, 0, z), "fire")
    # platform with steps, broken
    brick = lambda: ("stone_bricks", "stone_bricks", "cracked_stone_bricks", "mossy_stone_bricks", "polished_blackstone_bricks")[int(r.integers(5))]
    for x in range(-4, 6):
        for z in range(cz - 2, cz + 3):
            if not (abs(x - 0.5) > 4 and abs(z - cz) > 1):
                w.set((x, 0, z), brick())
    w.fill((-1, 0, cz + 3), (2, 0, cz + 3), "stone_brick_stairs[facing=north]")
    # the frame: 6 x 7, two cells deep at its foot
    x0, x1, y1 = -2, 3, 7
    w.fill((x0, 1, cz), (x1, y1, cz), "obsidian").fill((x0 + 1, 2, cz), (x1 - 1, y1 - 1, cz), "air")
    for at in ((x0, 3), (x1, 5), (x0 + 1, y1), (x1 - 1, 1)):
        w.set((*at, cz), "crying_obsidian")
    if lit:
        w.fill((x0 + 1, 2, cz), (x1 - 1, y1 - 1, cz), "portal[facing=south]")
    w.fill((x0 + 1, 1, cz + 1), (x1 - 1, 1, cz + 1), "stone_brick_slab")
    # broken columns, gold and a chest
    for x, z, t in ((-4, cz + 2, 4), (5, cz + 2, 2), (-4, cz - 2, 6), (5, cz - 2, 5)):
        for y in range(1, t + 1):
            w.set((x, y, z), "chiseled_stone_bricks" if y == t else brick())
    w.set((-4, 5, cz + 2), "lantern").set((5, 3, cz + 2), "gold_block").set((4, 1, cz + 1), "chest[facing=south]").set((-3, 1, cz + 1), "raw_gold_block").set((-6, 0, cz + 4), "stone_bricks").set((-6, 0, cz + 5), "mossy_stone_bricks").set((7, 0, cz + 3), "obsidian").set((-7, 0, cz + 1), "obsidian")
    w.set((7, 0, cz - 1), "blackstone").set((7, 1, cz - 1), "gold_block").set((6, 0, cz + 5), "netherrack").set((6, 1, cz + 5), "fire").set((-5, 0, cz + 6), "netherrack").set((-5, 1, cz + 6), "fire")
    w.fill((-4, 0, cz + 3), (-4, 2, cz + 3), "vine[facing=north]")
    trees(p, h, 60, "dark_oak", lambda x, z: math.hypot(x, z + 4) > 12 and not (z > 3 and abs(x) < 10), (6, 9), 4)
    p.plants(0.10, "forest", 5)
    s = p.scene
    s.light((0.5, 4.5, cz + 1.6), "#A040FF", power=3.2 if lit else 0.0, radius=11)
    s.light((0.5, 3.0, 5.0), "#C0A8FF", power=0.7, radius=9)
    if lit:
        p.air("portal", (0.5, 4, cz + 0.6), 34, spread=(1.8, 2.4, 0.25), size=1.0)
        p.hum("portal.portal", 6.0, 0.3, (0.5, 3, cz))
    p.blocks |= {"chest": (4, 1, cz + 1), "gold": (5, 3, cz + 2), "raw_gold": (-3, 1, cz + 1), "frame": (x0, 3, cz)}

    def light_up(at=0.0) -> None:
        t = s.time(at)
        w.fill((x0 + 1, 2, cz), (x1 - 1, y1 - 1, cz), "portal[facing=south]", at=t)
        s.flash(t, 0.35, "#B060FF", 0.6)
        s.sound("fire.ignite", t).sound("portal.trigger", t, 0.5)
        s.light((0.5, 4.5, cz + 1.6), "#A040FF", power=3.2, radius=11, at=t)
        s.burst("portal", (0.5, 4, cz + 0.6), t, count=260, spread=(1.8, 2.4, 0.3), seconds=max(s.seconds - t, 0.5))

    p.light_up = light_up
    p.spot("center", (0.5, 0.5))
    p.spot("portal", (0.5, cz + 1.5))
    p.spot("inside", (0.5, 2, cz + 0.5))
    p.spot("chest", (4.5, cz + 2.4), "north")
    p.look("wide", (3.6, 2.6, 9.4), (0.2, 3.9, cz), 60)
    p.look("front", (0.5, 2.3, 5.2), (0.5, 4.0, cz), 60)
    p.look("low", (-3.4, 0.6, 2.8), (0.9, 4.0, cz), 64)
    p.live("piglin", "zombie_pigman", (2.9, 1, cz + 2.4), face="southwest")


@stage("nether", "infierno", "inframundo", dimension="nether")
def nether(p: Stage) -> None:
    """The Nether: a ledge over a lake of lava, falls that come down from the roof, a fortress with its bridge behind, a crimson forest on the right, basalt and soul fire on the left, glowstone, and a ghast."""
    size, tall, depth = 120, 38, 14
    g = np.arange(size) - size // 2 + 0.5
    xx, zz = np.meshgrid(g, g, indexing="ij")
    rough = _noise(size, p.seed + 8, (22, 10, 5), (1.0, 0.5, 0.25))
    lake = np.hypot((xx + 2) / 1.7, zz + 19) - 11.5 + rough * 2.4
    lake = np.minimum(lake, np.hypot(xx + 15, (zz + 2) / 1.5) - 6.0 + rough * 1.5)
    h = np.round(np.clip((np.hypot(xx, zz) - 9) / 14, 0, 1) * (rough * 4 + 2)).astype(int)
    h = np.where(lake < 0, np.round(-3 - 3 * np.clip(-lake / 3, 0, 1)), np.where(lake < 1.4, np.minimum(h, 0), h)).astype(int)
    h += np.round(np.clip((np.abs(xx) - 27) / 10, 0, 1) * 9 + np.clip((-zz - 38) / 8, 0, 1) * 12).astype(int)
    w = p.land(h, "netherrack", "netherrack", "netherrack", "plains", height=tall, depth=depth)
    r, s2 = p.rng, size // 2
    n = {k: w._number(k) for k in ("netherrack", "lava", "nether_wart_block", "glowstone", "magma", "crimson_nylium", "soul_sand", "soul_soil", "blackstone", "basalt", "gravel", "quartz_ore", "nether_gold_ore")}
    yy = np.arange(tall + depth)[None, :, None] - depth
    H = h[:, None, :]
    w.base[(yy >= H) & (yy < -1)] = n["lava"]
    crimson = (xx > 3.5 + rough * 2) & (zz < 3 + rough * 3) & (lake > 0)
    soul = (xx < -3.5 + rough * 2) & (zz > -6) & (lake > 0)
    for i, j in zip(*np.nonzero(h > -3), strict=True):
        u, y = r.random(), int(h[i, j]) + depth - 1
        w.base[i, y, j] = n["crimson_nylium"] if crimson[i, j] else (n["soul_sand"] if u < 0.6 else n["soul_soil"]) if soul[i, j] else n["magma"] if lake[i, j] < 1.6 and u < 0.35 else n["gravel"] if u < 0.06 else n["quartz_ore"] if u > 0.97 else n["nether_gold_ore"] if u > 0.955 else n["netherrack"]
    # the roof, with what hangs from it
    roof = np.round(25 + _noise(size, p.seed + 12, (16, 7), (1.0, 0.5)) * 4.5 - np.clip((np.abs(xx) - 22) / 12, 0, 1) * 7 - np.clip((-zz - 34) / 10, 0, 1) * 6).astype(int)
    w.base[yy >= roof[:, None, :]] = n["netherrack"]
    for x, z, k in ((-5, -10, 5), (7, -13, 6), (1, -20, 7), (-11, -20, 5), (4, -3, 4), (12, -24, 6), (-14, -8, 4), (-2, -30, 6)):
        top = int(roof[x + s2, z + s2])
        for _ in range(k * 22):
            a, b, c = r.normal(0, 1.15, 3)
            w.set((round(x + a), round(top - abs(b) * 1.7), round(z + c)), "glowstone")
    for x, z in ((-6, -25), (10, -27), (-17, -14)):                             # falls
        for a, c in ((0, 0), (1, 0), (0, 1), (1, 1)):
            w.fill((x + a, -2, z + c), (x + a, int(roof[x + a + s2, z + c + s2]), z + c), "lava")
        p.air("lava", (x + 1, -0.6, z + 1), 4, spread=(1.2, 0.1, 1.2))
    # the fortress crosses behind, over arches
    z0, y0 = -31, 8
    w.fill((-40, y0, z0 - 2), (40, y0, z0 + 2), "nether_bricks")
    for z in (z0 - 2, z0 + 2):
        w.fill((-40, y0 + 1, z), (40, y0 + 1, z), "nether_bricks").fill((-40, y0 + 2, z), (40, y0 + 2, z), "nether_brick_fence")
    for x in range(-36, 41, 9):
        w.fill((x, -10, z0 - 2), (x + 2, y0 - 1, z0 + 2), "nether_bricks").fill((x - 1, y0 - 1, z0 - 2), (x + 3, y0 - 1, z0 + 2), "nether_bricks").fill((x - 2, y0 - 1, z0 - 2), (x + 4, y0 - 1, z0 + 2), "nether_bricks")
    k = Pen(w, 4, 0, z0)                                                       # its tower
    k.fill((-5, y0, -5), (5, y0 + 11, 5), "nether_bricks", hollow=True).fill((-5, y0, -5), (5, y0, 5), "nether_bricks").fill((-6, y0 + 9, -6), (6, y0 + 9, 6), "red_nether_bricks", hollow=True).fill((-5, y0 + 12, -5), (5, y0 + 12, 5), "nether_brick_fence", hollow=True)
    k.fill((-5, -10, -5), (5, y0 - 1, 5), "nether_bricks", hollow=True)
    for a in (-3, 0, 3):
        k.fill((a, y0 + 3, 5), (a, y0 + 6, 5), "nether_brick_fence").set(a, y0 + 4, 4, "glowstone")
    for a in (-5, 0, 5):
        k.set(a, y0 + 12, 5, "nether_bricks").set(a, y0 + 13, 5, "nether_bricks")
    # crimson forest
    for x, z, t in ((8, -4, 8), (13, -9, 11), (16, -2, 9), (12, 3, 7), (19, -13, 12), (9, -11, 6), (22, 3, 9)):
        y = int(h[x + s2, z + s2])
        if y < -2:
            continue
        w.fill((x, y, z), (x, y + t, z), "crimson_stem")
        for dy, rad in ((t - 2, 3.3), (t - 1, 3.1), (t, 2.4), (t + 1, 1.4)):
            for a in range(-4, 5):
                for c in range(-4, 5):
                    d = math.hypot(a, c)
                    if d <= rad and not (dy == t - 2 and d < 2.2) and (a or c or dy > t):
                        w.set((x + a, y + dy, z + c), "shroomlight" if r.random() < 0.07 else "nether_wart_block")
        for _ in range(5):
            a, c = (int(v) for v in r.integers(-3, 4, 2))
            if w.get((x + a, y + t - 2, z + c)) == "nether_wart_block":
                w.fill((x + a, y + t - 3 - int(r.integers(1, 3)), z + c), (x + a, y + t - 3, z + c), "weeping_vines")
    for i, j in zip(*np.nonzero(crimson & (h > -3)), strict=True):
        x, z, y = int(i) - s2, int(j) - s2, int(h[i, j])
        if r.random() < 0.13 and math.hypot(x, z) > 4 and w.get((x, y, z)) == "air" and w.get((x, y - 1, z)) == "crimson_nylium":
            w.set((x, y, z), ("crimson_roots", "crimson_roots", "crimson_fungus", "nether_sprouts")[int(r.integers(4))])
    # basalt columns and soul fire
    for _ in range(46):
        x, z = int(r.integers(-26, -5)), int(r.integers(-12, 6))
        y = int(h[x + s2, z + s2])
        if math.hypot(x, z) > 7:
            w.fill((x, y - 1, z), (x, y + int(r.integers(1, 7)) + (3 if x < -14 else 0), z), "basalt")
    for x, z in ((-5, 2), (-7, -3), (-6, 5), (-9, 1)):
        y = int(h[x + s2, z + s2])
        if w.get((x, y, z)) == "air" and y > -2:
            w.set((x, y - 1, z), "soul_soil").set((x, y, z), "soul_fire")
    for x, z in ((3, 4), (4, -6), (-3, -6), (5, 5)):
        if w.get((x, int(h[x + s2, z + s2]), z)) == "air" and h[x + s2, z + s2] > -2:
            w.set((x, int(h[x + s2, z + s2]) - 1, z), "netherrack").set((x, int(h[x + s2, z + s2]), z), "fire")
    s = p.scene
    s.fog = (20, 78)
    s.light((-2, 1, -12), "#FF6020", power=2.6, radius=20)
    s.light((0.5, 3.5, 6), "#FF9060", power=0.8, radius=10)
    s.light((-7, 1.5, 0), "#30C8E0", power=1.6, radius=6)
    p.air("spore", (3, 4, -2), 22, spread=(9, 5, 9))
    p.air("flame", (0, 0, -10), 5, spread=(10, 0.6, 5), size=0.7, speed=1.6)
    p.spot("center", (0.5, 0.5))
    p.spot("edge", (0.5, -5.0), "north")
    p.spot("forest", (6.5, -1.5), "west")
    p.spot("soul", (-4.4, 0.8), "east")
    p.spot("bridge", (-8, y0 + 1, z0 + 0.5), "south")
    p.look("wide", (1.8, 4.4, 11.5), (0.2, 5.2, -14), 66)
    p.look("lake", (0.6, 2.4, 2.4), (-1.0, 1.6, -20), 62)
    p.look("fortress", (-4, 4.0, -6), (2, 11, -31), 60)
    p.look("forest", (1.5, 2.6, 5.0), (12, 4.0, -7), 62)
    p.live("ghast", "ghast", (-7, 9, -17), face="southeast")
    p.live("piglin", "piglin", (4.2, -1.6), face="southwest")
    p.live("strider", "strider", (2.5, -1.3, -11), face="west")
    p.stroll("ghast", (-2, 10.5, -19), (-7.5, 8.5, -16), start=0.2, speed=1.0, rest=0.4)
    p.stroll("strider", (-6, -1.3, -12), (3, -1.3, -11), speed=1.2, rest=0.6)
    p.stroll("piglin", (2.6, -3.2), (4.2, -1.6), start=0.8, speed=1.2, rest=1.8)
    p.hum("ambient.nether_wastes.mood", 11.0, 0.3)
    p.hum("liquid.lava", 3.3, 0.2, (0, 0, -12))


@stage("ancient_city", "calabozo", "calabozo_del_warden", "warden", "ciudad_antigua", "deep_dark", "mazmorra", dimension="cave")
def ancient_city(p: Stage) -> None:
    """The dungeon of the Warden: an ancient city in the deep dark, with its great frame of reinforced deepslate, columns, soul lanterns, sculk that glows, sensors, shriekers and a chest. The Warden waits in front of the frame."""
    size = 92
    w = p.world = World((size, 48, size), (-46, -10, -58), "plains")
    r = p.rng
    X, Y, Z = w.size
    g, gz = np.arange(X) - 46 + 0.5, np.arange(Z) - 58 + 0.5
    xx, zz = np.meshgrid(g, gz, indexing="ij")
    n1, n2 = _noise(size, p.seed + 20, (17, 7), (1.0, 0.5)), _noise(size, p.seed + 21, (13, 5), (1.0, 0.6))
    far = np.hypot(xx / 25, (zz + 15) / 33) + n1 * 0.08
    floor = np.round(np.clip((far - 0.62) / 0.3, 0, 1) * 7 + np.clip((np.hypot(xx, zz) - 9) / 8, 0, 1) * n2 * 1.2).astype(int)
    floor[(np.abs(xx - 0.5) < 9) & (zz > -32)] = 0
    roof = np.round(9 + 21 * np.sqrt(np.clip(1 - far**2, 0, 1)) + n2 * 2.5).astype(int)
    yy = np.arange(Y)[None, :, None] - 10
    open_ = (yy >= floor[:, None, :]) & (yy < roof[:, None, :]) & (far < 1)[:, None, :]
    w.base[:] = w._number("deepslate")
    u = r.random(w.size)
    w.base[u > 0.9] = w._number("tuff")
    w.base[u > 0.985] = w._number("cobbled_deepslate")
    w.base[open_] = 0
    w.deck = floor.astype(np.int32)
    w.rooms.append((np.array([-24, -2, -50]), np.array([25, 36, 16])))
    # sculk that spreads over the ground
    top = lambda x, z: int(floor[x + 46, z + 58])
    spread = _noise(size, p.seed + 22, (9, 4), (1.0, 0.7))
    for i, j in zip(*np.nonzero(far < 1), strict=True):
        x, z, y = int(i) - 46, int(j) - 58, int(floor[i, j])
        if spread[i, j] > -0.12:
            w.set((x, y - 1, z), "sculk")
            v = r.random()
            if math.hypot(x, z) > 3.5 and abs(x - 0.5) > 3:
                if v < 0.016:
                    w.set((x, y, z), "sculk_sensor[active=true]" if v < 0.010 else "sculk_sensor")
                elif v < 0.021:
                    w.set((x, y, z), "sculk_catalyst")
    # the street, with its worn carpet
    for z in range(-26, 14):
        for x in range(-3, 5):
            v = r.random()
            if abs(x - 0.5) < 3 or v < 0.5:
                w.set((x, -1, z), "sculk" if v < 0.13 else "cracked_deepslate_tiles" if v < 0.3 else "polished_deepslate" if x in (-2, 3) else "deepslate_tiles")
        for x in (0, 1):
            if z < 8 and r.random() < 0.72:
                w.set((x, 0, z), "gray_carpet")
    # the great frame, on its steps
    cz = -24
    for i in range(3):
        w.fill((-10 + i, i, cz - 5), (11 - i, i, cz + 6 - i * 2), "deepslate_tiles").fill((-4 + i, i, cz + 6 - i * 2 + 1), (5 - i, i, cz + 6 - i * 2 + 1), "deepslate_tile_stairs[facing=north]").fill((-10 + i, i, cz + 6 - i * 2), (11 - i, i, cz + 6 - i * 2), "polished_deepslate")
    x0, x1, y1 = -7, 8, 17
    w.fill((x0, 3, cz), (x1, y1, cz + 1), "reinforced_deepslate").fill((x0 + 2, 4, cz), (x1 - 2, y1 - 2, cz + 1), "air").fill((x0 + 2, 3, cz), (x1 - 2, 3, cz + 1), "reinforced_deepslate")
    w.fill((x0 + 2, 4, cz - 2), (x1 - 2, y1 - 2, cz - 2), "sculk").fill((x0 + 2, 4, cz - 1), (x1 - 2, y1 - 2, cz - 1), "air")
    for x in range(x0, x1 + 1):
        for y in range(3, y1 + 1):
            if w.get((x, y, cz + 1)) == "reinforced_deepslate" and r.random() < 0.14:
                w.set((x, y, cz + 2), "sculk_vein[facing=north]")
    for x in (x0 + 2, x1 - 2):
        w.fill((x, 4, cz + 2), (x, 4, cz + 2), "soul_campfire")
    # columns, arches and ruins on both sides
    for z in (-19, -12, -5, 3):
        for a in (-6, 7):
            t = {-19: 13, -12: 11, -5: 9 if a < 0 else 5, 3: 3 if a < 0 else 10}[z]
            w.fill((a - 1, 0, z - 1), (a + 1, 0, z + 1), "polished_deepslate").fill((a, 1, z), (a, t, z), "deepslate_bricks").set((a, 2, z), "chiseled_deepslate").set((a, t - 1, z), "chiseled_deepslate")
            if t > 8:
                w.fill((a - 1, t, z - 1), (a + 1, t, z + 1), "deepslate_tile_slab").set((a, t, z), "deepslate_tiles")
                i = 1 if a < 0 else -1
                w.fill((a, t - 2, z), (a + 2 * i, t - 2, z), "deepslate_brick_wall").set((a + 2 * i, t - 3, z), "chain").set((a + 2 * i, t - 4, z), "soul_lantern[hanging=true]")
            else:
                w.set((a, t + 1, z), "soul_lantern")
    for a, i in ((-14, 1), (14, -1)):                                          # houses that fell
        for z in (-16, -5):
            for x in range(a - 3, a + 4):
                for c in range(z - 3, z + 4):
                    edge = abs(x - a) == 3 or abs(c - z) == 3
                    b = top(x, c) if abs(x) < 40 else 0
                    w.set((x, b - 1, c), "deepslate_tiles")
                    if edge and not (x == a + 3 * i and abs(c - z) < 2):
                        t = 5 - int(abs(x - a - 3 * i) * 0.4) + int(r.integers(-2, 2))
                        w.fill((x, b, c), (x, b + max(t, 0), c), "deepslate_bricks" if r.random() < 0.7 else "cracked_deepslate_bricks")
            w.set((a, top(a, z), z), "soul_lantern").set((a + 1, top(a + 1, z), z + 1), "candle[candles=3,lit=true]")
    w.set((4, 0, -4), "sculk_shrieker").set((-3, 0, -8), "sculk_shrieker").set((-4, 0, 1), "sculk_sensor[active=true]").set((5, 0, 0), "sculk_sensor").set((5, 0, -8), "chest[facing=west]").set((5, 0, -9), "white_candle[candles=4,lit=true]").set((5, 0, -7), "white_candle[candles=2,lit=true]").set((-4, 0, -10), "sculk_catalyst")
    w.set((-4, 0, 5), "sculk_sensor[active=true]").set((-5, 0, -2), "white_candle[candles=3,lit=true]")
    s = p.scene
    s.lamps, s.fog = "#58C8D8", (20, 72)
    s.grade.setdefault("exposure", 0.95)
    s.light((0.5, 9.0, cz + 4), "#20C0D8", power=2.4, radius=19)
    s.light((0.5, 6.0, -5), "#78B8D0", power=3.4, radius=13)
    s.light((0.5, 4.5, 6), "#90B8D0", power=2.4, radius=11)
    s.light((-7, 7, -14), "#3098B0", power=2.6, radius=13)
    s.light((8, 7, -14), "#3098B0", power=2.6, radius=13)
    s.light((0.5, 11.0, -12), "#3080A0", power=1.2, radius=20)
    p.air("soul", (0, 1, -10), 9, spread=(8, 1.2, 10), size=1.3)
    p.air("spore", (0, 5, -8), 16, spread=(9, 6, 12), colour=(0.2, 0.9, 0.9))
    p.blocks |= {"shrieker": (4, 0, -4), "sensor": (-4, 0, 1), "chest": (5, 0, -8), "catalyst": (-4, 0, -10)}

    def shriek(at=0.0) -> None:
        t, (x, y, z) = s.time(at), p.blocks["shrieker"]
        s.sound("shriek.sculk_shrieker", t, 1.3, where=(x, y, z))
        for i in range(8):
            s.burst("star", (x + 0.5, y + 0.9 + i * 0.35, z + 0.5), t + i * 0.12, count=16, spread=(0.4, 0.05, 0.4), colour=(0.3, 0.9, 1.0), speed=0.7)
        s.light((x + 0.5, 2, z + 0.5), "#40E0FF", power=4.0, radius=8, at=t, until=t + 1.2)
        s.camera.shake(t, 1.0, 0.7)

    p.shriek = shriek
    p.spot("center", (0.5, 0.5))
    p.spot("warden", (0.5, -9.5))
    p.spot("shrieker", (2.8, -3.0), "northeast")
    p.spot("chest", (3.9, -7.5), "east")
    p.spot("frame", (0.5, -21.0))
    p.look("wide", (1.4, 3.4, 11.0), (0.3, 6.2, -14), 64)
    p.look("warden", (2.0, 1.4, -1.0), (0.4, 2.6, -11), 56)
    p.look("frame", (0.5, 4.4, -7), (0.5, 9.0, -24), 66)
    p.look("shrieker", (1.0, 1.7, 1.2), (4.4, 0.6, -3.8), 50)
    p.live("warden", "warden", p["warden"])
    p.stroll("warden", (1.4, -6.8), (-0.8, -10.5), start=1.2, speed=1.0, rest=2.0)
    p.hum("ambient.cave", 8.0, 0.35)
    p.hum("mob.warden.heartbeat", 1.6, 0.5, (0.5, 2, -9))


@stage("end", "end_del_dragon", "end_del_dragón", "fin", "the_end", "dragon", "dragón", dimension="end")
def end(p: Stage, won: bool = False) -> None:
    """The island of the End with its obsidian towers, crystals that burn on them, the fountain in the middle and the dragon that flies around. won=True opens the exit portal, puts the egg and leaves the dragon out."""
    size, depth = 140, 22
    g = np.arange(size) - size // 2 + 0.5
    xx, zz = np.meshgrid(g, g, indexing="ij")
    rough = _noise(size, p.seed + 30, (24, 9, 4), (1.0, 0.45, 0.2))
    far = np.hypot(xx, zz + 14) + rough * 5
    h = np.where(np.hypot(xx, zz + 6) > 14, np.round(rough * 1.6), 0).astype(int)
    w = p.land(h, "end_stone", "end_stone", "end_stone", "plains", height=48, depth=depth)
    yy = np.arange(48 + depth)[None, :, None] - depth
    low = -np.clip((52 - far) / 52, 0, 1) ** 0.55 * 19 + rough * 2.5             # the island is thin at its edge
    w.base[(far > 50)[:, None, :] | (yy < low[:, None, :])] = 0
    r = p.rng
    # the towers, around the fountain
    cx, cz = 0, -12
    towers = []
    for i in range(10):
        a = math.radians(i * 36 + 18)
        x, z = round(cx + math.sin(a) * 25), round(cz - math.cos(a) * 25)
        t, rad = (15, 24, 18, 27, 13, 14, 26, 17, 22, 16)[i], (2.4, 3.3, 2.6, 3.5, 2.2, 2.2, 3.4, 2.5, 3.2, 2.4)[i]
        if z > 4:                                                              # where the camera walks
            continue
        towers.append((x, z, t))
        for u in range(-4, 5):
            for v in range(-4, 5):
                if math.hypot(u, v) <= rad:
                    w.fill((x + u, -3, z + v), (x + u, t, z + v), "obsidian")
        w.set((x, t + 1, z), "bedrock")
        if i in (2, 8):                                                        # two have a cage
            w.fill((x - 2, t + 1, z - 2), (x + 2, t + 4, z + 2), "iron_bars", hollow=True).fill((x - 2, t + 5, z - 2), (x + 2, t + 5, z + 2), "iron_bars")
        if not won:
            c = p.live(f"crystal{len(towers)}", "ender_crystal", (x + 0.5, t + 2, z + 0.5), scale=1.3)
            if c:
                p.scene.light((x + 0.5, t + 3, z + 0.5), "#FF70E0", power=2.2, radius=7)
                p.air("flame", (x + 0.5, t + 2, z + 0.5), 5, spread=(0.4, 0.2, 0.4), size=1.4)
    # the fountain
    for u in range(-4, 5):
        for v in range(-4, 5):
            d = math.hypot(u, v)
            if d < 3.6:
                w.set((cx + u, 0, cz + v), "bedrock")
            if 2.7 <= d < 3.7:
                w.set((cx + u, 1, cz + v), "bedrock")
            elif d < 2.7 and won and (u or v):
                w.set((cx + u, 1, cz + v), "end_portal")
    w.fill((cx, 1, cz), (cx, 5, cz), "bedrock")
    for dx, dz, f in ((0, 1, "south"), (0, -1, "north"), (1, 0, "east"), (-1, 0, "west")):
        w.set((cx + dx, 4, cz + dz), f"torch[facing={f}]")
    if won:
        w.set((cx, 6, cz), "dragon_egg")
        p.scene.light((cx + 0.5, 3, cz + 0.5), "#6040C0", power=2.5, radius=9)
    s = p.scene
    s.fog = (60, 170)
    s.light((0.5, 4.5, 7), "#E8D8FF", power=0.7, radius=12)
    s.light((0.5, 8, -10), "#C080FF", power=0.7, radius=16)
    p.air("portal", (0, 3, -8), 14, spread=(12, 3, 10), size=1.3)
    p.blocks |= {"egg": (cx, 6, cz), "fountain": (cx, 3, cz)}
    p.spot("center", (0.5, 0.5))
    p.spot("fountain", (0.5, -7.2))
    p.spot("tower", (towers[0][0] + 0.5, towers[0][1] + 5.0))
    p.look("wide", (3.2, 3.0, 13.5), (0.0, 9.0, -14), 70)
    p.look("fountain", (3.0, 2.2, -2.2), (0.3, 2.8, -12), 56)
    p.look("above", (17, 27, 14), (-1, 4, -14), 62)
    p.look("sky", (0.5, 1.4, 4.5), (0.5, 13, -14), 74)
    s.grade.setdefault("exposure", 0.55)
    if not won and p.live("dragon", "ender_dragon", (12, 14, -14)):
        ring = [(cx + math.cos(a) * 12, 13.5 + 2 * math.sin(a * 2), cz - 3 + math.sin(a) * 9) for a in np.linspace(0, math.tau, 25)[1:]]
        turns = math.ceil(s.seconds * 7 / 60) + 1
        p.cast["dragon"].walk(*(ring * turns), at=0.0, speed=6.5)
        s.light(p.cast["dragon"], "#C8A0FF", power=9.0, radius=16)
        t = 1.0
        while t < s.seconds:
            s.sound("mob.enderdragon.growl", t, 0.5, where=p.cast["dragon"])
            t += 7
    for i, (x, z) in enumerate(((-5.5, -4.5), (6.5, -8.5), (-9, -16), (9, -20))):
        p.live(f"enderman{i + 1}", "enderman", (x, z), face=float(r.uniform(-60, 60)))
    p.stroll("enderman1", (-3.8, -6.5), (-5.5, -4.5), start=0.8, speed=1.2, rest=2.0)
