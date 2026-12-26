"""What acts in a scene: mobs, players, items and loose blocks. Everything is written with seconds of the scene (or a word of its narration) and can be drawn at any instant."""

from __future__ import annotations

import bisect
import itertools
import math
from collections.abc import Callable
from typing import TYPE_CHECKING

import numpy as np

from minecraftframes import armor as gear
from minecraftframes import assets, grip, molang, shapes
from minecraftframes.blocks import sound_of
from minecraftframes.mobs import CARRIES, FLOATING, FLYERS, SWIMMERS, VEHICLES, Model, _cube, geometry, resolve
from minecraftframes.raster import CUTOUT, GLOW, TWOSIDED, Quads, Textures

if TYPE_CHECKING:
    from minecraftframes.scene import Scene

COMPASS = {"south": 0.0, "southwest": 45.0, "west": 90.0, "northwest": 135.0, "north": 180.0, "northeast": 225.0, "east": 270.0, "southeast": 315.0}

# how high one sits on them
SEATS = {"boat": 0.2, "chest_boat": 0.2, "minecart": 0.2, "horse": 1.42, "skeleton_horse": 1.42, "zombie_horse": 1.42, "donkey": 1.24, "mule": 1.31, "pig": 1.02, "strider": 1.6, "camel": 1.85, "llama": 1.62, "trader_llama": 1.62, "spider": 0.85,
         "chicken": 0.72, "ravager": 2.1}
PROPERTIES = {"minecraft:armadillo_state": "unrolled", "minecraft:climate_variant": "temperate"}


def _back(u: float) -> float:
    return 1 + 2.7 * (u - 1) ** 3 + 1.7 * (u - 1) ** 2


def _bounce(u: float) -> float:
    for a, b, c in ((1 / 2.75, 0, 0), (2 / 2.75, 1.5 / 2.75, 0.75), (2.5 / 2.75, 2.25 / 2.75, 0.9375)):
        if u < a:
            return 7.5625 * (u - b) ** 2 + c
    return 7.5625 * (u - 2.625 / 2.75) ** 2 + 0.984375


EASES: dict[str, Callable[[float], float]] = {
    "linear": lambda u: u, "smooth": lambda u: u * u * (3 - 2 * u), "in": lambda u: u * u, "out": lambda u: 1 - (1 - u) ** 2, "out3": lambda u: 1 - (1 - u) ** 3, "in3": lambda u: u**3,
    "inout": lambda u: 4 * u**3 if u < 0.5 else 1 - (2 - 2 * u) ** 3 / 2, "back": _back, "bounce": _bounce, "step": lambda u: float(u >= 1),
    "elastic": lambda u: u if u in (0, 1) else 2 ** (-10 * u) * math.sin((u * 10 - 0.75) * math.tau / 3) + 1,
}


def ease(name: str) -> Callable[[float], float]:
    if name not in EASES:
        raise ValueError(f"no ease {name!r}: use {', '.join(EASES)}")
    return EASES[name]


def _lerp(a, b, u: float):
    return tuple(x + (y - x) * u for x, y in zip(a, b, strict=True)) if isinstance(a, tuple) else a + (b - a) * u


class Channel:
    """A value that changes in time by stretches."""

    def __init__(self, value) -> None:
        self.start, self.keys = value, []

    def to(self, value, at: float, seconds: float, how: str = "smooth") -> None:
        ease(how)
        self.keys = [k for k in self.keys if k[0] < at]                        # what was written for later gives way
        self.keys.append((at, max(seconds, 0.0), self(at), value, how))

    def __call__(self, t: float):
        i = bisect.bisect_right(self.keys, t, key=lambda k: k[0]) - 1
        if i < 0:
            return self.start
        at, sec, a, b, how = self.keys[i]
        return b if sec <= 0 or t >= at + sec else _lerp(a, b, EASES[how]((t - at) / sec))


class Thing:
    """Position, turn and size in time. `at` is always a second of the scene, or a word that is said in it."""

    height, reach = 1.0, 0.5
    mounted = False                                                            # it turns with what it rides

    def __init__(self, scene: Scene, pos, *, face=0.0, scale: float = 1.0, grounded: bool = False) -> None:
        self.scene, self.grounded = scene, grounded
        face = getattr(pos, "face", "south") if face is None else face         # a place of a stage knows where one looks from it
        pos = tuple(float(v) for v in pos)
        if len(pos) == 2:
            pos = (pos[0], float(scene.floor(*pos)) if scene.world else 0.0, pos[1])
        if len(pos) != 3:
            raise ValueError(f"a position is (x, z) on the ground or (x, y, z), not {pos}")
        self.path = Channel(pos)
        self.hops: list[tuple[float, float, float]] = []
        self.yaw, self.size, self.tilt, self.roll = Channel(0.0), Channel(float(scale)), Channel(0.0), Channel(0.0)
        self.yaw.start = self._angle(face, 0.0)
        self.shown: list[tuple[float, bool]] = []
        self.spinning: list[tuple[float, float, float]] = []
        self.ride: tuple[Thing, float, tuple] | None = None
        self.hung: Cast | None = None                                          # at the end of a line
        self.glow = Channel((0.0, 0.0, 0.0, 0.0))
        self._walks: list[tuple[float, float, float]] = []

    # ------------------------------------------------------------------ where
    def pos(self, t: float) -> np.ndarray:
        if self.hung is not None:
            return self.hung.end(t) - (0, 0.1, 0)
        if self.ride and t >= self.ride[1]:
            on, _, (x, y, z) = self.ride
            a = math.radians(on._turned(t))
            return on.pos(t) + (x * math.cos(a) - z * math.sin(a), y, x * math.sin(a) + z * math.cos(a))
        p = np.array(self.path(t), float)
        if self.grounded and self.scene.world:
            p[1] = self.scene.ground(self.path, t)
        for a, sec, h in self.hops:
            if a <= t < a + sec:
                u = (t - a) / sec
                p[1] += 4 * h * u * (1 - u)
        return p

    def centre(self, t: float) -> np.ndarray:
        return self.pos(t) + (0, self.height * self.size(t) / 2, 0)

    def _angle(self, face, t: float) -> float:
        """A direction as degrees of the game: 0 south, 90 west, 180 north, 270 east."""
        if isinstance(face, str):
            if face == "camera":
                e = self.scene.camera.eye(t)
                return self._towards(e, t)
            if face in COMPASS:
                return COMPASS[face]
            raise ValueError(f"no direction {face!r}: use degrees, 'camera', an actor, a position or {', '.join(COMPASS)}")
        if isinstance(face, Thing):
            return self._towards(face.pos(t), t)
        if isinstance(face, (tuple, list, np.ndarray)):
            p = [float(v) for v in face]
            return self._towards((p[0], 0, p[-1]), t)
        return float(face)

    def _towards(self, p, t: float) -> float:
        d = np.asarray(p, float) - self.pos(t)
        return math.degrees(math.atan2(-d[0], d[2]))

    # ------------------------------------------------------------------ writing
    def turn(self, face, at=0.0, seconds: float = 0.25, how: str = "smooth"):
        """Look with the whole body towards degrees, a compass name, "camera", an actor or a position."""
        t = self.scene.time(at)
        now = self.yaw(t)
        self.yaw.to(now + (self._angle(face, t) - now + 180) % 360 - 180, t, seconds, how)
        return self

    def move(self, to, at=0.0, seconds: float = 1.0, how: str = "smooth"):
        """Slide to (x, y, z) without walking."""
        t = self.scene.time(at)
        to = tuple(float(v) for v in to)
        if len(to) == 2:
            to = (to[0], self.path(t)[1], to[1])
        self.path.to(to, t, seconds, how)
        return self

    def jump(self, at=0.0, height: float = 1.1, seconds: float = 0.55, times: int = 1):
        t = self.scene.time(at)
        for i in range(times):
            self.hops.append((t + i * seconds, seconds, height))
        return self

    def grow(self, to: float, at=0.0, seconds: float = 0.4, how: str = "back"):
        self.size.to(float(to), self.scene.time(at), seconds, how)
        return self

    def appear(self, at=0.0, seconds: float = 0.35, poof: bool = True, sound: str | None = "random.pop"):
        """Not there until `at`; then it pops up."""
        t = self.scene.time(at)
        self.shown += [(-1e9, False), (t, True)]
        full = self.size(t)
        self.size.to(0.01, t - 1e-3, 0)
        self.size.to(full, t, seconds, "back")
        if poof:
            self.scene.burst("poof", lambda s=self, t=t: s.pos(t) + (0, 0.4, 0), t, count=14, spread=0.35)
        if sound:
            self.scene.sound(sound, t, 0.6, where=self)
        return self

    def vanish(self, at=0.0, poof: bool = True, sound: str | None = "random.pop"):
        t = self.scene.time(at)
        self.shown.append((t, False))
        if poof:
            self.scene.burst("poof", lambda s=self, t=t: s.centre(t), t, count=22, spread=0.4)
        if sound:
            self.scene.sound(sound, t, 0.6, where=self)
        return self

    def spin(self, at=0.0, seconds: float = 1.0, turns: float = 1.0):
        self.spinning.append((self.scene.time(at), seconds, turns * 360))
        return self

    def flash(self, colour="#FFFFFF", at=0.0, seconds: float = 0.3, strength: float = 0.8):
        from minecraftframes.blocks import linear

        t, c = self.scene.time(at), linear(colour)
        self.glow.to((*c, strength), t, 0.02)
        self.glow.to((*c, 0.0), t + 0.02, seconds)
        return self

    def sit_on(self, other: Thing, at=0.0, offset=(0, 0.6, 0)):
        """Go wherever the other goes. offset: to its left, up, and ahead."""
        self.ride = (other, self.scene.time(at), tuple(offset))
        return self

    def visible(self, t: float) -> bool:
        on = True
        for at, yes in sorted(self.shown, key=lambda x: x[0]):
            if at <= t + 1e-6:
                on = yes
        return on and self.size(t) > 0.012

    def _turned(self, t: float) -> float:
        face = self.ride[0]._turned(t) if self.ride and self.mounted and t >= self.ride[1] else self.yaw(t)
        return face + sum(deg * EASES["smooth"](min(max((t - a) / s, 0), 1)) for a, s, deg in self.spinning if t >= a)

    def matrix(self, t: float) -> np.ndarray:
        a = math.radians(180 - self._turned(t))
        c, s = math.cos(a), math.sin(a)
        m = np.eye(4)
        m[:3, :3] = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        tilt = self.tilt(t) if self.hung is None else 75 + 14 * math.sin(t * 17) * math.exp(-0.5 * max(0.0, t - self.hung.bite))      # head up, and it shakes
        for deg, axis in ((tilt, 0), (self.roll(t), 2)):
            if deg:
                r = math.radians(deg)
                k = np.eye(3)
                i, j = [x for x in range(3) if x != axis]
                k[i, i] = k[j, j] = math.cos(r)
                k[i, j], k[j, i] = -math.sin(r), math.sin(r)
                m[:3, :3] = m[:3, :3] @ k
        m[:3, :3] *= self.size(t)
        m[:3, 3] = self.pos(t)
        return m

    def quads(self, t: float, tx: Textures) -> Quads:
        raise NotImplementedError

    def lit(self, q: Quads, t: float) -> Quads:
        sky, blk = self.scene.light_at(self.centre(t), t)
        g = self.glow(t)
        ch = {"light": (sky, blk, 1.0)}
        if g[3] > 0:
            ch["over"] = g
        return q.with_(**ch)


