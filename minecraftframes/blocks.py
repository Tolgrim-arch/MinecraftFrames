"""Blocks: from a name such as "oak_stairs[facing=east]" to its shape, textures, light and sound.

The table of textures is the game's own (`blocks.json`). Java names work too: the ones that differ are in JAVA.
"""

from __future__ import annotations

import re
from functools import lru_cache

import numpy as np

from minecraftframes import assets
from minecraftframes.originals.blocks import OWN
from minecraftframes.originals.blocks import model as own_model
from minecraftframes.raster import BLEND, CUTOUT, FLAT, GLOW, TWOSIDED, WATER, Textures

# directions: down, up, north (-z), south (+z), west (-x), east (+x)
DOWN, UP, NORTH, SOUTH, WEST, EAST = range(6)
DIRS = ("down", "up", "north", "south", "west", "east")
STEP = np.array([(0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0)])

JAVA = {
    "grass_block": "grass", "dirt_path": "grass_path", "cobblestone_stairs": "stone_stairs", "stone_stairs": "normal_stone_stairs", "bricks": "brick_block",
    "stone_slab": "normal_stone_slab", "spawner": "mob_spawner", "sugar_cane": "reeds", "jack_o_lantern": "lit_pumpkin", "magma_block": "magma", "note_block": "noteblock",
    "sea_lantern": "seaLantern", "terracotta": "hardened_clay", "lily_pad": "waterlily", "cobweb": "web", "nether_bricks": "nether_brick", "red_nether_bricks": "red_nether_brick",
    "powered_rail": "golden_rail", "melon": "melon_block", "dead_bush": "deadbush", "slime_block": "slime", "oak_door": "wooden_door", "oak_trapdoor": "trapdoor",
    "oak_fence_gate": "fence_gate", "oak_button": "wooden_button", "oak_pressure_plate": "wooden_pressure_plate", "end_stone_bricks": "end_bricks",
    "nether_quartz_ore": "quartz_ore", "snow_block": "snow", "shulker_box": "undyed_shulker_box", "light_gray_glazed_terracotta": "silver_glazed_terracotta",
    "rooted_dirt": "dirt_with_roots", "nether_portal": "portal", "repeater": "unpowered_repeater", "comparator": "unpowered_comparator", "iron_chain": "chain", "stonecutter": "stonecutter_block",
}
WOODS = ("oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry", "pale_oak", "poplar", "bamboo", "crimson", "warped")
LIGHT = {"torch": 14, "soul_torch": 10, "copper_torch": 14, "redstone_torch": 7, "lantern": 15, "soul_lantern": 10, "copper_lantern": 15, "glowstone": 15, "seaLantern": 15, "lava": 15,
         "flowing_lava": 15, "fire": 15, "soul_fire": 10, "lit_pumpkin": 15, "shroomlight": 15, "ochre_froglight": 15, "verdant_froglight": 15, "pearlescent_froglight": 15, "campfire": 15,
         "soul_campfire": 10, "beacon": 15, "end_rod": 14, "magma": 5, "lit_furnace": 13, "lit_smoker": 13, "lit_blast_furnace": 13, "lit_redstone_lamp": 15, "crying_obsidian": 10,
         "portal": 11, "end_portal": 15, "enchanting_table": 7, "glow_lichen": 7, "amethyst_cluster": 5, "ender_chest": 7, "sculk_catalyst": 6, "mob_spawner": 5, "brewing_stand": 1}
FULLBRIGHT = {"lava", "flowing_lava", "fire", "soul_fire", "glowstone", "seaLantern", "lit_redstone_lamp", "shroomlight", "end_portal", "portal", "ochre_froglight", "verdant_froglight",
              "pearlescent_froglight", "glowingobsidian"}
PLANTS = {"short_grass", "fern", "dandelion", "golden_dandelion", "poppy", "blue_orchid", "allium", "azure_bluet", "red_tulip", "orange_tulip", "white_tulip", "pink_tulip", "oxeye_daisy", "cornflower",
          "lily_of_the_valley", "wither_rose", "torchflower", "red_mushroom", "brown_mushroom", "crimson_fungus", "warped_fungus", "crimson_roots", "warped_roots", "nether_sprouts", "deadbush",
          "reeds", "web", "sweet_berry_bush", "wheat", "carrots", "potatoes", "beetroot", "nether_wart", "amethyst_cluster", "large_amethyst_bud", "medium_amethyst_bud", "small_amethyst_bud",
          "seagrass", "kelp", "short_dry_grass", "tall_dry_grass", "firefly_bush", "bush", "closed_eyeblossom", "open_eyeblossom", "hanging_roots", "pale_hanging_moss", "cave_vines", "twisting_vines",
          "weeping_vines", "tallgrass", "red_flower", "yellow_flower", "pointed_dripstone", "bamboo_sapling", "mangrove_propagule", "red_shrub", "cactus_flower",
          "tube_coral", "brain_coral", "bubble_coral", "fire_coral", "horn_coral", "fire", "soul_fire", "spore_blossom"}
