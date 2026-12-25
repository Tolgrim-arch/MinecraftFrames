"""Sets for explaining, telling news and playing music: places of this project's own design, built with blocks of the game. They come empty, for the video to bring its own actors."""

from __future__ import annotations

from minecraftframes.stages import Stage, stage
from minecraftframes.world import World


def hall(p: Stage, x: int, z0: int, z1: int, top: int, wall: str, floor: str, open_to: int = 10) -> World:
    """A closed room from x = -x to x, filmed from the south: its floor goes on under a camera that stays outside."""
    w = p.world = World((2 * x + 30, top + 16, z1 - z0 + open_to + 24), (-x - 15, -8, z0 - 10), "plains")
    w.base[:] = w._number("stone")
    w.fill((-x - 1, -1, z0 - 1), (x + 1, top + 1, z1 + 1), wall).fill((-x, 0, z0), (x, top, z1), "air")
    w.fill((-x, -1, z0), (x, -1, z1 + open_to), floor)
    w.fill((-x, 0, z1 + 1), (x, top, z1 + open_to), "air")
    w.room((-x, 0, z0), (x, top, z1))
    p.scene.fog = (40, 90)
    return w


@stage("news_studio", "noticiero", "estudio_de_noticias", "noticias", dimension="cave")
def news_studio(p: Stage) -> None:
    """A newsroom: a curved desk, a screen wall with a rising chart, two side screens, spotlights and a red floor ring. Leave the desk for who tells the news."""
    w = hall(p, 7, -8, 6, 7, "gray_concrete", "polished_deepslate")
    w.fill((-5, 0, -8), (5, 6, -8), "blue_concrete").fill((-5, 0, -8), (5, 0, -8), "seaLantern").fill((-5, 6, -8), (5, 6, -8), "seaLantern")
    for i, high in enumerate((2, 3, 2, 4, 5)):                                 # a chart that rises
        w.fill((2 * i - 4, 1, -8), (2 * i - 4, high, -8), "lime_concrete" if i == 4 else "light_blue_concrete")
    for x in (-7, 7):
        w.fill((x, 1, -5), (x, 4, -2), "cyan_concrete").fill((x, 1, -5), (x, 1, -2), "seaLantern")
    for x in range(-3, 4):
        w.set((x, 0, -3), "smooth_quartz" if abs(x) < 3 else "dark_oak_planks")
    for x in (-4, 4):
        w.set((x, 0, -4), "dark_oak_planks")
    for x in range(-2, 3):
        w.set((x, -1, -1), "red_concrete")
    for x in (-4, 4):
        w.set((x, -1, -2), "red_concrete").set((x, -1, -3), "red_concrete")
    for x in (-5, -2, 2, 5):
        w.fill((x, 7, -2), (x, 7, -2), "seaLantern").fill((x, 6, -2), (x, 6, -2), "end_rod[facing=down]")
    for x in (-6, 6):
        w.set((x, 0, -7), "potted_fern").set((x, 0, 3), "potted_fern")
    p.blocks |= {"desk": (0, 0, -3), "screen": (0, 3, -8)}
    p.spot("anchor", (0.5, -4.6))
    p.spot("center", (0.5, 0.5), "north")
    p.spot("left", (-3.4, -0.4))
    p.spot("right", (4.4, -0.4))
    p.look("wide", (0.5, 3.0, 9.5), (0.5, 2.5, -7), 60)
    p.look("anchor", (0.5, 2.4, 3.6), (0.5, 2.0, -7), 52)
    p.look("side", (-5.4, 2.9, 3.4), (2.6, 1.6, -5), 58)
    s = p.scene
    s.lamps = "#A8C8FF"
    s.light((0.5, 5.5, 0.5), "#E0ECFF", power=1.2, radius=11)
    s.light((0.5, 3.0, -6.5), "#4090FF", power=1.3, radius=7)
    s.light((0.5, 4.0, 4.0), "#FFFFFF", power=0.7, radius=10)
    p.hum("beacon.ambient", 4.0, 0.15)


