"""Stages under the sky: village, mine, house, farm, river and desert."""

from __future__ import annotations

import math

import numpy as np

from minecraftframes.stages import Pen, Stage, hills, stage
from minecraftframes.world import _noise

# what each village is made of: base, posts, walls, planks, stairs, slab, door, fence, path, lamp
BUILT = {
    "plains": {"base": "cobblestone", "post": "oak_log", "wall": "white_terracotta", "plank": "oak_planks", "stairs": "oak_stairs", "slab": "oak_slab", "wood": "oak", "path": "grass_path", "tree": "oak", "top": "grass",
               "under": "dirt", "biome": "plains", "crop": "wheat", "stone": "stone_bricks"},
    "taiga": {"base": "cobblestone", "post": "spruce_log", "wall": "spruce_planks", "plank": "stripped_spruce_log", "stairs": "spruce_stairs", "slab": "spruce_slab", "wood": "spruce", "path": "grass_path", "tree": "spruce",
              "top": "grass", "under": "dirt", "biome": "taiga", "crop": "potatoes", "stone": "mossy_cobblestone"},
    "savanna": {"base": "acacia_log", "post": "acacia_log", "wall": "orange_terracotta", "plank": "acacia_planks", "stairs": "acacia_stairs", "slab": "acacia_slab", "wood": "acacia", "path": "grass_path", "tree": "acacia",
                "top": "grass", "under": "dirt", "biome": "savanna", "crop": "wheat", "stone": "smooth_stone"},
    "desert": {"base": "cut_sandstone", "post": "cut_sandstone", "wall": "smooth_sandstone", "plank": "sandstone", "stairs": "sandstone_stairs", "slab": "sandstone_slab", "wood": "jungle", "path": "smooth_sandstone",
               "tree": "", "top": "sand", "under": "sand", "biome": "desert", "crop": "beetroot", "stone": "chiseled_sandstone"},
    "snowy": {"base": "stone_bricks", "post": "stripped_spruce_log", "wall": "spruce_planks", "plank": "spruce_planks", "stairs": "spruce_stairs", "slab": "spruce_slab", "wood": "spruce", "path": "grass_path", "tree": "spruce",
              "top": "snow", "under": "dirt", "biome": "snowy", "crop": "beetroot", "stone": "packed_ice"},
}


def lamp(p: Stage, x: int, y: int, z: int, wood: str = "oak") -> None:
    """A post with four lanterns."""
    w = p.world
    w.fill((x, y, z), (x, y + 2, z), f"{wood}_fence").set((x, y + 3, z), f"stripped_{wood}_log")
    for dx, dz, f in ((0, 1, "south"), (0, -1, "north"), (1, 0, "east"), (-1, 0, "west")):
        w.set((x + dx, y + 3, z + dz), f"torch[facing={f}]")


def cottage(p: Stage, k: dict, x: int, z: int, front: str = "south", wide: int = 3, deep: int = 5, tall: int = 3, chimney: bool = True) -> Pen:
    """A small house: x, z is the cell of its door. Its walls go from -wide to wide, and `deep` cells behind the door."""
    n = Pen(p.world, x, 0, z, front)
    a, c = wide, -deep
    n.fill((-a, -1, c), (a, -1, 0), k["base"]).fill((-a, 0, c), (a, 0, 0), k["base"], hollow=True).fill((-a, 1, c), (a, tall, 0), k["wall"], hollow=True)
    for i in (-a, a):
        for j in (c, 0):
            n.fill((i, 0, j), (i, tall, j), k["post"])
    n.fill((-a, tall + 1, c), (a, tall + 1, 0), k["plank"], hollow=True)
    n.gable(-a, a, c, 0, tall + 1, k["stairs"], k["plank"], k["slab"])
    n.fill((-1, 0, 0), (1, 2, 0), k["plank"]).door(0, 0, 0, k["wood"])
    for i in {-a + 1, a - 1}:
        n.set(i, 1, 0, "glass_pane").set(i, 1, c, "glass_pane")
    if tall > 3:
        for i in (-1, 0, 1):
            n.set(i, 4, 0, "glass_pane")
    m = c // 2
    for i in (-a, a):
        n.set(i, 1, m, "glass_pane").set(i, 1, m - 1, "glass_pane")
    n.fill((-1, 0, 1), (1, 0, 1), k["path"] if k["biome"] == "desert" else "air")
    n.set(-1, 2, 1, "torch[facing=south]").set(1, 2, 1, "torch[facing=south]")
    n.set(-a + 1, 0, 1, "composter[level=6]" if wide > 3 else "barrel")
    if k["biome"] != "desert":
        for i in range(2, a + 1):
            n.set(i, 0, 1, "oak_leaves" if k["tree"] != "spruce" else "sweet_berry_bush")
    n.set(0, 0, c + 1, "red_bed[facing=north,part=head]").set(0, 0, c + 2, "red_bed[facing=north,part=foot]").set(a - 1, 0, c + 1, "crafting_table").set(0, tall, m, "lantern[hanging=true]")
    if chimney:
        n.fill((a - 1, 0, c - 1), (a - 1, tall + 4, c - 1), "cobblestone").set(a - 1, tall + 5, c - 1, "campfire")
        sx, sz = n.middle(a - 1, c - 1)
        p.air("smoke", (sx, tall + 6, sz), 5, spread=0.2, size=2.2, speed=1.6, colour=(0.45, 0.45, 0.45))
    return n


def field(p: Stage, x: int, z: int, wide: int, deep: int, crop: str, border: str) -> None:
    """Crops with their water in the middle."""
    w = p.world
    w.fill((x, 0, z), (x + wide + 1, 0, z + deep + 1), f"{border}[axis=x]" if border.endswith("log") else border, hollow=True)
    for c in (z, z + deep + 1):
        w.fill((x, 0, c), (x + wide + 1, 0, c), f"{border}[axis=x]" if border.endswith("log") else border)
    if border.endswith("log"):
        for a in (x, x + wide + 1):
            w.fill((a, 0, z), (a, 0, z + deep + 1), f"{border}[axis=z]")
    w.fill((x + 1, -1, z + 1), (x + wide, -1, z + deep), "farmland")
    most = {"wheat": 7, "carrots": 3, "potatoes": 3, "beetroot": 3}[crop]
    for i in range(x + 1, x + wide + 1):
        for j in range(z + 1, z + deep + 1):
            w.set((i, 0, j), f"{crop}[age={max(0, most - int(p.rng.integers(0, 2 + (most > 3))))}]")
    m = x + (wide + 1) // 2
    w.fill((m, -1, z + 1), (m, -1, z + deep), "water").fill((m, 0, z + 1), (m, 0, z + deep), "air")