TALL = {"tall_grass": "double_plant_grass", "large_fern": "double_plant_fern", "sunflower": "double_plant_sunflower", "rose_bush": "double_plant_rose", "peony": "double_plant_paeonia",
        "lilac": "double_plant_syringa"}
CARPETS = {"moss_carpet", "pale_moss_carpet", "snow_layer", "carpet"}
GRASS_TINT = {"short_grass", "fern", "tall_grass", "large_fern", "tallgrass", "bush", "reeds"}
LEAF_FIXED = {"spruce_leaves": (0.38, 0.60, 0.38), "birch_leaves": (0.50, 0.65, 0.33)}
LEAF_PLAIN = {"cherry_leaves", "azalea_leaves", "azalea_leaves_flowered", "pale_oak_leaves", "orange_poplar_leaves", "red_poplar_leaves", "yellow_poplar_leaves"}
# grass and leaves (as the game shows them), water, by biome
BIOMES = {"plains": ("#91BD59", "#77AB2F", "#3F76E4"), "forest": ("#79C05A", "#59AE30", "#3F76E4"), "dark_forest": ("#507A32", "#59AE30", "#3F76E4"), "jungle": ("#59C93C", "#30BB0B", "#3F76E4"),
          "savanna": ("#BFB755", "#AEA42A", "#3F76E4"), "desert": ("#BFB755", "#AEA42A", "#32A598"), "taiga": ("#86B783", "#68A464", "#3D57D6"), "snowy": ("#80B497", "#60A17B", "#3938C9"),
          "swamp": ("#6A7039", "#6A7039", "#617B64"), "badlands": ("#90814D", "#9E814D", "#4E7F81"), "cherry": ("#B6DB61", "#B6DB61", "#5DB7EF"), "meadow": ("#83BB6D", "#63A948", "#0E4ECF"),
          "mushroom": ("#55C93F", "#2BBB0F", "#8A8997"), "ocean": ("#8EB971", "#71A74D", "#3F76E4"), "pale_garden": ("#778272", "#878D76", "#76889D")}


def linear(colour) -> tuple[float, float, float]:
    """A "#RRGGBB" or (r, g, b) in 0..1 as the game shows it, in linear light."""
    if isinstance(colour, str):
        c = colour.lstrip("#")
        if len(c) != 6 or re.search(r"[^0-9a-fA-F]", c):
            raise ValueError(f"a colour is written #RRGGBB, not {colour!r}")
        colour = tuple(int(c[i : i + 2], 16) / 255 for i in (0, 2, 4))
    return tuple(float(v) ** 2.2 for v in colour[:3])


@lru_cache(maxsize=4096)
def split(text: str) -> tuple[str, tuple[tuple[str, str], ...]]:
    """"oak_stairs[facing=east]" -> its game name and its states."""
    m = re.fullmatch(r"\s*(?:minecraft:)?([\w]+)\s*(?:\[(.*)\])?\s*", text)
    if not m:
        raise ValueError(f"a block is written name or name[state=value], not {text!r}")
    name, states = m[1], tuple(sorted(tuple(x.strip() for x in s.split("=", 1)) for s in (m[2] or "").split(",") if s.strip()))
    if any(len(s) != 2 for s in states):
        raise ValueError(f"the states of a block are written [state=value,...]: {text!r}")
    name = JAVA.get(name, name)
    if name.endswith("_wall_torch") or name == "wall_torch":
        name = name.replace("wall_", "")
    colour, _, kind = name.rpartition("_")
    if kind == "bed" and colour:                                               # red_bed, potted_poppy, water_cauldron: names of Java for a state
        name, states = "bed", tuple(sorted((*states, ("colour", colour))))
    elif name.startswith("potted_"):
        name, states = "flower_pot", tuple(sorted((*states, ("plant", split(name.removeprefix("potted_"))[0]))))
    elif name in ("water_cauldron", "lava_cauldron"):
        name, states = "cauldron", tuple(sorted({"level": "3", "liquid": colour, **dict(states)}.items()))
    if name not in ("air", "painting") and name not in OWN and name not in table():
        raise ValueError(assets.suggest(name, set(table()) | set(JAVA) | set(OWN), "block"))
    return name, states


@lru_cache(maxsize=1)
def table() -> dict:
    return {k: v for k, v in assets.data("blocks.json").items() if isinstance(v, dict) and "textures" in v}


def sound_of(name: str) -> str:
    """The family of sounds of a block: grass, stone, wood..."""
    n = split(name)[0]
    if n in OWN:
        return OWN[n].sound
    return table().get(n, {}).get("sound", "stone") if n != "air" else "stone"


