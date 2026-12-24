"""Mobs, players and other entities: their models, textures and animations, read from the game's own files."""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from minecraftframes import assets, dragon, molang
from minecraftframes.raster import CUTOUT, GLOW, TWOSIDED, Quads, Textures

JAVA = {"steve": "player", "alex": "player", "villager": "villager_v2", "zombie_villager": "zombie_villager_v2", "zombified_piglin": "zombie_pigman", "evoker": "evocation_illager",
        "end_crystal": "ender_crystal", "tropical_fish": "tropicalfish", "dragon": "ender_dragon", "ender_dragon": "ender_dragon", "golem": "iron_golem"}
# the opacity of these textures is not transparency: it says what shines, or what takes the colour of the dye
SOLID = {"sheep", "drowned", "spider", "cave_spider", "enderman", "phantom", "ender_dragon", "magma_cube", "blaze", "wolf", "cat", "shulker", "llama", "vex", "allay", "ghast", "glow_squid", "strider"}
EYES = {"spider", "cave_spider", "enderman", "phantom", "ender_dragon"}
BRIGHT = {"blaze", "magma_cube", "vex", "glow_squid", "allay", "ender_crystal"}
SCALE = {"player": 0.9375, "ghast": 4.5, "wither_skeleton": 1.2, "cave_spider": 0.7, "husk": 1.0625, "elder_guardian": 2.35, "slime": 2.0, "magma_cube": 2.0, "wither": 2.0, "polar_bear": 1.2,
         "villager_v2": 0.9375, "zombie_villager_v2": 0.9375, "wandering_trader": 0.9375, "witch": 0.9375, "evocation_illager": 0.9375, "vindicator": 0.9375, "pillager": 0.9375, "ravager": 1.0}
