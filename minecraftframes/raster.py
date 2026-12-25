"""The 3D engine: a software rasterizer in numba. No GPU, no browser and no drivers, so every machine draws the same pixels.

Geometry is a soup of quads (`Quads`). `draw` finds what each sample sees, then lights it once: sun with soft shadows, sky light and
block light of the world, ambient occlusion, point lights, fog, sky, clouds and water. Everything is computed in linear light.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from numba import njit, prange

CUTOUT, BLEND, GLOW, TWOSIDED, FLAT, WATER, NOSHADOW = 1, 2, 4, 8, 16, 32, 64
MIPS = 5
BANDS = 64
_LINEAR = (np.arange(256) / 255) ** 2.2                # a texel byte as linear light: a table costs less than a power per sample
# `_shade` runs for every sample of every frame: nothing in it may ask for memory (no np.empty, np.zeros or new arrays).


class Textures:
    """All the images in one buffer, with their smaller copies, so that far surfaces do not shimmer."""

    def __init__(self) -> None:
        self.names: dict = {}
        self.parts: list[np.ndarray] = []
        self.size = 0
        self.table: list[list[tuple[int, int, int]]] = []
        self.anims: dict[int, tuple[int, float, list[int]]] = {}
        self._packed = None

    def add(self, key, image: np.ndarray) -> int:
        """The number of an RGBA uint8 image. The same key is the same texture."""
        if key in self.names:
            return self.names[key]
        a = np.asarray(image, np.uint8)
        levels = []
        cur = a.astype(np.float32)
        for m in range(MIPS):
            if m:
                h, w = cur.shape[:2]
                if h % 2 or w % 2 or min(h, w) < 2:
                    levels.append(levels[-1])
                    continue
                al = cur[..., 3:] + 1e-3
                rgb = ((cur[..., :3] / 255) ** 2.2 * al).reshape(h // 2, 2, w // 2, 2, 3).sum((1, 3))
                s = al.reshape(h // 2, 2, w // 2, 2, 1).sum((1, 3))
                cur = np.concatenate([(rgb / s) ** (1 / 2.2) * 255, s / 4], -1)
            flat = np.clip(cur + 0.5 * (m > 0), 0, 255).astype(np.uint8)
            levels.append((self.size, flat.shape[1], flat.shape[0]))
            self.parts.append(flat.reshape(-1, 4))
            self.size += flat.shape[0] * flat.shape[1]
        self.names[key] = len(self.table)
        self.table.append(levels)
        self._packed = None
        return self.names[key]

    def add_strip(self, key, image: np.ndarray, ticks: float = 1, frames: list[int] | None = None) -> int:
        """An animated texture: a column of square frames, as the game keeps them."""
        if key in self.names:
            return self.names[key]
        w = image.shape[1]
        n = max(1, image.shape[0] // w)
        ids = [self.add((key, i), image[i * w : (i + 1) * w]) for i in range(n)]
        self.names[key] = ids[0]
        if n > 1:
            self.anims[ids[0]] = (n, max(ticks, 1) / 20, [ids[f % n] for f in (frames or range(n))])
        return ids[0]

    def pack(self, t: float) -> tuple[np.ndarray, np.ndarray]:
        """(pixels, table) at the second t."""
        if self._packed is None:
            parts = self.parts or [np.zeros((1, 4), np.uint8)]                 # a scene with only the sky and texts has no texture
            self._packed = (np.concatenate(parts), np.array(self.table or [[(0, 1, 1)] * MIPS], np.int64))
        pix, tab = self._packed
        if self.anims:
            tab = tab.copy()
            for first, (_, sec, order) in self.anims.items():
                tab[first] = self._packed[1][order[int(t / sec) % len(order)]]
        return pix, tab


_FIELDS = (("p", (4, 3), np.float32), ("uv", (4, 2), np.float32), ("light", (4, 3), np.float32), ("tint", (4,), np.float32), ("over", (4,), np.float32),
           ("tex", (), np.int32), ("flag", (), np.int32))


@dataclass
class Quads:
    """p: corners, counter-clockwise from outside. uv: texels. light: sky, block and ambient occlusion, 0..1. tint: colour and opacity. over: a colour laid on top and its share."""

    p: np.ndarray
    uv: np.ndarray
    light: np.ndarray
    tint: np.ndarray
    over: np.ndarray
    tex: np.ndarray
    flag: np.ndarray

    @classmethod
    def make(cls, p, uv, tex, *, light=(1.0, 0.0, 1.0), tint=(1, 1, 1, 1), over=(0, 0, 0, 0), flag=0) -> Quads:
        p = np.asarray(p, np.float32).reshape(-1, 4, 3)
        n = len(p)
        return cls(p, np.broadcast_to(np.asarray(uv, np.float32), (n, 4, 2)), np.broadcast_to(np.asarray(light, np.float32), (n, 4, 3)),
                   np.broadcast_to(np.asarray(tint, np.float32), (n, 4)), np.broadcast_to(np.asarray(over, np.float32), (n, 4)),
                   np.broadcast_to(np.asarray(tex, np.int32), (n,)), np.broadcast_to(np.asarray(flag, np.int32), (n,)))

    @classmethod
    def empty(cls) -> Quads:
        return cls(*(np.zeros((0, *s), t) for _, s, t in _FIELDS))

    @classmethod
    def join(cls, parts: list[Quads]) -> Quads:
        parts = [q for q in parts if len(q)]
        if not parts:
            return cls.empty()
        return parts[0] if len(parts) == 1 else cls(*(np.concatenate([getattr(q, k) for q in parts]) for k, _, _ in _FIELDS))

    def __len__(self) -> int:
        return len(self.p)

    def moved(self, m: np.ndarray) -> Quads:
        """The same quads through a 4x4 matrix."""
        p = (self.p @ m[:3, :3].T.astype(np.float32) + m[:3, 3].astype(np.float32)).astype(np.float32)
        if np.linalg.det(m[:3, :3]) < 0:
            return Quads(p[:, ::-1], self.uv[:, ::-1], self.light[:, ::-1], self.tint, self.over, self.tex, self.flag)
        return Quads(p, self.uv, self.light, self.tint, self.over, self.tex, self.flag)

    def with_(self, **changes) -> Quads:
        out = {k: getattr(self, k) for k, _, _ in _FIELDS}
        n = len(self)
        for k, v in changes.items():
            shape, kind = next((s, t) for name, s, t in _FIELDS if name == k)
            out[k] = np.broadcast_to(np.asarray(v, kind), (n, *shape))
        return Quads(**out)


@dataclass
class Sky:
    """The light of a moment. Colours are linear."""

    sun_dir: tuple = (0.4, 0.8, 0.3)
    sun: tuple = (2.6, 2.3, 1.9)
    ambient: tuple = (0.62, 0.78, 1.05)
    zenith: tuple = (0.12, 0.30, 0.85)
    horizon: tuple = (0.55, 0.75, 1.0)
    torch: tuple = (2.1, 1.15, 0.5)
    floor: tuple = (0.035, 0.04, 0.055)
    fog: tuple = (0.55, 0.75, 1.0)
    fog_start: float = 40.0
    fog_end: float = 140.0
    stars: float = 0.0
    disc: float = 1.0                          # the sun of the sky; the moon when it is negative
    clouds: float = 0.75
    cloud_y: float = 60.0
    shadow: float = 1.0
    under: float = 0.0                         # 1 = the camera is under water
    points: list = field(default_factory=list)  # (x, y, z, r, g, b, radius)


@njit(cache=True)
def _setup(p, uv, light, flag, M, W, H, out, info, only_blend):
    """Project, clip by the near plane and cull. out[k]: 3 vertices x (sx, sy, 1/w, then u, v, sky, block, ao, x, y, z, all over w)."""
    near = 0.05
    k = 0
    cx = np.zeros((4, 12))
    cl = np.zeros((5, 12))
    for q in range(len(p)):
        blend = (flag[q] & BLEND) != 0
        if blend != only_blend:
            continue
        lo = True
        x0 = y0 = 0
        for i in range(4):
            X, Y, Z = p[q, i, 0], p[q, i, 1], p[q, i, 2]
            a = M[0, 0] * X + M[0, 1] * Y + M[0, 2] * Z + M[0, 3]
            b = M[1, 0] * X + M[1, 1] * Y + M[1, 2] * Z + M[1, 3]
            w = M[2, 0] * X + M[2, 1] * Y + M[2, 2] * Z + M[2, 3]
            cx[i, 0], cx[i, 1], cx[i, 2] = a, b, w
            cx[i, 3], cx[i, 4] = uv[q, i, 0], uv[q, i, 1]
            cx[i, 5], cx[i, 6], cx[i, 7] = light[q, i, 0], light[q, i, 1], light[q, i, 2]
            cx[i, 8], cx[i, 9], cx[i, 10] = X, Y, Z
            if w > near:
                lo = False
            x0 += (a > w) - (a < -w)
            y0 += (b > w) - (b < -w)
        if lo or abs(x0) == 4 or abs(y0) == 4:
            continue
        ao = (cx[0, 7] + cx[2, 7] < cx[1, 7] + cx[3, 7]) * 1                    # the diagonal that keeps the occlusion round
        for h in range(2):
            i0, i1, i2 = ao, (1 + h + ao) % 4, (2 + h + ao) % 4
            n = 0
            idx = (i0, i1, i2)
            for e in range(3):
                A, B = cx[idx[e]], cx[idx[(e + 1) % 3]]
                if A[2] > near:
                    cl[n] = A
                    n += 1
                if (A[2] > near) != (B[2] > near):
                    s = (near * 1.0001 - A[2]) / (B[2] - A[2])
                    cl[n] = A + (B - A) * s
                    n += 1
            for j in range(1, n - 1):
                if k >= len(out):
                    return k
                for v, src in enumerate((0, j, j + 1)):
                    iw = 1 / cl[src, 2]
                    out[k, v, 0] = (cl[src, 0] * iw + 1) * 0.5 * W
                    out[k, v, 1] = (1 - cl[src, 1] * iw) * 0.5 * H
                    out[k, v, 2] = iw
                    for c in range(3, 11):
                        out[k, v, c] = cl[src, c] * iw
                t = out[k]
                area = (t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1])
                if abs(area) < 1e-9 or (area > 0 and not flag[q] & TWOSIDED):
                    continue
                if area < 0:
                    for c in range(11):
                        tmp = t[1, c]
                        t[1, c] = t[2, c]
                        t[2, c] = tmp
                ymin = min(t[0, 1], t[1, 1], t[2, 1])
                ymax = max(t[0, 1], t[1, 1], t[2, 1])
                xmin = min(t[0, 0], t[1, 0], t[2, 0])
                xmax = max(t[0, 0], t[1, 0], t[2, 0])
                if ymax < 0 or ymin > H or xmax < 0 or xmin > W:
                    continue
                info[k, 0] = q
                info[k, 1] = max(0, int(math.ceil(ymin - 0.5)))
                info[k, 2] = min(H - 1, int(math.floor(ymax - 0.5)))
                info[k, 3] = max(0, int(math.ceil(xmin - 0.5)))
                info[k, 4] = min(W - 1, int(math.floor(xmax - 0.5)))
                k += 1
    return k


@njit(cache=True, inline="always")
def _alpha(pix, tab, tex, u, v):
    off, w, h = tab[tex, 0, 0], tab[tex, 0, 1], tab[tex, 0, 2]
    return pix[off + (int(math.floor(v)) % h) * w + int(math.floor(u)) % w, 3]


@njit(cache=True, parallel=True)
def _depth(tri, info, n, tex, flag, pix, tab, W, H, zbuf, ids):
    """What each sample sees: the nearest triangle."""
    zbuf[:] = 0
    ids[:] = -1
    for band in prange(BANDS):
        for k in range(n):
            y0, y1 = info[k, 1] + (band - info[k, 1]) % BANDS, info[k, 2]
            if y0 > y1:
                continue
            t = tri[k]
            ax, ay, bx, by, cx, cy = t[0, 0], t[0, 1], t[1, 0], t[1, 1], t[2, 0], t[2, 1]
            inv = 1 / ((bx - ax) * (cy - ay) - (cx - ax) * (by - ay))
            q = info[k, 0]
            cut = (flag[q] & CUTOUT) != 0
            dw0, dw1 = -(cy - by) * inv, -(ay - cy) * inv
            for y in range(y0, y1 + 1, BANDS):
                py, px = y + 0.5, info[k, 3] + 0.5
                w0 = ((cx - bx) * (py - by) - (cy - by) * (px - bx)) * inv
                w1 = ((ax - cx) * (py - cy) - (ay - cy) * (px - cx)) * inv
                for x in range(info[k, 3], info[k, 4] + 1):
                    w2 = 1 - w0 - w1
                    if w0 >= -1e-9 and w1 >= -1e-9 and w2 >= -1e-9:
                        z = w0 * t[0, 2] + w1 * t[1, 2] + w2 * t[2, 2]
                        if z > zbuf[y, x]:
                            ok = True
                            if cut:
                                u = (w0 * t[0, 3] + w1 * t[1, 3] + w2 * t[2, 3]) / z
                                v = (w0 * t[0, 4] + w1 * t[1, 4] + w2 * t[2, 4]) / z
                                ok = _alpha(pix, tab, tex[q], u, v) > 100
                            if ok:
                                zbuf[y, x] = z
                                ids[y, x] = k
                    w0 += dw0
                    w1 += dw1


@njit(cache=True, parallel=True)
def _shadow(p, uv, tex, flag, pix, tab, M, size, depth):
    """Distance to the sun of the nearest surface, seen from it. Keeps what `depth` already holds."""
    bands = 16
    n = len(p)
    s = np.empty((n, 4, 3))
    for q in prange(n):
        for i in range(4):
            for r in range(3):
                s[q, i, r] = M[r, 0] * p[q, i, 0] + M[r, 1] * p[q, i, 1] + M[r, 2] * p[q, i, 2] + M[r, 3]
    for b in prange(bands):
        lo, hi = size * b // bands, size * (b + 1) // bands - 1
        for q in range(n):
            if flag[q] & (BLEND | NOSHADOW):
                continue
            ys0, ys1 = min(s[q, 0, 1], s[q, 1, 1], s[q, 2, 1], s[q, 3, 1]), max(s[q, 0, 1], s[q, 1, 1], s[q, 2, 1], s[q, 3, 1])
            if ys1 < lo or ys0 > hi + 1:
                continue
            for h in range(2):
                i, j, k = 0, 1 + h, 2 + h
                ax, ay, bx, by, cx, cy = s[q, i, 0], s[q, i, 1], s[q, j, 0], s[q, j, 1], s[q, k, 0], s[q, k, 1]
                area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
                if abs(area) < 1e-9:
                    continue
                inv = 1 / area
                x0, x1 = max(0, int(math.ceil(min(ax, bx, cx) - 0.5))), min(size - 1, int(math.floor(max(ax, bx, cx) - 0.5)))
                y0, y1 = max(lo, int(math.ceil(min(ay, by, cy) - 0.5))), min(hi, int(math.floor(max(ay, by, cy) - 0.5)))
                for y in range(y0, y1 + 1):
                    for x in range(x0, x1 + 1):
                        px, py = x + 0.5, y + 0.5
                        w0 = ((cx - bx) * (py - by) - (cy - by) * (px - bx)) * inv
                        w1 = ((ax - cx) * (py - cy) - (ay - cy) * (px - cx)) * inv
                        w2 = 1 - w0 - w1
                        if w0 < 0 or w1 < 0 or w2 < 0:
                            continue
                        z = w0 * s[q, i, 2] + w1 * s[q, j, 2] + w2 * s[q, k, 2]
                        if z >= depth[y, x]:
                            continue
                        if flag[q] & CUTOUT:
                            u = w0 * uv[q, i, 0] + w1 * uv[q, j, 0] + w2 * uv[q, k, 0]
                            v = w0 * uv[q, i, 1] + w1 * uv[q, j, 1] + w2 * uv[q, k, 1]
                            if _alpha(pix, tab, tex[q], u, v) <= 100:
                                continue
                        depth[y, x] = z


@njit(cache=True, inline="always")
def _hash(x, y):
    n = (x * 374761393 + y * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535


@njit(cache=True)
def _sky(dx, dy, dz, S, cloud, sunpix, moonpix, eye, t, out):
    """Colour of the sky in a direction. S: the numbers of `Sky`, in the order of `draw`."""
    up = max(dy, 0.0)
    k = (1 - up) ** 5 * 0.9 + 0.1 * (1 - up)
    glow = max(dx * S[0] + dy * S[1] + dz * S[2], 0.0)
    for c in range(3):
        out[c] = S[9 + c] * (1 - k) + S[12 + c] * k
    if S[24] > 0 and dy > 0:                                                   # stars: small squares on a cube around
        m = max(abs(dx), abs(dy), abs(dz))
        a, b = dx / m, (dz if abs(dy) == m else dy) / m
        if abs(dx) == m:
            a = dz / m + 3
        gx, gy = int(math.floor(a * 70)), int(math.floor(b * 70))
        r = _hash(gx + 517, gy + 91)
        if r > 0.985 and abs(a * 70 - gx - 0.5) < 0.13 + 0.12 * _hash(gy, gx) and abs(b * 70 - gy - 0.5) < 0.13 + 0.12 * _hash(gy, gx):
            tw = 0.65 + 0.35 * math.sin(t * 2 + r * 4000)
            for c in range(3):
                out[c] += S[24] * tw * min(1.0, dy * 4)
    if S[25] != 0:
        halo = glow**250 * 0.5 + glow**24 * 0.12
        for c in range(3):
            out[c] += S[3 + c] * halo * abs(S[25]) * (0.25 if S[25] < 0 else 1)
        if glow > 0.9:                                                         # the square disc
            ax, _ay, az = S[2], 0.0, -S[0]
            n = math.sqrt(ax * ax + az * az) + 1e-9
            ax, az = ax / n, az / n
            bx, by, bz = S[1] * az, S[2] * ax - S[0] * az, -S[1] * ax
            size = 0.13 if S[25] > 0 else 0.10
            u, v = (dx * ax + dz * az) / glow / size, (dx * bx + dy * by + dz * bz) / glow / size
            if abs(u) < 1 and abs(v) < 1:
                im = sunpix if S[25] > 0 else moonpix
                h, w = im.shape[:2]
                px = im[min(h - 1, int((v + 1) / 2 * h)), min(w - 1, int((u + 1) / 2 * w))]
                for c in range(3):
                    out[c] += (px[c] / 255) ** 2.2 * (6.0 if S[25] > 0 else 1.6)
    if S[26] > 0 and dy > 0.015 and S[27] > eye[1]:                            # the flat clouds of the game
        d = (S[27] - eye[1]) / dy
        u, v = (eye[0] + dx * d + t * 1.2) / 12, (eye[2] + dz * d) / 12
        if cloud[int(math.floor(v)) % cloud.shape[0], int(math.floor(u)) % cloud.shape[1], 3] > 100:
            a = S[26] * min(1.0, max(0.0, dy - 0.015) * 7)
            for c in range(3):
                out[c] += ((S[6 + c] + S[3 + c] * 0.28) * 0.85 - out[c]) * a


@njit(cache=True)
def _shade(t, w0, w1, w2, q, tex, flag, tint, over, nrm, dens, pix, tab, shadow, SM, S, pts, eye, angle, sec, cloud, sunpix, moonpix, out):
    """Light of one point of a triangle, in out[0:3], and its opacity in out[3]."""
    z = w0 * t[0, 2] + w1 * t[1, 2] + w2 * t[2, 2]
    tu = (w0 * t[0, 3] + w1 * t[1, 3] + w2 * t[2, 3]) / z
    tv = (w0 * t[0, 4] + w1 * t[1, 4] + w2 * t[2, 4]) / z
    X = (w0 * t[0, 8] + w1 * t[1, 8] + w2 * t[2, 8]) / z
    Y = (w0 * t[0, 9] + w1 * t[1, 9] + w2 * t[2, 9]) / z
    Z = (w0 * t[0, 10] + w1 * t[1, 10] + w2 * t[2, 10]) / z
    vx, vy, vz = X - eye[0], Y - eye[1], Z - eye[2]
    dist = math.sqrt(vx * vx + vy * vy + vz * vz) + 1e-9
    vx, vy, vz = vx / dist, vy / dist, vz / dist
    nx, ny, nz = nrm[q, 0], nrm[q, 1], nrm[q, 2]
    facing = -(nx * vx + ny * vy + nz * vz)
    if facing < 0:
        nx, ny, nz, facing = -nx, -ny, -nz, -facing
    f = flag[q]
    step = dist * angle * dens[q] / max(facing, 0.25)
    m = 0 if step < 1.5 else min(MIPS - 1, int(math.log2(step) + 0.5))
    base = tab[tex[q], 0]
    off, w, h = tab[tex[q], m, 0], tab[tex[q], m, 1], tab[tex[q], m, 2]
    tx = pix[off + int((math.floor(tv) % base[2]) * h // base[2]) * w + int((math.floor(tu) % base[1]) * w // base[1])]
    out[3] = tx[3] / 255 * tint[q, 3]
    col = ((_LINEAR[tx[0]] * tint[q, 0]) * (1 - over[q, 3]) + over[q, 0] * over[q, 3],
           (_LINEAR[tx[1]] * tint[q, 1]) * (1 - over[q, 3]) + over[q, 1] * over[q, 3],
           (_LINEAR[tx[2]] * tint[q, 2]) * (1 - over[q, 3]) + over[q, 2] * over[q, 3])
    sky = min(max((w0 * t[0, 5] + w1 * t[1, 5] + w2 * t[2, 5]) / z, 0.0), 1.0)
    blk = min(max((w0 * t[0, 6] + w1 * t[1, 6] + w2 * t[2, 6]) / z, 0.0), 1.0)
    ao = (w0 * t[0, 7] + w1 * t[1, 7] + w2 * t[2, 7]) / z
    if f & GLOW:
        for c in range(3):
            out[c] = col[c] * 1.9
    else:
        lit = 0.0
        ndl = nx * S[0] + ny * S[1] + nz * S[2]
        if f & FLAT:
            ndl = 0.72
        if ndl > 0 and sky > 0.01:
            lit = 1.0
            if S[28] > 0:
                px, py, pz = X + nx * 0.06, Y + ny * 0.06, Z + nz * 0.06
                sx = SM[0, 0] * px + SM[0, 1] * py + SM[0, 2] * pz + SM[0, 3]
                sy = SM[1, 0] * px + SM[1, 1] * py + SM[1, 2] * pz + SM[1, 3]
                sz = SM[2, 0] * px + SM[2, 1] * py + SM[2, 2] * pz + SM[2, 3] - 0.03 - (0.12 if f & FLAT else 0.0)
                n = shadow.shape[0]
                if 2 < sx < n - 3 and 2 < sy < n - 3:
                    gx, gy = sx - 0.5, sy - 0.5
                    ix, iy = int(gx), int(gy)
                    fx, fy = gx - ix, gy - iy
                    s = 0.0
                    for j in range(-1, 3):
                        wy = (1 - fy if j == -1 else fy if j == 2 else 1.0)
                        for i in range(-1, 3):
                            wx = (1 - fx if i == -1 else fx if i == 2 else 1.0)
                            if shadow[iy + j, ix + i] > sz:
                                s += wx * wy
                    lit = 1 - S[28] * (1 - s / 9)
            lit *= min(ndl * 1.15, 1.0) * min(1.0, sky * 1.6)
        side = 1.0 if f & FLAT else 0.78 + 0.22 * ny + 0.06 * abs(nx)
        amb = ao * side
        sk = (1.0 if sky == 1.0 else 0.0 if sky == 0.0 else sky**1.7) * amb      # open sky and no torch are the most common
        bl = (0.0 if blk == 0.0 else blk**2.1) * (0.55 + 0.45 * ao)
        r, g, b = 0.0, 0.0, 0.0
        for i in range(len(pts)):
            lx, ly, lz = pts[i, 0] - X, pts[i, 1] - Y, pts[i, 2] - Z
            d = math.sqrt(lx * lx + ly * ly + lz * lz) + 1e-6
            if d < pts[i, 6]:
                k = (1 - d / pts[i, 6]) ** 2 * (0.35 + 0.65 * max(0.0, (lx * nx + ly * ny + lz * nz) / d))
                r += pts[i, 3] * k
                g += pts[i, 4] * k
                b += pts[i, 5] * k
        out[0] = col[0] * (S[3] * lit + S[6] * sk + S[15] * bl + S[18] * amb + r)
        out[1] = col[1] * (S[4] * lit + S[7] * sk + S[16] * bl + S[19] * amb + g)
        out[2] = col[2] * (S[5] * lit + S[8] * sk + S[17] * bl + S[20] * amb + b)
        if f & WATER:
            wv = 0.05 * (math.sin(X * 2.1 + sec * 1.7) + math.sin(Z * 2.7 - sec * 1.3 + X))
            rx, ry, rz = vx - 2 * (vx * nx + vy * ny + vz * nz) * nx + wv, vy - 2 * (vx * nx + vy * ny + vz * nz) * ny, vz - 2 * (vx * nx + vy * ny + vz * nz) * nz + wv
            n = math.sqrt(rx * rx + ry * ry + rz * rz)
            fres = (0.06 + 0.94 * (1 - facing) ** 4) * sky
            ref = out[4:]                                                      # the second half of `out` is scratch
            _sky(rx / n, abs(ry / n), rz / n, S, cloud, sunpix, moonpix, eye, sec, ref)
            for c in range(3):
                out[c] = out[c] * (1 - fres) + ref[c] * fres
            out[3] = min(1.0, out[3] + fres * 0.6)
    fog = min(max((dist - S[29]) / max(S[30] - S[29], 1e-6), 0.0), 1.0)
    if fog > 0:
        fog = fog * fog * (3 - 2 * fog)
        for c in range(3):
            out[c] += (S[21 + c] - out[c]) * fog


@njit(cache=True, parallel=True)
def _light(tri, ids, tex, flag, tint, over, nrm, dens, info, pix, tab, shadow, SM, S, pts, eye, R, fx, fy, W, H, sec, cloud, sunpix, moonpix, img):
    angle = 2 * fy / H
    for band in prange(BANDS):                                                 # every BANDS-th row: sky rows are cheap and ground rows dear, so each thread gets of both
        out = np.empty(8)
        for i in range((H - band + BANDS - 1) // BANDS * W):
            y, x = band + i // W * BANDS, i % W
            k = ids[y, x]
            if k < 0:
                a, b = ((x + 0.5) / W * 2 - 1) * fx, (1 - (y + 0.5) / H * 2) * fy
                dx, dy, dz = R[0, 0] * a + R[1, 0] * b + R[2, 0], R[0, 1] * a + R[1, 1] * b + R[2, 1], R[0, 2] * a + R[1, 2] * b + R[2, 2]
                n = 1 / math.sqrt(dx * dx + dy * dy + dz * dz)
                if S[31] > 0:
                    out[0], out[1], out[2] = S[21], S[22], S[23]
                else:
                    _sky(dx * n, dy * n, dz * n, S, cloud, sunpix, moonpix, eye, sec, out)
            else:
                t = tri[k]
                ax, ay, bx, by, cx, cy = t[0, 0], t[0, 1], t[1, 0], t[1, 1], t[2, 0], t[2, 1]
                inv = 1 / ((bx - ax) * (cy - ay) - (cx - ax) * (by - ay))
                px, py = x + 0.5, y + 0.5
                w0 = ((cx - bx) * (py - by) - (cy - by) * (px - bx)) * inv
                w1 = ((ax - cx) * (py - cy) - (ay - cy) * (px - cx)) * inv
                _shade(t, w0, w1, 1 - w0 - w1, info[k, 0], tex, flag, tint, over, nrm, dens, pix, tab, shadow, SM, S, pts, eye, angle, sec, cloud, sunpix, moonpix, out)
            img[y, x, 0], img[y, x, 1], img[y, x, 2] = out[0], out[1], out[2]


@njit(cache=True, parallel=True)
def _blend(tri, order, tex, flag, tint, over, nrm, dens, info, pix, tab, shadow, SM, S, pts, eye, fy, W, H, sec, cloud, sunpix, moonpix, zbuf, img):
    angle = 2 * fy / H
    for band in prange(BANDS):
        out = np.empty(8)
        for k in order:
            y0, y1 = info[k, 1] + (band - info[k, 1]) % BANDS, info[k, 2]     # the rows of this triangle that are of this band
            if y0 > y1:
                continue
            t = tri[k]
            ax, ay, bx, by, cx, cy = t[0, 0], t[0, 1], t[1, 0], t[1, 1], t[2, 0], t[2, 1]
            inv = 1 / ((bx - ax) * (cy - ay) - (cx - ax) * (by - ay))
            for y in range(y0, y1 + 1, BANDS):
                for x in range(info[k, 3], info[k, 4] + 1):
                    px, py = x + 0.5, y + 0.5
                    w0 = ((cx - bx) * (py - by) - (cy - by) * (px - bx)) * inv
                    w1 = ((ax - cx) * (py - cy) - (ay - cy) * (px - cx)) * inv
                    w2 = 1 - w0 - w1
                    if w0 < 0 or w1 < 0 or w2 <= 0:                            # one edge open: the two halves of a quad never share a sample
                        continue
                    if w0 * t[0, 2] + w1 * t[1, 2] + w2 * t[2, 2] <= zbuf[y, x]:
                        continue
                    _shade(t, w0, w1, w2, info[k, 0], tex, flag, tint, over, nrm, dens, pix, tab, shadow, SM, S, pts, eye, angle, sec, cloud, sunpix, moonpix, out)
                    for c in range(3):
                        img[y, x, c] += (out[c] - img[y, x, c]) * out[3]


@njit(cache=True, parallel=True)
def _resolve(img, s, W, H, out):
    for y in prange(H):
        for x in range(W):
            for c in range(3):
                a = 0.0
                for j in range(s):
                    for i in range(s):
                        v = img[y * s + j, x * s + i, c]
                        a += min(v, 4.0)
                out[y, x, c] = a / (s * s)


def look_at(eye, target, roll: float = 0.0) -> np.ndarray:
    """Rows: right, up and forward of a camera."""
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    f = target - eye
    f /= np.linalg.norm(f) + 1e-12
    up = np.array([0.0, 1.0, 0.0]) if abs(f[1]) < 0.9995 else np.array([0.0, 0.0, -1.0 if f[1] > 0 else 1.0]) * -1
    r = np.cross(f, up)
    r /= np.linalg.norm(r) + 1e-12
    u = np.cross(r, f)
    if roll:
        c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll))
        r, u = r * c + u * s, u * c - r * s
    return np.stack([r, u, f])


class Engine:
    """Keeps the buffers between frames, and the shadows of what does not move."""

    def __init__(self, width: int, height: int, *, samples: int = 2, shadow_size: int = 2048) -> None:
        self.W, self.H, self.s = width, height, samples
        w, h = width * samples, height * samples
        self.z, self.ids, self.img = np.zeros((h, w), np.float32), np.zeros((h, w), np.int32), np.zeros((h, w, 3), np.float32)
        self.out = np.zeros((height, width, 3), np.float32)
        self.shadow_size = shadow_size
        self._still = None

    def _sun_matrix(self, sky: Sky, centre, radius: float) -> np.ndarray:
        d = np.asarray(sky.sun_dir, float)
        d /= np.linalg.norm(d)
        R = look_at(d, (0, 0, 0))
        k = self.shadow_size / (2 * radius)
        M = np.zeros((3, 4))
        M[0, :3], M[1, :3], M[2, :3] = R[0] * k, R[1] * k, R[2]
        c = np.asarray(centre, float)
        M[0, 3], M[1, 3] = self.shadow_size / 2 - round(M[0, :3] @ c), self.shadow_size / 2 - round(M[1, :3] @ c)      # whole texels: a camera that moves does not make the edges crawl
        return M

    def draw(self, still: Quads, moving: Quads, textures: Textures, sky: Sky, *, eye, basis: np.ndarray, fov: float, t: float = 0.0, still_key=None,
             shadow_centre=(0, 0, 0), shadow_radius: float = 40.0, sky_images=None, seen=None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(linear picture (H, W, 3), projection matrix, depth). fov: vertical, degrees. seen: which of the still quads are drawn; the others only make shadow."""
        w, h = self.W * self.s, self.H * self.s
        pix, tab = textures.pack(t)
        fy = math.tan(math.radians(fov) / 2)
        fx = fy * self.W / self.H
        eye = np.asarray(eye, float)
        M = np.zeros((3, 4))
        M[0, :3], M[1, :3], M[2, :3] = basis[0] / fx, basis[1] / fy, basis[2]
        M[:, 3] = -M[:, :3] @ eye
        SM = self._sun_matrix(sky, shadow_centre, shadow_radius)
        if sky.shadow > 0:
            key = (still_key, SM.tobytes())
            if self._still is None or still_key is None or self._still[0] != key:
                d = np.full((self.shadow_size, self.shadow_size), 1e9, np.float32)
                _shadow(still.p, still.uv, still.tex, still.flag, pix, tab, SM, self.shadow_size, d)
                self._still = (key, d)
            shadow = self._still[1]
            if len(moving):
                shadow = shadow.copy()
                _shadow(moving.p, moving.uv, moving.tex, moving.flag, pix, tab, SM, self.shadow_size, shadow)
        else:
            shadow = np.zeros((4, 4), np.float32)
        if seen is not None:
            still = Quads(*(getattr(still, k)[seen] for k, _, _ in _FIELDS))
        g = Quads.join([still, moving])
        g = Quads(*(np.ascontiguousarray(getattr(g, k)) for k, _, _ in _FIELDS))
        d1, d2 = g.p[:, 2] - g.p[:, 0], g.p[:, 3] - g.p[:, 1]
        nrm = np.cross(d1, d2).astype(np.float32)
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
        dens = (np.linalg.norm(g.uv[:, 1] - g.uv[:, 0], axis=1) / (np.linalg.norm(g.p[:, 1] - g.p[:, 0], axis=1) + 1e-9)).astype(np.float32)
        S = np.array([*(np.asarray(sky.sun_dir, float) / np.linalg.norm(sky.sun_dir)), *sky.sun, *sky.ambient, *sky.zenith, *sky.horizon, *sky.torch, *sky.floor, *sky.fog,
                      sky.stars, sky.disc, sky.clouds, sky.cloud_y, sky.shadow, sky.fog_start, sky.fog_end, sky.under], float)
        pts = np.array(sky.points, float).reshape(-1, 7)
        cloud, sunpix, moonpix = sky_images or (np.zeros((1, 1, 4), np.uint8),) * 3
        common = (g.tex, g.flag, g.tint, g.over, nrm, dens)
        tri, info = np.empty((len(g) * 3 + 8, 3, 11)), np.empty((len(g) * 3 + 8, 5), np.int64)
        n = _setup(g.p, g.uv, g.light, g.flag, M, w, h, tri, info, False)
        _depth(tri, info, n, g.tex, g.flag, pix, tab, w, h, self.z, self.ids)
        _light(tri, self.ids, *common, info, pix, tab, shadow, SM, S, pts, eye, basis, fx, fy, w, h, t, cloud, sunpix, moonpix, self.img)
        n = _setup(g.p, g.uv, g.light, g.flag, M, w, h, tri, info, True)
        if n:
            far = tri[:n, :, 2].mean(1)                                        # 1/w: the smallest is the farthest
            _blend(tri, np.argsort(far, kind="stable"), *common, info, pix, tab, shadow, SM, S, pts, eye, fy, w, h, t, cloud, sunpix, moonpix, self.z, self.img)
        _resolve(self.img, self.s, self.W, self.H, self.out)
        return self.out, M, self.z


def project(M: np.ndarray, point, width: int, height: int) -> tuple[float, float, float]:
    """(x, y, distance) in pixels of a point of the world. A distance below zero is behind the camera."""
    a, b, w = M[:, :3] @ np.asarray(point, float) + M[:, 3]
    k = 1 / w if abs(w) > 1e-6 else 1e6
    return (a * k + 1) * 0.5 * width, (1 - b * k) * 0.5 * height, w