@lru_cache(maxsize=4096)
def texture_path(key: str, variant: int = 0) -> str:
    tt = assets.data("textures/terrain_texture.json")["texture_data"]
    if key not in tt:
        return f"textures/blocks/{key}"
    t = tt[key]["textures"]
    t = t[variant % len(t)] if isinstance(t, list) else t
    if isinstance(t, dict) and "variations" in t:
        t = t["variations"][0]
    return t["path"] if isinstance(t, dict) else t


def _faces(name: str) -> list[str]:
    """The texture key of each direction."""
    if name == "painting":                                                     # it is not a block of the game, but it is hung like one
        return ["planks_oak"] * 6
    t = table()[name]["textures"]
    if isinstance(t, str):
        return [t] * 6
    side = t.get("side", next(iter(t.values())))
    return [t.get(d, side) for d in DIRS]


@lru_cache(maxsize=1)
def _flipbooks() -> dict:
    return {f["flipbook_texture"]: f for f in assets.data("textures/flipbook_textures.json")}


class Library:
    """The models of the blocks of a video, built when they are first used."""

    def __init__(self, textures: Textures, biome: str = "plains") -> None:
        if biome not in BIOMES:
            raise ValueError(f"no biome {biome!r}: use {', '.join(BIOMES)}")
        self.tx, self.biome = textures, biome
        self.grass, self.leaf, self.water = BIOMES[biome]
        self.ids: dict[str, int] = {"air": 0}
        self.names = ["air"]
        self.solid, self.opacity, self.light = [False], [0], [0]
        self.models: list[list] = [[]]
        self._arrays = None

    def tex(self, key: str, variant: int = 0) -> int:
        p = texture_path(key, variant)
        k = (p, self.grass) if p.endswith("grass_side") else p
        if k in self.tx.names:
            return self.tx.names[k]
        im = assets.image(p)
        if p.endswith("blocks/grass_side"):                                   # the opaque part takes the colour of the grass, the rest is bare earth
            im = im.copy()
            on = im[..., 3] > 0
            g = np.array([int(self.grass[i : i + 2], 16) / 255 for i in (1, 3, 5)])
            im[on, :3] = (im[on, :3] * g).astype(np.uint8)
            im[..., 3] = 255
        if im.shape[0] > im.shape[1]:
            f = _flipbooks().get(p, {})
            fr = f.get("frames")
            return self.tx.add_strip(k, im, f.get("ticks_per_frame", 1), fr if isinstance(fr, list) else None)
        return self.tx.add(k, im)

    def id(self, text: str) -> int:
        if text in self.ids:
            return self.ids[text]
        name, states = split(text)
        key = name + (f"[{','.join('='.join(s) for s in states)}]" if states else "")
        if key not in self.ids:
            make = _model
            if self.tx.style:
                from minecraftframes.tempera import block as make
            quads, solid, opacity = make(self, name, dict(states)) if name != "air" else ([], False, 0)
            self.ids[key] = len(self.names) if name != "air" else 0
            if name != "air":
                self.names.append(key)
                self.models.append(quads)
                self.solid.append(solid)
                self.opacity.append(opacity)
                self.light.append(_glow(name, dict(states)))
                self._arrays = None
        self.ids[text] = self.ids[key]
        return self.ids[key]

    def arrays(self):
        """The models as numbers, for the mesher: where each one starts, corners, texels, tint, texture, flags, face against which it hides."""
        if self._arrays is None:
            start, flat = [0], []
            for m in self.models:
                flat += m
                start.append(len(flat))
            n = max(len(flat), 1)
            p, uv, tint, meta = np.zeros((n, 4, 3), np.float32), np.zeros((n, 4, 2), np.float32), np.ones((n, 4), np.float32), np.zeros((n, 4), np.int64)
            for i, (a, b, c, d) in enumerate(flat):
                p[i], uv[i], tint[i], meta[i] = a, b, c, d
            self._arrays = (np.array(start), p, uv, tint, meta, np.array(self.solid), np.array(self.opacity, np.int64), np.array(self.light, np.int64))
        return self._arrays


def _glow(name: str, st: dict) -> int:
    """The light it gives, 0..15."""
    if name == "candle" or name.endswith("_candle"):
        return 3 * int(st.get("candles", 1)) if st.get("lit") == "true" else 0
    if name == "cauldron":
        return 15 if st.get("liquid") == "lava" and st.get("level", "0") != "0" else 0
    return OWN[name].light if name in OWN else LIGHT.get(name, 0)


