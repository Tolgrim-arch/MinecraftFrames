"""Stages with walls: the tunnel where one digs, the inside of the house, the laboratory and the enchanting room. The camera films them from outside if it needs to (see `World.room`)."""

from __future__ import annotations

import numpy as np

from minecraftframes.stages import Stage, hills, stage
from minecraftframes.stages.outdoors import home, yard
from minecraftframes.world import World, _noise


@stage("tunnel", "tunel", "túnel", "interior_de_la_mina", "mine_inside", dimension="cave")
def tunnel(p: Stage) -> None:
    """Inside the mine, where one digs: a gallery with rails, timber and torches, and on the right a wall full of ore at the height of the pickaxe. Its blocks have names: diamond, gold, iron, redstone..."""
    w = p.world = World((44, 26, 64), (-22, -8, -46), "taiga")
    r = p.rng
    rough = _noise(64, p.seed, (7, 3), (1.0, 0.6))
    n = {k: w._number(k) for k in ("stone", "deepslate", "tuff", "andesite", "cobblestone", "gravel", "cobbled_deepslate", "coal_ore", "iron_ore", "copper_ore", "mossy_cobblestone")}
    X, Y, Z = w.size
    u = r.random((X, Y, Z))
    for y in range(Y):
        low = y + w.origin[1] < 1
        seam = rough[(np.arange(X)[:, None] + y * 2) % 64, (np.arange(Z)[None] + y) % 64]
        w.base[:, y] = np.where(seam > 0.5, n["tuff" if low else "andesite"], np.where(seam < -0.75, n["cobbled_deepslate" if low else "cobblestone"], n["deepslate" if low else "stone"]))
    w.base[u > 0.985] = n["coal_ore"]
    w.base[(u > 0.976) & (u <= 0.985)] = n["iron_ore"]
    w.base[(u > 0.97) & (u <= 0.976)] = n["copper_ore"]
    # the gallery: wide where one digs, narrow behind, with rough walls
    for z in range(-36, 9):
        big = z > -6
        for x in range(-6, 3):
            for y in range(7):
                side = rough[(z + 40) % 64, (y * 5 + (x > 0) * 20) % 64]
                left = (-4.4 if big else -2.4) + 0.9 * side
                right = 3.0 if big else 2.6 + 0.7 * side
                roof = (5.2 if big else 4.1) + 0.8 * rough[(z + 9) % 64, (x + 30) % 64]
                if left <= x + 0.5 <= right and y + 0.5 < roof - 0.10 * abs(x + 0.5) ** 1.3:
                    w.set((x, y, z), "air")
    for z in range(-36, 9):
        for x in range(-6, 3):
            v = r.random()
            w.set((x, -1, z), "gravel" if v < 0.3 else "cobbled_deepslate" if v < 0.55 else "tuff" if v < 0.65 else "deepslate")
    # timber and light
    for z in (-6, -11, -16, -21, -26, -31):
        for x in (-3, 2):
            w.fill((x, 0, z), (x, 3, z), "oak_log" if z == -6 else "oak_fence")
        w.fill((-3, 4, z), (2, 4, z), "oak_log[axis=x]" if z == -6 else "oak_planks")
        w.set((-2, 3, z + 1), "torch[facing=south]" if z == -6 else "air").set((1, 3, z), "lantern[hanging=true]")
    w.set((-2, 3, -5), "torch[facing=south]").set((1, 3, -5), "torch[facing=south]")
    for z in range(-36, 9):
        w.set((-1, 0, z), "rail")
    w.fill((-4, 5, 2), (2, 5, 2), "oak_log[axis=x]").set((-2, 4, 2), "lantern[hanging=true]")
    # the wall that is dug: x = 3
    vein = {"diamond": (3, 1, 0), "diamond2": (3, 1, 1), "diamond3": (3, 2, 0), "diamond4": (3, 0, -1), "gold": (3, 2, -3), "gold2": (3, 3, -3), "gold3": (3, 2, -4), "iron": (3, 0, 2), "iron2": (3, 0, 3), "iron3": (3, 1, 3),
            "redstone": (3, 0, -4), "redstone2": (3, 0, -5), "emerald": (3, 3, 1), "lapis": (3, 3, 4), "lapis2": (3, 2, 4), "coal": (3, 4, -1), "coal2": (3, 4, 0), "copper": (3, 1, -5)}
    for x in (3, 4):
        w.fill((x, -1, -5), (x, 5, 8), "deepslate")
    for name, at in vein.items():
        w.set(at, f"deepslate_{name.rstrip('234')}_ore")
        p.blocks[name] = at
    w.set((4, 1, 0), "deepslate_diamond_ore").set((4, 2, 1), "deepslate_gold_ore")
    # what the miners left
    w.set((-4, 0, -4), "chest[facing=south]").set((-3, 0, -4), "crafting_table").set((-4, 0, -2), "barrel").set((-4, 1, -2), "lantern").set((-4, 0, 1), "cobblestone").set((-4, 0, 2), "raw_iron_block").set((-4, 1, 1), "coal_block").set((-4, 0, 0), "furnace[facing=east]")
    for at in ((2, 3, -7), (-3, 3, -12), (1, 3, -17), (-4, 4, 0)):
        w.set(at, "web")
    for x, z in ((0, -9), (-2, -14), (0, 5), (1, -2)):
        y = 3
        while y < 8 and w.get((x, y, z)) == "air":
            y += 1
        w.set((x, y - 1, z), "pointed_dripstone")
    p.world.room((-6, 0, -36), (2, 7, 8))
    p.blocks |= {"chest": (-4, 0, -4), "crafting_table": (-3, 0, -4), "furnace": (-4, 0, 0)}
    s = p.scene
    s.light((-0.8, 3.4, 4.2), "#FFC080", power=1.1, radius=11)
    s.light((0.6, 2.6, -0.4), "#FFB070", power=0.55, radius=6)
    s.fog, s.lamps = (16, 46), "#F6C89C"
    p.spot("face", (1.95, 0.5), "east")
    p.spot("center", (0.5, 0.5))
    p.spot("chest", (-3.4, -2.4), "north")
    p.spot("rails", (0.9, -8), "south")
    p.look("wide", (-3.0, 2.7, 7.4), (1.2, 1.7, -4), 60)
    p.look("dig", (-1.9, 1.9, 3.9), (2.6, 1.15, -0.2), 52)
    p.look("gallery", (0.0, 1.5, 3.0), (-0.3, 1.8, -12), 58)
    p.look("vein", (0.3, 1.75, 1.6), (3.2, 1.35, 0.2), 45)
    p.live("cart", "minecart", (-0.5, 0.06, -4.2), face="south")
    p.live("bat", "bat", (-1.5, 3.2, -9))
    p.stroll("bat", (1.0, 2.8, -16), (-1.5, 3.4, -8), (0.6, 3.0, -4), speed=3.0, rest=0.1)
    p.air("smoke", (0, 2, -2), 1.5, spread=(3, 2, 4), size=0.35, speed=0.15, colour=(0.45, 0.4, 0.35))
    p.hum("ambient.cave", 9.0, 0.25)