@stage("classroom", "aula", "sala_de_clases", "escuela", dimension="cave")
def classroom(p: Stage) -> None:
    """A classroom: a green blackboard, the teacher's desk, rows of desks with chairs, bookshelves, windows with daylight and a globe of blocks. To explain things step by step."""
    w = hall(p, 7, -9, 6, 6, "stripped_birch_log", "oak_planks")
    w.fill((-5, 1, -9), (5, 5, -9), "dark_oak_planks").fill((-4, 2, -9), (4, 4, -9), "green_concrete")
    w.fill((-4, 1, -8), (4, 1, -8), "oak_slab[type=top]")
    for x in (-7, 7):
        for z in (-5, -1, 3):
            w.fill((x, 2, z), (x, 4, z + 1), "seaLantern").fill((x, 2, z), (x, 4, z + 1), "white_stained_glass")
            w.fill((x + (1 if x > 0 else -1), 2, z), (x + (1 if x > 0 else -1), 4, z + 1), "seaLantern")
    w.set((-3, 0, -6), "oak_fence").set((-2, 0, -6), "oak_fence").set((-3, 1, -6), "oak_slab").set((-2, 1, -6), "oak_slab")
    w.set((-3, 2, -6), "potted_allium").set((-2, 2, -6), "candle[candles=2,lit=true]")
    for z in (-2, 1, 4):
        for x in (-4, -3, 3, 4):
            w.set((x, 0, z), "oak_fence").set((x, 1, z), "oak_slab")
        for x in (-4, -3, 3, 4):
            w.set((x, 0, z + 1), "oak_stairs[facing=south]")
    w.fill((5, 0, -9), (7, 3, -9), "bookshelf").fill((-7, 0, -9), (-6, 2, -9), "bookshelf")
    w.set((4, 0, -7), "oak_fence").set((4, 1, -7), "lapis_block").set((4, 2, -7), "green_wool")
    w.set((-6, 3, -9), "potted_cactus")
    for x in (-3, 3):
        for z in (-5, 1):
            w.set((x, 6, z), "lantern[hanging=true]")
    p.blocks |= {"board": (0, 3, -9), "desk": (-3, 1, -6), "globe": (4, 1, -7)}
    p.spot("board", (1.5, -6.8))
    p.spot("teacher", (-0.5, -6.0))
    p.spot("aisle", (0.5, 0.5), "north")
    p.spot("seat", (-2.5, 2.5), "north")
    p.look("wide", (0.5, 3.4, 10.0), (0.5, 2.2, -8), 60)
    p.look("board", (0.5, 3.0, 4.2), (0.5, 2.5, -9), 56)
    p.look("desks", (5.5, 3.6, 6.0), (-2.5, 0.8, -3), 56)
    s = p.scene
    s.lamps = "#FFE0B0"
    s.light((0.5, 5.0, -2.0), "#FFF4E0", power=1.3, radius=12)
    s.light((0.5, 3.0, -7.5), "#FFFFFF", power=0.7, radius=6)
    s.light((-6.0, 3.0, 1.0), "#D0E8FF", power=0.8, radius=8)
    s.light((7.0, 3.0, 1.0), "#D0E8FF", power=0.8, radius=8)