# ----------------------------------------------------------------------------- shapes
def box(x0, y0, z0, x1, y1, z1, tex, *, tint=(1, 1, 1, 1), flag=0, uv=None, skip=(), cull=True) -> list:
    """A box in sixteenths of a block. tex: one number, or six by direction. uv: {direction: (u0, v0, u1, v1)}; without it, the texture stays where the block has it."""
    a, b, c, d, e, f = x0 / 16, y0 / 16, z0 / 16, x1 / 16, y1 / 16, z1 / 16
    corners = {DOWN: ((a, b, c), (d, b, c), (d, b, f), (a, b, f)), UP: ((a, e, f), (d, e, f), (d, e, c), (a, e, c)), NORTH: ((d, b, c), (a, b, c), (a, e, c), (d, e, c)),
               SOUTH: ((a, b, f), (d, b, f), (d, e, f), (a, e, f)), WEST: ((a, b, c), (a, b, f), (a, e, f), (a, e, c)), EAST: ((d, b, f), (d, b, c), (d, e, c), (d, e, f))}
    auto = {DOWN: (x0, z0, x1, z1), UP: (x0, z0, x1, z1), NORTH: (16 - x1, 16 - y1, 16 - x0, 16 - y0), SOUTH: (x0, 16 - y1, x1, 16 - y0), WEST: (z0, 16 - y1, z1, 16 - y0),
            EAST: (16 - z1, 16 - y1, 16 - z0, 16 - y0)}
    edge = {DOWN: y0 <= 0, UP: y1 >= 16, NORTH: z0 <= 0, SOUTH: z1 >= 16, WEST: x0 <= 0, EAST: x1 >= 16}
    out = []
    for k in range(6):
        if k in skip:
            continue
        u0, v0, u1, v1 = (uv or {}).get(k, auto[k])
        t = ((u0, v0), (u1, v0), (u1, v1), (u0, v1)) if k == DOWN else ((u0, v1), (u1, v1), (u1, v0), (u0, v0))
        out.append((corners[k], t, tint, (tex if isinstance(tex, int) else tex[k], flag, k if cull and edge[k] else -1, k)))
    return out


def turn(quads: list, quarter: int) -> list:
    """Turn a model around the vertical, by quarters: 0 north, 1 east, 2 south, 3 west for a model that faces north."""
    ring = [NORTH, EAST, SOUTH, WEST]
    out = []
    for p, uv, tint, (t, f, cull, face) in quads:
        q = [tuple(v) for v in p]
        for _ in range(quarter % 4):
            q = [(1 - z, y, x) for x, y, z in q]
        go = lambda d: ring[(ring.index(d) + quarter) % 4] if d in ring else d
        out.append((tuple(q), uv, tint, (t, f, go(cull), go(face))))
    return out


def flip(quads: list) -> list:
    """Upside down."""
    return [(tuple((x, 1 - y, z) for x, y, z in reversed(p)), tuple(reversed(uv)), tint, (t, f, {UP: DOWN, DOWN: UP}.get(c, c), {UP: DOWN, DOWN: UP}.get(k, k))) for p, uv, tint, (t, f, c, k) in quads]


def cross(tex: int, tint=(1, 1, 1, 1), flag=0, height=1.0, wide=0.9) -> list:
    a, b = 0.5 - wide / 2, 0.5 + wide / 2
    f = CUTOUT | TWOSIDED | FLAT | flag
    uv = ((0, 16), (16, 16), (16, 0), (0, 0))
    return [(((a, 0, a), (b, 0, b), (b, height, b), (a, height, a)), uv, tint, (tex, f, -1, UP)), (((a, 0, b), (b, 0, a), (b, height, a), (a, height, b)), uv, tint, (tex, f, -1, UP))]


FACING = {"north": 0, "east": 1, "south": 2, "west": 3}
LINKED = ("_fence", "_wall", "glass_pane", "iron_bars", "copper_bars")


def linked(name: str) -> bool:
    return name == "iron_bars" or name.endswith(("_fence", "_wall", "glass_pane", "copper_bars"))


def _wood_texture(name: str, end: str) -> str:
    wood = name.removesuffix(end)
    return {"dark_oak": "planks_big_oak", "crimson": "crimson_planks", "warped": "warped_planks"}.get(wood, f"planks_{wood}")