@stage("house_inside", "interior_de_la_casa", "casa_por_dentro", "bedroom", "dormitorio", time="afternoon")
def house_inside(p: Stage) -> None:
    """Inside the house: bed, lit furnace, crafting table, chests that open, bookshelves, lectern, picture, carpet and lanterns. Outside its windows are the garden and the trees of `house`."""
    x, z = 0, 4
    h = hills(88, p.seed + 1, 7, lambda a, b: (np.maximum(np.abs(a) - 12, np.maximum(b - 25, -b - 8)) / 12))
    w = p.land(h, "grass", "dirt", "stone", "plains")
    n = home(p, x, z)
    yard(p, h, x, z)
    w.fill((-5, 0, 5), (5, 3, 14), "air").fill((-5, -1, 5), (5, -1, 14), "spruce_planks")                          # the floor goes on under a camera that is outside
    w.room((-4, 0, -4), (4, 3, 3))
    s = p.scene
    s.light((0.5, 2.6, 1.5), "#FFD0A0", power=1.0, radius=9)
    s.light((3.5, 1.0, -2.6), "#FF9040", power=0.8, radius=4)
    p.spot("center", (0.5, 0.5))
    p.spot("furnace", n.middle(3, -7), "north")
    p.spot("crafting_table", n.middle(1, -7), "north")
    p.spot("chest", n.middle(3, -4), "east")
    p.spot("bed", n.middle(-2, -6), "west")
    p.spot("lectern", n.middle(-3, -5), "west")
    p.spot("door", n.middle(0, -1), "north")
    p.look("wide", (1.0, 2.5, 8.4), (0.4, 1.7, -4), 56)
    p.look("kitchen", (-0.6, 2.2, 3.0), (2.8, 1.0, -4), 52)
    p.look("bedroom", (0.9, 2.2, 2.6), (-3.0, 0.9, -3.6), 54)
    p.look("chests", (0.4, 1.9, 2.4), (4.4, 0.8, -0.6), 48)
    p.live("cat", "cat", n.middle(-2, -3), face="southeast")
    p.stroll("cat", n.middle(2, -4), n.middle(-1, -2), start=1.0, speed=0.9, rest=2.5)
    fx, fz = n.middle(3, -8)
    p.air("flame", (fx, 0.35, fz + 0.52), 3, spread=(0.25, 0.1, 0.02), size=0.7)
    p.hum("block.furnace.lit", 3.1, 0.3, (fx, 0.5, fz))