@stage("museum", "museo", "galeria", "galería", dimension="cave")
def museum(p: Stage) -> None:
    """A museum of blocks: pedestals with one treasure each, glass cases, columns, a red carpet and spotlights. Each pedestal has a name (diamond, gold, emerald, amethyst, netherite, lapis), to talk about it."""
    w = hall(p, 8, -12, 6, 7, "smooth_stone", "polished_andesite")
    w.fill((-1, -1, -12), (1, -1, 16), "red_concrete")
    for z in (-10, -5, 0, 5):
        for x in (-7, 7):
            w.fill((x, 0, z), (x, 7, z), "quartz_pillar")
            w.set((x, 0, z), "chiseled_quartz_block")
    for x in (-7, 7):
        w.fill((x, 6, -12), (x, 6, 6), "smooth_quartz_slab[type=top]")
    shows = (("diamond", -4, -3, "diamond_block"), ("gold", 4, -3, "gold_block"), ("emerald", -4, -7, "emerald_block"),
             ("amethyst", 4, -7, "amethyst_block"), ("lapis", -4, 1, "lapis_block"), ("netherite", 4, 1, "netherite_block"))
    for name, x, z, block in shows:
        w.set((x, 0, z), "chiseled_stone_bricks").set((x, 1, z), block)
        w.fill((x - 1, -1, z - 1), (x + 1, -1, z + 1), "polished_blackstone")
        w.set((x, 7, z), "seaLantern")
        p.blocks[name] = (x, 1, z)
        p.scene.light((x + 0.5, 3.5, z + 0.5), "#FFF0D0", power=0.9, radius=4)
    # the centrepiece, in a glass case at the far end
    w.fill((-2, 0, -11), (2, 0, -9), "polished_blackstone_bricks").fill((-1, 1, -10), (1, 3, -10), "glass")
    w.set((0, 1, -10), "crying_obsidian").set((0, 2, -10), "beacon").set((0, 3, -10), "glass")
    w.fill((-3, 2, -12), (3, 5, -12), "purple_stained_glass").fill((-3, 2, -13), (3, 5, -13), "pearlescent_froglight")
    for x in (-3, 3):
        w.fill((x, 0, -9), (x, 0, -9), "polished_blackstone_wall").set((x, 1, -9), "lantern")
    p.blocks["centre"] = (0, 2, -10)
    p.spot("entrance", (0.5, 4.5), "north")
    p.spot("center", (0.5, -2.5), "north")
    p.spot("end", (0.5, -7.5), "north")
    p.spot("left", (-2.5, -3.5), "west")
    p.spot("right", (3.5, -3.5), "east")
    p.look("wide", (0.5, 3.4, 10.0), (0.5, 2.0, -9), 62)
    p.look("case", (0.5, 2.5, -2.0), (0.5, 2.0, -11), 52)
    p.look("pieces", (-0.6, 2.6, 1.6), (-4.0, 1.3, -4.5), 56)
    s = p.scene
    s.lamps = "#FFE8C0"
    s.light((0.5, 5.5, -1.0), "#FFF8E8", power=1.1, radius=11)
    s.light((0.5, 3.0, -10.5), "#C080FF", power=1.0, radius=6)
    s.light((0.5, 4.0, 5.0), "#FFFFFF", power=0.5, radius=9)


@stage("server_room", "sala_de_servidores", "centro_de_datos", "data_center", "tecnologia", "tecnología", dimension="cave")
def server_room(p: Stage) -> None:
    """A technology room: two aisles of racks of observers with blinking lamps, cables of copper on the ceiling, a console with screens at the far end and cold blue light."""
    w = hall(p, 7, -16, 6, 6, "gray_concrete", "smooth_stone")
    w.fill((-1, -1, -16), (1, -1, 16), "light_gray_concrete")
    r = p.rng
    for z in range(-13, 3, 3):
        for x, face in ((-4, "east"), (4, "west")):
            for y in range(4):
                for dz in (0, 1):
                    lamp = r.random() < 0.3
                    w.set((x, y, z + dz), ("verdant_froglight" if r.random() < 0.6 else "lit_redstone_lamp") if lamp else f"observer[facing={face}]" if y % 2 else "iron_block")
            w.fill((x, 4, z), (x, 4, z + 1), "smooth_stone_slab")
            w.fill((x, 5, z), (x, 6, z), "chain[axis=y]")
    for x in (-2, 2):
        w.fill((x, 6, -16), (x, 6, 6), "cut_copper")
    for z in (-12, -6, 0):
        w.fill((-1, 7, z), (1, 7, z), "seaLantern")
    w.fill((-4, 1, -16), (4, 4, -16), "black_concrete").fill((-3, 2, -16), (-1, 3, -16), "cyan_concrete").fill((1, 2, -16), (3, 3, -16), "lime_concrete")
    w.set((-2, 4, -16), "seaLantern").set((2, 4, -16), "seaLantern")
    w.fill((-2, 0, -15), (2, 0, -15), "smooth_stone").set((0, 1, -15), "lectern[facing=south,book=true]").set((-2, 1, -15), "redstone_torch").set((2, 1, -15), "redstone_torch")
    w.set((6, 0, 2), "cauldron[level=3,liquid=cyan]").set((-6, 0, 2), "daylight_detector")
    p.blocks |= {"console": (0, 1, -15), "screen": (0, 3, -16), "rack": (-4, 1, -4)}
    p.spot("console", (0.5, -13.5), "north")
    p.spot("center", (0.5, -3.5))
    p.spot("entrance", (0.5, 3.5), "north")
    p.spot("rack", (-2.4, -3.0), "west")
    p.look("wide", (0.5, 3.1, 9.6), (0.5, 2.1, -13), 62)
    p.look("console", (1.6, 2.6, -6.0), (0.0, 2.0, -16), 56)
    p.look("rack", (2.6, 2.4, 1.6), (-4.0, 1.6, -7), 60)
    s = p.scene
    s.lamps = "#90C8FF"
    s.light((0.5, 5.0, -3.0), "#80B8FF", power=1.1, radius=10)
    s.light((0.5, 5.0, -10.0), "#80B8FF", power=0.9, radius=10)
    s.light((0.5, 3.0, -15.0), "#50E8FF", power=1.1, radius=6)
    s.light((0.5, 4.0, 5.0), "#FFFFFF", power=0.4, radius=9)
    for z in (-11, -5, 1):
        p.air("magic", (-3.4, 2.0, z), 3, spread=(0.1, 1.2, 0.8), size=0.5, speed=0.4, colour=(0.3, 0.8, 1.0))
    p.hum("beacon.ambient", 4.0, 0.3)