CHARGE = 1.25                                                                   # seconds to charge a crossbow


class Actor(Thing):
    """A mob or a player."""

    def __init__(self, scene: Scene, kind: str, pos, *, face=None, scale: float = 1.0, variant: str = "default", baby: bool = False, skin: str | None = None, dye: str | tuple | None = None,
                 profession: str | None = None, biome: str | None = None, level: int | str = 0, markings: str | None = None, armor: str | None = None,
                 saddle: bool = False, ground: bool | None = None, helmet: str | None = None, chestplate: str | None = None, leggings: str | None = None, boots: str | None = None) -> None:
        self.kind = resolve(kind)
        slots, put = {"helmet": helmet, "chestplate": chestplate, "leggings": leggings, "boots": boots}, {}
        if self.kind in gear.WEARERS:
            put, armor = gear.outfit(armor, **slots), None
        elif said := [k for k, v in slots.items() if v is not None]:
            raise ValueError(f"a {self.kind} wears no {said[0]}: only {', '.join(sorted(gear.WEARERS))}")
        if any(put.values()) and baby:
            raise ValueError(f"a baby {self.kind} wears no armor")
        self.look = {"variant": variant, "baby": baby, "skin": skin, "dye": dye, "profession": profession, "biome": biome or (scene.world.biome if scene.world else "plains"), "level": level,
                     "markings": markings, "armor": armor, "saddle": saddle}
        self.model = Model(scene.textures, kind, **self.look)
        self.height, self.reach = self.model.height, self.model.reach
        on_ground = self.kind not in FLYERS | SWIMMERS if ground is None else ground
        super().__init__(scene, pos, face=face, scale=scale, grounded=on_ground and len(pos) == 2)
        self.eyes: list[tuple[float, object]] = []
        self.acts: list[tuple[float, float, str, dict]] = []
        self.held: list[tuple[float, str, Thing | None]] = []
        self.shots: list = []                                                  # what it has let go: arrows and tridents
        self.poses: list[tuple[float, float, dict]] = []
        self.dead: float | None = None
        self.swell_ch = Channel(0.0)
        self.questions: list[tuple[float, dict]] = []
        self.swims: list[tuple[float, float, bool]] = []
        self.glides: list[tuple[float, float]] = []
        self.dressed: list[tuple[float, str, str | None, str | None]] = [(-1e9, slot, name, dye if isinstance(dye, str) else None) for slot, name in put.items() if name]
        self.up, self.blocks = 0.0, self._blocks(variant)
        if self.kind != "ender_dragon" and scale:                              # its size as it stands, not as it is in the file
            p = self.quads(0.3, scene.textures).moved(np.linalg.inv(self.matrix(0.3))).p
            if len(p):
                low, high = float(p[..., 1].min()), float(p[..., 1].max())
                self.up = -low if self.kind in FLOATING else 0.0
                self.height, self.reach = high + self.up, float(np.abs(p[..., [0, 2]]).max())

    def _blocks(self, variant: str) -> list[tuple[Quads, str, np.ndarray]]:
        """The real blocks that a mob carries: (its quads, the bone it goes with, where)."""
        put = []

        def add(name: str, bone: str, at, size: float, turned: float = 0.0) -> None:
            a = math.radians(turned)
            m = np.eye(4)
            m[:3, :3] = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]]) * size
            m[:3, 3] = np.array(at, float) - m[:3, :3] @ (0.5, 0, 0.5)
            put.append((self.scene.block_shape(name), bone, m))

        if self.kind in CARRIES:
            add(CARRIES[self.kind], "", (0, 0.19, 0), 0.75)
        elif self.kind == "snow_golem" and variant != "sheared":
            add("carved_pumpkin", "head", (0, 1.19, 0), 0.625, 180)
        elif self.kind == "mooshroom" and not self.look["baby"]:
            kind = "brown_mushroom" if variant == "brown" else "red_mushroom"
            for bone, at, turned in (("body", (0.22, 1.375, -0.3), 42), ("body", (-0.2, 1.375, 0.42), 10), ("head", (0, 1.5, -0.68), 12)):
                add(kind, bone, at, 0.75, turned)
        return put

    @property
    def humanoid(self) -> bool:
        return {"rightarm", "leftarm", "head"} <= self.model.has

    # ------------------------------------------------------------------ writing
    def walk(self, *to, at=0.0, seconds: float | None = None, speed: float = 2.6, steps: bool = True, then=None):
        """Walk through one or more points, (x, z) or (x, y, z), looking where it goes. speed: blocks a second (a player runs at 5.6). then: where it looks on arriving."""
        t = self.scene.time(at)
        if not to:
            raise ValueError("walk needs at least one point: walk((3, 0), at=1)")
        here = self.path(t)
        pts = [here]
        for p in to:
            p = tuple(float(v) for v in p)
            pts.append((p[0], pts[-1][1] if len(p) == 2 else p[1], p[-1]))
        legs = [math.dist((a[0], a[2]), (b[0], b[2])) for a, b in itertools.pairwise(pts)]
        total = sum(legs) or 1e-6
        v = total / seconds if seconds else speed
        begin = t
        for i, (a, b, d) in enumerate(zip(pts, pts[1:], legs, strict=False)):
            sec = max(d / v, 1e-3)
            self.path.to(b, t, sec, "linear")
            if d > 1e-3:
                self.turn(math.degrees(math.atan2(-(b[0] - a[0]), b[2] - a[2])), t, 0.2 if i or t > 0 else 0.0)
            t += sec
        self._walks = [(a, min(b, begin), k) for a, b, k in self._walks if a < begin]          # what it was going to walk gives way
        self.scene.steps = [x for x in self.scene.steps if x[1] is not self or x[0] < begin]
        self._walks.append((begin, t, v))
        if steps and self.kind not in FLYERS | SWIMMERS | VEHICLES:
            gap = max(0.24, 1.35 / max(v, 0.5) * 0.62)
            n = int((t - begin) / gap)
            for i in range(n):
                self.scene.steps.append((begin + (i + 0.5) * gap, self))
        if then is not None:
            self.turn(then, t, 0.3)
        self.arrives = t
        return self

    def run(self, *to, at=0.0, **more):
        more.setdefault("speed", 5.6)
        return self.walk(*to, at=at, **more)

    def swim(self, *to, at=0.0, seconds: float | None = None, speed: float = 1.6, under: bool | None = None) -> Actor:
        """Swim through one or more points (x, y, z), or (x, z) at the height where it is. In the water its position is the middle of its body: on the surface, that of the water.
        under: with the strokes of who dives; without it, a crawl. If it is not said, it dives when the block over it is water. A fish, or whatever lives in the water, simply goes."""
        t = begin = self.scene.time(at)
        if not to:
            raise ValueError("swim needs at least one point: swim((3, -0.2, 0), at=1)")
        here, pts = self.path(t), []
        for p in to:
            p = tuple(float(v) for v in p)
            pts.append(p if len(p) == 3 else (p[0], (pts[-1] if pts else here)[1], p[1]))
        w = self.scene.world
        if under is None:
            under = w is not None and all(w.get((x, y + 0.6, z), t).startswith("water") for x, y, z in pts)
        self.grounded = False
        total = sum(math.dist(a, b) for a, b in itertools.pairwise([here, *pts])) or 1e-6
        v = total / seconds if seconds else speed
        for i, p in enumerate(pts):
            a = self.path(t)
            sec = max(math.dist(a, p) / v, 1e-3)
            self.path.to(p, t, sec, "linear")
            flat = math.hypot(p[0] - a[0], p[2] - a[2])
            if flat > 1e-3:
                self.turn(math.degrees(math.atan2(-(p[0] - a[0]), p[2] - a[2])), t, min(0.5, sec) if i or t > 0 else 0.0)
            self.tilt.to(math.degrees(math.atan2(p[1] - a[1], max(flat, 1e-3))), t, min(0.5, sec) if i or t > 0 else 0.0)
            t += sec
        if self.humanoid:
            self.swims = [(a, min(b, begin), u) for a, b, u in self.swims if a < begin]
            self.swims.append((begin, t, bool(under)))
        self.arrives = t
        return self

    def glide(self, *to, at=0.0, seconds: float | None = None, speed: float = 9.0, sound: bool = True) -> Actor:
        """Fly with the elytra through one or more points (x, y, z), lying, with the wings open. It needs chestplate="elytra". To land, end the last point on the ground."""
        t = begin = self.scene.time(at)
        if self.kind != "player":
            raise ValueError("only a player glides")
        if self.wearing("chestplate", t) != "elytra":
            raise ValueError('to glide it needs the elytra: s.player(..., chestplate="elytra"), or wear(chestplate="elytra") before')
        if not to:
            raise ValueError("glide needs at least one point: glide((10, 6, 0), at=1)")
        start = tuple(float(v) for v in self.pos(t))
        pts = [start]
        for p in to:
            p = tuple(float(v) for v in p)
            pts.append(p if len(p) == 3 else (p[0], pts[-1][1], p[1]))
        total = sum(math.dist(a, b) for a, b in itertools.pairwise(pts)) or 1e-6
        v = total / seconds if seconds else speed
        self.path.to(start, t, 0.0)
        self.grounded = False
        for i, (a, p) in enumerate(itertools.pairwise(pts)):
            sec = max(math.dist(a, p) / v, 1e-3)
            self.path.to(p, t, sec, "linear")
            flat = math.hypot(p[0] - a[0], p[2] - a[2])
            turning = min(0.4, sec) if i or t > 0 else 0.0
            if flat > 1e-3:
                self.turn(math.degrees(math.atan2(-(p[0] - a[0]), p[2] - a[2])), t, turning)
            self.tilt.to(math.degrees(math.atan2(p[1] - a[1], max(flat, 1e-3))), t, turning)
            t += sec
        self.tilt.to(0.0, t, 0.4)
        self.glides = [(a, min(b, begin)) for a, b in self.glides if a < begin]
        self.glides.append((begin, t))
        if sound:
            self.scene.sound("synth:whoosh", begin, 0.7, where=self)
        self.arrives = t
        return self

    def wear(self, armor: str | None = None, at=0.0, helmet: str | None = None, chestplate: str | None = None, leggings: str | None = None, boots: str | None = None, dye: str | None = None,
             sound: bool = True) -> Actor:
        """Put on, change or take off ("none") armor during the scene. armor: the four pieces at once. chestplate="elytra" for the wings. dye: the colour of the leather."""
        t = self.scene.time(at)
        if self.kind not in gear.WEARERS:
            raise ValueError(f"a {self.kind} wears no armor: only {', '.join(sorted(gear.WEARERS))}")
        if self.look["baby"]:
            raise ValueError(f"a baby {self.kind} wears no armor")
        put = gear.outfit(armor, helmet=helmet, chestplate=chestplate, leggings=leggings, boots=boots)
        if not put:
            raise ValueError('wear needs what to put on: wear("diamond"), wear(chestplate="elytra"), or wear("none") to take all off')
        self.dressed += [(t, slot, name, dye) for slot, name in put.items()]
        if sound and t > 0 and (names := [n for n in put.values() if n]):
            kind = {"chainmail": "chain", "golden": "gold", "turtle": "generic"}.get(names[-1], names[-1])
            self.scene.sound(f"armor.equip_{kind}", t, 0.8, where=self)
        return self

    def _dressed(self, slot: str, t: float) -> tuple[str | None, str | None]:
        out = (None, None)
        for at, s, name, dye in sorted(self.dressed, key=lambda x: x[0]):
            if s == slot and at <= t + 1e-6:
                out = (name, dye)
        return out

    def wearing(self, slot: str, t: float) -> str | None:
        """What it has in a slot at that second."""
        return self._dressed(slot, t)[0]

    def _ramp(self, spans: list, i: int, t: float) -> float | None:
        """How much of the pose of a span (swim, glide) there is at t: it comes in and goes out in 0.4 s. None outside of it."""
        a, b = spans[i][:2]
        if not a <= t <= b + 0.4:
            return None
        new = 1.0 if i and a - spans[i - 1][1] < 0.05 or a <= 0 else min(1.0, (t - a) / 0.4)
        goes = i + 1 < len(spans) and spans[i + 1][0] - b < 0.05
        return EASES["smooth"](min(new, 1.0 if goes or b >= self.scene.seconds - 0.05 else max(0.0, (b + 0.4 - t) / 0.4)))

    def _gliding(self, t: float) -> float:
        for i in range(len(self.glides)):
            if (k := self._ramp(self.glides, i, t)) is not None:
                return k
        return 0.0

    def _lying(self, t: float) -> tuple[float, bool]:
        """(how much it lies in the water, 0..1, and whether it dives)."""
        for i, (_, _, under) in enumerate(self.swims):
            if (k := self._ramp(self.swims, i, t)) is not None:
                return k, under
        return 0.0, False

    def _gear(self, t: float, tx: Textures, m: np.ndarray, by: dict, bones: np.ndarray) -> list[Quads]:
        """The armour and the elytra that it wears now."""
        out = []
        for slot in gear.SLOTS if self.dressed else ():
            name, dye = self._dressed(slot, t)
            if name == "elytra":
                glide = self._gliding(t)
                ahead = np.array(self.path(t + 0.05), float) - self.path(t - 0.05) if glide else (0, 0, 0)
                sneak = max((min(1.0, (t - a) / 0.18, (a + s - t) / 0.18) for a, s, k, _ in self.acts if k == "sneak" and a <= t < a + s), default=0.0)
                out.append(gear.elytra(tx, m, by["body"], *gear.wings(glide, gear.descent(ahead), sneak, self._lying(t)[0])))
            elif name:
                out.append(gear.worn(self.model, tx, slot, name, dye, m, bones))
        return out

    def centre(self, t: float) -> np.ndarray:
        return self.pos(t) + (0, self.height * self.size(t) / 2 * (1 - max(self._lying(t)[0], self._gliding(t))), 0)

    def fish(self, spot, at=0.0, bite=None, catch: str | None = "cod", rod: str = "fishing_rod", seconds: float | None = None, **look) -> Cast:
        """Cast the line to a point of the water (x, y, z), wait, and at `bite` pull out what bit: a creature, which hangs from the line. catch=None: nothing bites.
        look: variant or scale of what is caught. Returns the line; `line.fish` is the catch."""
        t = self.scene.time(at)
        end = self.scene.time(bite) if bite is not None else 1e9
        if end < t + 1.4:
            raise ValueError("the line needs 1.4 s to reach the water: give a later bite")
        self.hold(rod, t if t > 0 else -1.0).turn(spot, t)
        self._act("fish", t, (seconds or 1e9), bite=end - t)
        line = Cast(self.scene, self, spot, t, end)
        self.scene.things.append(line)
        if catch and bite is not None:
            line.fish = self.scene.mob(catch, tuple(line.end(end)), face=90, **look)
            line.fish.shown += [(-1e9, False), (end - 0.05, True)]
            line.fish.hung = line
        return line

    def trade(self, other: Actor, give: str = "emerald", get: str = "bread", at=0.0) -> Actor:
        """Give something to somebody and receive something else, in three seconds: each one offers what it has in its hand, and it flies to the hand of the other."""
        t = self.scene.time(at)
        self.turn(other, t).look_at(other, t).hold(give, t)
        other.turn(self, t).look_at(self, t).hold(get, t + 1.5)
        for a, b, name, u in ((self, other, give, t), (other, self, get, t + 1.5)):
            a._act("offer", u, 1.15)
            b._act("offer", u + 0.35, 0.95)
            a.hold(None, u + 0.55)
            b.hold(name, u + 0.95)
            flying = self.scene.item(name, (0, 0, 0), turning=400, bob=0.0, scale=0.55)
            flying.path.start = tuple(a.hand(u + 0.55))
            flying.path.to(tuple(b.hand(u + 0.95)), u + 0.55, 0.4, "linear")
            flying.hops.append((u + 0.55, 0.4, 0.5))
            flying.shown += [(-1e9, False), (u + 0.55, True), (u + 0.95, False)]
            self.scene.sound("random.pop", u + 0.95, 0.5, 1.4, where=b)
        other.nod(t + 1.0, 0.6)
        self.scene.burst("happy", lambda: self.hand(t + 2.5), t + 2.45, count=12, spread=0.3)
        return self

    def look_at(self, target, at=0.0):
        """Turn the head, up to 75 degrees, towards "camera", an actor or a position. None = straight ahead."""
        if isinstance(target, str) and target != "camera":
            raise ValueError("look_at takes 'camera', an actor, a position or None")
        self.eyes.append((self.scene.time(at), target))
        return self

    def _act(self, name: str, at, seconds: float, **more):
        self.acts.append((self.scene.time(at), seconds, name, more))
        return self

    def attack(self, at=0.0, target: Actor | None = None, times: int = 1, every: float = 0.45, damage: bool = True):
        t = self.scene.time(at)
        for i in range(times):
            self._act("attack", t + i * every, 0.32)
            if target is not None and damage:
                target.hurt(t + i * every + 0.13, by=self)
        return self

    def hurt(self, at=0.0, by: Thing | None = None, push: float = 0.7, sound: bool = True):
        """Red, a small jump back, and its complaint."""
        t = self.scene.time(at)
        self.flash("#FF2020", t, 0.4, 0.55)
        self.hops.append((t, 0.3, 0.28))
        if by is not None and push:
            d = self.pos(t) - by.pos(t)
            n = math.hypot(d[0], d[2]) or 1
            p = self.path(t)
            self.move((p[0] + d[0] / n * push, p[1], p[2] + d[2] / n * push), t, 0.3, "out")
        if sound:
            self.say("hurt", t)
        return self

    def die(self, at=0.0, sound: bool = True):
        """Falls on its side, red, and turns into smoke."""
        t = self.scene.time(at)
        self.dead = t
        self.glow.to((0.9, 0.02, 0.02, 0.5), t, 0.05)
        self.shown.append((t + 1.0, False))
        self.scene.burst("poof", lambda s=self, t=t: s.pos(t + 0.9) + (0, 0.3, 0), t + 0.95, count=26, spread=0.5)
        if sound:
            self.say("death", t)
        return self

    def say(self, event: str = "ambient", at=0.0, volume: float = 1.0, pitch: float = 1.0):
        """Its own voice: ambient, hurt, death, or another event of the game. A mob without that sound stays silent."""
        from minecraftframes.sound import mob_sound

        t = self.scene.time(at)
        if name := mob_sound(self.kind, event):
            self.scene.sound(name, t, volume, pitch * (1.4 if self.look["baby"] else 1.0), where=self)
        if event == "ambient":
            self._act("speak", t, 0.5)
        return self

    def wave(self, at=0.0, seconds: float = 1.4):
        return self._act("wave", at, seconds)

    def point(self, at=0.0, seconds: float = 1.5):
        return self._act("point", at, seconds)

    def nod(self, at=0.0, seconds: float = 0.8):
        return self._act("nod", at, seconds)

    def shake(self, at=0.0, seconds: float = 0.9):
        """Says no."""
        return self._act("shake", at, seconds)

    def dance(self, at=0.0, seconds: float = 4.0, bpm: float | None = None):
        """On the beat of the music of the video, if it has one."""
        return self._act("dance", at, seconds, bpm=bpm or self.scene.video.bpm or 120)

    def sneak(self, at=0.0, seconds: float = 1.0):
        return self._act("sneak", at, seconds)

    def sit_on(self, other: Thing, at=0.0, offset=None):
        """Ride a mob, a boat or a minecart, or sit on a block: seated at its height, and turning with it. offset: to its left, up, and ahead."""
        if offset is None:
            kind = getattr(other, "kind", "")
            offset = (0, SEATS.get(kind, other.height * 0.9) * other.size(self.scene.time(at)), {"camel": 0.55, "llama": -0.25, "trader_llama": -0.25}.get(kind, 0))
        self.mounted = True
        if self.humanoid:
            self.sit(at)
        return super().sit_on(other, at, offset)

    def sit(self, at=0.0, seconds: float = 1e9):
        return self._act("sit", at, seconds)

    def cheer(self, at=0.0, seconds: float = 1.2):
        """Both arms up, with jumps."""
        t = self.scene.time(at)
        self.jump(t, 0.5, 0.4, max(1, int(seconds / 0.4)))
        return self._act("cheer", t, seconds)

    def tremble(self, at=0.0, seconds: float = 1.0):
        return self._act("tremble", at, seconds)

    def mine(self, at=0.0, seconds: float = 1.0):
        """Hits with the hand again and again. To break the block too: `scene.break_block(pos, at, seconds)`."""
        t = self.scene.time(at)
        for i in range(max(1, round(seconds / 0.28))):
            self._act("attack", t + i * 0.28, 0.28)
        return self

    def pose(self, bones: dict, at=0.0, seconds: float = 0.3):
        """Anything else: {"rightArm": (x, y, z)} in degrees of the game, or {"head": {"rotation": .., "position": .., "scale": ..}}. {} goes back to normal."""
        clean = {}
        for b, v in bones.items():
            if b.lower() not in self.model.has:
                raise ValueError(assets.suggest(b.lower(), self.model.has, "bone"))
            clean[b.lower()] = dict(v) if isinstance(v, dict) else {"rotation": tuple(v)}
        self.poses.append((self.scene.time(at), max(seconds, 1e-3), clean))
        return self

    def swell(self, at=0.0, seconds: float = 1.5, sound: bool = True):
        """A creeper that is about to explode. It ends in `scene.explode(...)`, or in `calm`."""
        t = self.scene.time(at)
        self.swell_ch.to(1.0, t, seconds, "linear")
        if sound:
            self.scene.sound("random.fuse", t, 1.0, where=self)
        return self

    def calm(self, at=0.0, seconds: float = 0.4):
        self.swell_ch.to(0.0, self.scene.time(at), seconds)
        return self

    def hold(self, item: str | None, at=0.0, hand: str = "right"):
        """An item, or a block, in the right hand, or in the left one with hand="left". None = nothing."""
        if hand not in ("right", "left"):
            raise ValueError(f'hand="{hand}": it is "right" or "left"')
        self.held.append((self.scene.time(at), hand, None if item is None else _in_hand(self.scene, item)))
        return self

    def aim(self, at=0.0, seconds: float = 1.5, target=None, hand: str | None = None, damage: bool = True, speed: float | None = None):
        """Aims what it holds (a bow, a crossbow or a trident) and lets go after `seconds`: the arrow or the trident flies, falls on
        the way, sticks where it hits, and hurts whom it hits (damage=False: without harm). target: an actor, a position (x, y, z)
        or (x, z) on the ground: it turns to it and the arc is worked out. Without target it shoots where it faces.
        speed: blocks a second, lower to see it fly (the game: 60 a bow, 63 a crossbow, 50 the trident). A bow drawn for less than
        1 s shoots weaker; a crossbow needs more than 1.25 s. The shots stay in `.shots`. Call hold() first, and write before this
        where the target walks."""
        from minecraftframes.projectile import SPEED, Shot

        t = self.scene.time(at)
        for side in (hand,) if hand else ("right", "left"):
            item = self._holding(t, side)
            if item is not None and item.name in ("bow", "crossbow", "trident"):
                break
        else:
            raise ValueError('aim() needs a "bow", a "crossbow" or a "trident" in the hand at that moment: call hold() before')
        what, release = item.name, t + seconds
        if what == "crossbow" and seconds <= CHARGE:
            raise ValueError(f"a crossbow takes {CHARGE} s to charge: give aim() more seconds")
        if target is not None:
            self.turn(target, t).look_at(target, t)
        self.acts.append((t, seconds, "aim", {"hand": side, "what": what}))
        power = min(1.0, (seconds * seconds + 2 * seconds) / 3) if what == "bow" else 1.0
        self.shots.append(self.scene._add(Shot(self.scene, self, what, release, speed / 20 if speed else SPEED[what] * power, target, damage)))
        if what == "trident":
            self.hold(None, release, side)
        sound = {"bow": "random.bow", "crossbow": "crossbow.shoot", "trident": "item.trident.throw"}[what]
        self.scene.sound(sound, release, 0.8, where=self)
        return self

    def block(self, at=0.0, seconds: float = 1.5, hand: str | None = None):
        """Raises its shield. Call hold("shield") first."""
        t = self.scene.time(at)
        for side in (hand,) if hand else ("left", "right"):
            item = self._holding(t, side)
            if item is not None and item.name == "shield":
                return self._act("block", t, seconds, hand=side)
        raise ValueError('block() needs a "shield" in the hand at that moment: call hold("shield") before')

    def state(self, at=0.0, **query):
        """Answers for the animations of the game: state(is_sitting=1), state(is_angry=1), state(is_sheared=1)..."""
        self.questions.append((self.scene.time(at), {k.lower(): float(v) if not isinstance(v, str) else v for k, v in query.items()}))
        return self

    # ------------------------------------------------------------------ reading
    def _gait(self, t: float) -> tuple[float, float]:
        """(how much it has walked, as the game counts it, and how fast now, 0..1)."""
        far, now = 0.0, 0.0
        for a, b, v in self._walks:
            if t > a:
                k = min(v / 4.6, 1.0)
                far += (min(t, b) - a) * 20 * k * 0.8
                now = max(now, max(k, 0.42) * min(1, (t - a) / 0.15, max(0.0, (b + 0.15 - t) / 0.15)))
        return far, now

    def _to_camera(self, t: float) -> tuple[float, float]:
        """The turn that makes a flat picture face the camera."""
        d = np.linalg.inv(self.matrix(t)[:3, :3]) @ (self.scene.camera.eye(t) - self.pos(t) - (0, self.height * self.size(t) / 2, 0))
        d = d / (np.linalg.norm(d) + 1e-9)
        return math.degrees(math.asin(d[1])), -math.degrees(math.atan2(d[0], d[2]))

    def _head(self, t: float) -> tuple[float, float]:
        out = (0.0, 0.0)
        for i, (at, target) in enumerate(self.eyes):
            if at > t:
                break
            aim = (0.0, 0.0)
            if target is not None:
                p = self.scene.camera.eye(t) if isinstance(target, str) else target.pos(t) + (0, target.height * target.size(t) * 0.85, 0) if isinstance(target, Thing) else np.asarray(target, float)
                e = self.pos(t) + (0, self.height * self.size(t) * 0.88, 0)
                d = p - e
                yaw = (math.degrees(math.atan2(-d[0], d[2])) - self._turned(t) + 180) % 360 - 180
                aim = (-math.degrees(math.atan2(d[1], math.hypot(d[0], d[2]))), yaw)
                aim = (max(-50, min(50, aim[0])), max(-75, min(75, aim[1])))
            u = EASES["smooth"](min(1.0, (t - at) / 0.3)) if i or at > 0 else 1.0
            out = (out[0] + (aim[0] - out[0]) * u, out[1] + (aim[1] - out[1]) * u)
        return out

    def _extra(self, t: float) -> dict:
        ex: dict[str, dict] = {}

        def add(bone: str, rotation=(0, 0, 0), position=(0, 0, 0), scale=(1, 1, 1)) -> None:
            e = ex.setdefault(bone, {"rotation": (0, 0, 0), "position": (0, 0, 0), "scale": (1, 1, 1)})
            e["rotation"] = tuple(a + b for a, b in zip(e["rotation"], rotation, strict=True))
            e["position"] = tuple(a + b for a, b in zip(e["position"], position, strict=True))
            e["scale"] = tuple(a * b for a, b in zip(e["scale"], scale, strict=True))

        player, arms = self.kind == "player", self.humanoid
        lying, under = self._lying(t)
        glide = self._gliding(t)
        if lying > 0:
            self._stroke(t, lying, under, add)
        if glide > 0:
            add("head", (-72 * glide, 0, 0))
            for side, s in (("right", 1), ("left", -1)):
                add(f"{side}arm", (0, 0, s * (9 + 2 * math.sin(t * 9)) * glide))
                add(f"{side}leg", (0, 0, s * 2 * glide))
        lying = max(lying, glide)
        if player and lying < 1:
            far, v = self._gait(t)
            v *= 1 - glide
            s = math.cos(math.radians(far * 38.17)) * v
            add("rightleg", (s * 80, 0, 0))
            add("leftleg", (-s * 80, 0, 0))
            add("rightarm", (-s * 57, 0, 0))
            add("leftarm", (s * 57, 0, 0))
            hx, hy = self._head(t)
            add("head", (hx, hy, 0))
            for side, way in (("right", -1), ("left", 1)):                     # an arm with something swings half, and goes a bit ahead
                if self._holding(t, side) and not lying:
                    add(f"{side}arm", (-way * s * 28.5 - 18, 0, 0))
            breath = math.cos(math.radians(t * 20 * 5.16)) * 2.6 + 2.6
            add("rightarm", (math.sin(t * 1.34) * 2.6, 0, breath))
            add("leftarm", (-math.sin(t * 1.34) * 2.6, 0, -breath))
        down = 0.0
        for a, sec, kind, more in self.acts:
            if not a <= t < a + sec:
                continue
            u, x = (t - a) / sec, t - a
            env = min(1.0, x / 0.18, (a + sec - t) / 0.18)
            k = EASES["smooth"](max(0.0, env))
            if kind == "attack":
                f = math.sin(min(1, math.sqrt(u)) * math.pi)
                if arms:
                    add("rightarm", (-95 * f - 15 * math.sin(u * math.pi), 0, -18 * f))
                    add("body", (0, 14 * math.sin(math.sqrt(u) * math.tau), 0))
                else:
                    add("head", (-28 * f, 0, 0), (0, 0, -3.0 * f))
            elif kind == "wave" and arms:
                add("rightarm", (0, 0, k * (150 + 18 * math.sin(x * 13))))
            elif kind == "point" and arms:
                add("rightarm", (-88 * k, 0, 0))
            elif kind == "offer" and arms:
                add("rightarm", (-72 * k, 8 * k, 0))
                add("body", (6 * k, 0, 0))
            elif kind == "fish" and arms:
                bite = more["bite"]
                up = np.interp(x, [0, 0.35, 0.6, 0.9, bite - 0.05, bite + 0.18, bite + 0.6], [-40, -165, -48, -62, -62, -138, -84])      # back, the cast, the wait, and the pull
                add("rightarm", (float(up) + (2.5 * math.sin(x * 2.2) if 0.9 < x < bite else 0), -6, 0))
                add("leftarm", (-55 * min(1.0, x / 0.4) + 20 * max(0.0, math.sin(max(0.0, x - bite) * 14)) * (x < bite + 1.2), 24, 0))
                add("body", (float(np.interp(x, [0, 0.35, 0.6, 1.0, bite, bite + 0.18, bite + 0.7], [0, -7, 9, 2, 2, -13, -3])), 0, 0))
            elif kind == "nod":
                add("head", (22 * k * math.sin(x * 14), 0, 0))
            elif kind == "shake":
                add("head", (0, 30 * k * math.sin(x * 15), 0))
            elif kind == "speak":
                add("head", (-12 * math.sin(u * math.pi), 0, 0))
            elif kind == "cheer" and arms:
                add("rightarm", (0, 0, k * (160 + 10 * math.sin(x * 16))))
                add("leftarm", (0, 0, -k * (160 - 10 * math.sin(x * 16))))
            elif kind == "sit":
                if arms:
                    add("rightleg", (-82 * k, 10, 0))
                    add("leftleg", (-82 * k, -10, 0))
                    down -= 0.6 * k * min(1.0, self.height / 1.85)
            elif kind == "sneak" and arms:
                add("body", (28 * k, 0, 0))
                add("head", (-28 * k if "head" in self.model.bones and self.model.bones["head"].get("parent") else 0, 0, 0))
                add("rightarm", (22 * k, 0, 0))
                add("leftarm", (22 * k, 0, 0))
                down -= 0.12 * k
            elif kind == "dance":
                b = (t + self.scene.start) * more["bpm"] / 60 * math.pi
                hit = abs(math.sin(b))
                if arms:
                    add("rightarm", (-60 * k - 45 * k * math.sin(b), 0, 25 * k))
                    add("leftarm", (-60 * k + 45 * k * math.sin(b), 0, -25 * k))
                    add("head", (10 * k * hit, 0, 9 * k * math.sin(b)))
                else:
                    add("head", (0, 0, 16 * k * math.sin(b)))
                down += 0.10 * k * hit
            elif kind == "tremble":
                add("body" if "body" in self.model.has else self.model.order[0], (0, 4 * k * math.sin(x * 60), 0), (0.35 * k * math.sin(x * 71), 0, 0))
        if arms:
            self._use_pose(t, ex)
        if self.poses:
            goal: dict = {}
            for at, sec, bones in self.poses:
                if at > t:
                    break
                w = EASES["smooth"](min(1.0, (t - at) / sec))
                for b in set(goal) | set(bones):
                    old, new = goal.get(b, {}), bones.get(b, {})
                    goal[b] = {c: tuple(p + (q - p) * w for p, q in zip(old.get(c, d), new.get(c, d), strict=True)) for c, d in (("rotation", (0, 0, 0)), ("position", (0, 0, 0)), ("scale", (1, 1, 1)))}
            for b, ch in goal.items():
                add(b, **ch)
        ex["__down"] = down
        return ex

    def _use_pose(self, t: float, ex: dict) -> None:
        """The arms of who aims, throws or blocks: the poses of Java, that take the place of the walk."""
        for a, sec, kind, more in self.acts:
            if kind not in ("aim", "block") or not a <= t < a + sec + 0.2:
                continue
            k = EASES["smooth"](max(0.0, min(1.0, (t - a) / 0.15, (a + sec + 0.2 - t) / 0.2)))
            side = 1 if more["hand"] == "right" else -1
            main, other = f"{more['hand']}arm", "leftarm" if side == 1 else "rightarm"
            hx, hy = self._head(t)

            def put(arm: str, x: float, y: float, _k=k, ex=ex) -> None:
                e = ex.setdefault(arm, {"rotation": (0, 0, 0), "position": (0, 0, 0), "scale": (1, 1, 1)})
                e["rotation"] = tuple(p + (q - p) * _k for p, q in zip(e["rotation"], (x, y, 0), strict=True))

            deg = math.degrees
            if kind == "block":
                old = ex.get(main, {}).get("rotation", (0, 0, 0))[0]
                put(main, old * 0.5 - 54, -30 * side)
            elif more["what"] == "bow":
                put(main, -90 + hx, deg(-0.1) * side + hy)
                put(other, -90 + hx, deg(0.5) * side + hy)
            elif more["what"] == "trident":
                put(main, ex.get(main, {}).get("rotation", (0, 0, 0))[0] * 0.5 - 180, 0)
            else:                                                              # crossbow: it is charged, and then held with both
                u = min(1.0, (t - a) / CHARGE)
                if u < 1:
                    put(main, deg(-0.97), deg(-0.8) * side)
                    put(other, deg(-0.97) + (-90 - deg(-0.97)) * u, deg(0.4 + 0.45 * u) * side)
                else:
                    put(main, -90 + hx + deg(0.1), deg(-0.3) * side + hy)
                    put(other, deg(-1.5) + hx, deg(0.6) * side + hy)

    def _item_state(self, t: float, hand: str, item) -> str | None:
        """What it holds changes while it is used: a bow is drawn, a shield blocks."""
        for a, sec, kind, more in self.acts:
            if not a <= t < a + sec or more.get("hand") != hand:
                continue
            if kind == "block" and item.name == "shield":
                return "shield_blocking"
            if kind == "aim" and item.name == more["what"]:
                if item.name == "bow":
                    u = min(1.0, t - a)                                        # a full draw takes a second
                    return f"bow_pulling_{2 if u >= 0.9 else 1 if u >= 0.65 else 0}"
                if item.name == "crossbow":
                    u = (t - a) / CHARGE
                    return "crossbow_arrow" if u >= 1 else f"crossbow_pulling_{2 if u >= 0.8 else 1 if u >= 0.58 else 0}"
                return "trident_throwing"
        return None

    def _stroke(self, t: float, k: float, under: bool, add) -> None:
        """The arms and the legs of who swims. An arm at 0 lies along the body, at -90 points to the bottom, and at -180 ahead."""
        if under:                                                              # both arms open the water, and the body follows as a wave
            u = (t * 0.62) % 1
            pull = EASES["smooth"](min(1.0, max(0.0, (u - 0.25) / 0.35))) * (1 - EASES["smooth"](min(1.0, max(0.0, (u - 0.68) / 0.32))))
            for side, s in (("right", 1), ("left", -1)):
                add(f"{side}arm", ((-172 + 118 * pull) * k, 0, s * 52 * math.sin(math.pi * pull * 0.8) * k))
                add(f"{side}leg", ((16 * math.sin(t * 5.2) + s * 9 * math.sin(t * 5.2 + 0.8)) * k, 0, 0))
            add("body", (6 * math.sin(t * 5.2 + 1.2) * k, 0, 0))
        else:
            a = (t * 0.95) % 1
            for side, s, late in (("right", 1, 0.0), ("left", -1, 0.5)):
                add(f"{side}arm", (((a + late) % 1 * 360 - 180) * k, 0, s * 9 * k))
                add(f"{side}leg", (s * 24 * math.sin(t * 15) * k, 0, 0))
            add("body", (0, 13 * math.sin(a * math.tau) * k, 0))
        add("head", ((-58 if under else -40) * k, 0 if under else 9 * math.sin(t * 6) * k, 0))

    def _holding(self, t: float, hand: str = "right") -> Thing | None:
        out = None
        for at, side, item in sorted(self.held, key=lambda x: x[0]):
            if side == hand and at <= t + 1e-6:
                out = item
        return out

    def hand(self, t: float, ahead=(0.0, 0.0, 0.0)) -> np.ndarray:
        """Where its right hand is. ahead: a point from it, as the hand turns, in blocks."""
        m, by, _, _ = self._stand(t)
        name = next((b for b in ("rightitem", "rightarm", "arms", "body", "head") if b in by), None)
        if name is None:
            return self.centre(t)
        h = by[name].copy()
        h[:3, 3] /= 16
        p = self.model.pivot[name] / 16 + np.asarray(ahead, float) - (0, 0.62 if name == "rightarm" else 0, 0)
        return (m @ h @ np.append(p, 1.0))[:3]

    def _stand(self, t: float):
        """(the matrix of the whole body, that of each bone by name, all of them, and the answers for the animations)."""
        ex = self._extra(t)
        down = ex.pop("__down")
        far, v = self._gait(t)
        hx, hy = self._head(t)
        fly = self.kind in FLYERS | SWIMMERS
        env = molang.Env(life_time=t + 10, modified_distance_moved=far if not fly else t * 6, distance_from_camera=5.0, modified_move_speed=v, target_x_rotation=hx, target_y_rotation=hy, head_x_rotation=lambda *_: hx,
                         head_y_rotation=lambda *_: hy, is_on_ground=float(not fly), is_alive=1.0, health=20.0, max_health=20.0, is_moving=float(v > 0.05 or fly), ground_speed=v * 4, is_baby=float(self.look["baby"]),
                         swell_amount=self.swell_ch(t), wing_flap_position=t * 9 if fly else 0.0, wing_flap_speed=1.0 if fly else 0.0, body_y_rotation=0.0, delta_time=1 / 30, key_frame_lerp_factor=0.0,
                         anim_time=t, frame_alpha=0.0, camera_rotation=lambda i=0, *_: self._to_camera(t)[int(i)], is_in_water=float(self.kind in SWIMMERS), is_in_water_or_rain=float(self.kind in SWIMMERS), vertical_speed=0.0, scale=1.0, is_eating=0.0, property=lambda name="", *_: PROPERTIES.get(name, 0.0))
        if self.look["saddle"]:
            env.query["is_saddled"] = 1.0
        for at, q in self.questions:
            if at <= t + 1e-6:
                env.query.update(q)
        if any(a <= t < a + s and k == "sit" for a, s, k, _ in self.acts):
            env.query.update(is_sitting=1.0, state=2.0)
        bones, by = self.model.pose(env, ex)
        m = self.matrix(t)
        k = self.model.scale
        m = m @ np.diag([k, k, k, 1.0])
        m[1, 3] += down * self.size(t)
        swim, glide = self._lying(t)[0], self._gliding(t)
        lie = max(swim, glide)
        if lie > 0:                                                            # face down, around the middle of its body
            a, r = math.radians(84 * swim if swim > glide else 90 * glide), np.eye(4)
            r[1, 1] = r[2, 2] = math.cos(a)
            r[1, 2], r[2, 1] = math.sin(a), -math.sin(a)
            r[:3, 3] = r[:3, :3] @ (0, -self.height / 2 / k * lie, 0)
            m = m @ r
        if self.dead is not None and t >= self.dead:
            a = math.radians(min(1.0, math.sqrt(min(1.0, (t - self.dead) / 0.55))) * 90)
            r = np.eye(4)
            r[0, 0] = r[1, 1] = math.cos(a)
            r[0, 1], r[1, 0] = -math.sin(a), math.sin(a)
            m = m @ r
        m = m @ np.array([[1, 0, 0, 0], [0, 1, 0, self.up / k], [0, 0, 1, 0], [0, 0, 0, 1.0]])
        return m, by, bones, env

    def held_tip(self, t: float) -> np.ndarray:
        """The point of what it holds that is farthest from its hand: the end of a rod."""
        m, by, _, _ = self._stand(t)
        item, hand, grip = self._holding(t), self._hand_bone(by), self.hand(t)
        if item is None or hand is None:
            return grip
        h = by[hand].copy()
        h[:3, 3] /= 16
        points = item.held_quads(m @ h, self.scene.textures, self.model, hand).p.reshape(-1, 3)
        return points[np.argmax(np.linalg.norm(points - grip, axis=1))]

    @staticmethod
    def _hand_bone(by: dict, side: str = "right") -> str | None:
        arms = ("arms",) if side == "right" else ()                             # crossed arms hold one thing
        return next((b for b in (f"{side}item", f"{side}arm", *arms) if b in by), None)

    def quads(self, t: float, tx: Textures) -> Quads:
        m, by, bones, env = self._stand(t)
        parts = [self.model.mesh(m, bones, self.model.hidden(env), t)]
        for shape, bone, where in self.blocks:
            h = by[bone].copy() if bone else np.eye(4)
            h[:3, 3] /= 16
            parts.append(shape.moved(m @ h @ where))
        parts += self._gear(t, tx, m, by, bones)
        q = self.lit(Quads.join(parts), t)
        s = self.swell_ch(t)
        if s > 0 and int(s * s * 14) % 2:
            q = q.with_(over=(1.0, 1.0, 1.0, 0.55))
        for side in ("right", "left"):
            item, hand = self._holding(t, side), self._hand_bone(by, side)
            if item is not None and hand:
                h = by[hand].copy()
                h[:3, 3] /= 16
                q = Quads.join([q, self.lit(item.held_quads(m @ h, tx, self.model, hand, self._item_state(t, side, item)), t)])
        return q


