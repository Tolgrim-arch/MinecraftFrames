"""A piece of world: blocks in a box of limited size, that change in time, with the light of the game.

Coordinates are those of Minecraft: x east, y up, z south. The block at (x, y, z) goes from there to (x+1, y+1, z+1), and the ground of a flat world is at y = 0:
a mob stands at y = 0 and a block on the floor is placed at y = 0.
"""

from __future__ import annotations

import math

import numpy as np
from numba import njit

from minecraftframes.blocks import STEP, Library, linked, split
from minecraftframes.originals.blocks import OWN, soft_ones
from minecraftframes.raster import NOSHADOW, Quads, Textures


@njit(cache=True)
def _spread(ids, opacity, light, sky):
    """Sky light and block light, 0..15, as the game spreads them: one less in each step."""
    X, Y, Z = ids.shape
    out = np.zeros((X, Y, Z), np.int8)
    queue = np.empty((X * Y * Z * 2 + 16, 3), np.int32)
    head = tail = 0
    if sky:
        for x in range(X):
            for z in range(Z):
                v = 15
                for y in range(Y - 1, -1, -1):
                    o = opacity[ids[x, y, z]]
                    if o >= 15:
                        break
                    v -= o
                    if v <= 0:
                        break
                    out[x, y, z] = v
                    queue[tail, 0], queue[tail, 1], queue[tail, 2] = x, y, z
                    tail += 1
    else:
        for x in range(X):
            for y in range(Y):
                for z in range(Z):
                    if light[ids[x, y, z]] > 0:
                        out[x, y, z] = light[ids[x, y, z]]
                        queue[tail, 0], queue[tail, 1], queue[tail, 2] = x, y, z
                        tail += 1
    n = len(queue)
    while head != tail:
        x, y, z = queue[head]
        head = (head + 1) % n
        v = out[x, y, z]
        for k in range(6):
            a, b, c = x + STEP[k, 0], y + STEP[k, 1], z + STEP[k, 2]
            if not (0 <= a < X and 0 <= b < Y and 0 <= c < Z):
                continue
            o = opacity[ids[a, b, c]]
            if o >= 15:
                continue
            w = v - 1 - o
            if w > out[a, b, c]:
                out[a, b, c] = w
                queue[tail, 0], queue[tail, 1], queue[tail, 2] = a, b, c
                tail = (tail + 1) % n
    return out


