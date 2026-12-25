"""Mobs, players and other entities: their models, textures and animations, read from the game's own files."""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from minecraftframes import assets, boats, dragon, molang
from minecraftframes.raster import BLEND, CUTOUT, GLOW, TWOSIDED, Quads, Textures

JAVA = {"steve": "player", "alex": "player", "villager": "villager_v2", "zombie_villager": "zombie_villager_v2", "zombified_piglin": "zombie_pigman", "evoker": "evocation_illager",
        "end_crystal": "ender_crystal", "tropical_fish": "tropicalfish", "dragon": "ender_dragon", "ender_dragon": "ender_dragon", "golem": "iron_golem"}
# the opacity of these textures is not transparency: it says what shines, or what takes the colour of the dye
SOLID = {"sheep", "drowned", "spider", "cave_spider", "enderman", "phantom", "ender_dragon", "magma_cube", "blaze", "wolf", "cat", "llama", "vex", "allay", "ghast", "glow_squid", "strider"}
EYES = {"spider", "cave_spider", "enderman", "phantom", "ender_dragon"}
BRIGHT = {"blaze", "magma_cube", "vex", "glow_squid", "allay", "ender_crystal", "xp_orb", "fireball", "small_fireball", "dragon_fireball"}
SCALE = {"player": 0.9375, "donkey": 0.87, "mule": 0.92, "xp_orb": 0.3, "small_fireball": 0.75, "fireball": 2.0, "dragon_fireball": 2.0, "wither_skeleton": 1.2, "cave_spider": 0.7, "husk": 1.0625, "elder_guardian": 2.35, "slime": 2.0, "magma_cube": 2.0, "wither": 2.0, "polar_bear": 1.2,
         "villager_v2": 0.9375, "zombie_villager_v2": 0.9375, "wandering_trader": 0.9375, "witch": 0.9375, "evocation_illager": 0.9375, "vindicator": 0.9375, "pillager": 0.9375, "ravager": 1.0}
FLOATING = {"squid", "glow_squid", "guardian", "elder_guardian", "ghast", "happy_ghast", "egg", "ender_pearl", "eye_of_ender_signal", "snowball", "ice_ball", "xp_bottle", "splash_potion", "lingering_potion",
            "fireball", "small_fireball", "dragon_fireball", "fireworks_rocket", "shulker_bullet", "evocation_fang", "tropicalfish", "fishing_hook"}      # part of them is under their feet: they are raised, so that their lowest point is where one puts them
CARRIES = {"chest_minecart": "chest", "hopper_minecart": "hopper", "tnt_minecart": "tnt", "command_block_minecart": "command_block"}
FLYERS = {"bat", "bee", "allay", "vex", "phantom", "ghast", "happy_ghast", "blaze", "parrot", "wither", "ender_dragon", "breeze"}
SWIMMERS = {"cod", "salmon", "tropicalfish", "pufferfish", "squid", "glow_squid", "dolphin", "guardian", "elder_guardian", "axolotl", "tadpole", "nautilus", "turtle"}
UPRIGHT = {"polar_bear", "cat", "ocelot"}         # their body is drawn standing in the file, and the game lays it down
BOATS = {"boat", "chest_boat"}
VEHICLES = BOATS | {"minecart", "chest_minecart", "hopper_minecart", "tnt_minecart", "command_block_minecart"}
CLOTHES = {"plains": "plains", "forest": "plains", "dark_forest": "plains", "meadow": "plains", "cherry": "plains", "mushroom": "plains", "ocean": "plains", "pale_garden": "plains", "desert": "desert",
           "badlands": "desert", "jungle": "jungle", "savanna": "savanna", "snowy": "snow", "snow": "snow", "swamp": "swamp", "taiga": "taiga"}      # what the villagers of each biome wear
WORKS = {"nitwit", "unskilled", "armorer", "butcher", "cartographer", "cleric", "farmer", "fisherman", "fletcher", "leatherworker", "librarian", "shepherd", "stonemason", "tool_smith", "weapon_smith"}
LEVELS = ("stone", "iron", "gold", "emerald", "diamond")
DEFAULTS = {"boat": "oak", "chest_boat": "oak", "ocelot": "wild", "axolotl": "lucy", "elder_guardian": "elder", "happy_ghast": "happy_ghast", "parrot": "red_blue", "cat": "tabby"}      # the first texture of these is not what one expects
VILLAGERS = {"villager_v2", "zombie_villager_v2"}


@lru_cache(maxsize=1)
def catalogue() -> dict[str, dict]:
    """identifier -> its description, in the newest version of each."""
    best: dict[str, tuple] = {}
    for f in sorted(assets.path("entity").glob("*.json")):
        d = assets.parse(f.read_text(encoding="utf-8-sig"))["minecraft:client_entity"]["description"]
        name = d["identifier"].split(":")[1]
        rank = tuple(int(x) for x in str(d.get("min_engine_version", "0")).split("."))
        if d.get("geometry") and (name not in best or rank >= best[name][0]):
            best[name] = (rank, d)
    return {k: v[1] for k, v in sorted(best.items())}