def _model(lib: Library, name: str, st: dict) -> tuple[list, bool, int]:
    """(quads, is it a full opaque cube, how much light it takes)."""
    if name in OWN:
        return own_model(lib, name, st)
    keys = _faces(name)
    glow = GLOW if name in FULLBRIGHT else 0
    grass, leaf = (*linear(lib.grass), 1), (*linear(lib.leaf), 1)
    face = st.get("facing", "south")
    if face not in FACING and face not in ("up", "down"):
        raise ValueError(f"facing={face}: use north, east, south, west, up or down")
    q = FACING.get(face, 0)
    T = lambda key, v=0: lib.tex(key, v)
    from minecraftframes import furniture

    if name in furniture.NAMES or name.endswith("_candle"):
        return furniture.shape(lib, name, st, keys), False, 0
    if name in ("water", "flowing_water"):
        t = T("still_water_grey")
        level = 14.2 if st.get("top", "yes") == "yes" else 16
        return box(0, 0, 0, 16, level, 16, t, tint=(*linear(lib.water), 0.72), flag=BLEND | WATER | TWOSIDED), False, 1
    if name in ("lava", "flowing_lava"):
        return box(0, 0, 0, 16, 14.2 if st.get("top", "yes") == "yes" else 16, 16, T("still_lava"), flag=GLOW), False, 4
    if name == "grass":
        return box(0, 0, 0, 16, 16, 16, [T("grass_bottom"), T("grass_top"), *[T("grass_side")] * 4])[0:1] + [
            (*x[:2], grass if x[3][3] == UP else x[2], x[3]) for x in box(0, 0, 0, 16, 16, 16, [T("grass_bottom"), T("grass_top"), *[T("grass_side")] * 4], skip=(DOWN,))], True, 15
    if name.endswith("_leaves") or name in ("leaves", "leaves2", "azalea_leaves_flowered"):
        tint = (1, 1, 1, 1) if name in LEAF_PLAIN else (*linear(LEAF_FIXED[name]), 1) if name in LEAF_FIXED else leaf
        return box(0, 0, 0, 16, 16, 16, T(keys[2]), tint=tint, flag=CUTOUT | TWOSIDED, cull=False), False, 1
    if name in TALL:
        half = "top" if st.get("half") in ("upper", "top") else "bottom"
        tint = grass if name in GRASS_TINT else (1, 1, 1, 1)
        out = cross(T(f"textures/blocks/{TALL[name]}_{half}".split("/")[-1]), tint)
        if name == "sunflower" and half == "top":
            out += box(2, 5, 8, 14, 15, 9, lib.tx.add("sunflower", assets.image("textures/blocks/double_plant_sunflower_front")), flag=CUTOUT, uv={k: (0, 0, 16, 16) for k in range(6)}, skip=(0, 1, 4, 5))
        return out, False, 0
    if name in PLANTS or name.endswith(("_sapling", "_coral")):
        key = keys[2]
        age = {"wheat": 7, "carrots": 3, "potatoes": 3, "beetroot": 3, "nether_wart": 2, "sweet_berry_bush": 3}.get(name, 0)
        tint = grass if name in GRASS_TINT and name != "reeds" else (1, 1, 1, 1)
        key = {"short_grass": "short_grass", "seagrass": "seagrass_short", "kelp": "kelp_top" if st.get("top") == "true" else "kelp_a"}.get(name, key)
        if name in ("fire", "soul_fire"):
            return cross(T(key), flag=GLOW, wide=1.0, height=1.2), False, 0
        return cross(T(key, int(st.get("age", age))), tint), False, 0
    if name in ("torch", "soul_torch", "redstone_torch", "copper_torch", "unlit_redstone_torch"):
        t = T(keys[2])
        out = box(7, 0, 7, 9, 10, 9, t, uv={UP: (7, 6, 9, 8), DOWN: (7, 13, 9, 15), **{k: (7, 6, 9, 16) for k in (2, 3, 4, 5)}}, cull=False)
        head = box(7, 8, 7, 9, 10, 9, t, uv={UP: (7, 6, 9, 8), **{k: (7, 6, 9, 8) for k in (2, 3, 4, 5)}}, skip=(DOWN,), flag=GLOW, cull=False)
        out = out + ([(tuple((x + (x - 0.5) * 0.02, y + 0.001, z + (z - 0.5) * 0.02) for x, y, z in p), *r) for p, *r in head] if name != "unlit_redstone_torch" else [])
        if "facing" in st and q is not None and face in FACING:                # on a wall: it leans away from it
            out = turn([(tuple((x, y * 0.94 + 0.2, z + 0.42 - y * 0.42) for x, y, z in p), *r) for p, *r in out], q)
        return out, False, 0
    if name.endswith("lantern") and name != "seaLantern":
        t = T(keys[2])
        up = 1 if st.get("hanging") == "true" else 0
        side = {k: (0, 2, 6, 9) for k in (2, 3, 4, 5)}
        cap = {k: (1, 0, 5, 2) for k in (2, 3, 4, 5)}
        out = box(5, up, 5, 11, 7 + up, 11, t, uv={**side, UP: (0, 9, 6, 15), DOWN: (0, 9, 6, 15)}, flag=CUTOUT | GLOW, cull=False)
        return out + box(6, 7 + up, 6, 10, 9 + up, 10, t, uv={**cap, UP: (1, 10, 5, 14)}, skip=(DOWN,), flag=CUTOUT, cull=False) + (
            box(7.2, 10, 8, 8.8, 16, 8, t, uv={k: (11, 6, 14, 12) for k in (2, 3)}, skip=(0, 1, 4, 5), flag=CUTOUT | TWOSIDED, cull=False) if up else []), False, 0
    if name.endswith("_stairs"):
        t = [T(k) for k in keys]
        out = turn(box(0, 0, 0, 16, 8, 16, t) + box(0, 8, 0, 16, 16, 8, t, skip=(DOWN,)), q)       # facing: where it climbs to
        return (flip(out) if st.get("half") == "top" else out), False, 0
    if name.endswith("_slab") and "double" not in name:
        t = [T(k) for k in keys]
        kind = st.get("type", st.get("half", "bottom"))
        return (box(0, 0, 0, 16, 16, 16, t), True, 15) if kind == "double" else (box(0, 8, 0, 16, 16, 16, t) if kind == "top" else box(0, 0, 0, 16, 8, 16, t), False, 0)
    if name.endswith(("_fence", "_wall")):
        wall = name.endswith("_wall")
        t = T(keys[2])
        links = st.get("links", "")
        w, h = (4, 16) if wall else (6, 16)
        straight = wall and links in ("ns", "we")
        out = [] if straight else box(w, 0, w, 16 - w, h, 16 - w, t)
        for d, (a, b) in {"n": (0, 0), "s": (2, 0), "w": (3, 0), "e": (1, 0)}.items():
            if d in links:
                arm = box(5, 0, 0, 11, 14 if not straight else 13, 8, t) if wall else box(7, 6, 0, 9, 9, 6, t) + box(7, 12, 0, 9, 15, 6, t)
                out += turn(arm, a)
        return out, False, 0
    if name.endswith("_fence_gate") or name == "fence_gate":
        t = T(keys[2])
        out = box(0, 5, 7, 2, 16, 9, t) + box(14, 5, 7, 16, 16, 9, t)
        bars = [(2, 6), (2, 12)]
        if st.get("open") == "true":
            for y in (6, 12):
                out += box(0, y, 0, 2, y + 3, 7, t) + box(14, y, 0, 16, y + 3, 7, t)
        else:
            out += [x for a, y in bars for x in box(a, y, 7, 14, y + 3, 9, t)] + box(6, 9, 7, 10, 12, 9, t)
        return turn(out, q), False, 0
    if name.endswith(("glass_pane", "bars")):
        t = T(keys[2])
        links = st.get("links", "") or "nswe"
        f = BLEND | TWOSIDED if "stained" in name else CUTOUT | TWOSIDED
        out = box(7, 0, 7, 9, 16, 9, t, flag=f) if links == "-" else []
        for d, a in {"n": 0, "e": 1, "s": 2, "w": 3}.items():
            if d in links:
                out += turn(box(7, 0, 0, 9, 16, 8, t, flag=f, skip=(SOUTH,)), a)
        return out, False, 0
    if name.endswith("_trapdoor") or name == "trapdoor":
        t = T(keys[2])
        if st.get("open") == "true":
            return turn(box(0, 0, 13, 16, 16, 16, t, flag=CUTOUT), q), False, 0
        return (box(0, 13, 0, 16, 16, 16, t, flag=CUTOUT) if st.get("half") == "top" else box(0, 0, 0, 16, 3, 16, t, flag=CUTOUT)), False, 0
    if name.endswith("_door"):
        wood = name.removesuffix("_door").replace("wooden", "oak")
        top = st.get("half") in ("upper", "top")
        idx = {"oak": 0, "spruce": 1, "birch": 2, "jungle": 3, "acacia": 4, "dark_oak": 5, "iron": 6}.get(wood)
        t = T("door_upper" if top else "door_lower", idx) if idx is not None else T(keys[2] if top else keys[0])
        side = {NORTH: (16, 0, 0, 16), SOUTH: (0, 0, 16, 16), WEST: (0, 0, 3, 16), EAST: (0, 0, 3, 16)}
        out = box(0, 0, 13, 16, 16, 16, t, uv=side, flag=CUTOUT)
        return turn(out, q + (1 if st.get("open") == "true" else 0)), False, 0
    if name in CARPETS or name.endswith("_carpet"):
        layers = int(st.get("layers", 1))
        h = 2 * layers if name == "snow_layer" else 1
        return box(0, 0, 0, 16, h, 16, T(keys[2])), h >= 16, 0
    if name.endswith("_pressure_plate"):
        return box(1, 0, 1, 15, 0.6 if st.get("pressed") == "true" else 1, 15, T(keys[2])), False, 0
    if name.endswith("_button"):
        return turn(box(5, 6, 14, 11, 10, 16, T(keys[2])), q), False, 0
    if name in ("rail", "golden_rail", "detector_rail", "activator_rail"):
        up = ((0, 0.06, 1), (1, 0.06, 1), (1, 0.06, 0), (0, 0.06, 0))
        return turn([(up, ((0, 16), (16, 16), (16, 0), (0, 0)), (1, 1, 1, 1), (T(keys[2]), CUTOUT | TWOSIDED, -1, UP))], q if "facing" in st else 0), False, 0
    if name in ("redstone_wire", "waterlily", "pink_petals", "wildflowers", "leaf_litter", "tripWire", "frog_spawn"):
        tint = (*linear("#ff2010" if st.get("powered", "true") == "true" else "#4c0000"), 1) if name == "redstone_wire" else (*linear("#208030"), 1) if name == "waterlily" else (1, 1, 1, 1)
        key = "redstone_dust_line" if name == "redstone_wire" and "facing" in st else "redstone_dust_cross" if name == "redstone_wire" else keys[2]
        up = ((0, 0.03, 1), (1, 0.03, 1), (1, 0.03, 0), (0, 0.03, 0))
        lit = GLOW if name == "redstone_wire" and st.get("powered", "true") == "true" else 0
        return turn([(up, ((0, 16), (16, 16), (16, 0), (0, 0)), tint, (T(key), CUTOUT | TWOSIDED | lit, -1, UP))], (q + 1) if "facing" in st else 0), False, 0
    if name in ("ladder", "vine", "glow_lichen", "sculk_vein", "resin_clump"):
        wall = ((0, 0, 0.95), (1, 0, 0.95), (1, 1, 0.95), (0, 1, 0.95))
        tint = leaf if name == "vine" else (1, 1, 1, 1)
        return turn([(wall, ((16, 16), (0, 16), (0, 0), (16, 0)), tint, (T(keys[2]), CUTOUT | TWOSIDED, -1, UP))], q), False, 0
    if name in ("chest", "trapped_chest", "ender_chest") or name.endswith("copper_chest"):
        kind = {"chest": "normal", "trapped_chest": "trapped", "ender_chest": "ender"}.get(name, "copper_default")
        return chest(lib, kind, q, 1.0 if st.get("open") == "true" else float(st.get("lid", 0))), False, 0
    if name == "cactus":
        t = [T(k) for k in keys]
        f = CUTOUT
        a = box(0, 0, 1, 16, 16, 15, t, flag=f, skip=(0, 1, 4, 5), cull=False) + box(1, 0, 0, 15, 16, 16, t, flag=f, skip=(0, 1, 2, 3), cull=False)
        return a + box(0, 0, 0, 16, 16, 16, t, flag=f, skip=(2, 3, 4, 5)), False, 0
    if name in ("grass_path", "farmland"):
        return box(0, 0, 0, 16, 15, 16, [T(k) for k in keys]), False, 15
    if name in ("campfire", "soul_campfire"):
        log = T("campfire_log") if "campfire_log" in assets.data("textures/terrain_texture.json")["texture_data"] else T("oak_log_side")
        side = {k: (0, 0, 16, 4) for k in range(6)}
        out = [x for a in ((1, 0, 0, 5, 4, 16), (11, 0, 0, 15, 4, 16)) for x in box(*a, log, cull=False, uv={**side, UP: (0, 0, 16, 4), NORTH: (0, 4, 4, 8), SOUTH: (0, 4, 4, 8)})]
        out += [x for a in ((0, 3, 11, 16, 7, 15), (0, 3, 1, 16, 7, 5)) for x in box(*a, log, cull=False, uv={**side, WEST: (0, 4, 4, 8), EAST: (0, 4, 4, 8)})]
        fire = lib.tx.names.get("campfire") or lib.tx.add_strip("campfire", assets.image(f"textures/blocks/{name}"), 2)
        return out + cross(fire, flag=GLOW, wide=1.0, height=1.05), False, 0
    if name == "end_rod":
        t = T(keys[2])
        return box(6, 0, 6, 10, 1, 10, t, uv={k: (2, 2, 6, 6) for k in range(6)}) + box(7, 1, 7, 9, 16, 9, t, uv={**{k: (0, 0, 2, 15) for k in (2, 3, 4, 5)}, UP: (2, 0, 4, 2)}, flag=GLOW), False, 0
    if name == "lightning_rod":
        t = T(keys[2])
        return cross(t, wide=0.2 * 1.4), False, 0
    if name == "end_portal_frame":
        return box(0, 0, 0, 16, 13, 16, [T(k) for k in keys]), False, 0
    if name in ("portal", "end_portal"):
        t = T(keys[2])
        if name == "end_portal":
            return box(0, 11, 0, 16, 12, 16, t, flag=GLOW, tint=(0.02, 0.05, 0.06, 1), cull=False), False, 0
        return turn(box(0, 0, 6, 16, 16, 10, t, flag=BLEND | GLOW | TWOSIDED, skip=(0, 1, 4, 5)), q), False, 0
    if name == "cake":
        return box(1, 0, 1, 15, 8, 15, [T(k) for k in keys]), False, 0
    if name.endswith("anvil"):
        t = [T(k) for k in keys]
        top = [t[0]] * 6
        return turn(box(2, 0, 2, 14, 4, 14, top) + box(4, 4, 3, 12, 5, 13, top) + box(6, 5, 4, 10, 10, 12, top) + box(3, 10, 0, 13, 16, 16, t), q), False, 0
    if name.endswith("_shulker_box") or name == "undyed_shulker_box":
        return box(0, 0, 0, 16, 16, 16, [T(k) for k in keys]), False, 0
    if name in ("glass", "tinted_glass", "slime", "honey_block", "ice", "frosted_ice", "beacon", "mob_spawner", "trial_spawner", "vault", "copper_grate") or name.endswith(("stained_glass", "copper_grate")):
        blend = name in ("slime", "honey_block", "ice", "frosted_ice", "tinted_glass") or name.endswith("stained_glass")
        if name == "beacon":
            return box(0, 0, 0, 16, 16, 16, T("glass"), flag=CUTOUT) + box(3, 3, 3, 13, 13, 13, T("beacon_core"), flag=GLOW, uv={k: (3, 3, 13, 13) for k in range(6)}) + box(
                2, 0.2, 2, 14, 3, 14, T("obsidian")), False, 0
        return box(0, 0, 0, 16, 16, 16, [T(k) for k in keys], flag=(BLEND if blend else CUTOUT) | TWOSIDED), False, 0
    if name in ("carved_pumpkin", "lit_pumpkin", "furnace", "lit_furnace", "smoker", "lit_smoker", "blast_furnace", "lit_blast_furnace", "dispenser", "dropper", "loom", "beehive", "bee_nest",
                "observer", "barrel", "piston", "sticky_piston", "lectern", "chiseled_bookshelf", "crafter") or name.endswith("_glazed_terracotta"):
        t = [T(k) for k in keys]
        front = {"carved_pumpkin": "pumpkin_face", "lit_pumpkin": "pumpkin_face", "furnace": "furnace_front_off", "lit_furnace": "furnace_front_on"}.get(name)
        side = {"carved_pumpkin": "pumpkin_side", "lit_pumpkin": "pumpkin_side", "furnace": "furnace_side", "lit_furnace": "furnace_side"}.get(name)
        if front:
            t = [t[0], t[1], T(side), lib.tx.add(("blocks", name), assets.image("textures/blocks/pumpkin_face_on")) if name == "lit_pumpkin" else T(front), T(side), T(side)]
        out = box(0, 0, 0, 16, 16, 16, t)
        if name in ("lit_pumpkin", "lit_furnace"):
            out = [(p, uv, tint, (x, GLOW if k == SOUTH else 0, c, k)) for p, uv, tint, (x, _, c, k) in out]
        return turn(out, q + 2) if front or name.startswith(("lit_", "smoker", "blast", "loom", "bee")) else (turn(out, q) if "facing" in st else out), True, 15
    if name.endswith(("_log", "_stem", "_wood", "_hyphae")) or name in ("hay_block", "bone_block", "basalt", "polished_basalt", "quartz_pillar", "purpur_pillar", "deepslate"):
        t = [T(k) for k in keys]
        axis = st.get("axis", "y")
        if axis != "y":
            side, end = t[2], t[1]
            lay = {k: (0, 0, 16, 16) for k in range(6)}
            out = box(0, 0, 0, 16, 16, 16, [side, side, end, end, side, side], uv=lay)
            out = [(p, tuple((v, u) for u, v in uv) if k in (WEST, EAST) else uv, tint, (x, f, c, k)) for p, uv, tint, (x, f, c, k) in out]
            return turn(out, 1 if axis == "x" else 0), True, 15
        return box(0, 0, 0, 16, 16, 16, t), True, 15
    t = [T(k) for k in keys]
    return box(0, 0, 0, 16, 16, 16, t, flag=glow), True, 15