@njit(cache=True)
def _mesh(ids, start, mp, muv, mtint, meta, solid, wet, sky, blk, origin, P, UV, L, C, T, F, count_only):
    X, Y, Z = ids.shape
    n = 0
    tang = np.array([[[1, 0, 0], [0, 0, 1]], [[1, 0, 0], [0, 0, 1]], [[1, 0, 0], [0, 1, 0]], [[1, 0, 0], [0, 1, 0]], [[0, 0, 1], [0, 1, 0]], [[0, 0, 1], [0, 1, 0]]])
    for x in range(X):
        for y in range(Y):
            for z in range(Z):
                b = ids[x, y, z]
                if b == 0:
                    continue
                for m in range(start[b], start[b + 1]):
                    cull, face = meta[m, 2], meta[m, 3]
                    if cull >= 0:
                        a, c, d = x + STEP[cull, 0], y + STEP[cull, 1], z + STEP[cull, 2]
                        if c < 0:
                            continue
                        if 0 <= a < X and c < Y and 0 <= d < Z:
                            o = ids[a, c, d]
                            if solid[o] or (o == b and not solid[b]) or (wet[o] and wet[b]):      # water goes on behind its plants
                                continue
                    if count_only:
                        n += 1
                        continue
                    full = cull >= 0
                    for i in range(4):
                        for r in range(3):
                            P[n, i, r] = mp[m, i, r] + origin[r] + (x if r == 0 else y if r == 1 else z)
                        UV[n, i, 0], UV[n, i, 1] = muv[m, i, 0], muv[m, i, 1]
                        if full:                                               # the four cells that touch the corner, outside the face
                            nx, ny, nz = x + STEP[face, 0], y + STEP[face, 1], z + STEP[face, 2]
                            s0 = 1 if mp[m, i, 0] * tang[face, 0, 0] + mp[m, i, 1] * tang[face, 0, 1] + mp[m, i, 2] * tang[face, 0, 2] > 0.5 else -1
                            s1 = 1 if mp[m, i, 0] * tang[face, 1, 0] + mp[m, i, 1] * tang[face, 1, 1] + mp[m, i, 2] * tang[face, 1, 2] > 0.5 else -1
                            occ = 0
                            ss = sb = 0.0
                            cells = 0
                            blocked = 0
                            for j in range(4):
                                u, v = (j == 1 or j == 3) * s0, (j == 2 or j == 3) * s1
                                a = nx + tang[face, 0, 0] * u + tang[face, 1, 0] * v
                                c = ny + tang[face, 0, 1] * u + tang[face, 1, 1] * v
                                d = nz + tang[face, 0, 2] * u + tang[face, 1, 2] * v
                                if 0 <= a < X and 0 <= c < Y and 0 <= d < Z:
                                    if solid[ids[a, c, d]]:
                                        occ += j > 0
                                        blocked += j == 1 or j == 2
                                        continue
                                    if j == 3 and blocked == 2:
                                        occ += 1
                                        continue
                                    ss += sky[a, c, d]
                                    sb += blk[a, c, d]
                                else:
                                    ss += 15
                                cells += 1
                            cells = max(cells, 1)
                            L[n, i, 0], L[n, i, 1] = ss / cells / 15, sb / cells / 15
                            L[n, i, 2] = 1.0 - 0.2 * min(occ, 3)
                        else:
                            L[n, i, 0], L[n, i, 1], L[n, i, 2] = max(sky[x, y, z], 0) / 15, blk[x, y, z] / 15, 0.92
                            if solid[b] or (sky[x, y, z] == 0 and blk[x, y, z] == 0):
                                for k in range(6):
                                    a, c, d = x + STEP[k, 0], y + STEP[k, 1], z + STEP[k, 2]
                                    if 0 <= a < X and 0 <= c < Y and 0 <= d < Z:
                                        L[n, i, 0], L[n, i, 1] = max(L[n, i, 0], sky[a, c, d] / 15), max(L[n, i, 1], blk[a, c, d] / 15)
                    for r in range(4):
                        C[n, r] = mtint[m, r]
                    T[n], F[n] = meta[m, 0], meta[m, 1]
                    n += 1
    return n


