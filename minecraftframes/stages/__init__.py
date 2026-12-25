"""Places ready to film in: `place = s.stage("village")`.

A stage gives the scene its world, its hour, its light and its inhabitants, and knows by name where to stand (`place["well"]`), which blocks can be used (`place.block("chest")`),
who lives there (`place.cast["golem"]`) and from where it is seen best (`place.view("wide")`). One acts around (0, 0) and the camera goes to the south, as in every world.
"""

from __future__ import annotations

import inspect
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from minecraftframes import assets
from minecraftframes.world import World, _noise, _plants

if TYPE_CHECKING:
    from minecraftframes.actors import Actor
    from minecraftframes.scene import Camera, Scene

RING = ("north", "east", "south", "west")


class Spot(tuple):
    """Where one stands, (x, z) or (x, y, z), and where one looks from there."""

    face: object

    def __new__(cls, pos, face="south"):
        out = super().__new__(cls, (float(v) for v in pos))
        out.face = face
        return out


class Pen:
    """Writes blocks from a corner of its own and turned by quarters, so that a house is drawn once and can look anywhere. Drawn, its front looks south: a goes to the right, b up and c to the front."""

    def __init__(self, world: World, x: int, y: int, z: int, front: str = "south") -> None:
        self.w, self.at, self.q = world, (int(x), int(y), int(z)), (RING.index(front) - 2) % 4

    def spot(self, a: float, b: float, c: float) -> tuple[float, float, float]:
        for _ in range(self.q):
            a, c = -c, a
        return self.at[0] + a, self.at[1] + b, self.at[2] + c

    def middle(self, a: float, c: float) -> tuple[float, float]:
        """The middle of a cell, to stand on it."""
        x, _, z = self.spot(a, 0, c)
        return x + 0.5, z + 0.5

    def look(self, face: str) -> str:
        return RING[(RING.index(face) + self.q) % 4]

    def block(self, name: str) -> str:
        if self.q and "[" in name:
            name = re.sub(r"facing=(north|east|south|west)", lambda m: f"facing={self.look(m[1])}", name)
            if self.q % 2:
                name = re.sub(r"axis=([xz])", lambda m: f"axis={'z' if m[1] == 'x' else 'x'}", name)
        return name

    def set(self, a: int, b: int, c: int, name: str) -> Pen:
        self.w.set(self.spot(a, b, c), self.block(name))
        return self

    def fill(self, p, q, name: str, **k) -> Pen:
        self.w.fill(self.spot(*p), self.spot(*q), self.block(name), **k)
        return self

    def door(self, a: int, b: int, c: int, wood: str = "oak", **state) -> Pen:
        more = "".join(f",{k}={v}" for k, v in state.items())
        return self.set(a, b, c, f"{wood}_door[facing=north,half=lower{more}]").set(a, b + 1, c, f"{wood}_door[facing=north,half=upper{more}]")

    def gable(self, a0: int, a1: int, c0: int, c1: int, b: int, stairs: str, wall: str, ridge: str, over: int = 1, deep: bool = False) -> int:
        """A roof of two slopes over the walls a0..a1, c0..c1, whose ridge goes from side to side, or from front to back (deep). Returns the height of its ridge."""
        if deep:
            left, right = a0 - 1, a1 + 1
            while left <= right:
                if left == right:
                    self.fill((left, b, c0 - over), (left, b, c1 + over), ridge)
                    break
                self.fill((left, b, c0 - over), (left, b, c1 + over), f"{stairs}[facing=east]").fill((right, b, c0 - over), (right, b, c1 + over), f"{stairs}[facing=west]")
                if right - 1 > left:
                    for c in (c0, c1):
                        self.fill((left + 1, b, c), (right - 1, b, c), wall)
                left, right, b = left + 1, right - 1, b + 1
            return b
        front, back = c1 + 1, c0 - 1
        while front >= back:
            if front == back:
                self.fill((a0 - over, b, front), (a1 + over, b, front), ridge)
                break
            self.fill((a0 - over, b, front), (a1 + over, b, front), f"{stairs}[facing=north]")
            self.fill((a0 - over, b, back), (a1 + over, b, back), f"{stairs}[facing=south]")
            if front - 1 > back:
                for a in (a0, a1):
                    self.fill((a, b, back + 1), (a, b, front - 1), wall)
            front, back, b = front - 1, back + 1, b + 1
        return b