@stage("lab", "laboratorio", "laboratory", dimension="cave")
def lab(p: Stage) -> None:
    """A laboratory: three glass tubes with creatures, potions of colours that bubble, brewing stands, a wall of screens, pipes of copper and white light. Tubes: `place.cast["creeper"]`, `zombie`, `allay`."""
    w = p.world = World((44, 26, 44), (-22, -8, -26), "plains")
    w.base[:] = w._number("deepslate")
    x0, x1, z0, z1, top = -6, 6, -9, 7, 6
    w.fill((x0 - 1, -1, z0 - 1), (x1 + 1, top + 1, z1 + 1), "light_gray_concrete").fill((x0, 0, z0), (x1, top, z1), "air")
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 10):
            w.set((x, -1, z), "smooth_stone" if (x + z) % 2 else "polished_andesite")
    for z in range(z0, z1 + 10):
        w.set((0, -1, z), "light_blue_concrete")
    w.fill((x0 - 1, 0, z0 - 1), (x1 + 1, 0, z1 + 1), "gray_concrete", hollow=True).fill((x0 - 1, 4, z0 - 1), (x1 + 1, 4, z1 + 1), "cyan_concrete", hollow=True)
    for x in (-3, 3):                                                          # lamps of the ceiling
        w.fill((x, top + 1, z0 + 1), (x, top + 1, z1), "seaLantern").fill((x - 1, top + 1, z0), (x - 1, top + 1, z1), "iron_block").fill((x + 1, top + 1, z0), (x + 1, top + 1, z1), "iron_block")
    for z in (-9, -4, 1, 6):
        for x in (x0, x1):
            w.fill((x, 0, z), (x, top, z), "quartz_pillar")
        w.fill((x0, top, z), (x1, top, z), "smooth_quartz_slab[type=top]")
    # the tubes
    for name, x, glass, lamp in (("zombie", -4, "cyan", "seaLantern"), ("creeper", 0, "lime", "verdant_froglight"), ("allay", 4, "light_blue", "pearlescent_froglight")):
        c = -7
        w.fill((x - 1, 0, c - 1), (x + 1, 0, c + 1), "iron_block").set((x, 0, c), lamp).fill((x - 1, 1, c - 1), (x + 1, 4, c + 1), "glass", hollow=True).fill((x, 1, c - 1), (x, 4, c - 1), f"{glass}_stained_glass").fill((x - 1, 5, c - 1), (x + 1, 5, c + 1), "iron_block").set((x, 5, c), lamp)
        for i in (-1, 1):
            for j in (-1, 1):
                w.fill((x + i, 1, c + j), (x + i, 4, c + j), "iron_bars")
        w.fill((x, 6, c), (x, 6, c), "cut_copper")
        p.blocks[f"tube_{name}"] = (x, 1, c + 1)
        p.scene.light((x + 0.5, 2.6, c + 1.4), {"lime": "#80FF50", "cyan": "#50E0FF", "light_blue": "#80B0FF"}[glass], power=1.3, radius=3.5)
        p.air("bubble", (x + 0.5, 1.4, c + 0.5), 6, spread=(0.4, 0.4, 0.4), size=0.8, speed=1.0)
    w.fill((x0, 6, -7), (x1, 6, -7), "cut_copper")
    # potions, on the left
    w.fill((-6, 0, -3), (-6, 0, 0), "smooth_quartz").fill((-6, 0, 2), (-6, 0, 5), "smooth_quartz")
    for z, what in ((-3, "brewing_stand"), (-2, "potted_warped_fungus"), (-1, "brewing_stand"), (0, "purple_candle[candles=3,lit=true]"), (2, "brewing_stand"), (3, "sculk_sensor[active=true]"), (4, "potted_crimson_fungus"), (5, "lantern")):
        w.set((-6, 1, z), what)
    for z, colour in ((-3, "lime"), (-1, "magenta"), (2, "cyan")):
        w.set((-5, 0, z), f"cauldron[level=3,liquid={colour}]")
        c = {"lime": (0.3, 1.0, 0.1), "magenta": (1.0, 0.2, 0.9), "cyan": (0.1, 0.9, 1.0)}[colour]
        p.air("magic", (-4.5, 1.05, z + 0.5), 7, spread=(0.3, 0.05, 0.3), size=0.8, speed=0.8, colour=c)
        p.scene.light((-4.5, 1.5, z + 0.5), c, power=1.2, radius=3.2)
    for z in range(-3, 6):
        w.set((-6, 3, z), "smooth_quartz_slab[type=top]")
    for z, what in ((-3, "potted_blue_orchid"), (-2, "amethyst_cluster"), (-1, "candle[candles=2,lit=true]"), (0, "dragon_egg"), (2, "potted_cactus"), (4, "amethyst_cluster")):
        w.set((-6, 4, z), what)
    # screens and machines, on the right
    w.fill((6, 0, -3), (6, 0, 0), "observer[facing=west]").fill((7, 1, -3), (7, 3, 0), "black_concrete").fill((6, 0, 2), (6, 0, 5), "smooth_quartz")
    for z, y, what in ((-3, 1, "lit_redstone_lamp"), (-2, 1, "verdant_froglight"), (-1, 1, "black_concrete"), (0, 1, "seaLantern"), (-3, 2, "seaLantern"), (-2, 2, "black_concrete"), (-1, 2, "verdant_froglight"), (0, 2, "lit_redstone_lamp"),
                       (-3, 3, "black_concrete"), (-2, 3, "pearlescent_froglight"), (-1, 3, "seaLantern"), (0, 3, "black_concrete")):
        w.set((7, y, z), what)
    w.set((6, 1, 2), "stonecutter[facing=west]").set((6, 1, 3), "redstone_torch").set((6, 1, 4), "redstone_torch").set((6, 1, 5), "potted_cactus").set((5, 0, -1), "lectern[facing=west,book=true]").set((6, 3, 4), "smooth_quartz_slab[type=top]").set((6, 3, 3), "smooth_quartz_slab[type=top]")
    w.set((5, 0, 2), "chest[facing=west]").set((5, 0, 3), "chest[facing=west]").set((6, 4, 3), "potted_red_mushroom").set((6, 4, 4), "tnt")
    w.fill((5, 6, -3), (5, 6, 6), "chain[axis=z]").fill((-5, 6, -3), (-5, 6, 6), "chain[axis=z]")
    w.room((x0, 0, z0), (x1, top, z1))
    s = p.scene
    s.lamps, s.fog = "#8C9CAC", (40, 90)
    s.light((0.5, 5.4, 3.0), "#E8F4FF", power=0.95, radius=13)
    s.light((0.5, 2.4, -4.6), "#90FF70", power=0.5, radius=5)
    p.blocks |= {"chest": (5, 0, 2), "cauldron": (-5, 0, -1), "lectern": (5, 0, -1), "tnt": (6, 4, 4)}
    p.spot("center", (0.5, 0.5))
    p.spot("potions", (-3.6, -0.4), "west")
    p.spot("screens", (3.9, -0.4), "east")
    p.spot("tubes", (0.5, -4.2), "north")
    p.spot("chest", (4.0, 2.6), "east")
    p.look("wide", (1.6, 3.0, 9.6), (0.2, 2.5, -6), 60)
    p.look("tubes", (0.9, 1.9, 0.6), (0.5, 2.5, -7), 60)
    p.look("potions", (-0.4, 2.3, 3.2), (-5.4, 1.1, -1.4), 54)
    p.look("screens", (1.4, 2.2, 3.6), (6.6, 1.5, -1.4), 54)
    p.live("zombie", "zombie", (-3.5, 1, -6.5))
    p.live("creeper", "creeper", (0.5, 1, -6.5))
    p.live("allay", "allay", (4.5, 2.0, -6.5))
    for name in ("zombie", "creeper", "allay"):
        if name in p.cast:
            p.cast[name].look_at("camera")
    p.hum("beacon.ambient", 4.0, 0.25)
    p.hum("random.potion.brewed", 5.5, 0.2, (-5, 1, 0))