def variants(name: str) -> list[str]:
    """The looks that `variant=` accepts."""
    d = catalogue()[resolve(name)]
    if name in VILLAGERS or resolve(name) in VILLAGERS:
        return []
    layers = {"default", "baby", "saddle", "armor", "beam", "outer", "outer_small", "bioluminescent_layer", "spots_1", "spots_2", "tendrils", "heart", "ghost", "overlay", "ropes", "eyes", "breeze_eyes", "breeze_wind", "flower",
              "cape", "exploding", "armor_white", "armor_blue", "cracked_none", "elder"}
    out = [k.removeprefix("base_") for k in {**d["textures"], **d["geometry"]} if k not in layers and "Pattern" not in k
           and not k.startswith(("baby_", "breeze_wind", "eyes_", "armor_", "decor_", "markings_"))
           and (k not in d["textures"] or any(assets.path(d["textures"][k] + x).is_file() for x in (".png", ".tga")))]        # some are named and do not come
    return out + {"creeper": ["charged"], "creaking": ["active"], "snow_golem": ["sheared"], "wither": ["armor"]}.get(d["identifier"].split(":")[1], [])


def options(name: str) -> str:
    """What else `scene.mob` accepts for it, in one line for each."""
    n = resolve(name)
    d = catalogue()[n]
    tx, out = d["textures"], []
    pick = lambda start: ", ".join(k[len(start) :] for k in tx if k.startswith(start) and not k.endswith("_none"))
    if n in VILLAGERS:
        out += [f"biome: {', '.join(dict.fromkeys(CLOTHES.values()))}", f"profession: none, {', '.join(sorted(k.replace('_smith', 'smith') for k in tx if k in WORKS))}"]
        out += [f"level: 1 to 5 ({', '.join(LEVELS)})"] if n == "villager_v2" else []
    if names := variants(n):
        out.append(f"variant: {', '.join(names)}")
    if "markings_white" in tx:
        out.append(f"markings: {pick('markings_')}")
    if n == "tropicalfish":
        out.append('markings: 1 to 6, dye: (body, pattern), such as ("orange", "white")')
    if armor := pick("armor_") if n != "wither" else "":
        out.append(f"armor: {armor}")
    elif decor := pick("decor_"):
        out.append(f"armor: {decor}")
    if "saddle" in tx or n.endswith("horse") or n in ("donkey", "mule"):
        out.append("saddle: True")
    if n == "sheep":
        out.append(f"dye: {', '.join(DYES)}, or #RRGGBB")
    from minecraftframes import armor as gear  # it is written over the models of this module

    if n in gear.WEARERS:
        out.append(gear.describe())
    if "baby" in d["geometry"] or n == "happy_ghast":
        out.append("baby: True")
    return "\n".join(out)


def resolve(name: str) -> str:
    n = JAVA.get(name, name)
    if n not in catalogue():
        raise ValueError(assets.suggest(name, set(catalogue()) | set(JAVA), "mob"))
    return n


@lru_cache(maxsize=1)
def _geometries() -> dict[str, tuple]:
    """geometry -> (its parent, texture size, bones), of both formats."""
    out = {}
    files = [assets.path("models", "mobs.json"), *sorted(assets.path("models", "entity").glob("*.json"))]
    for f in files:
        doc = assets.parse(f.read_text(encoding="utf-8-sig"))
        for g in doc.get("minecraft:geometry", []):
            d = g["description"]
            out[d["identifier"]] = (None, (d.get("texture_width", 64), d.get("texture_height", 64)), g.get("bones", []))
        for k, g in doc.items():
            if k.startswith("geometry."):
                name, _, parent = k.partition(":")
                out[name] = (parent or None, (g.get("texturewidth", 64), g.get("textureheight", 32 if "textureheight" not in g else 64)), g.get("bones", []))
    return out


@lru_cache(maxsize=1)
def _animations() -> dict:
    out = {}
    for f in sorted(assets.path("animations").glob("*.json")):
        out.update(assets.parse(f.read_text(encoding="utf-8-sig")).get("animations", {}))
    return out


@lru_cache(maxsize=1)
def _controllers() -> dict:
    out = {}
    for f in sorted(assets.path("animation_controllers").glob("*.json")):
        out.update(assets.parse(f.read_text(encoding="utf-8-sig")).get("animation_controllers", {}))
    return out


@lru_cache(maxsize=1)
def _renders() -> dict:
    out = {}
    for f in sorted(assets.path("render_controllers").glob("*.json")):
        out.update(assets.parse(f.read_text(encoding="utf-8-sig")).get("render_controllers", {}))
    return out


def geometry(name: str) -> tuple[tuple[int, int], dict[str, dict]]:
    """(texture size, bones by name) with what it takes from its parents."""
    table = _geometries()
    if name not in table:
        raise ValueError(f"the assets have no model {name!r}")
    parent, size, bones = table[name]
    out = {k: dict(v) for k, v in geometry(parent)[1].items()} if parent else {}
    for b in bones:
        key = b["name"].lower()
        old = out.get(key, {})
        new = {**old, **b} if not b.get("reset") else dict(b)
        if old.get("cubes") and b.get("cubes") and not b.get("reset"):         # what a model adds to its parent goes over it, like the wool of a sheep
            new["cubes"] = [c for c in old["cubes"] if c not in b["cubes"]] + b["cubes"]
        out[key] = new
    return size, out


