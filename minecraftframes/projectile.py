"""What flies when a bow, a crossbow or a trident lets go: it falls on the way, sticks where it hits and hurts whom it hits.

The flight is that of the game: each tick (1/20 s) it moves by its speed, which then keeps 99% of itself and loses
0.05 blocks a tick downwards. It leaves at 3 blocks a tick from a full bow, 3.15 from a crossbow and 2.5 the trident.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from minecraftframes.actors import Actor, Thing
from minecraftframes.mobs import Model
from minecraftframes.raster import Quads, Textures
from minecraftframes.world import _soft

if TYPE_CHECKING:
    from minecraftframes.scene import Scene

SPEED = {"bow": 3.0, "crossbow": 3.15, "trident": 2.5}                         # blocks a tick
DRAG, GRAVITY = 0.99, 0.05
# of its model: where the point is, and where it points to
_SHAPE = {"arrow": ((0.0, 0.0, -3 / 16), (0.0, 0.0, -1.0)), "thrown_trident": ((0.0, 27 / 16, 0.0), (0.0, 1.0, 0.0))}


def _sum(n: float) -> float:
    return (1 - DRAG**n) / (1 - DRAG)


def flight(start: np.ndarray, velocity: np.ndarray, n: float) -> np.ndarray:
    """Where it is n ticks after it left."""
    p = start + velocity * _sum(n)
    p[1] -= GRAVITY * (n - _sum(n)) / (1 - DRAG)
    return p


def velocity_at(velocity: np.ndarray, n: float) -> np.ndarray:
    return velocity * DRAG**n - (0, GRAVITY * _sum(n), 0)


def towards(start: np.ndarray, goal: np.ndarray, speed: float) -> np.ndarray:
    """The speed to leave with to pass through goal, by the flattest of the two arcs."""
    for n in np.arange(0.05, 120, 0.05):
        v = goal - start
        v[1] += GRAVITY * (n - _sum(n)) / (1 - DRAG)
        v = v / _sum(n)
        if np.linalg.norm(v) <= speed:
            return v
    raise ValueError(f"the target is too far for this shot ({np.linalg.norm(goal - start):.0f} blocks): come closer, draw longer or give a higher speed=")


def _rotation(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The turn that takes the direction a to b."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, c = np.cross(a, b), float(a @ b)
    if c < -0.9999:
        axis = np.array([0.0, 1, 0]) if abs(a[1]) < 0.9 else np.array([1.0, 0, 0])
        return 2 * np.outer(axis, axis) - np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


class Shot(Thing):
    """An arrow or a trident in the air, and after it, where it stuck: `hit` is whom, or "block", or None; `lands` the second."""

    extra = True                                                               # it may leave the picture, and it stops inside blocks

    def __init__(self, scene: Scene, who: Actor, kind: str, release: float, speed: float, target=None, damage: bool = True) -> None:
        self.kind = self.name = "thrown_trident" if kind == "trident" else "arrow"
        eye = who.pos(release) + (0, who.height * who.size(release) * 0.82, 0)
        if target is None:
            yaw, pitch = math.radians(who.yaw(release)), math.radians(who._head(release)[0])
            aim = np.array([-math.sin(yaw) * math.cos(pitch), -math.sin(pitch), math.cos(yaw) * math.cos(pitch)])
        else:
            aim = self._goal(scene, target, release) - eye
            aim[1] = 0
        aim = aim / (np.linalg.norm(aim) or 1)
        start = eye + aim * 0.5
        super().__init__(scene, tuple(start))
        if target is None:
            velocity = aim * speed
        else:                                                                  # a target that walks: aim where it will be
            n = 0.0
            for _ in range(4):
                goal = self._goal(scene, target, release + n / 20)
                velocity = towards(start, goal, speed)
                n = float(np.linalg.norm(goal - start) / np.linalg.norm(velocity))
        self.who, self.start, self.velocity, self.release = who, start, velocity, release
        self.model = Model(scene.textures, self.kind)
        self.ticks, self.hit = self._fly(scene)
        self.lands = release + self.ticks / 20
        self.shown = [(-1e9, False), (release, True)]
        self.held_by: tuple[Thing, np.ndarray] | None = None
        if isinstance(self.hit, Thing):
            self.held_by = (self.hit, np.linalg.inv(self.hit.matrix(self.lands)) @ self._pose(self.ticks, 0.15))
            if damage and isinstance(self.hit, Actor):
                self.hit.hurt(self.lands, by=who, push=0.4)
        if self.hit is not None:
            name = ("item.trident.hit" if isinstance(self.hit, Thing) else "item.trident.hit_ground") if kind == "trident" else "random.bowhit"
            scene.sound(name, self.lands, 0.9, where=tuple(flight(start, velocity, self.ticks)))
        else:
            self.shown.append((self.lands, False))

    @staticmethod
    def _goal(scene: Scene, target, t: float) -> np.ndarray:
        if isinstance(target, Thing):
            return target.pos(t) + (0, target.height * target.size(t) * 0.6, 0)
        p = [float(v) for v in target]
        if len(p) == 2:
            p = [p[0], scene.floor(*p) if scene.world else 0.0, p[1]]
        return np.array(p, float)

    def _fly(self, scene: Scene) -> tuple[float, object]:
        """(ticks until it stops, what stops it)."""
        others = [x for x in scene.things if isinstance(x, Actor) and x is not self.who]
        n = 0.0
        while n < 100:                                                         # five seconds
            n += 0.15 / max(float(np.linalg.norm(velocity_at(self.velocity, n))), 0.15)
            p, t = flight(self.start, self.velocity, n), self.release + n / 20
            for x in others:
                if not x.visible(t):
                    continue
                s = x.size(t)
                wide, d = max(0.3, min(x.reach, x.height) * 0.5) * s, p - x.pos(t)
                if abs(d[0]) <= wide and abs(d[2]) <= wide and 0 <= d[1] <= x.height * s:
                    return n, x
            if scene.world is None:
                if p[1] <= 0:
                    return n, "block"
            else:
                block = scene.world.get(p, t)
                if block != "air" and not _soft(block):
                    return n, "block"
        return n, None

    def _pose(self, n: float, sunk: float = 0.0) -> np.ndarray:
        """Where its model goes after n ticks. sunk: how far past the point of the hit."""
        v = velocity_at(self.velocity, n)
        tip, ahead = (np.array(a) for a in _SHAPE[self.kind])
        m = np.eye(4)
        m[:3, :3] = _rotation(ahead, v)
        m[:3, 3] = flight(self.start, self.velocity, n) + v / np.linalg.norm(v) * sunk - m[:3, :3] @ tip
        return m

    def visible(self, t: float) -> bool:
        return super().visible(t) and (self.held_by is None or t < self.lands or self.held_by[0].visible(t))

    def pos(self, t: float) -> np.ndarray:
        if self.held_by and t >= self.lands:
            return (self.held_by[0].matrix(t) @ self.held_by[1])[:3, 3]
        return flight(self.start, self.velocity, min(max(t - self.release, 0.0) * 20, self.ticks))

    def centre(self, t: float) -> np.ndarray:
        """Where its light is read: behind the point, that may be inside a block."""
        v = velocity_at(self.velocity, min(max(t - self.release, 0.0) * 20, self.ticks))
        return self.pos(t) - v / np.linalg.norm(v) * 0.6

    def quads(self, t: float, tx: Textures) -> Quads:
        if self.held_by and t >= self.lands:
            m = self.held_by[0].matrix(t) @ self.held_by[1]
        else:
            n = min(max(t - self.release, 0.0) * 20, self.ticks)
            m = self._pose(n, 0.15 if t >= self.lands and self.hit == "block" else 0.0)
        return self.lit(self.model.quads.moved(m), t)