def _in_hand(scene: Scene, name: str) -> Item | Block | Shaped:
    from minecraftframes.blocks import split

    if name in ("shield", "trident"):
        return Shaped(scene, name)
    if name in _FLAT_BLOCKS:                                                   # blocks that in the hand are a flat picture
        return Item(scene, name, (0, 0, 0), image=assets.image(f"textures/blocks/{_FLAT_BLOCKS[name]}"))
    if name in assets.item_paths():
        return Item(scene, name, (0, 0, 0))
    try:
        split(name)
    except ValueError:
        raise ValueError(assets.suggest(name, assets.item_paths(), "item")) from None
    return Block(scene, name, (0, 0, 0))


_ITEM_CACHE: dict = {}
_FLAT_BLOCKS = {"torch": "torch_on", "soul_torch": "soul_torch", "redstone_torch": "redstone_torch_on", "copper_torch": "copper_torch"}


def extrude(image: np.ndarray, tex: int, flag: int = 0) -> Quads:
    """An item as the game shows it in the hand: its picture with one pixel of thickness. One block wide, centred, facing south."""
    h, w = image.shape[:2]
    on = image[..., 3] > 100
    d = 0.5 / 16
    p, uv = [], []
    for z, x0, x1, u0, u1 in ((d, -0.5, 0.5, 0, w), (-d, 0.5, -0.5, w, 0)):
        p.append(((x0, -0.5, z), (x1, -0.5, z), (x1, 0.5, z), (x0, 0.5, z)))
        uv.append(((u0, h), (u1, h), (u1, 0), (u0, 0)))
    for y, x in zip(*np.nonzero(on), strict=True):
        a, b, top, low = x / w - 0.5, (x + 1) / w - 0.5, 0.5 - y / h, 0.5 - (y + 1) / h
        c = ((x + 0.3, y + 0.7), (x + 0.7, y + 0.7), (x + 0.7, y + 0.3), (x + 0.3, y + 0.3))
        if y == 0 or not on[y - 1, x]:
            p.append(((a, top, d), (b, top, d), (b, top, -d), (a, top, -d)))
            uv.append(c)
        if y == h - 1 or not on[y + 1, x]:
            p.append(((a, low, -d), (b, low, -d), (b, low, d), (a, low, d)))
            uv.append(c)
        if x == 0 or not on[y, x - 1]:
            p.append(((a, low, -d), (a, low, d), (a, top, d), (a, top, -d)))
            uv.append(c)
        if x == w - 1 or not on[y, x + 1]:
            p.append(((b, low, d), (b, low, -d), (b, top, -d), (b, top, d)))
            uv.append(c)
    return Quads.make(np.array(p), np.array(uv), tex, flag=CUTOUT | flag)