class Stage:
    """The place of a scene. What its builder writes: `world`, spots, blocks, views and cast."""

    def __init__(self, scene: Scene, name: str, *, life: bool, seed: int) -> None:
        self.scene, self.name, self.life, self.seed = scene, name, life, seed
        self.spots: dict[str, Spot] = {}
        self.blocks: dict[str, tuple[int, int, int]] = {}
        self.cast: dict[str, Actor] = {}
        self.views: dict[str, dict] = {}
        self.rng = np.random.default_rng(seed + 11)

    # ------------------------------------------------------------------ what a video uses
    def __getitem__(self, name: str) -> Spot:
        """Where to stand: s.player(place["door"])."""
        if name not in self.spots:
            raise ValueError(f"the stage {self.name!r} has no place {name!r}: it has {', '.join(self.spots)}")
        return self.spots[name]

    def block(self, name: str) -> tuple[int, int, int]:
        """The cell of a block with a name: s.break_block(place.block("diamond"), at=2)."""
        if name not in self.blocks:
            raise ValueError(f"the stage {self.name!r} has no block {name!r}: it has {', '.join(self.blocks) or 'none'}")
        return self.blocks[name]

    def view(self, name: str = "wide", at=0.0, seconds: float = 0.0, how: str = "smooth") -> Camera:
        """The camera goes to one of the views of the place: place.view("wide").push(0.15)."""
        if name not in self.views:
            raise ValueError(f"the stage {self.name!r} has no view {name!r}: it has {', '.join(self.views)}")
        return self.scene.camera.go(**self.views[name], at=at, seconds=seconds, how=how)

    # ------------------------------------------------------------------ what a builder writes
    @property
    def world(self) -> World:
        return self.scene.world

    @world.setter
    def world(self, w: World) -> None:
        self.scene.world = w

    def land(self, heights: np.ndarray, *more, **k) -> World:
        self.world = World.land(heights, *more, **k)
        self.world.deck = np.asarray(heights).astype(np.int32)
        return self.world

    def plants(self, share: float, kind: str = "plains", clear: float = 5.0) -> None:
        _plants(self.world, share, self.seed, kind, clear)
        self.world.version += 1

    def spot(self, name: str, pos, face="south") -> None:
        self.spots[name] = Spot(pos, face)

    def look(self, name: str, eye, look, fov: float = 50.0) -> None:
        self.views[name] = {"eye": tuple(float(v) for v in eye), "look": tuple(float(v) for v in look), "fov": fov}

    def live(self, name: str, kind: str, pos, **look) -> Actor | None:
        """An inhabitant, if they were asked for."""
        if not self.life:
            return None
        self.cast[name] = self.scene.mob(kind, pos, **look)
        self.cast[name].extra = True                                           # `check` does not miss it if the camera leaves it out
        return self.cast[name]

    def stroll(self, name: str, *points, start: float = 0.0, speed: float = 1.0, rest: float = 1.2) -> None:
        """An inhabitant that comes and goes between points for as long as the scene lasts."""
        if name not in self.cast:
            return
        a, t, i = self.cast[name], start, 0
        while t < self.scene.seconds:
            a.walk(points[i % len(points)], at=t, speed=speed)
            t, i = a.arrives + rest, i + 1

    def hum(self, sound: str, every: float, volume: float, where=None) -> None:
        """A sound of the place, again and again."""
        t = 0.0
        while self.life and t < self.scene.seconds:
            self.scene.sound(sound, t, volume, where=where)
            t += every

    def air(self, kind: str, pos, rate: float, **more) -> None:
        """Particles that never stop: `rate` of them each second."""
        sec = self.scene.seconds + 3
        self.scene.burst(kind, pos, -3.0, count=max(1, round(rate * sec)), seconds=sec, **more)