class World:
    """Blocks inside a box: `size` (x, y, z) cells from `origin`. What is outside does not exist, and light enters from there."""

    def __init__(self, size=(48, 32, 48), origin=(-24, -8, -24), biome: str = "plains") -> None:
        self.size, self.origin, self.biome = tuple(int(v) for v in size), tuple(int(v) for v in origin), biome
        if min(self.size) < 1 or np.prod(self.size, dtype=np.int64) > 24_000_000:
            raise ValueError(f"a world of {self.size} is too big or empty: 160x64x160 is plenty for a short")
        self.base = np.zeros(self.size, np.int32)
        self.names = ["air"]
        self._numbers = {"air": 0}
        self.changes: list[tuple[float, tuple[int, int, int], int]] = []
        self.version = 0
        self._cache: dict = {}
        self.rooms: list[tuple[np.ndarray, np.ndarray]] = []
        self.deck: np.ndarray | None = None

    # ------------------------------------------------------------------ writing
    def _number(self, block: str) -> int:
        if block not in self._numbers:
            split(block)                                                       # an unknown name fails here, on the line that wrote it
            self._numbers[block] = len(self.names)
            self.names.append(block)
        return self._numbers[block]

    def _cell(self, pos) -> tuple[int, int, int] | None:
        c = tuple(math.floor(p) - o for p, o in zip(pos, self.origin, strict=True))
        return c if all(0 <= v < s for v, s in zip(c, self.size, strict=True)) else None

    def set(self, pos, block: str, *, at: float | None = None) -> World:
        """Put a block. at: second of the scene in which it changes; without it, it was always there."""
        n, c = self._number(block), self._cell(pos)
        if c is None:
            return self
        if at is None:
            self.base[c] = n
        else:
            self.changes.append((float(at), c, n))
        self.version += 1
        return self

    def get(self, pos, t: float = 0.0) -> str:
        c = self._cell(pos)
        if c is None:
            return "air"
        n = self.base[c]
        for at, cell, k in sorted(self.changes, key=lambda x: x[0]):
            if cell == c and at <= t:
                n = k
        return self.names[n]

    def fill(self, a, b, block: str, *, at: float | None = None, hollow: bool = False, keep: bool = False) -> World:
        """All the cells between two corners, both included. hollow: only the four walls, without floor or ceiling. keep: only where there was air."""
        lo, hi = [min(p, q) for p, q in zip(a, b, strict=True)], [max(p, q) for p, q in zip(a, b, strict=True)]
        if at is None and not hollow:
            n = self._number(block)
            s = tuple(slice(max(0, math.floor(p) - o), max(0, math.floor(q) - o + 1)) for p, q, o in zip(lo, hi, self.origin, strict=True))
            part = self.base[s]
            part[(part == 0) if keep else np.ones(part.shape, bool)] = n
            self.version += 1
            return self
        for x in range(math.floor(lo[0]), math.floor(hi[0]) + 1):
            for y in range(math.floor(lo[1]), math.floor(hi[1]) + 1):
                for z in range(math.floor(lo[2]), math.floor(hi[2]) + 1):
                    if hollow and not (x in (lo[0], hi[0]) or z in (lo[2], hi[2])):
                        continue
                    if not keep or self.get((x, y, z)) == "air":
                        self.set((x, y, z), block, at=at)
        return self

    def build(self, pos, layers: list[str], key: dict[str, str], *, at: float | None = None, every: float = 0.0) -> list[tuple[float, tuple, str]]:
        """A building drawn with letters: `layers` go from the bottom up, each one a text whose lines go south and whose letters go east. " " leaves what there was.
        at and every: it is built block by block from that second. Returns [(second, position, block)] so that each one can sound."""
        done, n = [], 0
        for y, layer in enumerate(layers):
            for z, line in enumerate(layer.strip("\n").split("\n")):
                for x, ch in enumerate(line):
                    if ch == " ":
                        continue
                    if ch not in key:
                        raise ValueError(f"the letter {ch!r} of the building is not in its key: {', '.join(key)}")
                    p = (pos[0] + x, pos[1] + y, pos[2] + z)
                    when = None if at is None else at + n * every
                    self.set(p, key[ch], at=when)
                    done.append((when or 0.0, p, key[ch]))
                    n += 1
        return done

    def room(self, a, b) -> World:
        """Say that the cells between two corners are the inside of a place: a room, a tunnel, a cave. There one stands on its floor, not on its roof, and the camera may be behind its walls:
        those between it and the room are not drawn, but they still make shadow."""
        lo, hi = np.array([min(p, q) for p, q in zip(a, b, strict=True)]), np.array([max(p, q) + 1 for p, q in zip(a, b, strict=True)])
        self.rooms.append((lo, hi))
        return self.ground((lo[0], lo[2]), (hi[0] - 1, hi[2] - 1), lo[1])

    def ground(self, a, b, y: float) -> World:
        """Say at what height one walks between two corners (x, z), when there is something above: the crown of a tree, a bridge, a roof. One stands on what is there, or on the first thing with room above it."""
        if self.deck is None:
            self.deck = np.full((self.size[0], self.size[2]), -10000, np.int32)
        x, z = (sorted((math.floor(a[i]) - self.origin[k], math.floor(b[i]) - self.origin[k])) for i, k in ((0, 0), (1, 2)))
        self.deck[max(0, x[0]) : max(0, x[1] + 1), max(0, z[0]) : max(0, z[1] + 1)] = math.floor(y)
        self.version += 1
        return self

    def hides(self, p, t: float = 0.0) -> bool:
        """Is there something in this point that covers what is behind? The walls of a room do not: they are seen from inside only."""
        if self.rooms and not any((lo <= p).all() and (p < hi).all() for lo, hi in self.rooms):
            return False
        n = self.get(p, t)
        return n != "air" and not _soft(n) and "glass" not in n and split(n)[0] != "portal"

    def seen_from(self, eye, quads: Quads) -> np.ndarray | None:
        """Which quads are drawn for a camera: all but the ones between it and the room that it films from outside."""
        if not self.rooms:
            return None
        eye = np.asarray(eye, float)
        lo, hi = min(self.rooms, key=lambda r: float(np.linalg.norm(np.maximum(np.maximum(r[0] - eye, eye - r[1]), 0))))
        if self._cache.get("middle_of") is not quads:
            self._cache["middle_of"], self._cache["middle"] = quads, quads.p.mean(1)
        c, on = self._cache["middle"], np.ones(len(quads), bool)
        for k in range(3):
            if eye[k] > hi[k]:
                on &= (c[:, k] <= hi[k] + 1e-3) | (c[:, 1] <= lo[1] + 1e-3) & (k != 1)      # the ground stays: the floor goes on under the camera
            elif eye[k] < lo[k] and k != 1:
                on &= (c[:, k] >= lo[k] - 1e-3) | (c[:, 1] <= lo[1] + 1e-3)
        return None if on.all() else on

    def surface(self, x: float, z: float, t: float = 0.0) -> float:
        """As `top`, but exact: half a block on a slab, a bit less on a path."""
        y = self.top(x, z, t)
        n, st = split(self.get((x, y - 1, z), t))
        low = 0.5 if n.endswith("_slab") and "double" not in n and dict(st).get("type", "bottom") == "bottom" or dict(st).get("cut") == "low" else LOW.get(n, 0.0)
        return y - low

    def top(self, x: float, z: float, t: float = 0.0) -> int:
        """Height at which something stands on this column. Plants and water do not count."""
        c = self._cell((x, self.origin[1], z))
        if c and self.deck is not None and self.deck[c[0], c[2]] > -10000:
            free = lambda y: self._free((x, y, z), t)
            y, roof = int(self.deck[c[0], c[2]]), self.origin[1] + self.size[1]
            while y > self.origin[1] and free(y - 1):                          # somebody dug
                y -= 1
            while y < roof and not (free(y) and free(y + 1)):
                y += 1
            return y
        for y in range(self.origin[1] + self.size[1] - 1, self.origin[1] - 1, -1):
            b = self.get((x, y, z), t) if self.changes else self.names[self.base[c]] if (c := self._cell((x, y, z))) else "air"
            if b != "air" and not _soft(b):
                return y + 1
        return self.origin[1]

    def _free(self, p, t: float) -> bool:
        n = self.get(p, t)
        return n == "air" or _soft(n) or _open(n)

    def tree(self, pos, kind: str = "oak", height: int = 5, seed: int = 0) -> World:
        r = np.random.default_rng(abs(seed + 7919 * int(pos[0]) + 104729 * int(pos[2])))
        x, y, z = (math.floor(v) for v in pos)
        leaves, log = f"{kind}_leaves", f"{kind}_log"
        if kind == "spruce":
            h = height + 3
            for i in range(h - 1):
                w = 0 if i == 0 else 1 + (i % 2) * (1 if i < h - 4 else 0) + (i > 5) * (i % 2)
                for dx in range(-w, w + 1):
                    for dz in range(-w, w + 1):
                        if abs(dx) + abs(dz) < 2 * w or w == 0 or w == 1 and abs(dx) + abs(dz) < 2:
                            self.fill((x + dx, y + h - i, z + dz), (x + dx, y + h - i, z + dz), leaves, keep=True)
            self.fill((x, y, z), (x, y + h - 1, z), log)
            return self
        wide = 3 if kind in ("cherry", "dark_oak") else 2
        for dy in range(-2, 2):
            w = wide if dy < 0 else 1
            for dx in range(-w, w + 1):
                for dz in range(-w, w + 1):
                    corner = abs(dx) == w and abs(dz) == w
                    if corner and (dy == 1 or r.random() < 0.6):
                        continue
                    self.fill((x + dx, y + height + dy, z + dz), (x + dx, y + height + dy, z + dz), leaves, keep=True)
        self.fill((x, y, z), (x, y + height - 1, z), log)
        return self

    def plant(self, share: float = 0.3, *, kind: str = "plains", seed: int = 1, clear: float = 0.0) -> World:
        """More grass and flowers, on a share of the cells. kind: those of which landscape. clear: radius around (0, 0) that stays almost without them."""
        _plants(self, share, seed, kind, clear)
        self.version += 1
        return self

    def mow(self, pos=(0, 0), radius: float = 6.0) -> World:
        """Take away grass and flowers around (x, z), so that nothing covers what is filmed there."""
        x0, z0 = float(pos[0]), float(pos[-1])
        soft = np.array([i > 0 and _soft(n) and split(n)[0] not in ("water", "tide") for i, n in enumerate(self.names)])
        X, _, Z = self.size
        xx, zz = np.meshgrid(np.arange(X) + self.origin[0] + 0.5 - x0, np.arange(Z) + self.origin[2] + 0.5 - z0, indexing="ij")
        self.base[soft[self.base] & (np.hypot(xx, zz) <= radius)[:, None, :]] = 0
        self.version += 1
        return self

    # ------------------------------------------------------------------ made worlds
    @classmethod
    def flat(cls, size: int = 64, ground: str = "grass", *, under: str = "dirt", depth: int = 3, height: int = 24, biome: str = "plains", plants: float = 0.0, seed: int = 1) -> World:
        """A floor whose surface is y = 0. plants: share of the cells with grass and flowers (0.12 is a meadow)."""
        w = cls((size, height + depth, size), (-size // 2, -depth, -size // 2), biome)
        w.base[:, : depth - 1] = w._number(under)
        w.base[:, depth - 1] = w._number(ground)
        if plants:
            _plants(w, plants, seed, clear=5.0)
        w.version += 1
        return w

    @classmethod
    def terrain(cls, kind: str = "plains", size: int = 96, *, seed: int = 1, height: int = 40, hills: float | None = None, clear: float = 7.0) -> World:
        """A landscape. clear: radius around (0, 0) that stays flat, at y = 0, and almost without plants, to act on it.
        kinds: plains, forest, birch, taiga, snowy, desert, savanna, cherry, badlands, beach, mushroom, nether, end, superflat."""
        if kind not in KINDS:
            raise ValueError(f"no landscape {kind!r}: use {', '.join(KINDS)}")
        biome, top, under, tree, trees, plants, amp = KINDS[kind]
        amp = amp if hills is None else hills
        depth = 12
        g = np.arange(size) - size // 2 + 0.5
        xx, zz = np.meshgrid(g, g, indexing="ij")
        r = np.hypot(xx, zz)
        ease = np.clip((r - clear) / 14, 0, 1)
        h = _noise(size, seed, (34, 15, 7), (1.0, 0.4, 0.15)) * amp + amp * 0.35 * np.clip((r - clear) / 40, 0, 1.5)
        if kind == "beach":
            h = np.clip((xx * 0.12) + _noise(size, seed, (18,), (1.0,)), -5, 6) - 1
            ease = np.ones_like(ease)
        h = np.round(np.clip(h * ease, -depth + 5, height - 14)).astype(int)
        w = cls.land(h, top, under, {"nether": "netherrack", "end": "end_stone", "badlands": "hardened_clay", "desert": "sandstone"}.get(kind, "stone"), biome, height=height, depth=depth)
        yy, H = np.arange(height + depth)[None, :, None] - depth, h[:, None, :]
        if kind == "badlands":
            for i, band in enumerate(("orange_terracotta", "hardened_clay", "yellow_terracotta", "red_terracotta", "white_terracotta", "brown_terracotta")):
                w.base[(yy < H - 1) & ((yy + 30) % 6 == i)] = w._number(band)
        if kind == "beach":
            w.base[(yy >= H) & (yy < -1)] = w._number("water")
        w.version += 1
        rng = np.random.default_rng(seed)
        if trees:
            placed: list = []
            for _ in range(int(size * size * trees)):
                x, z = (int(v) for v in rng.integers(-size // 2 + 3, size // 2 - 3, 2))
                if math.hypot(x, z) < clear + 3 or any(abs(x - a) + abs(z - b) < 5 for a, b in placed):
                    continue
                placed.append((x, z))
                w.tree((x, int(h[x + size // 2, z + size // 2]), z), tree, int(rng.integers(4, 7)), seed)
        if plants:
            _plants(w, plants, seed, kind, clear)
        return w

    @classmethod
    def land(cls, heights: np.ndarray, top: str = "grass", under: str = "dirt", rock: str = "stone", biome: str = "plains", *, height: int = 40, depth: int = 12) -> World:
        """Ground of the heights that you give, one for each column (x, z), with its middle in (0, 0): top, three layers under it, and rock."""
        h = np.asarray(heights).astype(int)
        w = cls((h.shape[0], height + depth, h.shape[1]), (-h.shape[0] // 2, -depth, -h.shape[1] // 2), biome)
        yy, H = np.arange(height + depth)[None, :, None] - depth, h[:, None, :]
        r, t, u = w._number(rock), w._number(top), w._number(under)
        w.base[(yy < H - 4)] = r
        w.base[(yy >= H - 4) & (yy < H - 1)] = u
        w.base[yy == H - 1] = t
        w.version += 1
        return w

    # ------------------------------------------------------------------ reading
    def moments(self) -> list[float]:
        return sorted({c[0] for c in self.changes})

    def key(self, t: float) -> tuple:
        """Changes when the blocks do."""
        return id(self), self.version, sum(c[0] <= t + 1e-6 for c in self.changes)

    def cells(self, t: float) -> np.ndarray:
        ids = self.base.copy()
        for at, cell, n in sorted(self.changes, key=lambda x: x[0]):
            if at <= t + 1e-6:
                ids[cell] = n
        return ids

    def mesh(self, t: float, textures: Textures) -> tuple[Quads, np.ndarray, np.ndarray]:
        """(quads, sky light, block light) at the second t."""
        k = self.key(t)
        if self._cache.get("key") == k and self._cache.get("tx") is textures:
            return self._cache["out"]
        lib = self._cache.get("lib")
        if lib is None or lib.tx is not textures:
            lib = Library(textures, self.biome)
        cells = self.cells(t)
        names = np.array([lib.id(n) for n in self.names], np.int32)
        ids = names[cells]
        self._links(cells, ids, lib)
        start, mp, muv, mtint, meta, solid, opacity, light = lib.arrays()
        sky, blk = _spread(ids, opacity, light, True), _spread(ids, opacity, light, False)
        wet = np.array([split(n)[0] in ("water", "flowing_water", "seagrass", "kelp") or split(n)[0] in OWN and not lib.solid[i] for i, n in enumerate(lib.names)])
        o = np.array(self.origin, np.float32)
        none = np.zeros((0, 4, 3), np.float32)
        n = _mesh(ids, start, mp, muv, mtint, meta, solid, wet, sky, blk, o, none, none[..., :2], none, none[:, 0], np.zeros(0, np.int32), np.zeros(0, np.int32), True)
        q = Quads(np.empty((n, 4, 3), np.float32), np.empty((n, 4, 2), np.float32), np.empty((n, 4, 3), np.float32), np.empty((n, 4), np.float32), np.zeros((n, 4), np.float32),
                  np.empty(n, np.int32), np.empty(n, np.int32))
        _mesh(ids, start, mp, muv, mtint, meta, solid, wet, sky, blk, o, q.p, q.uv, q.light, q.tint, q.tex, q.flag, False)
        if self.rooms:
            q = Quads.join([q, self._under_walls(ids, solid, lib, sky, blk)])
        self._cache = {"key": k, "tx": textures, "lib": lib, "out": (q, sky, blk)}
        return self._cache["out"]

    def _under_walls(self, ids, solid, lib: Library, sky, blk) -> Quads:
        """The floor goes on under the walls of a room, which are not drawn when it is filmed through them."""
        p, uv, tint, tex, light = [], [], [], [], []
        o = np.array(self.origin)
        for lo, hi in self.rooms:
            a, b = lo - o, hi - o
            y = int(a[1])
            for x in range(max(0, a[0] - 3), min(self.size[0], b[0] + 3)):
                for z in range(max(0, a[2] - 3), min(self.size[2], b[2] + 12)):
                    if y < 1 or a[0] <= x < b[0] and a[2] <= z < b[2] or not solid[ids[x, y, z]]:
                        continue
                    near = (min(max(x, a[0]), b[0] - 1), y, min(max(z, a[2]), b[2] - 1))
                    for c, t, k, (tx, _, _, face) in lib.models[ids[x, y - 1, z]]:
                        if face == 1:
                            p.append(np.array(c) + (x, y - 1, z) + o)
                            uv.append(t)
                            tint.append(k)
                            tex.append(tx)
                            light.append(((sky[near] / 15, blk[near] / 15, 1.0),) * 4)
        return Quads.make(p, uv, tex, light=light, tint=tint, flag=NOSHADOW) if p else Quads.empty()

    def _links(self, cells: np.ndarray, ids: np.ndarray, lib: Library) -> None:
        """Fences, walls and panes join their neighbours, water and lava know if something is above, and tall plants have two halves."""
        solid = np.array(lib.solid)
        parsed = [split(n) for n in self.names]
        for n, (name, st) in enumerate(parsed):
            if linked(name) and "links" not in dict(st):
                for x, y, z in np.argwhere(cells == n):
                    links = ""
                    for d, dx, dz in (("n", 0, -1), ("s", 0, 1), ("w", -1, 0), ("e", 1, 0)):
                        a, c = x + dx, z + dz
                        if 0 <= a < self.size[0] and 0 <= c < self.size[2]:
                            other = parsed[cells[a, y, c]][0]
                            if solid[lib.ids[self.names[cells[a, y, c]]]] or (linked(other) and other.rsplit("_", 1)[-1] == name.rsplit("_", 1)[-1]) or other.endswith("fence_gate"):
                                links += d
                    ids[x, y, z] = lib.id(f"{name}[links={links or '-'}]")
            elif name in ("water", "lava", "tide") and (cells == n).any():
                at = cells == n
                above = np.zeros_like(at)
                above[:, :-1] = at[:, 1:]
                ids[at & above] = lib.id(f"{name}[top=no]")

    def light_at(self, pos, t: float, textures: Textures) -> tuple[float, float]:
        """(sky, block) light 0..1 in a point."""
        _, sky, blk = self.mesh(t, textures)
        c = self._cell(pos)
        if c is None:
            return 1.0, 0.0
        x, y, z = c
        best = (float(sky[c]) / 15, float(blk[c]) / 15)
        if best == (0.0, 0.0) and y + 1 < self.size[1]:
            best = (float(sky[x, y + 1, z]) / 15, float(blk[x, y + 1, z]) / 15)
        return best


KINDS = {
    "plains": ("plains", "grass", "dirt", "oak", 0.0016, 0.16, 7), "forest": ("forest", "grass", "dirt", "oak", 0.011, 0.10, 6), "birch": ("forest", "grass", "dirt", "birch", 0.010, 0.10, 6),
    "taiga": ("taiga", "grass", "dirt", "spruce", 0.009, 0.10, 9), "snowy": ("snowy", "snow", "dirt", "spruce", 0.004, 0.0, 9), "desert": ("desert", "sand", "sand", "", 0, 0.006, 5),
    "savanna": ("savanna", "grass", "dirt", "acacia", 0.002, 0.25, 5), "cherry": ("cherry", "grass", "dirt", "cherry", 0.006, 0.12, 8), "badlands": ("badlands", "red_sand", "red_sand", "", 0, 0.006, 16),
    "beach": ("ocean", "sand", "sand", "", 0, 0.0, 3), "mushroom": ("mushroom", "mycelium", "dirt", "", 0, 0.03, 6), "nether": ("plains", "netherrack", "netherrack", "", 0, 0.012, 10),
    "end": ("plains", "end_stone", "end_stone", "", 0, 0.0, 4), "superflat": ("plains", "grass", "dirt", "", 0, 0.0, 0),
}


def _soft(block: str) -> bool:
    from minecraftframes.blocks import CARPETS, PLANTS, TALL

    n = split(block)[0]
    if n in OWN:
        return n in soft_ones()
    return n in PLANTS or n in TALL or n in CARPETS or n.endswith(("_sapling", "_carpet")) or n in ("water", "torch", "pink_petals", "wildflowers", "waterlily", "vine")


# how much lower than a whole block one stands on them
LOW = {"grass_path": 1 / 16, "farmland": 1 / 16, "bed": 7 / 16, "chest": 2 / 16, "enchanting_table": 4 / 16, "soul_sand": 2 / 16, "campfire": 9 / 16, "soul_campfire": 9 / 16, "sculk_sensor": 0.5, "sculk_shrieker": 0.5}


def _open(block: str) -> bool:
    """One goes through it, or under it."""
    n, st = split(block)
    if n in OWN:                                                               # "trail" is not a rail
        return False
    return n in PASSED or n.endswith(("_door", "_button", "_pressure_plate", "lantern", "candle", "torch", "rail", "_sign", "chain", "bell")) and n != "seaLantern" or n == "pointed_dripstone" or (
        n.endswith("trapdoor") and dict(st).get("open") == "true") or n.endswith("fence_gate") and dict(st).get("open") == "true"


PASSED = {"ladder", "lever", "painting", "redstone_wire", "sculk_vein", "glow_lichen", "portal", "end_rod", "lava", "flowing_water", "tripWire", "light_block", "lightning_rod", "scaffolding", "flower_pot"}


def _plants(w: World, share: float, seed: int, kind: str = "plains", clear: float = 0.0) -> None:
    """Few and low ones where it is acted: between the camera and a mob, a clump of grass covers the whole picture."""
    rng = np.random.default_rng(seed + 5)
    mix = {"desert": ["deadbush", "cactus"], "badlands": ["deadbush", "cactus"], "mushroom": ["red_mushroom", "brown_mushroom"], "nether": ["fire", "crimson_roots", "crimson_fungus"],
           "cherry": ["short_grass", "short_grass", "pink_petals", "pink_tulip"], "taiga": ["fern", "short_grass", "large_fern"], "savanna": ["short_grass", "tall_grass"]}.get(
               kind, ["short_grass"] * 9 + ["dandelion", "poppy", "tall_grass", "azure_bluet", "oxeye_daisy", "cornflower"])
    ground = {w._numbers.get(b) for b in ("grass", "grass_block", "sand", "red_sand", "mycelium", "netherrack")} - {None}
    X, Y, Z = w.size
    for x, z in zip(*np.nonzero(rng.random((X, Z)) < share), strict=True):
        col = np.nonzero(w.base[x, :, z])[0]
        if not len(col) or col[-1] + 2 >= Y or w.base[x, col[-1], z] not in ground:
            continue
        p = mix[int(rng.integers(len(mix)))]
        y = col[-1] + 1
        near_act = math.hypot(x + w.origin[0], z + w.origin[2]) / max(clear, 1e-6)
        if near_act < 1 and (rng.random() > 0.3 or near_act < 0.4 or p in ("tall_grass", "large_fern", "cactus", "fire")):
            continue
        if p == "cactus":
            near = w.base[max(0, x - 1) : x + 2, y, max(0, z - 1) : z + 2]
            if not near.any():
                w.base[x, y : y + int(rng.integers(1, 4)), z] = w._number("cactus")
            continue
        w.base[x, y, z] = w._number(p)
        if p in ("tall_grass", "large_fern"):
            w.base[x, y + 1, z] = w._number(f"{p}[half=upper]")


def _noise(n: int, seed: int, scales, weights) -> np.ndarray:
    """Smooth hills, about -1..1."""
    rng = np.random.default_rng(seed)
    out = np.zeros((n, n))
    for s, w in zip(scales, weights, strict=True):
        k = int(n / s) + 3
        g = rng.uniform(-1, 1, (k, k))
        a = np.arange(n) / s
        i, f = a.astype(int), a % 1
        f = f * f * (3 - 2 * f)
        row = g[i][:, i] * (1 - f)[:, None] * (1 - f)[None] + g[i + 1][:, i] * f[:, None] * (1 - f)[None] + g[i][:, i + 1] * (1 - f)[:, None] * f[None] + g[i + 1][:, i + 1] * f[:, None] * f[None]
        out += w * row
    return out