class Item(Thing):
    """An item that floats, turns and can be collected."""

    def __init__(self, scene: Scene, name: str, pos, *, scale: float = 1.0, turning: float = 60.0, bob: float = 0.08, face=0.0, shine: bool = False,
                 image: np.ndarray | None = None) -> None:
        self.name = name
        im = assets.item(name) if image is None else image
        self.tex = scene.textures.add(("item", name), im)
        key = (name, shine)
        if key not in _ITEM_CACHE:
            _ITEM_CACHE[key] = extrude(im, 0, GLOW if shine else 0)
        self.shape = _ITEM_CACHE[key]
        super().__init__(scene, pos, face=face, scale=scale)
        self.turning, self.bob = turning, bob

    def centre(self, t: float) -> np.ndarray:
        return self.pos(t) + (0, 0.5 * self.size(t), 0)

    def collect(self, by: Thing, at=0.0, seconds: float = 0.25):
        """Flies to who picks it up."""
        t = self.scene.time(at)
        self.move(tuple(by.pos(t) + (0, by.height * 0.4, 0)), t, seconds, "in")
        self.shown.append((t + seconds, False))
        self.scene.sound("random.pop", t + seconds * 0.8, 0.5, 1.5, where=by)
        return self

    def quads(self, t: float, tx: Textures) -> Quads:
        m = self.matrix(t)
        a = math.radians(self.turning * t)
        r = np.eye(4)
        r[0, 0] = r[2, 2] = math.cos(a)
        r[0, 2], r[2, 0] = math.sin(a), -math.sin(a)
        r[1, 3] = 0.5 + self.bob * (1 + math.sin(t * 2.6))
        return self.lit(self.shape.with_(tex=self.tex).moved(m @ r), t)

    def held_quads(self, m: np.ndarray, tx: Textures, model: Model, bone: str, state: str | None = None) -> Quads:
        """state: the frame of a bow or a crossbow that is being drawn, such as bow_pulling_1."""
        shape, tex = self.shape, self.tex
        if state:
            im = assets.item(state)
            tex = tx.add(("item", state), im)
            if (state, False) not in _ITEM_CACHE:
                _ITEM_CACHE[(state, False)] = extrude(im, 0, 0)
            shape = _ITEM_CACHE[(state, False)]
        return shape.with_(tex=tex).moved(m @ grip.held(model, bone, grip.kind_of(self.name)))