def chest(lib: Library, kind: str, quarter: int, lid: float) -> list:
    """The chest with its own texture (64x64) and a lid that opens (0 shut, 1 open)."""
    import math

    t = lib.tx.add(("chest", kind), assets.image(f"textures/entity/chest/{kind}"))

    def part(x, y, z, w, h, d, u, v):                                          # laid out as the models of the game: the texture is unfolded around the box
        uv = {EAST: (u, v + d, u + d, v + d + h), SOUTH: (u + d, v + d, u + d + w, v + d + h), WEST: (u + d + w, v + d, u + 2 * d + w, v + d + h),
              NORTH: (u + 2 * d + w, v + d, u + 2 * d + 2 * w, v + d + h), UP: (u + d, v, u + d + w, v + d), DOWN: (u + d + w, v, u + d + 2 * w, v + d)}
        return box(x, y, z, x + w, y + h, z + d, t, uv=uv, cull=False)

    base = part(1, 0, 1, 14, 10, 14, 0, 19)
    top = part(1, 9, 1, 14, 5, 14, 0, 0) + part(7, 7, 15, 2, 4, 1, 0, 0)
    a = -math.radians(85) * lid
    c, s = math.cos(a), math.sin(a)
    hy, hz = 9 / 16, 1 / 16
    top = [(tuple((x, hy + (y - hy) * c - (z - hz) * s, hz + (y - hy) * s + (z - hz) * c) for x, y, z in p), *r) for p, *r in top]
    return turn(base + top, quarter + 2)