def _rot(x: float, y: float, z: float) -> np.ndarray:
    """Degrees of the game (its models are mirrored in x) to a matrix, in its order: x, then y, then z."""
    a, b, c = math.radians(-x), math.radians(-y), math.radians(z)
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    return np.array([[cc * cb, cc * sb * sa - sc * ca, cc * sb * ca + sc * sa], [sc * cb, sc * sb * sa + cc * ca, sc * sb * ca - cc * sa], [-sb, cb * sa, cb * ca]])


def _cube(c: dict, bone: dict, size: tuple[int, int], real: tuple[int, int]) -> list[tuple[np.ndarray, np.ndarray]]:
    """The faces of a cube: corners in sixteenths, x already mirrored, and texels."""
    o, s = c.get("origin", [0, 0, 0]), c.get("size", [0, 0, 0])
    g = c.get("inflate", bone.get("inflate", 0.0))
    x0, y0, z0 = -(o[0] + s[0]) - g, o[1] - g, o[2] - g
    x1, y1, z1 = -o[0] + g, o[1] + s[1] + g, o[2] + s[2] + g
    faces = {"north": ((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)), "south": ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)),
             "east": ((x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)), "west": ((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)),
             "up": ((x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)), "down": ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1))}
    uv = c.get("uv", [0, 0])
    k = np.array([real[0] / size[0], real[1] / size[1]])
    if isinstance(uv, dict):
        whole = {"north": s[:2], "south": s[:2], "east": s[:0:-1], "west": s[:0:-1], "up": s[::2], "down": s[::2]}
        rect = {f: (*uv[f]["uv"], *uv[f].get("uv_size", whole[f])) for f in uv if f in faces}
        # in these, up and down are written from the other side
        rect = {f: (u + w, v + h, -w, -h) if f in ("up", "down") else (u, v, w, h) for f, (u, v, w, h) in rect.items()}
    else:
        w, h, d = (math.floor(v) for v in s)
        u, v = uv
        rect = {"east": (u, v + d, d, h), "west": (u + d + w, v + d, d, h), "up": (u + d + w, v + d, -w, -d), "down": (u + d + 2 * w, v, -w, d),
                "south": (u + 2 * d + w, v + d, w, h), "north": (u + d, v + d, w, h)}
        if c.get("mirror", bone.get("mirror")):
            rect = {f: (a + p, b, -p, q) for f, (a, b, p, q) in rect.items()}
            rect["east"], rect["west"] = rect["west"], rect["east"]
    out = []
    for f, (a, b, p, q) in rect.items():
        if not p or not q:
            continue
        t = np.array([(a, b + q), (a + p, b + q), (a + p, b), (a, b)], float) * k
        out.append((np.array(faces[f], float), _inset(t)))
    return out


def _inset(t: np.ndarray) -> np.ndarray:
    """A hair inside its own texels: a sample on the border never reads the neighbour."""
    return t + np.sign(t.mean(0) - t) * 0.002