@stage("enchanting", "encantamientos", "mesa_de_encantamientos", "library", "biblioteca", dimension="cave")
def enchanting(p: Stage) -> None:
    """A library with the enchanting table in its middle, surrounded by bookshelves at the distance that gives level 30, whose letters fly to the book; candles, amethyst, lapis and high shelves."""
    w = p.world = World((44, 28, 44), (-22, -8, -26), "plains")
    w.base[:] = w._number("stone")
    x0, x1, z0, z1, top = -5, 5, -9, 6, 7
    w.fill((x0 - 1, -1, z0 - 1), (x1 + 1, top + 1, z1 + 1), "dark_oak_planks").fill((x0, 0, z0), (x1, top, z1), "air")
    w.fill((x0, -1, z0), (x1, -1, z1 + 10), "polished_blackstone_bricks").fill((-1, -1, z0), (1, -1, z1 + 10), "polished_deepslate")
    # walls of books, between columns
    w.fill((x0, 0, z0), (x1, 5, z0), "bookshelf").fill((x0, 0, z0), (x0, 5, z1), "bookshelf").fill((x1, 0, z0), (x1, 5, z1), "bookshelf").fill((x0, 6, z0), (x1, 6, z1), "dark_oak_log[axis=x]", hollow=True)
    for z in (-9, -5, -1, 3, 6):
        for x in (x0, x1):
            w.fill((x, 0, z), (x, 6, z), "dark_oak_log")
        w.fill((x0 + 1, 7, z), (x1 - 1, 7, z), "dark_oak_log[axis=x]").set((x0 + 1, 6, z), "dark_oak_stairs[facing=west,half=top]").set((x1 - 1, 6, z), "dark_oak_stairs[facing=east,half=top]")
    for x in (-2, 2):
        w.fill((x, 0, z0), (x, 6, z0), "dark_oak_log")
    w.fill((-1, 2, z0), (1, 5, z0), "purple_stained_glass").fill((-1, 2, z0 - 1), (1, 5, z0 - 1), "pearlescent_froglight").fill((0, 2, z0), (0, 5, z0), "magenta_stained_glass").fill((-1, 1, z0), (1, 1, z0), "chiseled_bookshelf")
    for x, z in ((x0 + 1, -7), (x1 - 1, 1)):
        w.fill((x, 0, z), (x, 5, z), f"ladder[facing={'east' if x < 0 else 'west'}]")
    # table and its ring: two cells away, two high, open to the south
    tx, tz = 0, -3
    w.fill((tx - 2, -1, tz - 2), (tx + 2, -1, tz + 2), "crying_obsidian").fill((tx - 1, -1, tz - 1), (tx + 1, -1, tz + 1), "obsidian").set((tx, 0, tz), "enchanting_table[facing=south]")
    for x in range(tx - 2, tx + 3):
        w.fill((x, 0, tz - 2), (x, 1, tz - 2), "bookshelf")
    for z in range(tz - 1, tz + 2):
        for x in (tx - 2, tx + 2):
            w.fill((x, 0, z), (x, 1, z), "bookshelf")
    for x, z, what in ((-2, -5, "amethyst_cluster"), (2, -5, "amethyst_cluster"), (-1, -5, "purple_candle[candles=3,lit=true]"), (1, -5, "purple_candle[candles=2,lit=true]"), (-2, -3, "candle[candles=4,lit=true]"), (2, -3, "candle[candles=3,lit=true]"), (-2, -2, "potted_allium"), (2, -2, "lantern")):
        w.set((x, 2, z), what)
    # the rest of the room
    w.fill((-2, 0, 1), (2, 0, 4), "purple_carpet").fill((-1, 0, 1), (1, 0, 4), "magenta_carpet").set((-4, 0, 1), "lectern[facing=east,book=true]").set((-4, 0, 3), "chest[facing=east]").set((4, 0, -1), "lapis_block").set((4, 1, -1), "candle[candles=4,lit=true]").set((4, 0, 4), "anvil").set((4, 0, 0), "lapis_block")
    w.set((-4, 0, -4), "purple_candle[candles=4,lit=true]").set((4, 0, -5), "budding_amethyst").set((4, 1, -5), "amethyst_cluster").set((4, 0, -4), "amethyst_cluster").set((-4, 0, -7), "ender_chest[facing=south]")
    for x, z, y in ((-3, -1, 5), (3, -1, 5), (-3, -6, 4), (3, -6, 4), (0, 2, 5)):
        w.fill((x, y + 1, z), (x, top, z), "chain").set((x, y, z), "soul_lantern[hanging=true]" if x else "lantern[hanging=true]")
    w.room((x0, 0, z0), (x1, top, z1))
    s = p.scene
    s.fog = (30, 70)
    s.light((0.5, 1.8, -2.5), "#B070FF", power=1.5, radius=5)
    s.light((0.5, 4.2, -6.5), "#C060FF", power=1.2, radius=8)
    s.light((0.5, 4.2, 3.0), "#FFD0A0", power=1.6, radius=11)
    table = (tx + 0.5, 1.25, tz + 0.5)
    for a in ((tx - 1.2, 1.4, tz + 0.5), (tx + 2.2, 1.4, tz + 0.5), (tx + 0.5, 1.5, tz - 1.2)):
        p.air("glyph", a, 7, spread=(0.4 if a[0] != tx + 0.5 else 2.0, 0.6, 1.4 if a[0] != tx + 0.5 else 0.3), to=table)
    p.air("magic", table, 2, spread=0.3, size=0.7, speed=0.6)
    p.blocks |= {"table": (tx, 0, tz), "chest": (-4, 0, 3), "anvil": (4, 0, 4), "bookshelf": (tx - 2, 1, tz), "ender_chest": (-4, 0, -7)}
    p.spot("table", (0.5, -0.9), "north")
    p.spot("center", (0.5, 1.5))
    p.spot("lectern", (-2.6, 1.5), "west")
    p.spot("chest", (-2.6, 3.5), "west")
    p.look("wide", (1.7, 3.2, 8.8), (0.3, 2.4, -4), 58)
    p.look("table", (1.9, 2.3, 1.7), (0.4, 1.1, -3), 50)
    p.look("above", (0.5, 6.6, 1.4), (0.5, 0.6, -3), 60)
    p.live("cat", "cat", (2.8, 2.6), face="northwest")
    p.hum("ambient.candle", 1.7, 0.3, table)