def trees(p: Stage, h: np.ndarray, count: int, kind: str, free, tall=(4, 7), gap: int = 5) -> None:
    """Trees where free(x, z) says yes."""
    size = h.shape[0]
    done: list = []
    for _ in range(count * 12):
        if len(done) >= count:
            break
        x, z = (int(v) for v in p.rng.integers(-size // 2 + 3, size // 2 - 3, 2))
        if not free(x, z) or any(abs(x - a) + abs(z - b) < gap for a, b in done):
            continue
        done.append((x, z))
        p.world.tree((x, int(h[x + size // 2, z + size // 2]), z), kind, int(p.rng.integers(*tall)), p.seed)


@stage("village", "aldea", "pueblo", time="morning")
def village(p: Stage, biome: str = "plains") -> None:
    """A village around its square: well, church with a bell, houses with smoke, smithy, crops, market and lamps. biome: plains, taiga, savanna, desert, snowy."""
    if biome not in BUILT:
        raise ValueError(f"no village of {biome!r}: use {', '.join(BUILT)}")
    k = BUILT[biome]
    h = hills(112, p.seed, 7, lambda x, z: (np.maximum(np.abs(x) - 19, np.maximum(z - 16, -z - 33)) / 14))
    w = p.land(h, k["top"], k["under"], "sandstone" if biome == "desert" else "stone", k["biome"])
    # streets with ragged edges
    r = p.rng
    for x in range(-19, 20):
        for z in range(-31, 18):
            d = min(abs(x - 0.5) - 1.6, abs(z + 3.5) - 1.6, math.hypot(x - 0.5, z + 1.5) - 5.2)
            if d + r.uniform(-0.6, 0.6) < 0 and w.get((x, -1, z)) == k["top"]:
                w.set((x, -1, z), k["path"] if r.random() < 0.95 else "coarse_dirt" if biome != "desert" else "cut_sandstone")
    # the well
    x, z = -5, -9
    w.fill((x, -1, z), (x + 3, 0, z + 3), k["stone"], hollow=True).fill((x + 1, -4, z + 1), (x + 2, -1, z + 2), "water").fill((x + 1, 0, z + 1), (x + 2, 0, z + 2), "air")
    for i in (x, x + 3):
        for j in (z, z + 3):
            w.fill((i, 1, j), (i, 2, j), f"{k['wood']}_fence")
    w.fill((x, 3, z), (x + 3, 3, z + 3), k["slab"]).fill((x + 1, 3, z + 1), (x + 2, 3, z + 2), k["plank"]).set((x + 1, 2, z + 1), "chain").set((x + 1, 1, z + 1), "lantern[hanging=true]")
    # church at the end of the street
    n = Pen(w, 0, 0, -22)
    n.fill((-4, -1, -9), (4, -1, 0), k["stone"]).fill((-4, 0, -9), (4, 5, 0), k["base"], hollow=True)
    n.gable(-4, 4, -9, 0, 6, k["stairs"], k["base"], k["slab"])
    n.fill((-2, 0, 0), (2, 13, 4), k["base"], hollow=True).fill((-2, 0, 0), (2, 0, 4), k["stone"], hollow=True).fill((-1, 0, 0), (1, 3, 0), "air")
    n.fill((-2, 13, 0), (2, 13, 4), k["stone"]).fill((-1, 9, 0), (1, 11, 4), "air").fill((-2, 9, 1), (2, 11, 3), "air").set(0, 12, 2, k["plank"]).set(0, 11, 2, "bell")
    for i, f in ((0, "north"), (1, "north"), (2, "north")):
        n.fill((-3 + i, 14 + i, 5 - i), (3 - i, 14 + i, 5 - i), f"{k['stairs']}[facing={f}]").fill((-3 + i, 14 + i, -1 + i), (3 - i, 14 + i, -1 + i), f"{k['stairs']}[facing=south]")
        n.fill((-3 + i, 14 + i, i), (-3 + i, 14 + i, 4 - i), f"{k['stairs']}[facing=east]").fill((3 - i, 14 + i, i), (3 - i, 14 + i, 4 - i), f"{k['stairs']}[facing=west]")
    n.set(0, 17, 2, k["plank"]).set(0, 18, 2, "lightning_rod").door(0, 0, 4, k["wood"]).fill((0, 3, 4), (0, 6, 4), "yellow_stained_glass_pane")
    n.set(-1, 2, 5, "torch[facing=south]").set(1, 2, 5, "torch[facing=south]")
    # houses
    other = {**k, "stairs": "spruce_stairs", "slab": "spruce_slab", "plank": "spruce_planks"} if biome == "plains" else k
    cottage(p, other, -12, -8, "east")
    cottage(p, other, 9, -10, "south", wide=4, deep=6, tall=4)
    cottage(p, k, -9, -19, "south")
    cottage(p, k, 12, -22, "west", chimney=False)
    cottage(p, k, -14, 7, "east", wide=3, deep=5)
    # smithy, open to the square
    n = Pen(w, 12, 0, 3, "west")
    n.fill((-3, -1, -6), (3, -1, 0), "smooth_stone").fill((-3, 0, -6), (3, 3, -6), "cobblestone").fill((-3, 0, -5), (-3, 3, -3), "cobblestone")
    for i in (-3, 3):
        n.fill((i, 0, 0), (i, 3, 0), k["post"])
    n.fill((3, 0, -6), (3, 3, -6), k["post"]).fill((-4, 4, -7), (4, 4, 1), k["slab"]).fill((-3, 4, -6), (3, 4, 0), k["plank"])
    n.fill((-2, 0, -5), (0, 0, -4), "cobblestone").fill((-2, 0, -5), (-1, 0, -5), "lava").set(0, 0, -5, "lit_furnace[facing=south]").set(1, 0, -5, "lit_blast_furnace[facing=south]").set(1, 1, -5, "furnace[facing=south]")
    n.set(2, 0, -2, "anvil[facing=east]").set(-1, 0, -1, "grindstone").set(2, 0, -5, "chest[facing=south]").set(0, 3, -2, "lantern[hanging=true]").set(-2, 0, -2, "water_cauldron")
    fx, fz = n.middle(-1, -5)
    p.air("lava", (fx, 1, fz), 1.5, spread=0.4)
    # market stall, crops, hay
    for i, wool in ((0, "red"), (1, "white"), (2, "red"), (3, "white"), (4, "red")):
        w.fill((-13 + i, 3, 0), (-13 + i, 3, 2), f"{wool}_wool")
    for i in (-13, -9):
        w.fill((i, 0, 2), (i, 2, 2), f"{k['wood']}_fence").fill((i, 0, 0), (i, 2, 0), f"{k['wood']}_fence")
    w.fill((-12, 0, 2), (-10, 0, 2), "barrel").set((-12, 1, 2), "cake").set((-10, 1, 2), "potted_poppy").set((-11, 1, 2), "melon")
    field(p, 7, 8, 7, 6, k["crop"], k["post"] if k["post"].endswith("log") and "stripped" not in k["post"] else "oak_log" if biome != "desert" else "cut_sandstone")
    for a, b, c in ((5, 0, -7), (6, 0, -7), (5, 0, -8), (5, 1, -7), (-7, 0, 4), (-8, 0, 4), (-8, 0, 5), (-8, 1, 4)):
        w.set((a, b, c), "hay_block" if (a + c) % 3 else "hay_block[axis=x]")
    for a, c in ((-5, 5), (3, -7), (4, -14), (-3, -15)):
        lamp(p, a, 0, c, "oak" if biome == "desert" else k["wood"])
    if k["tree"]:
        trees(p, h, 26, k["tree"], lambda x, z: max(abs(x) - 18, z - 17, -z - 33) > 0 and not (z > 10 and abs(x) < 9))
        if biome == "plains":
            w.tree((6, 0, -17), "oak", 5, p.seed)
    p.plants(0.13 if biome not in ("desert", "snowy") else 0.01 if biome == "desert" else 0.0, "desert" if biome == "desert" else biome)
    p.spot("square", (0.5, 0.5))
    p.spot("well", (-0.4, -6.5), "west")
    p.spot("church", (0.5, -15.5))
    p.spot("smithy", (10.5, 3.5), "east")
    p.spot("market", (-10.5, 3.8), "north")
    p.spot("field", (10.5, 7), "south")
    p.spot("street", (0.5, 9))
    p.blocks |= {"bell": (0, 11, -20), "anvil": n.spot(2, 0, -2), "chest": n.spot(2, 0, -5), "furnace": n.spot(0, 0, -5), "hay": (5, 1, -7), "well": (-4, -1, -8), "church_door": (0, 0, -18)}
    p.look("wide", (6.5, 6.2, 15.5), (-0.8, 3.6, -9), 62)
    p.look("square", (3.2, 2.1, 7.4), (-0.4, 2.0, -4), 55)
    p.look("above", (13, 21, 22), (-1, 0, -8), 58)
    p.look("smithy", (6.6, 2.2, 5.6), (14, 1.3, 2.8), 60)
    p.live("golem", "iron_golem", (3.6, -8.5), face=30)
    p.live("farmer", "villager", (-2.4, -5.0), profession="farmer")
    p.live("smith", "villager", (13.3, 3.6), profession="weaponsmith", face="west")
    p.live("librarian", "villager", (2.6, -12), profession="librarian")
    p.live("child", "villager", (-3.4, -1.0), baby=True)
    p.live("cat", "cat", (4.4, -5.4), face="southwest")
    p.stroll("farmer", (-2.6, -1.6), (-6.4, -2.6), (-2.4, -5.0), speed=1.1)
    p.stroll("librarian", (1.6, -5.6), (1.6, -13.5), start=0.4, speed=1.3)
    p.stroll("child", (3.2, -3.4), (4.2, 1.8), (-3.4, -1.0), speed=2.6, rest=0.5)
    p.stroll("golem", (2.6, -14.5), (3.6, -8.5), start=1.0, speed=0.9, rest=2)


@stage("mine", "mina", "entrada_de_la_mina", time="morning")
def mine(p: Stage) -> None:
    """The mouth of a mine in the mountain: timbered entrance with rails that come out of it, carts, lanterns, scaffolding, piles of ore and a miners' camp. To dig inside, the stage is `tunnel`."""
    def flat(x, z):
        return np.clip((-z - 9) / 10, 0, 1) + np.clip((np.abs(x) - 13) / 12, 0, 1) * np.clip((8 - z) / 12, 0, 1)

    size = 104
    h = hills(size, p.seed + 3, 6, lambda x, z: (np.hypot(x, z) - 13) / 14)
    g = np.arange(size) - size // 2 + 0.5
    xx, zz = np.meshgrid(g, g, indexing="ij")
    wall = np.clip(flat(xx, zz), 0, 1) * (15 + 6 * np.cos(xx / 9) + hills(size, p.seed + 5, 5, lambda x, z: x * 0 + 1))
    h = np.minimum(np.maximum(h, np.round(wall * np.clip((36 - np.hypot(xx, zz + 12) * 0.55) / 24, 0, 1))), 27).astype(int)
    h[(np.abs(xx - 0.5) < 3) & (zz > -9)] = 0
    w = p.land(h, "grass", "dirt", "stone", "taiga", height=42)
    r = p.rng
    seam = _noise(size, p.seed + 9, (9, 4), (1.0, 0.4))
    # bare rock where it is steep, with veins
    steep = np.maximum(np.abs(np.gradient(h.astype(float))[0]), np.abs(np.gradient(h.astype(float))[1]))
    for i, j in zip(*np.nonzero((steep >= 0.9) | (h > 17)), strict=True):
        x, z = int(i) - size // 2, int(j) - size // 2
        lowest = int(h[max(0, i - 1) : i + 2, max(0, j - 1) : j + 2].min())
        for y in range(lowest - 1, int(h[i, j])):
            u = r.random()
            w.set((x, y, z), "coal_ore" if u < 0.035 else "iron_ore" if u < 0.055 else "copper_ore" if u < 0.07 else "andesite" if seam[i, (y * 2 + j) % size] > 0.35 else "tuff" if seam[(i + 40) % size, (y * 2 - j) % size] > 0.5 else "cobblestone" if u > 0.93 else "mossy_cobblestone" if u > 0.97 else "stone")
    # the mouth
    w.fill((-2, 0, -26), (3, 4, -8), "air").fill((-2, -1, -26), (3, -1, -8), "stone").fill((-3, 0, -26), (-3, 5, -9), "stone").fill((4, 0, -26), (4, 5, -9), "stone").fill((-3, 5, -26), (4, 6, -9), "stone").fill((-3, 0, -27), (4, 5, -27), "stone")
    for z in (-8, -12, -16, -20, -24):
        for x in (-2, 3):
            w.fill((x, 0, z), (x, 3, z), "oak_log" if z == -8 else "oak_fence")
        w.fill((-2, 4, z), (3, 4, z), "oak_log[axis=x]" if z == -8 else "oak_planks")
        if z < -8:
            w.set((-1, 3, z), "torch[facing=east]").set((2, 3, z), "lantern[hanging=true]")
    w.fill((-4, 0, -8), (-3, 5, -8), "cobblestone").fill((4, 0, -8), (5, 5, -8), "cobblestone").fill((-4, 6, -8), (5, 6, -8), "cobblestone").fill((-3, 5, -8), (4, 5, -8), "spruce_log[axis=x]")
    w.fill((-3, 5, -7), (4, 5, -7), "spruce_slab").set((-2, 4, -7), "lantern[hanging=true]").set((3, 4, -7), "lantern[hanging=true]")
    # rails and paths
    for z in range(-26, 15):
        w.set((0, 0, z), "rail" if z % 8 else "golden_rail")
        for x in range(-3, 4):
            if z > -8 and r.random() < 1.25 - abs(x - 0.5) * 0.24:
                w.set((x, -1, z), "gravel" if r.random() < 0.78 else "coarse_dirt")
    # scaffolding with a crane
    w.fill((7, 0, -8), (8, 8, -7), "scaffolding").fill((6, 9, -8), (9, 9, -6), "spruce_slab").fill((7, 10, -7), (7, 12, -7), "spruce_fence").fill((3, 13, -7), (8, 13, -7), "spruce_log[axis=x]").fill((3, 9, -7), (3, 12, -7), "chain").set((3, 8, -7), "barrel")
    # piles, camp
    for x, z, what, n in ((-6, -4, "raw_iron_block", 3), (-7, -2, "coal_block", 4), (6, -3, "raw_copper_block", 3), (7, 3, "cobblestone", 5), (-6, 5, "cobblestone", 3), (5, -5, "raw_gold_block", 1)):
        for i in range(n * 2):
            a, c = x + int(r.integers(0, 2)), z + int(r.integers(0, 2))
            y = 0
            while w.get((a, y, c)) != "air":
                y += 1
            if y < 3 and w.get((a, -1, c)) != "air":
                w.set((a, y, c), what)
    w.set((-5, 0, 1), "crafting_table").set((-6, 0, 1), "furnace[facing=east]").set((-6, 0, 2), "chest[facing=east]").set((-5, 0, 3), "campfire").set((-7, 0, 1), "barrel").set((-7, 1, 1), "lantern").set((5, 0, 1), "barrel").set((5, 1, 1), "lantern").set((5, 0, 2), "stonecutter[facing=east]")
    for x, z in ((-4, 7), (5, 7), (-4, -5), (5, -1)):
        w.fill((x, 0, z), (x, 1, z), "spruce_fence").set((x, 2, z), "lantern")
    trees(p, h, 34, "spruce", lambda x, z: (abs(x) > 9 or z > 14 or z < -30) and h[x + size // 2, z + size // 2] < 20 and steep[x + size // 2, z + size // 2] < 1 and not (z > 8 and abs(x) < 10), (5, 9))
    p.plants(0.07, "taiga", 6)
    p.air("smoke", (-4.5, 1.0, 3.5), 5, spread=0.15, size=1.6, speed=1.4, colour=(0.45, 0.45, 0.45))
    p.scene.light((0.5, 3, -12), "#FFA040", power=2.0, radius=10)
    p.spot("center", (2.0, 0.5))
    p.spot("mouth", (1.9, -6), "north")
    p.spot("inside", (1.9, -14), "south")
    p.spot("camp", (-3.6, 2.2), "west")
    p.blocks |= {"chest": (-6, 0, 2), "crafting_table": (-5, 0, 1), "furnace": (-6, 0, 1), "iron": (-6, 0, -4), "coal": (-7, 0, -2)}
    p.look("wide", (6.8, 4.6, 14.5), (-0.4, 4.6, -9), 62)
    p.look("mouth", (2.6, 1.8, 3.4), (0.4, 2.2, -10), 58)
    p.look("rails", (0.5, 0.7, 7.5), (0.5, 2.6, -10), 55)
    p.live("cart", "chest_minecart", (0.5, 0.06, -13), face="south")
    if p.life:
        c, sec = p.cast["cart"], p.scene.seconds
        t = 0.0
        while t < sec:
            c.move((0.5, 0.06, 5), t, 4.0, "linear").move((0.5, 0.06, -13), t + 5.5, 4.0, "linear")
            p.scene.sound("minecart.base", t, 0.25, where=c)
            t += 11
    p.live("miner", "villager", (-2.4, -3.2), profession="toolsmith", biome="taiga", face="east")
    p.stroll("miner", (3.2, -2.0), (-2.4, -3.2), start=1.0)


def home(p: Stage, x: int, z: int) -> Pen:
    """The house of `house` and of `house_inside`: x, z is its front door. Inside, a room of 9 x 8 and 4 high, with its furniture."""
    w = p.world
    n = Pen(w, x, 0, z)
    n.fill((-5, -1, -9), (5, -1, 0), "spruce_planks").fill((-5, 0, -9), (5, 4, 0), "white_terracotta", hollow=True).fill((-5, 0, -9), (5, 0, 0), "stone_bricks", hollow=True)
    for a in (-5, 5):
        for c in (-9, -5, 0):
            n.fill((a, 0, c), (a, 4, c), "oak_log")
    for c in (-9, 0):
        for a in (-2, 2):
            n.fill((a, 0, c), (a, 4, c), "oak_log")
    n.fill((-5, 5, -9), (5, 5, 0), "oak_planks").fill((-5, 5, 0), (5, 5, 0), "oak_log[axis=x]").fill((-5, 5, -9), (5, 5, -9), "oak_log[axis=x]").fill((-5, 5, -9), (-5, 5, 0), "oak_log[axis=z]").fill((5, 5, -9), (5, 5, 0), "oak_log[axis=z]")
    n.gable(-5, 5, -9, 0, 6, "dark_oak_stairs", "white_terracotta", "dark_oak_slab", deep=True)
    for c in (0, -9):                                                          # the attic: its timber and its window
        n.fill((-4, 8, c), (4, 8, c), "stripped_oak_log[axis=x]").fill((-3, 6, c), (-3, 7, c), "oak_log").fill((3, 6, c), (3, 7, c), "oak_log").fill((0, 9, c), (0, 11, c), "oak_log")
        n.fill((-1, 6, c), (1, 7, c), "glass_pane")
    n.fill((-1, 0, 0), (1, 3, 0), "oak_planks").door(0, 0, 0).fill((-1, 1, 0), (-1, 1, 0), "glass_pane").fill((1, 1, 0), (1, 1, 0), "glass_pane")
    for a in (-4, 3):
        n.fill((a, 1, 0), (a + 1, 2, 0), "glass_pane").fill((a, 1, -9), (a + 1, 2, -9), "glass_pane")
    for a in (-5, 5):
        n.fill((a, 1, -3), (a, 2, -2), "glass_pane").fill((a, 1, -7), (a, 2, -7), "glass_pane")
    # inside: the ceiling with its beams
    for c in (-7, -4, -1):
        n.fill((-4, 4, c), (4, 4, c), "stripped_oak_log[axis=x]")
    # kitchen on the right of the back wall
    n.set(4, 0, -8, "barrel").set(3, 0, -8, "lit_furnace[facing=south]").set(2, 0, -8, "lit_smoker[facing=south]").set(1, 0, -8, "crafting_table").set(4, 0, -7, "water_cauldron")
    n.set(3, 1, -8, "potted_azure_bluet").set(4, 1, -8, "lantern").fill((1, 3, -8), (4, 3, -8), "oak_slab[type=top]")
    # chests along the right wall
    n.set(4, 0, -5, "chest[facing=west]").set(4, 0, -4, "chest[facing=west]").set(4, 1, -5, "chest[facing=west]").set(4, 2, -4, "torch[facing=west]").set(4, 1, -4, "potted_red_tulip")
    # bedroom corner on the left
    n.set(-4, 0, -8, "bookshelf").set(-4, 1, -8, "bookshelf").set(-4, 2, -8, "potted_fern").set(-3, 0, -8, "red_bed[facing=north,part=head]").set(-3, 0, -7, "red_bed[facing=north,part=foot]").set(-2, 0, -8, "barrel").set(-2, 1, -8, "candle[candles=3,lit=true]")
    n.set(-4, 0, -4, "bookshelf").set(-4, 1, -4, "bookshelf").set(-4, 0, -5, "lectern[facing=east,book=true]")
    n.set(-1, 1, -8, "painting[art=sunset]")
    # carpet, table, lamp
    n.fill((-1, 0, -5), (1, 0, -3), "red_carpet").fill((0, 0, -5), (0, 0, -3), "white_carpet").fill((-1, 0, -4), (1, 0, -4), "white_carpet").set(0, 0, -4, "red_carpet")
    n.set(-4, 0, -1, "oak_fence").set(-4, 1, -1, "white_carpet").set(-3, 0, -1, "oak_stairs[facing=west]").set(4, 0, -1, "potted_oak_sapling").set(-1, 2, -1, "torch[facing=north]").set(1, 2, -1, "torch[facing=north]")
    n.set(0, 3, -5, "lantern[hanging=true]").set(-3, 3, -2, "lantern[hanging=true]").set(3, 3, -2, "lantern[hanging=true]")
    # porch
    n.fill((-2, -1, 1), (2, -1, 2), "spruce_planks").fill((-2, 0, 2), (-2, 2, 2), "oak_fence").fill((2, 0, 2), (2, 2, 2), "oak_fence").fill((-3, 3, 1), (3, 3, 3), "dark_oak_slab").set(0, 2, 2, "air")
    n.set(-1, 2, 1, "torch[facing=south]").set(1, 2, 1, "torch[facing=south]").set(-2, 0, 1, "potted_poppy").set(2, 0, 1, "potted_poppy")
    for a in (-4, -3, 3, 4):
        n.set(a, 0, 1, "azalea_leaves_flowered" if a % 2 else "oak_leaves")
    # chimney
    n.fill((5, 0, -6), (6, 11, -6), "cobblestone").fill((6, 0, -5), (6, 3, -5), "cobblestone").set(6, 12, -6, "campfire").set(5, 12, -6, "cobblestone_wall")
    x, z = n.middle(6, -6)
    p.air("smoke", (x, 13.2, z), 6, spread=0.2, size=2.6, speed=1.8, colour=(0.45, 0.45, 0.45))
    p.blocks |= {"door": n.spot(0, 0, 0), "chest": n.spot(4, 0, -4), "big_chest": n.spot(4, 0, -5), "furnace": n.spot(3, 0, -8), "crafting_table": n.spot(1, 0, -8), "bed": n.spot(-3, 0, -7), "bookshelf": n.spot(-4, 1, -4)}
    return n


def yard(p: Stage, h: np.ndarray, x: int, z: int) -> None:
    """What surrounds the house: garden with its fence, path, pond, trees."""
    w = p.world
    for a in (-9, 9):
        w.fill((x + a, 0, z + 2), (x + a, 0, z + 9), "oak_fence")
    for a, b in ((-9, -3), (3, 9)):
        w.fill((x + a, 0, z + 9), (x + b, 0, z + 9), "oak_fence")
    for a in (-3, 3):
        w.fill((x + a, 0, z + 9), (x + a, 1, z + 9), "oak_log").set((x + a, 2, z + 9), "lantern")
    for c in range(3, 22):
        for a in (-1, 0, 1):
            w.set((x + a, -1, z + c), "grass_path" if p.rng.random() < 0.92 else "coarse_dirt")
    field(p, x + 4, z + 3, 3, 3, "carrots", "oak_log")
    for a, c, f in ((-7, 4, "poppy"), (-6, 4, "oxeye_daisy"), (-7, 5, "cornflower"), (-5, 4, "dandelion"), (-6, 6, "allium"), (-7, 7, "pink_tulip"), (-5, 7, "poppy"), (-8, 5, "white_tulip")):
        w.set((x + a, 0, z + c), f)
    w.set((x - 4, 0, z + 5), "bee_nest[facing=south]")
    s = h.shape[0] // 2
    trees(p, h, 30, "oak", lambda a, c: (abs(a - x) > 11 or c < z - 14 or c > z + 24) and not (c > z and abs(a - x) < 9 + (c - z) * 0.3))
    w.tree((x - 9, int(h[x - 9 + s, z - 7 + s]), z - 7), "birch", 6, p.seed)
    p.plants(0.16, "plains", 4)


@stage("house", "casa", "casa_por_fuera", time="afternoon")
def house(p: Stage) -> None:
    """A country house seen from its garden: porch, chimney with smoke, flowers, vegetable patch, fence and trees. It is furnished too: its inside is the stage `house_inside`."""
    x, z = 0, -7
    h = hills(96, p.seed + 1, 7, lambda a, b: (np.maximum(np.abs(a) - 12, np.maximum(b - 14, -b - 19)) / 12))
    p.land(h, "grass", "dirt", "stone", "plains")
    home(p, x, z)
    yard(p, h, x, z)
    p.spot("garden", (0.5, 0.5))
    p.spot("door", (0.5, -4.6), "north")
    p.spot("porch", (0.5, -4.6), "south")
    p.spot("gate", (0.5, 4.5))
    p.spot("vegetables", (3.2, -1.5), "east")
    p.look("wide", (1.8, 2.9, 12.6), (0.3, 4.9, -8), 58)
    p.look("door", (2.4, 1.9, 1.6), (0.3, 1.9, -7), 58)
    p.look("above", (12, 17, 14), (0, 2, -9), 58)
    p.live("dog", "wolf", (-2.6, -2.5), variant="tame")
    p.live("hen", "chicken", (-4.6, 0.6), face="east")
    p.live("bee", "bee", (-5.5, 1.6, -0.5))
    p.stroll("dog", (-2.0, 1.4), (1.8, -1.6), (-2.6, -2.5), speed=1.8)
    p.stroll("hen", (-5.6, -0.4), (-4.2, 1.4), start=0.5, speed=0.7)
    p.stroll("bee", (-4.0, 2.0, -2.2), (-6.4, 1.5, -1.8), (-5.5, 1.7, -0.5), speed=1.2, rest=0.3)


@stage("farm", "granja", "granja_de_animales", time="morning")
def farm(p: Stage) -> None:
    """A farm of animals: red barn, silo, fenced pens of cows, pigs, sheep and hens on both sides of the path, crops, water trough and hay."""
    h = hills(104, p.seed + 2, 7, lambda x, z: (np.maximum(np.abs(x) - 17, np.maximum(z - 15, -z - 30)) / 12))
    w = p.land(h, "grass", "dirt", "stone", "plains")
    r = p.rng
    for z in range(-15, 22):
        for x in range(-1, 3):
            w.set((x, -1, z), "grass_path" if r.random() < 0.9 else "coarse_dirt")
    # barn, open to the path
    n = Pen(w, 0, 0, -15)
    n.fill((-6, -1, -11), (6, -1, 0), "coarse_dirt").fill((-6, 0, -11), (6, 5, 0), "red_terracotta", hollow=True).fill((-6, 0, -11), (6, 0, 0), "cobblestone", hollow=True)
    for a in (-6, -3, 3, 6):
        n.fill((a, 0, 0), (a, 5, 0), "stripped_birch_log")
    for a in (-6, 6):
        for c in (-11, -7, -4):
            n.fill((a, 0, c), (a, 5, c), "stripped_birch_log")
    n.fill((-2, 0, 0), (2, 4, 0), "air").fill((-3, 5, 0), (3, 5, 0), "stripped_birch_log[axis=x]").fill((-6, 6, 0), (6, 6, 0), "stripped_birch_log[axis=x]").fill((-6, 6, -11), (6, 6, -11), "red_terracotta").fill((-6, 6, -11), (-6, 6, 0), "red_terracotta").fill((6, 6, -11), (6, 6, 0), "red_terracotta")
    for i, (half, y) in enumerate(((7, 7), (6, 9), (4, 11), (2, 12))):         # the roof breaks its slope, as in the old barns; its ridge goes to the back
        lower = 6 if i == 0 else (7, 9, 11, 12)[i - 1]
        for c in range(-12, 2):
            for s in (-1, 1):
                w.fill((s * half, lower if i else 6, -15 + c), (s * half, y, -15 + c), "dark_oak_planks" if i == 0 else "spruce_planks")
                if i:
                    prev = (7, 6, 4, 2)[i - 1]
                    w.fill((s * half, lower, -15 + c), (s * (prev - 1), lower, -15 + c), "spruce_planks")
    w.fill((-2, 13, -27), (2, 13, -14), "spruce_slab")
    for c in (0, -11):                                                         # its gables
        for y, half in ((7, 6), (8, 5), (9, 5), (10, 3), (11, 3), (12, 1)):
            n.fill((-half, y, c), (half, y, c), "red_terracotta")
        n.fill((-5, 9, c), (5, 9, c), "stripped_birch_log[axis=x]")
    n.fill((-1, 7, 0), (1, 8, 0), "hay_block[axis=x]").fill((-2, 6, 0), (-2, 9, 0), "stripped_birch_log").fill((2, 6, 0), (2, 9, 0), "stripped_birch_log").fill((-2, 9, 0), (2, 9, 0), "stripped_birch_log[axis=x]")
    n.fill((-5, 0, -10), (-3, 2, -8), "hay_block").fill((3, 0, -10), (5, 1, -7), "hay_block[axis=x]").set(-5, 0, -3, "chest[facing=east]").set(5, 0, -3, "barrel").set(0, 5, -5, "lantern[hanging=true]").set(-3, 3, 1, "lantern").set(3, 3, 1, "lantern")
    n.set(-3, 2, 1, "oak_fence").set(3, 2, 1, "oak_fence")
    # silo
    for y in range(12):
        for x in range(-3, 4):
            for z in range(-3, 4):
                if 2.2 < math.hypot(x, z) < 3.4 and (y < 9):
                    w.set((11 + x, y, -19 + z), "smooth_stone" if y % 4 else "light_gray_concrete")
                elif y >= 9 and math.hypot(x, z) < 3.6 - (y - 9) * 1.2:
                    w.set((11 + x, y, -19 + z), "cut_copper")
    # pens: cows and sheep behind, pigs and hens in front
    pens = {"cows": (-13, -12, -4, -4), "sheep": (5, -12, 14, -4), "pigs": (-12, -1, -4, 6), "hens": (5, -1, 12, 6)}
    for name, (x0, z0, x1, z1) in pens.items():
        w.fill((x0, 0, z0), (x1, 0, z1), "oak_fence", hollow=True)
        for x in (x0, x1):
            for z in (z0, z1):
                w.set((x, 0, z), "oak_log").set((x, 1, z), "torch" if name in ("pigs", "hens") else "oak_slab")
        gate = x1 if x1 < 0 else x0
        w.set((gate, 0, (z0 + z1) // 2), "oak_fence_gate[facing=east]")
        if name == "pigs":
            for x in range(x0 + 1, x1):
                for z in range(z0 + 1, z1):
                    if r.random() < 0.7:
                        w.set((x, -1, z), "mud" if r.random() < 0.6 else "coarse_dirt")
    w.fill((-11, 0, -11), (-9, 0, -11), "water_cauldron").set((-12, 0, -8), "hay_block").set((-12, 0, -9), "hay_block[axis=x]").set((13, 0, -11), "hay_block").fill((-11, 0, 0), (-10, 0, 0), "composter[level=5]")
    w.fill((9, 0, 0), (11, 1, 1), "spruce_planks").fill((8, 2, -1), (12, 2, 2), "spruce_slab").set((10, 0, 1), "air").set((9, 0, 2), "hay_block")
    field(p, -13, 9, 8, 7, "wheat", "oak_log")
    field(p, 6, 9, 7, 7, "carrots", "oak_log")
    w.fill((10, 0, 12), (10, 1, 12), "oak_fence").set((10, 2, 12), "carved_pumpkin[facing=west]")
    for x, z in ((-3, -14), (4, -14), (-2, 7), (3, 7)):
        w.fill((x, 0, z), (x, 1, z), "oak_fence").set((x, 2, z), "lantern")
    trees(p, h, 26, "oak", lambda x, z: max(abs(x) - 17, z - 20, -z - 30) > 0 and not (z > 12 and abs(x) < 10))
    p.plants(0.12, "plains", 4)
    p.spot("path", (0.5, 0.5))
    p.spot("barn", (0.5, -12.5))
    p.spot("inside", (0.5, -19))
    p.spot("pigs", (-2.6, 2.5), "west")
    p.spot("hens", (4.0, 2.5), "east")
    p.spot("cows", (-2.6, -8), "west")
    p.spot("sheep", (4.0, -8), "east")
    p.blocks |= {"chest": (-5, 0, -18), "pig_gate": (-4, 0, 2), "hen_gate": (5, 0, 2), "cow_gate": (-4, 0, -8), "sheep_gate": (5, 0, -8), "hay": (-12, 0, -8)}
    p.look("wide", (5.8, 5.6, 15), (-0.6, 4.4, -12), 62)
    p.look("path", (0.9, 1.8, 7.2), (0.5, 3.0, -12), 58)
    p.look("pens", (0.6, 3.4, 7.4), (-6.8, 0.2, -0.4), 58)
    p.look("above", (12, 20, 19), (0, 0, -8), 60)
    herd = (("cow", "cow", (-7, -7)), ("cow2", "cow", (-10.5, -6)), ("calf", "cow", (-8.2, -9.6)), ("sheep", "sheep", (7.4, -6.4)), ("sheep2", "sheep", (10.4, -8.6)), ("lamb", "sheep", (7.2, -9.4)),
            ("pig", "pig", (-6.2, 1.4)), ("pig2", "pig", (-8.8, 3.4)), ("piglet", "pig", (-6.6, 4.0)), ("hen", "chicken", (6.8, 1.6)), ("hen2", "chicken", (7.8, 4.2)), ("chick", "chicken", (7.4, 2.6)), ("horse", "horse", (3.4, -12.6)))
    young = {"calf", "lamb", "piglet", "chick"}
    looks = {"sheep2": {"dye": "black"}, "horse": {"variant": "chestnut", "markings": "white"}}
    for i, (name, kind, at) in enumerate(herd):
        p.live(name, kind, at, baby=name in young, face=float(r.uniform(-80, 80)), **looks.get(name, {}))
        if name != "horse":
            dx, dz = r.uniform(-1.4, 1.4, 2)
            p.stroll(name, (at[0] + dx, at[1] + dz), at, start=float(r.uniform(0, 2)), speed=0.8 if kind != "chicken" else 1.0, rest=float(1.5 + i % 3))


@stage("river", "rio", "río", time="morning")
def river(p: Stage) -> None:
    """A river that comes down between hills with a wooden bridge, sandy banks, reeds, water lilies, fish, and a pier with its boat. The camera can go under the water."""
    size = 112
    bed = lambda z: 5.0 + 6.5 * np.sin((z + 4) / 13.0) * np.clip(-z / 9, 0, 1) - np.clip(-z - 12, 0, 60) * 0.12
    g = np.arange(size) - size // 2 + 0.5
    xx, zz = np.meshgrid(g, g, indexing="ij")
    far = np.abs(xx - bed(zz))                                                 # how far from the middle of the water
    land = hills(size, p.seed + 4, 8, lambda x, z: (np.abs(x - bed(z)) - 9) / 15)
    land = np.maximum(land, 0) + np.round(np.clip((far - 22) / 12, 0, 1) * 5 * np.clip((-zz + 6) / 20, 0, 1)).astype(int)
    h = np.where(far < 6.2, np.round(-1 - 4.2 * np.clip((6.2 - far) / 4.2, 0, 1)), land).astype(int)
    w = p.land(h, "grass", "dirt", "stone", "forest")
    r, s = p.rng, size // 2
    for i, j in zip(*np.nonzero(far < 8.6), strict=True):
        x, z, y = int(i) - s, int(j) - s, int(h[i, j])
        if y < 0:
            u = r.random()
            w.fill((x, y - 2, z), (x, y - 1, z), "gravel" if u < 0.3 else "clay" if u < 0.42 else "sand")
            if y < -1:
                w.fill((x, y, z), (x, -2, z), "water")
            if y <= -4 and r.random() < 0.3:
                w.set((x, y, z), "seagrass")
            elif y <= -4 and r.random() < 0.06:
                w.fill((x, y, z), (x, -3, z), "kelp").set((x, -3, z), "kelp[top=true]")
        elif y == 0 and r.random() < 1.3 - (far[i, j] - 6.2) * 0.42:
            w.fill((x, -2, z), (x, -1, z), "sand" if r.random() < 0.85 else "gravel")
    for i, j in zip(*np.nonzero((far > 6.0) & (far < 7.6) & (h == 0)), strict=True):
        x, z = int(i) - s, int(j) - s
        if r.random() < 0.16 and math.hypot(x, z) > 4 and not (z > 1 and x < 4):   # the camera goes there
            w.fill((x, 0, z), (x, int(r.integers(1, 4)), z), "reeds")
    for i, j in zip(*np.nonzero((far > 3.4) & (far < 5.8) & (h < -1)), strict=True):
        if r.random() < 0.09:
            w.set((int(i) - s, -1, int(j) - s), "waterlily")
    # the bridge, behind
    z0 = -15
    x0, x1 = round(float(bed(np.float64(z0)))) - 8, round(float(bed(np.float64(z0)))) + 8
    for x in range(x0, x1 + 1):
        y = round(2.2 * math.sin(math.pi * (x - x0) / (x1 - x0)))
        for z in (z0, z0 + 1, z0 + 2):
            w.set((x, y, z), "spruce_planks").fill((x, y + 1, z), (x, y + 4, z), "air")
            if y > 0 and x in (x0, x1):
                w.set((x, y - 1, z), "spruce_planks")
        w.ground((x, z0), (x, z0 + 2), y + 1)
        for z in (z0 - 1, z0 + 3):
            w.set((x, y, z), "stripped_spruce_log[axis=x]").set((x, y + 1, z), "spruce_fence")
            if (x - x0) % 5 == 3:
                w.fill((x, y - 5, z), (x, y - 1, z), "spruce_log").set((x, y + 2, z), "lantern")
    # the pier: from the bank to the water
    for x in range(-2, 5):
        w.fill((x, -1, -1), (x, -1, 1), "spruce_planks")
    w.ground((-2, -1), (4, 1), 0)
    for x in (0, 4):
        for z in (-1, 1):
            w.fill((x, -5, z), (x, 0 if x else -2, z), "spruce_log")
    w.set((4, 1, 1), "lantern").set((0, 0, -1), "barrel").set((1, 0, -1), "barrel")
    p.world.version += 1
    trees(p, h, 40, "birch", lambda x, z: 9 < abs(x - float(bed(np.float64(z)))) and h[x + s, z + s] >= 0 and not (z > 3 and -9 < x < 14) and math.hypot(x, z) > 9 and abs(z - z0) > 4, (5, 8))
    trees(p, h, 16, "oak", lambda x, z: 11 < abs(x - float(bed(np.float64(z)))) < 40 and h[x + s, z + s] >= 0 and not (z > 0 and -10 < x < 15) and w.get((x, int(h[x + s, z + s]), z)) == "air" and abs(z - z0) > 4, (5, 7))
    p.plants(0.16, "forest", 5)
    p.spot("bank", (-1.5, 0.5), "east")
    p.spot("pier", (3.3, 0.5), "east")
    p.spot("bridge", ((x0 + x1) / 2 + 0.5, z0 + 1.5), "south")
    p.spot("shore", (-3.5, 5.5))
    p.look("wide", (0.2, 5.6, 14.5), (3.2, 0.8, -9), 62)
    p.look("pier", (-2.6, 2.3, 5.6), (4.4, 0.4, -4), 56)
    p.look("bridge", (4.5, 1.2, -1.5), (3.6, 1.4, -14), 58)
    p.look("under", (7.6, -2.7, 4.4), (5.6, -2.9, -8), 70)
    p.live("boat", "boat", (6.4, -1.32, 2.4), variant="spruce", face=200)
    mid = lambda z: float(bed(np.float64(z)))
    for i, (kind, z, y) in enumerate((("salmon", -2, -2.6), ("cod", -4, -3.2), ("salmon", -7, -2.4), ("cod", 0, -3.0), ("tropicalfish", -1, -2.7))):
        name = f"fish{i + 1}"
        p.live(name, kind, (mid(z) + 0.5 + i % 3 * 0.6, y, z), face="north")
        p.stroll(name, (mid(z - 6) + (i % 2), y, z - 6), (mid(z) + 0.5 + i % 3 * 0.6, y + 0.3, z), start=i * 0.3, speed=1.6, rest=0.2)
    if "boat" in p.cast:
        b, t = p.cast["boat"], 0.0
        while t < p.scene.seconds:
            b.move((6.4, -1.26, 2.4), t, 1.2).move((6.4, -1.34, 2.4), t + 1.2, 1.2)
            t += 2.4
    p.hum("liquid.water", 2.6, 0.18, (5, -1, -3))


@stage("desert", "desierto", time=16.4)
def desert(p: Stage) -> None:
    """Dunes with a great temple of sandstone, cacti, dead bushes, the bones of a giant, and an oasis with palms."""
    p.scene.grade.setdefault("exposure", 0.52)                                 # so much light on the sand burns the picture
    size = 128
    h = hills(size, p.seed + 6, 8, lambda x, z: np.minimum((np.hypot(x, z) - 10) / 16, np.maximum(np.abs(x) - 15, np.abs(z + 28) - 15) / 9), (30, 13, 9))
    w = p.land(h, "sand", "sand", "sandstone", "desert")
    s = size // 2
    # temple: a pyramid with two towers
    n = Pen(w, 0, 0, -20)
    for y in range(11):
        k = 11 - y
        n.fill((-k, y, -k - 11), (k, y, k - 11), "sandstone" if y % 3 else "cut_sandstone")
        if y % 2 == 0:
            n.fill((-k, y, k - 11), (k, y, k - 11), "smooth_sandstone")
    for a in (-12, 9):
        n.fill((a, 0, -2), (a + 3, 11, 1), "cut_sandstone").fill((a, 11, -2), (a + 3, 11, 1), "chiseled_sandstone").fill((a - 1, 12, -3), (a + 4, 12, 2), "sandstone_slab").fill((a, 12, -2), (a + 3, 12, 1), "smooth_sandstone")
        for b, name in ((3, "orange_terracotta"), (4, "blue_terracotta"), (5, "orange_terracotta"), (8, "orange_terracotta")):
            n.fill((a + 1, b, 1), (a + 2, b, 1), name)
        n.set(a, 4, 1, "orange_terracotta").set(a + 3, 4, 1, "orange_terracotta")
    n.fill((-3, 0, -5), (3, 7, 1), "cut_sandstone").fill((-4, 8, -5), (4, 8, 2), "sandstone_slab").fill((-3, 8, -5), (3, 8, 1), "chiseled_sandstone").fill((-3, 0, 1), (-3, 7, 1), "chiseled_sandstone").fill((3, 0, 1), (3, 7, 1), "chiseled_sandstone")
    n.fill((-1, 0, -9), (1, 3, 1), "air").fill((-1, -1, -9), (1, -1, 1), "smooth_sandstone").set(0, 5, 1, "blue_terracotta").set(-1, 5, 1, "orange_terracotta").set(1, 5, 1, "orange_terracotta").set(0, 6, 1, "orange_terracotta").set(0, 4, 1, "orange_terracotta")
    n.set(-2, 2, 2, "torch[facing=south]").set(2, 2, 2, "torch[facing=south]").set(0, 0, -9, "chest[facing=south]").set(-1, 2, -8, "torch[facing=south]").set(1, 2, -8, "torch[facing=south]")
    n.fill((-1, -1, 2), (1, -1, 9), "smooth_sandstone")
    # oasis on the left
    ox, oz = -10, -5
    for x in range(-7, 8):
        for z in range(-6, 7):
            d = math.hypot(x / 1.25, z) + p.rng.uniform(-0.35, 0.35)
            if d < 5.4:
                w.fill((ox + x, 0, oz + z), (ox + x, 4, oz + z), "air").set((ox + x, -1, oz + z), "grass")
            if d < 3.5:
                w.fill((ox + x, -3, oz + z), (ox + x, -2, oz + z), "sand").set((ox + x, -1, oz + z), "water").set((ox + x, -2, oz + z), "water")
    for x, z, t in ((ox - 5, oz - 2, 7), (ox + 1, oz - 5, 8), (ox + 5, oz - 2, 6)):
        w.fill((x, 0, z), (x, t, z), "jungle_log")
        for i in range(1, 5):
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1), (0.75, 0.75), (-0.75, 0.75), (0.75, -0.75), (-0.75, -0.75)):
                w.set((x + round(dx * i), t + (1 if i < 3 else 0 if i == 3 else -1), z + round(dz * i)), "azalea_leaves")
        w.set((x, t + 1, z), "azalea_leaves")
    for x, z, y in ((ox + 4, oz + 1, 2), (ox - 4, oz + 2, 3), (ox + 2, oz + 4, 2), (ox - 1, oz + 4, 1)):
        w.fill((x, 0, z), (x, y - 1, z), "reeds")
    for _ in range(16):
        x, z = ox + int(p.rng.integers(-6, 7)), oz + int(p.rng.integers(-5, 6))
        if w.get((x, -1, z)) == "grass" and w.get((x, 0, z)) == "air":
            w.set((x, 0, z), ("short_grass", "fern", "bush")[int(p.rng.integers(3))])
    # cacti that are seen, and bones
    for x, z, t in ((6, -7, 3), (9, -3, 4), (4, -13, 2), (-5, -14, 3), (12, -9, 3), (7, 4, 2), (-7, 6, 3)):
        y = int(h[x + s, z + s])
        w.fill((x, y, z), (x, y + t - 1, z), "cactus")
        if t > 2:
            w.set((x, y + t, z), "cactus_flower")
    w.fill((14, 4, 3), (24, 4, 3), "bone_block[axis=x]").fill((25, 3, 2), (27, 4, 4), "bone_block[axis=x]").set((27, 4, 2), "air").set((27, 4, 4), "air")      # what a giant left
    for x in range(14, 25, 2):
        for d in (-1, 1):
            w.set((x, 4, 3 + d), "bone_block[axis=z]").fill((x, -1, 3 + d * 2), (x, 3, 3 + d * 2), "bone_block")
    p.plants(0.012, "desert", 5)
    p.spot("center", (0.5, 0.5))
    p.spot("temple", (0.5, -15.5))
    p.spot("inside", (0.5, -26.5), "north")
    p.spot("oasis", (-4.0, -2.0), "west")
    p.blocks |= {"chest": (0, 0, -29), "cactus": (6, 1, -7)}
    p.look("wide", (5.2, 4.4, 15), (-0.6, 4.6, -14), 62)
    p.look("temple", (0.5, 1.6, -6.5), (0.5, 4.6, -20), 60)
    p.look("oasis", (0.6, 3.0, 5.5), (-10, 1.2, -6), 60)
    p.look("dunes", (33, 5.0, 14), (20, 3.0, 2.0), 60)
    p.live("camel", "camel", (3.8, -4.5), face="southwest")
    p.live("rabbit", "rabbit", (-3.0, 1.6), face="east", variant="gold")
    p.stroll("camel", (-1.8, -6.5), (3.8, -4.5), start=0.6, speed=1.2, rest=2.0)
    p.stroll("rabbit", (-4.6, -0.6), (-3.0, 1.6), start=0.3, speed=2.2, rest=1.4)


@stage("quarry", "cantera", "mina_a_cielo_abierto", "mina_en_la_superficie", "open_pit", time="day")
def quarry(p: Stage) -> None:
    """An open pit mine dug in terraces: a lake of lava at the bottom and a fall of lava on the far wall, big veins of iron and coal in the walls, rails with a cart, a crane, ladders, piles of ore and a miners' camp."""
    size, cz = 96, -18
    g = np.arange(size) - size // 2 + 0.5
    xx, zz = np.meshgrid(g, g, indexing="ij")
    rough = _noise(size, p.seed + 21, (11, 5), (1.0, 0.5))
    far = np.maximum(np.abs(xx) / 1.15, np.abs(zz - cz)) + rough * 1.1         # squarish rings, as one digs
    h = np.zeros((size, size), int)
    for edge, low in ((17, -2), (14, -4), (11, -6), (8, -8), (5.5, -10)):
        h[far < edge] = low
    out = hills(size, p.seed + 22, 6, lambda x, z: np.clip((np.maximum(np.abs(x) / 1.2, np.abs(z - cz)) - 22) / 10, 0, 1) * np.clip((-z - 4) / 10, 0, 1))
    h = np.where(h < 0, h, np.maximum(out, 0))
    w = p.land(h, "grass", "dirt", "stone", "plains", height=32, depth=18)
    s, r = size // 2, p.rng
    seam = _noise(size, p.seed + 23, (7, 3), (1.0, 0.5))
    # bare rock in the pit
    rocks = ("stone", "stone", "stone", "andesite", "cobblestone", "tuff")
    for i, j in zip(*np.nonzero(far < 18.5), strict=True):
        x, z = int(i) - s, int(j) - s
        for y in range(-17, int(h[i, j])):
            if y >= h[i, j] - 8:
                k = int((seam[(i + y * 3) % size, (j + y * 5) % size] + 1.5) * 2) % len(rocks)
                w.set((x, y, z), rocks[k])
        if h[i, j] == 0:
            w.set((x, -1, z), "gravel" if r.random() < 0.55 else "coarse_dirt")

    # the faces of the steps: what is seen of each column from its lower neighbours
    faces = []
    for i, k in zip(*np.nonzero(far < 18.5), strict=True):
        low = int(min(h[i - 1, k], h[i + 1, k], h[i, k - 1], h[i, k + 1]))
        faces += [(int(i) - s, y, int(k) - s) for y in range(low, int(h[i, k]))]
    faces = np.array(faces)
    order = r.permutation(len(faces))
    seeds: list[np.ndarray] = []
    for n in order:                                                            # veins spread apart, one of iron and one of coal in turn
        if faces[n][2] < -8 and all(np.abs(faces[n] - q).sum() > 6 for q in seeds):
            seeds.append(faces[n])
            ore = "iron_ore" if len(seeds) % 2 else "coal_ore"
            for c in faces[np.linalg.norm(faces - faces[n], axis=1) < 2.3]:
                if r.random() < 0.8:
                    w.set(tuple(int(v) for v in c), ore)
        if len(seeds) == 34:
            break
    # the lake of lava at the bottom, and its fall
    for i, j in zip(*np.nonzero((np.hypot(xx + 0.5, zz - cz) + rough * 1.6 < 4.2) & (h == -10)), strict=True):
        w.set((int(i) - s, -11, int(j) - s), "lava").set((int(i) - s, -12, int(j) - s), "lava")
    w.set((0, -11, cz), "lava").set((1, -11, cz), "lava")
    lx, floor_ = 4, None
    for z in range(cz - 14, cz):                                               # it pours from step to step down to the lake
        y = int(h[lx + s, z + s])
        if floor_ is not None and y < floor_:
            w.fill((lx, y, z), (lx, floor_, z), "lava")
        elif floor_ is not None:
            w.set((lx, y - 1, z), "lava")
        floor_ = y
        if y == -10:
            break
    lz = cz - 8
    # what the miners use: rails on the rim, a cart, a crane, piles
    for x in range(-22, 23):
        w.set((x, 0, 1), "golden_rail[facing=east]" if x % 8 == 0 else "rail[facing=east]")
    w.fill((12, 0, -3), (13, 7, -2), "scaffolding").fill((11, 8, -3), (14, 8, -1), "spruce_slab").fill((6, 9, -2), (13, 9, -2), "spruce_log[axis=x]").fill((6, 5, -2), (6, 8, -2), "chain").set((6, 4, -2), "barrel")
    for x, z, what, n in ((-9, 3, "raw_iron_block", 3), (-11, 5, "coal_block", 4), (8, 4, "coal_block", 3), (10, 3, "raw_iron_block", 2), (-6, 6, "cobblestone", 3)):
        for i in range(n * 2):
            a, c = x + int(r.integers(0, 2)), z + int(r.integers(0, 2))
            y = 0
            while w.get((a, y, c)) != "air":
                y += 1
            w.set((a, y, c), what)
    w.set((-4, 0, 3), "chest[facing=south]").set((-3, 0, 3), "crafting_table").set((-5, 0, 3), "furnace[facing=south]").set((4, 0, 3), "barrel").set((4, 1, 3), "lantern")
    for x in (-14, -5, 5, 14):
        w.set((x, 0, -1), "spruce_fence").set((x, 1, -1), "lantern")
    w.fill((-2, -10, -7), (-2, -9, -7), "ladder[facing=north]")
    trees(p, h, 30, "oak", lambda x, z: max(abs(x) - 22, -z - 40, z - 12) > 0 and h[x + s, z + s] >= 0 and not (z > 0 and abs(x) < 16))
    p.plants(0.08, "plains", 8)
    p.blocks |= {"chest": (-4, 0, 3), "furnace": (-5, 0, 3), "lava": (0, -11, cz)}
    p.spot("rim", (0.5, 0.0))
    p.spot("camp", (-1.5, 4.5))
    p.spot("crane", (9.5, -0.5), "northwest")
    p.spot("bottom", (-3.5, cz + 2.5), "northeast")
    p.look("wide", (0.5, 12.0, 11.0), (0.5, -7.0, -18), 62)
    p.look("lava", (-2.5, -3.0, -8.0), (2.0, -10.0, -23), 62)
    p.look("ores", (3.0, -1.0, -12.0), (-9.0, -6.0, -25), 55)
    p.look("rim", (-19.0, 4.5, 3.0), (-2.0, -3.0, -14), 62)
    s_ = p.scene
    s_.grade.setdefault("exposure", 0.5)                                       # so much bare stone burns the picture
    s_.light((0.5, -8.0, cz), "#FF7020", power=2.4, radius=11)
    s_.light((lx + 0.5, -6.0, lz + 2.0), "#FF7020", power=1.6, radius=7)
    p.live("cart", "minecart", (-9.5, 0.06, 1.5), face="east")
    p.air("smoke", (0.5, -9.5, cz), 5, spread=(3, 0.3, 3), size=0.7, speed=0.5, colour=(0.25, 0.22, 0.2))
    p.air("flame", (0.5, -9.8, cz), 4, spread=(2.5, 0.2, 2.5), size=1.0)
    if p.life:
        p.hum("liquid.lava", 2.5, 0.35, (0, -10, cz))