class Model:
    """One entity with one look: its bones and the quads that hang from each."""

    def __init__(self, textures: Textures, name: str, *, variant: str = "default", baby: bool = False, skin: str | None = None, dye: str | None = None, profession: str | None = None,
                 biome: str = "plains", level: int = 0, markings: str | None = None, armor: str | None = None, saddle: bool = False) -> None:
        self.name = resolve(name)
        if variant not in ("default", "alex") and variant not in variants(self.name):
            raise ValueError(f"{self.name} has no variant {variant!r}: it has {', '.join(variants(self.name)) or 'only one look'}")
        if variant == "default" and not (baby and self.name == "happy_ghast"):
            variant = DEFAULTS.get(self.name, variant)
        if self.name == "trader_llama" and not armor and not baby:
            armor = "wandering_trader"
        if name == "alex" and variant == "default":
            variant = "alex"
        d = self.about = catalogue()[self.name]
        self.slim = False
        geo = d["geometry"]
        first = next(iter(geo))
        key = "baby" if baby and "baby" in geo else "default" if variant in ("charged", "armor") else variant if variant in geo else "default" if "default" in geo else first
        if variant == "alex" and "geometry.humanoid.customSlim" in _geometries():
            geo, key = {"alex": "geometry.humanoid.customSlim"}, "alex"
            self.slim = True
        self.baby, self.small = baby, 0.2375 if baby and self.name == "happy_ghast" else 0.5 if baby and "baby" not in geo else 1.0
        if self.name in BOATS:
            size, self.bones = boats.shape(variant == "bamboo", self.name == "chest_boat")
        else:
            size, self.bones = geometry(geo[key])
        if self.name == "ender_dragon":
            self.bones = dragon.assemble(self.bones)
        im, tex_key = self._image(d, "default" if variant in ("charged", "active", "sheared", "armor") else variant, baby, skin, dye, profession, biome, level, markings, None if "armor" in geo else armor)
        tex = textures.add(tex_key, im)
        real = (im.shape[1], im.shape[0])
        if real[1] * size[0] != real[0] * size[1]:                             # the file says one size and its image has another proportion: the width is what counts
            size = (size[0], size[0] * real[1] / real[0])
        flag = TWOSIDED | CUTOUT | (GLOW if self.name in BRIGHT else 0)
        self.order = self._sorted()
        index = {b: i for i, b in enumerate(self.order)}
        self.pivot = {b: self._pivot(self.bones[b].get("pivot", [0, 0, 0])) for b in self.order}
        p, uv, self.own = self._cubes(self.bones, size, real, index, baby)
        if self.name == "bed":                                                 # it is drawn standing in the file
            p = p[..., [0, 2, 1]] * (1, -1, 1) + (0, 0.5625, -1)
        self.quads = Quads.make(p, uv, tex, flag=flag)
        self.eyes = None
        if self.name in EYES:
            raw = assets.image(d["textures"].get("default"))
            glow = raw.copy()
            on = (raw[..., 3] > 0) & (raw[..., 3] < 255) if self.name not in ("enderman", "phantom", "ender_dragon") else (raw[..., 3] < 255) & (raw[..., :3].max(-1) > 40)
            glow[..., 3] = np.where(on, 255, 0)
            if on.any():
                e = self.quads.with_(tex=textures.add((tex_key, "eyes"), glow), flag=CUTOUT | GLOW | TWOSIDED)
                p = e.p + _normals(e.p)[:, None] * 0.004
                self.eyes = e.with_(p=p)
        self.wide: dict[int, int] = {}
        self.moving: list[tuple[int, int, tuple, tuple | None]] = []             # quads of a layer whose texture slides, or that shine and go out
        if self.eyes is None:
            for shape, im, how in self._layers(d, variant, baby, armor, saddle):
                bones = geometry(geo[shape])[1]
                there = geometry(geo[shape])[0]
                p, uv, own = self._cubes({b: v for b, v in bones.items() if b in index}, there, (im.shape[1], im.shape[0]), index, baby)
                if how.get("only"):
                    keep = own == index[how["only"]]
                    p, uv, own = p[keep], uv[keep], own[keep]
                n = len(self.quads)
                more = Quads.make(p, uv, textures.add((self.name, "layer", shape, how["key"]), im), flag=how.get("flag", 0) | TWOSIDED | (0 if how.get("flag", 0) & BLEND else CUTOUT))
                more = more.with_(p=more.p + _normals(more.p)[:, None] * how.get("lift", 0.002), tint=(1, 1, 1, how.get("alpha", 1.0)))
                self.quads, self.own = Quads.join([self.quads, more]), np.concatenate([self.own, own])
                self.wide[n] = im.shape[1]
                if "slide" in how or "beat" in how:
                    self.moving.append((n, len(self.quads), how.get("slide", (0, 0)), how.get("beat")))
        self.saddle = saddle
        self.has = set(self.order)
        y = [q[:, 1].max() for q in self.quads.p] if len(self.quads) else [1.0]
        self.scale = SCALE.get(self.name, 1.0) * self.small
        self.height = float(max(y)) * self.scale
        if self.name == "ender_dragon":                                        # loose pieces do not tell its size
            self.height = 5.0
        self.reach = 5.5 if self.name == "ender_dragon" else float(np.abs(self.quads.p[..., [0, 2]]).max()) * self.scale if len(self.quads) else 0.5      # how far it goes to a side or ahead
        self.env0 = molang.Env()
        molang.run(d.get("scripts", {}).get("initialize"), self.env0)

    def _cubes(self, bones: dict, size, real, index: dict[str, int], baby: bool) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The quads of these bones, in blocks, with their texels and the number of the bone of each."""
        ps, uvs, own = [], [], []
        for b, bone in bones.items():
            if bone.get("neverRender"):
                continue
            tilt = bone.get("bind_pose_rotation") if "rotation" not in bone else None
            if b == "brim" and tilt is None:                                   # the wide hat of the villagers lies flat
                tilt = (-90, 0, 0)
            if (b == "body" or (b in ("tail1", "tail2") and self.name in ("cat", "ocelot"))) and self.name in UPRIGHT and not baby and not any("rotation" in c for c in bone.get("cubes", [])):
                tilt = (90, 0, 0)
            bind = _rot(*tilt) if tilt else None
            for c in bone.get("cubes", []):
                turn = _rot(*c["rotation"]) if "rotation" in c else None
                o, sz = c.get("origin", [0, 0, 0]), c.get("size", [0, 0, 0])
                pv = self._pivot(c.get("pivot", [o[k] + sz[k] / 2 for k in range(3)]))          # without a pivot, a cube turns around its centre
                for p, t in _cube(c, bone, size, real):
                    if turn is not None:
                        p = (p - pv) @ turn.T + pv
                    if bind is not None:
                        p = (p - self.pivot[b]) @ bind.T + self.pivot[b]
                    ps.append(p)
                    uvs.append(t)
                    own.append(index[b])
        return np.array(ps, float).reshape(-1, 4, 3) / 16, np.array(uvs, float).reshape(-1, 4, 2), np.array(own, int)

    def _layers(self, d, variant: str, baby: bool, armor: str | None, saddle: bool) -> list[tuple[str, np.ndarray, dict]]:
        """What the game draws over the body with another model or another light: (which model, its picture, how)."""
        tx, geo, out = d["textures"], d["geometry"], []

        def add(shape: str, key: str, energy: bool = False, **how) -> None:
            im = assets.image(tx[key]).copy()
            if energy:                                                         # the black of these adds nothing
                im[..., 3] = im[..., :3].max(-1)
                how = {"flag": BLEND | GLOW, "slide": (0.2, 0.2), "alpha": 0.6, **how}
            out.append((shape, im, {"key": key, **how}))

        if armor and "armor" in geo:
            own = {k[6:]: k for k in tx if k.startswith("armor_") and k != "armor_none"}
            add("armor", self._choose(armor, own, "armor"))
        if saddle and "saddle" in tx and not baby:
            add("saddle" if "saddle" in geo else "default", "saddle", only=None if "saddle" in geo else "body")
        if self.name in ("stray", "bogged"):
            add("overlay", "overlay")
        elif self.name == "breeze":
            add("breeze_eyes", "breeze_eyes", flag=GLOW)
            for part, speed in (("top", 0.4), ("mid", 0.5), ("bottom", 0.6)):
                add(f"breeze_wind_{part}", "breeze_wind", flag=BLEND, slide=(speed, 0))
        elif self.name == "copper_golem":
            add("default", f"eyes_{variant}" if f"eyes_{variant}" in tx else "eyes_default", flag=GLOW)
        elif self.name == "creaking" and variant == "active":
            add("default", "eyes", flag=GLOW)
        elif self.name == "warden":
            add("default", "bioluminescent_layer", flag=GLOW)
            add("default", "spots_1", flag=GLOW | BLEND, beat=(0.9, 0.0))
            add("default", "spots_2", flag=GLOW | BLEND, beat=(0.9, math.pi))
            add("default", "heart", flag=GLOW | BLEND, beat=(math.tau, 0.0))
        elif self.name == "sulfur_cube":
            add("small" if baby or variant == "small" else "default", "outer_small" if baby or variant == "small" else "outer", flag=BLEND)
        elif self.name == "slime":
            add("armor", "default", flag=BLEND, only="cube", alpha=0.6, lift=0.0)
        elif self.name == "creeper" and variant == "charged":
            add("charged", "charged", True)
        elif self.name == "wither" and variant == "armor":
            add("armor", "armor_blue", True)
        return out

    @staticmethod
    def _pivot(p) -> np.ndarray:
        return np.array([-p[0], p[1], p[2]], float)

    def _sorted(self) -> list[str]:
        done: list[str] = []

        def visit(b: str) -> None:
            if b in done or b not in self.bones:
                return
            if (p := self.bones[b].get("parent")) and p.lower() != b:
                visit(p.lower())
            done.append(b)

        for b in self.bones:
            visit(b)
        return done

    def _choose(self, value: str, options: dict[str, str], what: str) -> str:
        """The key of a texture by its short name, or an error that says which ones there are."""
        if not options:
            raise ValueError(f"{self.name} has no {what}")
        if value not in options:
            raise ValueError(f"{self.name} has no {what} {value!r}: it has {', '.join(options)}")
        return options[value]

    def _image(self, d, variant, baby, skin, dye, profession, biome, level, markings, armor) -> tuple[np.ndarray, tuple]:
        """Its picture: one texture, or several painted one over the other as the game does."""
        tx = d["textures"]
        pre = "baby_" if baby and "baby" in d["geometry"] else ""
        layer = lambda start: {k[len(start) :]: k for k in tx if k.startswith(start) and not k.endswith("_none")}
        if self.name in VILLAGERS:
            return self._villager(tx, pre, profession or "farmer", biome, level)
        if profession or level:
            raise ValueError(f"only villagers have a profession and a level, not {self.name}")
        over = []
        if markings:
            what = "Pattern" if self.name == "tropicalfish" else "markings_"
            own = {k[8:]: k for k in tx if k.startswith("bPattern" if variant == "typeB" else "aPattern")} if what == "Pattern" else layer("markings_")
            over.append(pre + self._choose(str(markings), own, "markings"))
        if armor:
            own = layer("armor_") or layer("decor_")
            over.append(self._choose(armor, own, "armor"))
            if baby:
                raise ValueError(f"a baby {self.name} wears no armor")
        if self.name == "tropicalfish":
            one, two = dye if isinstance(dye, (tuple, list)) else (dye or "orange", "white")
            key = variant if variant in tx else "typeA"
            im = _dyed(assets.image(tx[key]), one)
            for k in over or [f"{key[-1].lower()}Pattern1"]:
                im = _over(im, _dyed(assets.image(tx[k]), two))
            return im, (self.name, key, str(markings), one, two)
        if f"base_{variant}" in tx or "base_brown" in tx:
            variant = f"{pre}{self._choose('brown' if variant == 'default' else variant, layer('base_'), 'variant')}"
            im = assets.image(tx[variant])
            for k in over:
                im = _over(im, assets.image(tx[k]))
            return im, (self.name, variant, markings, armor)
        if self.name == "iron_golem" and variant.startswith("cracked"):
            return _over(assets.image(tx["default"]), assets.image(tx[self._choose(variant, {k: k for k in tx if k.startswith("cracked")}, "variant")])), (self.name, variant)
        im, key = self._plain(d, variant, baby, skin, dye)
        for k in over:
            im = _over(im, assets.image(tx[k]))
        return im, (*key, markings, armor)

    def _villager(self, tx: dict, pre: str, profession: str, biome: str, level) -> tuple[np.ndarray, tuple]:
        """Skin, clothes of its biome, those of its work over them, and the badge of its level."""
        works = {k.replace("_smith", "smith"): k for k in tx if k in WORKS}
        names = {**works, "none": "unskilled", "mason": "stonemason", "tool_smith": "tool_smith", "weapon_smith": "weapon_smith"}
        if profession not in names:
            raise ValueError(f"no profession {profession!r}: use none, {', '.join(sorted(works))}")
        if biome not in CLOTHES:
            raise ValueError(f"no villager from {biome!r}: use {', '.join(dict.fromkeys(CLOTHES.values()))}")
        if level in LEVELS:
            level = LEVELS.index(level) + 1
        if level not in range(6):
            raise ValueError(f"the level of a villager goes from 1 to 5 ({', '.join(LEVELS)}), or 0 for none, not {level!r}")
        im = assets.image(tx.get(f"{pre}base") or tx[f"{pre}default"])
        clothes, work = assets.image(tx[pre + CLOTHES[biome]]), names[profession]
        if not pre and work != "unskilled":                                    # children do not work
            uniform = assets.image(tx[work])
            clothes = clothes.copy()
            clothes[(uniform[..., 3] == 0) & (uniform[..., :3].max(-1) == 0)] = 0     # its black and transparent texels take away the hat of the biome
            im = _over(_over(im, clothes), uniform)
            if level and work != "nitwit" and f"level_{LEVELS[level - 1]}" in tx:
                im = _over(im, assets.image(tx[f"level_{LEVELS[level - 1]}"]))
        else:
            im = _over(im, clothes)
        return im, (self.name, pre, CLOTHES[biome], work, level)

    def _plain(self, d, variant, baby, skin, dye) -> tuple[np.ndarray, tuple]:
        tx = d["textures"]
        if skin:
            from PIL import Image

            with Image.open(skin) as f:
                im = np.array(f.convert("RGBA"))
            if im.shape[0] * 2 == im.shape[1]:                                 # the old skins, of half the height: the left limbs repeat the right ones
                full = np.zeros((im.shape[1], im.shape[1], 4), np.uint8)
                k = im.shape[1] // 64
                full[: 32 * k] = im
                full[48 * k : 64 * k, 16 * k : 32 * k], full[48 * k : 64 * k, 32 * k : 48 * k] = im[16 * k : 32 * k, : 16 * k], im[16 * k : 32 * k, 40 * k : 56 * k]
                im = full
            return im, ("skin", str(skin))
        if variant == "alex":
            return assets.image("textures/entity/alex"), ("alex",)
        options = [f"baby_{variant}", f"{variant}_baby", "baby_default", "baby", "default_baby", "baby_temperate"] if baby else []
        own = [k for k in tx if k.startswith("baby_")] if baby else []           # those without a plain one: the first
        key = next((k for k in [*options, *own[:1], variant, "default"] if k in tx), next(iter(tx)))
        im = assets.image(tx[key])
        if self.name.endswith("horse") and "default" not in tx:
            key = next(iter(tx))
        if self.name in SOLID:
            im = im.copy()
            a = im[..., 3].copy()
            if self.name == "sheep" and not baby:
                c = np.array(_hex(dye) if dye else (1.0, 1.0, 1.0))
                wool = a > 200
                im[wool, :3] = (im[wool, :3] * c).astype(np.uint8)
            im[..., 3] = 255 if self.name in ("sheep", "drowned", "wolf", "cat", "llama", "strider", "magma_cube", "blaze", "ghast") else np.where((a == 0) & (im[..., :3].max(-1) == 0), 0, 255)
            if self.name in ("sheep", "wolf", "cat", "strider", "magma_cube", "blaze", "ghast", "llama", "drowned"):
                im[(im[..., :3].max(-1) == 0) & (a == 0), 3] = 0
        return im, (self.name, key, baby, dye)

    # ------------------------------------------------------------------ movement
    def pose(self, env: molang.Env, extra: dict[str, dict[str, tuple]] | None = None, *, own: bool = True) -> tuple[np.ndarray, dict[str, np.ndarray]]:
        """The matrix of each bone. extra: {bone: {"rotation"|"position"|"scale": (x, y, z)}} on top of the animation of the game."""
        if self.name in BOATS:
            extra = {**boats.row(env.query.get("modified_distance_moved", 0.0)), **(extra or {})}
        if self.name == "ender_dragon":
            q, ex = env.query, extra or {}
            head = ex.get("head", {}).get("rotation", (0, 0, 0))
            by = dragon.matrices(self.order, self.pivot, q.get("wing_flap_position", 0.0) / 18, q.get("life_time", 0.0),
                                 (q.get("target_x_rotation", 0.0) + head[0], q.get("target_y_rotation", 0.0) + head[1]), max(0.0, -head[0]) / 12)
            return np.array([by[b] for b in self.order]), by
        rot = {b: np.array(self.bones[b].get("rotation", (0, 0, 0)), float) for b in self.order}
        pos, sca = {b: np.zeros(3) for b in self.order}, {b: np.ones(3) for b in self.order}
        if own and self.name != "player":
            s = self.about.get("scripts", {})
            env.vars = {**self.env0.vars, "variable.state": float(env.query.get("state", 3.0 if self.name != "parrot" else 1.0)), **env.vars}
            if "guardian" in self.name:                                        # it adds these up frame by frame: here, what they come to in calm water
                env.vars.update({"variable.spike_animation_speed": 1.0, "variable.tail_animation_speed": 0.125, "variable.tail_swim": env.query.get("life_time", 0.0) * 5})
            molang.run(s.get("pre_animation"), env)
            for item in s.get("animate", []):
                name, weight = next(iter(item.items())) if isinstance(item, dict) else (item, 1.0)
                self._play(name, molang.value(weight, env), env, rot, pos, sca)
            for c in self.about.get("animation_controllers", []) if not s.get("animate") else []:
                self._play(c if isinstance(c, str) else next(iter(c.values())), 1.0, env, rot, pos, sca)
        for b, ch in (extra or {}).items():
            if b in rot:
                rot[b] = rot[b] + np.array(ch.get("rotation", (0, 0, 0)), float)
                pos[b] = pos[b] + np.array(ch.get("position", (0, 0, 0)), float)
                sca[b] = sca[b] * np.array(ch.get("scale", (1, 1, 1)), float)
        out, by = np.empty((len(self.order), 4, 4)), {}
        for i, b in enumerate(self.order):
            m = np.eye(4)
            pv = self.pivot[b]
            m[:3, :3] = _rot(*rot[b]) * sca[b]
            m[:3, 3] = pv + np.array([-pos[b][0], pos[b][1], pos[b][2]]) - m[:3, :3] @ pv
            parent = (self.bones[b].get("parent") or "").lower()
            by[b] = out[i] = by[parent] @ m if parent in by else m
        return out, by

    def _play(self, name: str, weight: float, env, rot, pos, sca, depth: int = 0) -> None:
        if abs(weight) < 1e-4 or depth > 5:
            return
        full = self.about.get("animations", {}).get(name, name)
        if full.startswith("controller."):
            c = _controllers().get(full)
            if not c:
                return
            states = c["states"]
            now = c.get("initial_state", "default" if "default" in states else next(iter(states)))
            seen = set()
            while now not in seen and now in states:                           # the state in which it would rest with these answers
                seen.add(now)
                for t in states[now].get("transitions", []):
                    to, cond = next(iter(t.items()))
                    if molang.value(cond, env):
                        now = to
                        break
            for a in states.get(now, {}).get("animations", []):
                n, w = next(iter(a.items())) if isinstance(a, dict) else (a, 1.0)
                self._play(n, weight * molang.value(w, env), env, rot, pos, sca, depth + 1)
            return
        a = _animations().get(full)
        if not a:
            return
        t = molang.value(a["anim_time_update"], env) if "anim_time_update" in a else env.query.get("life_time", 0.0)
        length = a.get("animation_length") or max((float(k) for b in a.get("bones", {}).values() for ch in b.values() if isinstance(ch, dict) for k in ch if _is_time(k)), default=0)
        if length:
            t = t % length if a.get("loop") is True else min(t, length)
        env.query["anim_time"] = t
        for b, channels in a.get("bones", {}).items():
            b = b.lower()
            if b not in rot:
                continue
            for kind, table in (("rotation", rot), ("position", pos), ("scale", sca)):
                if kind in channels:
                    now = table[b]
                    if kind == "position":                                     # `this` is where the pivot is from that of its parent, or from the height of a player
                        up = self.bones.get((self.bones[b].get("parent") or "").lower(), {}).get("pivot", (0, 24, 0)) if self.bones[b].get("parent") else (0, 24, 0)
                        now = now + np.array(self.bones[b].get("pivot", (0, 0, 0)), float) - np.array(up, float)
                    v = _channel(channels[kind], t, env, now)
                    if kind == "position" and self.name == "parrot" and b.startswith("leg"):
                        continue
                    table[b] = table[b] * (1 + (v - 1) * weight) if kind == "scale" else table[b] + v * weight

    def hidden(self, env: molang.Env) -> set[str]:
        """The bones that the game does not draw in this state: saddles, bags, armour, the ball of an armadillo..."""
        import fnmatch

        seen: set[str] = set()
        rules = False
        for c in self.about.get("render_controllers", []):
            name, when = next(iter(c.items())) if isinstance(c, dict) else (c, 1.0)
            if not molang.value(when, env) or name not in _renders():
                continue
            rules, out = True, set()
            for rule in _renders()[name].get("part_visibility", []):
                pattern, cond = next(iter(rule.items()))
                hit = {b for b in self.order if fnmatch.fnmatch(b, pattern.lower())}
                out = out - hit if molang.value(cond, env) else out | hit
            seen |= set(self.order) - out                                      # each one paints its parts: what none paints is not seen
        return set(self.order) - seen if rules and seen else set()

    def mesh(self, matrix: np.ndarray, bones: np.ndarray, hide: set[str] = frozenset(), t: float = 0.0) -> Quads:
        """Its quads in the world. matrix: where it stands."""
        q = self.quads if self.eyes is None else Quads.join([self.quads, self.eyes])
        own = self.own if self.eyes is None else np.concatenate([self.own, self.own])
        m = matrix @ _sixteen(bones)
        p = np.einsum("nij,nkj->nki", m[own][:, :3, :3], q.p) + m[own][:, None, :3, 3]
        q = q.with_(p=p.astype(np.float32))
        if self.name == "xp_orb":                                              # its texture is grey, and it goes from green to yellow
            q = q.with_(tint=(0.5 + 0.5 * math.sin(t * 10), 1.0, 0.1 + 0.1 * math.sin(t * 10 + 4.19), 1.0))
        if self.moving:
            uv, tint = q.uv.copy(), q.tint.copy()
            for a, b, slide, beat in self.moving:
                uv[a:b] += np.array(slide, np.float32) * t * self.wide[a]
                if beat:
                    tint[a:b, 3] = max(0.0, math.cos(t * beat[0] + beat[1])) ** 2
            q = q.with_(uv=uv, tint=tint)
        if hide:
            keep = ~np.isin(own, [i for i, b in enumerate(self.order) if b in hide])
            q = Quads(q.p[keep], q.uv[keep], q.light[keep], q.tint[keep], q.over[keep], q.tex[keep], q.flag[keep])
        return q


def _sixteen(m: np.ndarray) -> np.ndarray:
    m = m.copy()
    m[:, :3, 3] /= 16
    return m


def _normals(p: np.ndarray) -> np.ndarray:
    n = np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1])
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)


def _is_time(k: str) -> bool:
    return k.replace(".", "", 1).isdigit()


def _triple(v, env: molang.Env, now: np.ndarray) -> np.ndarray:
    if isinstance(v, dict):
        v = v.get("post", v.get("pre", v.get("vector", 0)))
    if not isinstance(v, list):
        v = [v] * 3
    out = np.empty(3)
    for i in range(3):
        env.this = float(now[i])
        out[i] = molang.value(v[i] if i < len(v) else 0, env)
    return out


def _channel(ch, t: float, env: molang.Env, now: np.ndarray) -> np.ndarray:
    if not isinstance(ch, dict):
        return _triple(ch, env, now)
    keys = sorted((float(k), k) for k in ch if _is_time(k))
    if not keys:
        return _triple(ch, env, now)
    i = sum(k <= t for k, _ in keys) - 1
    if i < 0:
        return _triple(ch[keys[0][1]], env, now)
    if i + 1 >= len(keys):
        return _triple(ch[keys[-1][1]], env, now)
    (a, ka), (b, kb) = keys[i], keys[i + 1]
    u = (t - a) / (b - a)
    after = ch[kb]
    p, q = _triple(ch[ka], env, now), _triple(after["pre"] if isinstance(after, dict) and "pre" in after else after, env, now)
    if isinstance(after, dict) and after.get("lerp_mode") == "catmullrom" or isinstance(ch[ka], dict) and ch[ka].get("lerp_mode") == "catmullrom":
        o = _triple(ch[keys[max(i - 1, 0)][1]], env, now)
        r = _triple(ch[keys[min(i + 2, len(keys) - 1)][1]], env, now)
        return 0.5 * (2 * p + (q - o) * u + (2 * o - 5 * p + 4 * q - r) * u * u + (3 * p - o - 3 * q + r) * u**3)
    return p + (q - p) * u


def _dyed(im: np.ndarray, colour: str) -> np.ndarray:
    im = im.copy()
    im[..., :3] = im[..., :3] * np.array(_hex(colour))
    return im


def _over(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    if a.shape != b.shape:
        raise ValueError(f"two textures of different sizes cannot be painted together: {a.shape} and {b.shape}")
    k = b[..., 3:].astype(float) / 255
    out = a.copy()
    out[..., :3] = (a[..., :3] * (1 - k) + b[..., :3] * k).astype(np.uint8)
    out[..., 3] = np.maximum(a[..., 3], b[..., 3])
    return out


DYES = {"white": "#F9FFFE", "orange": "#F9801D", "magenta": "#C74EBD", "light_blue": "#3AB3DA", "yellow": "#FED83D", "lime": "#80C71F", "pink": "#F38BAA", "gray": "#474F52", "light_gray": "#9D9D97",
        "cyan": "#169C9C", "purple": "#8932B8", "blue": "#3C44AA", "brown": "#835432", "green": "#5E7C16", "red": "#B02E26", "black": "#1D1D21"}


def _hex(c: str) -> tuple[float, float, float]:
    c = DYES.get(c, c).lstrip("#")
    if len(c) != 6:
        raise ValueError(f"a dye is one of {', '.join(DYES)}, or #RRGGBB")
    return tuple(int(c[i : i + 2], 16) / 255 for i in (0, 2, 4))