@dataclass
class Entry:
    build: Callable
    also: tuple[str, ...]
    about: str
    time: str
    dimension: str


STAGES: dict[str, Entry] = {}


def stage(name: str, *also: str, time: str = "day", dimension: str = "overworld"):
    """Register a builder. Its docstring is what `minecraftframes stages` tells, and its keywords are the options of the stage."""
    def keep(f: Callable) -> Callable:
        STAGES[name] = Entry(f, also, " ".join(inspect.getdoc(f).split()), time, dimension)
        return f

    return keep


def hills(size: int, seed: int, amp: float, flat: Callable | None = None, scales=(34, 15, 7)) -> np.ndarray:
    """Heights of a landscape that is at 0 where it is acted. flat(x, z): 0 where it stays flat, up to 1 where the hills are whole."""
    g = np.arange(size) - size // 2 + 0.5
    xx, zz = np.meshgrid(g, g, indexing="ij")
    k = np.clip((np.hypot(xx, zz) - 9) / 16, 0, 1) if flat is None else np.clip(flat(xx, zz), 0, 1)
    return np.round((_noise(size, seed, scales, (1.0, 0.4, 0.15)) * amp + amp * 0.3) * k).astype(int)


def find(name: str) -> str:
    key = name.strip().lower().replace(" ", "_").replace("-", "_")
    for k, e in STAGES.items():
        if key == k or key in e.also:
            return k
    raise ValueError(assets.suggest(key, {*STAGES, *(x for e in STAGES.values() for x in e.also)}, "stage") if name else f"a stage is one of {', '.join(STAGES)}")


def options(name: str) -> dict[str, object]:
    return {k: p.default for k, p in list(inspect.signature(STAGES[name].build).parameters.items())[1:]}


def build(scene: Scene, name: str, *, time=None, life: bool = True, seed: int = 1, **more) -> Stage:
    name = find(name)
    e, known = STAGES[name], options(name)
    for k in more:
        if k not in known:
            raise ValueError(f"the stage {name!r} has no option {k!r}: it has time, life, seed{''.join(f', {x}' for x in known)}")
    scene.dimension = e.dimension
    scene.place_time(e.time if time is None else time)
    p = Stage(scene, name, life=life, seed=seed)
    e.build(p, **more)
    for v in p.views.values():                                                 # a view looks at what is seen first in its direction: the picture is the same
        eye, look = np.array(v["eye"]), np.array(v["look"])
        far = float(np.linalg.norm(look - eye))
        hit = next((k for k in np.arange(0.5, far, 0.25) if p.world.hides(eye + (look - eye) / far * k)), None)
        if hit:
            v["look"] = tuple(float(q) for q in eye + (look - eye) / far * max(hit - 0.25, 0.5))
    first = next(iter(p.views))
    v = p.views[first]
    scene.camera.first.update(eye=scene.camera._spot(v["eye"]), look=scene.camera._spot(v["look"]), fov=v["fov"])
    return p


def tell(name: str) -> str:
    """What a stage has, for whoever is going to write a video in it."""
    from minecraftframes.scene import Video

    name = find(name)
    e, p = STAGES[name], Video("stage", captions=False).scene(1).stage(name)
    more = "".join(f", {k}={v!r}" for k, v in options(name).items())
    out = [f'{name}   (also: {", ".join(e.also)})', e.about, f'  options: time={e.time!r}, life=True, seed=1{more}' if e.dimension == "overworld" else f"  options: life=True, seed=1{more}",
           "  places: " + ", ".join(f"{k} ({', '.join(f'{v:g}' for v in q)})" for k, q in p.spots.items())]
    out += ["  blocks: " + ", ".join(p.blocks)] if p.blocks else []
    out += ["  views:  " + ", ".join(p.views)] + (["  cast:   " + ", ".join(p.cast)] if p.cast else [])
    return "\n".join(out)


from minecraftframes.stages import depths, indoors, outdoors, studios  # noqa: F401