class Shaped:
    """What the game holds with a model and not with a flat picture: the shield and the trident."""

    def __init__(self, scene: Scene, name: str) -> None:
        size, bones = geometry(f"geometry.{name}")
        im = assets.image(f"textures/entity/{name}")
        faces = [f for b in bones.values() for c in b["cubes"] for f in _cube(c, b, size, (im.shape[1], im.shape[0]))]
        p = np.array([p for p, _ in faces])
        # to where Java has these models in the space of its items: a half turn around y, and the origin it uses
        p = p * (-1, 1, -1) + {"shield": (-1, -28, 1), "trident": (0, -24, 0)}[name]
        self.name = name
        self.shape = Quads.make(p / 16 - 0.5, np.array([t for _, t in faces]), scene.textures.add(("entity", name), im), flag=CUTOUT)

    def held_quads(self, m: np.ndarray, tx: Textures, model: Model, bone: str, state: str | None = None) -> Quads:
        return self.shape.moved(m @ grip.held(model, bone, state or self.name))


class Cast(Thing):
    """The line of a rod: it flies to the water, waits with its float, and comes back with what bit."""

    height = 0.2

    def __init__(self, scene: Scene, who: Actor, spot, at: float, bite: float) -> None:
        super().__init__(scene, spot)
        self.who, self.at, self.bite, self.fish = who, at, bite, None
        self.lands = at + 1.05
        self.float = shapes.boxes(scene.textures, [(0, 0.6, 0, 2.2, 1.6, 2.2, "#EE6A5B"), (0, -0.8, 0, 2.2, 1.4, 2.2, "#FBEBD0"), (0, 2, 0, 0.6, 1.6, 0.6, "#2B2850")])
        spot = self.path.start
        for t, n in ((self.lands, 12), (bite - 0.35, 8), (bite, 34)):
            if t < scene.seconds:
                scene.burst("splash", spot, t, count=n, spread=0.22, size=0.8)
                scene.sound("synth:splash", t, 0.3 if n < 34 else 0.5, where=spot)

    def tip(self, t: float) -> np.ndarray:
        return self.who.held_tip(t)

    def end(self, t: float) -> np.ndarray:
        """Where the end of the line is."""
        tip, spot, start = self.tip(t), np.array(self.path(t), float), self.at + 0.5
        hang = tip + (0.10 * math.sin(t * 3.1), -0.45, 0.10 * math.cos(t * 2.7))
        if t < start:
            return hang
        if t < self.lands:
            u = (t - start) / (self.lands - start)
            return hang + (spot - hang) * u + (0, 1.3 * 4 * u * (1 - u), 0)
        if t < self.bite:
            nibble = self.bite - t < 0.4
            return spot + (0, 0.035 * math.sin(t * 3.3) - (0.16 * abs(math.sin((self.bite - t) * 16)) if nibble else 0), 0)
        u = EASES["smooth"](min(1.0, (t - self.bite) / 0.75))
        swing = math.exp(-1.6 * max(0.0, t - self.bite - 0.6))
        hang = tip + (0.35 * swing * math.sin(t * 5), -0.95, 0.35 * swing * math.cos(t * 5))
        return spot + (hang - spot) * u + (0, 1.5 * 4 * u * (1 - u), 0)

    def quads(self, t: float, tx: Textures) -> Quads:
        if t < self.at:
            return Quads.empty()
        a, b = self.tip(t), self.end(t)
        u = np.linspace(0, 1, 13)[:, None]
        slack = 0.5 if self.lands <= t < self.bite else 0.08
        line = a + (b - a) * u - np.array([0, 1.0, 0]) * 4 * slack * u * (1 - u) * min(1.0, float(np.linalg.norm(b - a)) / 4)
        parts = [shapes.ribbon(tx, line, "#FFF8E8", 0.022)]
        if self.fish is None or t < self.bite:
            m = np.eye(4)
            m[:3, 3] = b
            parts.append(self.float.moved(m))
        return self.lit(Quads.join(parts), t)