@stage("concert", "concierto", "escenario_musical", "tarima", time="night")
def concert(p: Stage) -> None:
    """A concert stage in the open air at night: a raised platform, a wall of coloured lights, walls of speakers, towers with spotlights and notes in the air. For music videos: a floor of squares lights up in front."""
    w = p.world = World((64, 40, 64), (-32, -6, -40), "plains")
    w.fill((-32, -6, -40), (31, -2, 23), "dirt").fill((-32, -1, -40), (31, -1, 23), "grass")
    w.fill((-8, 0, -12), (8, 0, -4), "polished_blackstone_bricks").fill((-8, 0, -3), (8, 0, -3), "polished_blackstone_brick_stairs[facing=north]")
    w.ground((-8, -12), (8, -4), 1)
    w.fill((-9, 1, -13), (9, 10, -13), "black_concrete")
    lights = ("ochre_froglight", "verdant_froglight", "pearlescent_froglight")
    for i, x in enumerate(range(-6, 7, 2)):
        for y in range(2, 2 + (3, 5, 4, 7, 4, 5, 3)[i]):
            w.set((x, y, -13), lights[i % 3])
    for x in (-8, 8):
        for y in range(1, 4):
            w.fill((x - (x > 0), y, -10), (x + (x < 0), y, -9), "jukebox" if y % 2 else "noteblock")
    for x in (-10, 10):
        for z in (-11, -3):
            w.fill((x, 0, z), (x, 8, z), "iron_bars").set((x, 9, z), "seaLantern")
    w.fill((-10, 9, -11), (10, 9, -11), "iron_bars")
    for x in (-5, 0, 5):
        w.set((x, 8, -11), "end_rod[facing=down]")
    for x in range(-7, 8):
        for z in range(-1, 8):
            w.set((x, -1, z), ("red_concrete", "blue_concrete", "purple_concrete", "yellow_concrete")[(x // 2 + z // 2) % 4] if (x + z) % 2 == 0 else "black_concrete")
    p.blocks |= {"speaker": (-8, 1, -9)}
    p.spot("singer", (0.5, -6.0))
    p.spot("left", (-4.4, -6.5))
    p.spot("right", (5.4, -6.5))
    p.spot("floor", (0.5, 2.5), "north")
    p.look("wide", (0.5, 4.2, 14.0), (0.5, 4.0, -11), 62)
    p.look("singer", (0.5, 2.8, 1.5), (0.5, 3.0, -11), 54)
    p.look("side", (-11.0, 5.0, 4.0), (1.0, 2.2, -9), 60)
    s = p.scene
    for x, colour in ((-6, "#FF40A0"), (0, "#40C0FF"), (6, "#B060FF")):
        s.light((x + 0.5, 5.0, -8.0), colour, power=1.8, radius=9)
    s.light((0.5, 4.0, 2.0), "#FFD0A0", power=1.0, radius=10)
    s.light((0.5, 3.0, -3.0), "#FFF0E0", power=2.6, radius=9)
    for x, c in ((-6, (1.0, 0.2, 0.6)), (0, (0.2, 0.8, 1.0)), (6, (1.0, 0.85, 0.2))):
        p.air("note", (x + 0.5, 2.5, -9), 3, spread=(1.0, 1.0, 0.5), size=1.4, colour=c)


@stage("rooftop", "azotea", "ciudad_de_noche", "city", "ciudad", time="night")
def rooftop(p: Stage) -> None:
    """The flat roof of a building in a city at night: railing, water tank, benches and lanterns, and all around towers with lit windows. For talks, news and music."""
    w = p.world = World((96, 64, 96), (-48, -30, -64), "plains")
    r = p.rng
    w.fill((-48, -30, -64), (47, -29, 31), "gray_concrete")
    w.fill((-9, -28, -10), (9, -1, 10), "deepslate_tiles").fill((-9, -1, -10), (9, -1, 10), "smooth_stone")
    for x in range(-9, 10):
        for z in (-10, 10):
            w.set((x, 0, z), "iron_bars")
    for z in range(-10, 11):
        for x in (-9, 9):
            w.set((x, 0, z), "iron_bars")
    w.fill((-8, 0, -8), (-6, 0, -6), "spruce_fence").fill((-8, 1, -8), (-6, 3, -6), "stripped_spruce_log").fill((-8, 4, -8), (-6, 4, -6), "spruce_slab")
    for x in (3, 4, 5):
        w.set((x, 0, -8), "spruce_stairs[facing=north]")
    w.set((-4, 0, -9), "oak_log").set((-4, 1, -9), "lantern").set((7, 0, -9), "oak_log").set((7, 1, -9), "lantern")
    w.set((8, 0, 4), "lightning_rod").set((8, 0, -2), "daylight_detector")
    # the city: towers with windows, lower ones near so the far ones show
    wins = ("ochre_froglight", "seaLantern", "pearlescent_froglight")
    walls = ("black_concrete", "gray_concrete", "blue_concrete", "cyan_terracotta", "deepslate_bricks")
    for bx, bz, high in ((-30, -26, 16), (-17, -30, 24), (-3, -40, 30), (12, -28, 20), (25, -34, 14), (-38, -6, 8), (32, -10, 12), (-28, 8, -4), (28, 12, 2), (-44, -40, 22), (38, -48, 26), (6, -58, 34), (-24, -54, 28)):
        half = int(r.integers(3, 6))
        wall = walls[int(r.integers(len(walls)))]
        w.fill((bx - half, -28, bz - half), (bx + half, high, bz + half), wall)
        light = wins[int(r.integers(len(wins)))]
        for y in range(-20, high - 1, 3):
            for u in range(-half + 1, half, 2):
                if r.random() < 0.55:
                    w.set((bx + u, y, bz + half), light)
                if r.random() < 0.35:
                    w.set((bx + half, y, bz + u), light).set((bx - half, y, bz + u), light)
        w.set((bx, high + 1, bz), "redstone_torch")
    p.blocks |= {"bench": (4, 0, -8), "tank": (-7, 2, -7)}
    p.spot("center", (0.5, 0.5))
    p.spot("edge", (0.5, -8.5), "north")
    p.spot("bench", (4.5, -6.5))
    p.spot("tank", (-4.0, -4.0), "northwest")
    p.look("wide", (1.5, 4.6, 14.0), (0.0, 3.0, -16), 66)
    p.look("skyline", (0.5, 2.6, 3.0), (-2.0, 5.0, -30), 68)
    p.look("edge", (5.5, 2.8, -1.0), (-1.0, 1.4, -12), 58)
    s = p.scene
    s.fog = (60, 180)
    s.light((0.5, 4.0, 2.0), "#C8D8FF", power=1.0, radius=14)
    s.light((-3.5, 2.0, -8.5), "#FFB060", power=1.1, radius=6)
    s.light((7.5, 2.0, -8.5), "#FFB060", power=1.1, radius=6)
    p.hum("ambient.weather.thunder", 40.0, 0.05)