FLYERS = {"bat", "bee", "allay", "vex", "phantom", "ghast", "happy_ghast", "blaze", "parrot", "wither", "ender_dragon", "breeze"}
SWIMMERS = {"cod", "salmon", "tropicalfish", "pufferfish", "squid", "glow_squid", "dolphin", "guardian", "elder_guardian", "axolotl", "tadpole", "nautilus", "turtle"}
UPRIGHT = {"polar_bear", "cat", "ocelot"}         # their body is drawn standing in the file, and the game lays it down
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
        rect = {f: (*uv[f]["uv"], *uv[f].get("uv_size", [0, 0])) for f in uv if f in faces}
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

    def __init__(self, textures: Textures, name: str, *, variant: str = "default", baby: bool = False, skin: str | None = None, dye: str | None = None, profession: str = "farmer",
                 biome: str = "plains") -> None:
        self.name = resolve(name)
        if name == "alex" and variant == "default":
            variant = "alex"
        d = self.about = catalogue()[self.name]
        geo = d["geometry"]
        first = next(iter(geo))
        key = "baby" if baby and "baby" in geo else variant if variant in geo else "default" if "default" in geo else first
        if variant == "alex" and "geometry.humanoid.customSlim" in _geometries():
            geo, key = {"alex": "geometry.humanoid.customSlim"}, "alex"
        self.baby, self.small = baby, 0.5 if baby and "baby" not in geo else 1.0
        size, self.bones = geometry(geo[key])
        if self.name == "ender_dragon":
            self.bones = dragon.assemble(self.bones)
        im, tex_key = self._image(d, variant, baby, skin, dye, profession, biome)
        tex = textures.add(tex_key, im)
        real = (im.shape[1], im.shape[0])
        if real[1] * size[0] != real[0] * size[1]:                             # the file says one size and its image has another proportion: the width is what counts
            size = (size[0], size[0] * real[1] / real[0])
        flag = TWOSIDED | CUTOUT | (GLOW if self.name in BRIGHT else 0)
        self.order = self._sorted()
        index = {b: i for i, b in enumerate(self.order)}
        ps, uvs, own = [], [], []
        self.pivot = {b: self._pivot(self.bones[b].get("pivot", [0, 0, 0])) for b in self.order}
        for b in self.order:
            bone = self.bones[b]
            if bone.get("neverRender"):
                continue
            tilt = bone.get("bind_pose_rotation") if "rotation" not in bone else None
            if b == "brim" and tilt is None:                                   # the wide hat of the villagers lies flat
                tilt = (-90, 0, 0)
            if b == "body" and self.name in UPRIGHT and not baby and not any("rotation" in c for c in bone.get("cubes", [])):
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
        self.own = np.array(own, int)
        self.quads = Quads.make(np.array(ps).reshape(-1, 4, 3) / 16, np.array(uvs).reshape(-1, 4, 2), tex, flag=flag)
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
        self.has = set(self.order)
        y = [q[:, 1].max() for q in self.quads.p] if len(self.quads) else [1.0]
        self.scale = SCALE.get(self.name, 1.0) * self.small
        self.height = float(max(y)) * self.scale
        if self.name == "ender_dragon":                                        # loose pieces do not tell its size
            self.height = 5.0
        self.reach = 5.5 if self.name == "ender_dragon" else float(np.abs(self.quads.p[..., [0, 2]]).max()) * self.scale if len(self.quads) else 0.5      # how far it goes to a side or ahead
        self.env0 = molang.Env()
        molang.run(d.get("scripts", {}).get("initialize"), self.env0)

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

    def _image(self, d, variant, baby, skin, dye, profession, biome) -> tuple[np.ndarray, tuple]:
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
        if self.name in VILLAGERS:
            base = "textures/entity/" + ("villager2" if self.name == "villager_v2" else "zombie_villager2")
            im = assets.image(tx.get("default", f"{base}/villager"))
            for part in (f"{base}/biomes/biome_{biome}", f"{base}/biomes/biome-{biome}-zombie", f"{base}/professions/{profession}"):
                try:
                    im = _over(im, assets.image(part))
                except ValueError:
                    continue
            return im, (self.name, biome, profession)
        options = [f"baby_{variant}", f"{variant}_baby", "baby_default", "baby", "default_baby", "baby_temperate"] if baby else []
        key = next((k for k in [*options, variant, "default"] if k in tx), next(iter(tx)))
        if variant != "default" and key != variant and not baby and variant not in d["geometry"]:
            raise ValueError(f"{self.name} has no variant {variant!r}: it has {', '.join(tx)}")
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
            im[..., 3] = 255 if self.name in ("sheep", "drowned", "wolf", "cat", "shulker", "llama", "strider", "magma_cube", "blaze", "ghast") else np.where((a == 0) & (im[..., :3].max(-1) == 0), 0, 255)
            if self.name in ("sheep", "wolf", "cat", "strider", "magma_cube", "blaze", "ghast", "shulker", "llama", "drowned"):
                im[(im[..., :3].max(-1) == 0) & (a == 0), 3] = 0
        return im, (self.name, key, baby, dye)

    # ------------------------------------------------------------------ movement
    def pose(self, env: molang.Env, extra: dict[str, dict[str, tuple]] | None = None, *, own: bool = True) -> tuple[np.ndarray, dict[str, np.ndarray]]:
        """The matrix of each bone. extra: {bone: {"rotation"|"position"|"scale": (x, y, z)}} on top of the animation of the game."""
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
                    if kind == "position":                                     # `this` is where the pivot is, counted from the height of a player except in the guardians
                        now = now + np.array(self.bones[b].get("pivot", (0, 0, 0)), float) - (0, 0 if "guardian" in self.name and not b.startswith("tail") else 24, 0)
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

    def mesh(self, matrix: np.ndarray, bones: np.ndarray, hide: set[str] = frozenset()) -> Quads:
        """Its quads in the world. matrix: where it stands."""
        q = self.quads if self.eyes is None else Quads.join([self.quads, self.eyes])
        own = self.own if self.eyes is None else np.concatenate([self.own, self.own])
        m = matrix @ _sixteen(bones)
        p = np.einsum("nij,nkj->nki", m[own][:, :3, :3], q.p) + m[own][:, None, :3, 3]
        q = q.with_(p=p.astype(np.float32))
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


def _over(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    if a.shape != b.shape:
        return a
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