class Block(Thing):
    """A block that is not part of the world: it falls, flies, turns, grows. Its position is the centre of its base."""

    def __init__(self, scene: Scene, name: str, pos, *, scale: float = 1.0, face=0.0, turning: float = 0.0) -> None:
        self.name = name
        self.shape = scene.block_shape(name)
        super().__init__(scene, pos, face=face, scale=scale)
        self.turning = turning
        self.primed: list[tuple[float, float]] = []

    def fall(self, at=0.0, height: float = 8.0, seconds: float | None = None, sound: bool = True):
        """Drops from above onto its place, with weight."""
        t = self.scene.time(at)
        x, y, z = self.path(t)
        sec = seconds or math.sqrt(2 * height / 32)
        self.shown += [(-1e9, False), (t, True)]
        self.path.to((x, y + height, z), t - 1e-3, 0)
        self.path.to((x, y, z), t, sec, "in")
        if sound:
            self.scene.sound(f"dig.{sound_of(self.name)}", t + sec, 1.0, 0.8, where=self)
            self.scene.burst("poof", (x, y + 0.1, z), t + sec, count=12, spread=0.45, size=0.7)
        return self

    def light_fuse(self, at=0.0, seconds: float = 2.5, sound: bool = True):
        """TNT about to go off: it blinks. Then call scene.explode."""
        t = self.scene.time(at)
        self.primed.append((t, t + seconds))
        if sound:
            self.scene.sound("random.fuse", t, 1.0, where=self)
        return self

    def quads(self, t: float, tx: Textures) -> Quads:
        r = np.eye(4)
        if self.turning:
            a = math.radians(self.turning * t)
            r[0, 0] = r[2, 2] = math.cos(a)
            r[0, 2], r[2, 0] = math.sin(a), -math.sin(a)
        c = np.diag([-1.0, 1, -1, 1])                                          # its south side is its front, like the face of a mob
        c[:3, 3] = (0.5, 0, 0.5)
        q = self.lit(self.shape.moved(self.matrix(t) @ r @ c), t)
        for a, b in self.primed:
            if a <= t < b and int((t - a) * 5) % 2 == 0:
                q = q.with_(over=(1, 1, 1, 0.7))
        return q

    def held_quads(self, m: np.ndarray, tx: Textures, model: Model, bone: str, state: str | None = None) -> Quads:
        centred = np.eye(4)
        centred[:3, 3] = -0.5
        return self.shape.moved(m @ grip.held(model, bone, "block") @ centred)


class Picture(Thing):
    """An image standing in the world, such as a logo or a screenshot: `height` blocks tall, seen from both sides."""

    def __init__(self, scene: Scene, image, pos, *, height: float = 2.0, face="south", scale: float = 1.0, glow: bool = True) -> None:
        im = np.asarray(image)
        self.height = height
        super().__init__(scene, pos, face=face, scale=scale)
        w = height * im.shape[1] / im.shape[0]
        self.reach = w / 2
        tex = scene.textures.add(("picture", id(image)), im)
        h, k = im.shape[:2]
        self.shape = Quads.make(((w / 2, 0, 0), (-w / 2, 0, 0), (-w / 2, height, 0), (w / 2, height, 0)), ((0, h), (k, h), (k, 0), (0, 0)), tex, flag=CUTOUT | TWOSIDED | (GLOW if glow else 0),
                                tint=(0.55, 0.55, 0.55, 1) if glow else (1, 1, 1, 1))

    def quads(self, t: float, tx: Textures) -> Quads:
        return self.lit(self.shape.moved(self.matrix(t)), t)
