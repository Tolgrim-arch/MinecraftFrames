"""`Video` and `Scene`: what a video.py writes.

    from minecraftframes import Video, World

    v = Video("creeper", music="curious")
    s = v.scene(say="El creeper nació de un error.")
    s.world = World.terrain("plains", seed=3)
    pig = s.mob("pig", (0, 0))
    s.camera.shot(pig, "medium")
    pig.vanish(at="error")

Every `at` is a second of the scene or a word of its narration. `Scene.frame(t)` draws any instant on its own.
"""

from __future__ import annotations

import math
import unicodedata
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from minecraftframes import assets, light, news, overlay, particles, tempo
from minecraftframes.actors import EASES, Actor, Block, Channel, Item, Picture, Thing, ease
from minecraftframes.blocks import Library, linear, sound_of, split, texture_path
from minecraftframes.music.song import STYLES
from minecraftframes.raster import CUTOUT, NOSHADOW, Engine, Quads, Textures, look_at, project
from minecraftframes.sound import Cue, check_name
from minecraftframes.voice import Narration
from minecraftframes.world import World

if TYPE_CHECKING:
    from minecraftframes.stages import Stage

TRANSITIONS = ("cut", "fade", "flash", "blocks", "pixels", "portal", "zoom")
SHOTS = {"close": (1.5, 0.80), "medium": (2.3, 0.62), "full": (3.3, 0.50), "wide": (4.8, 0.45), "far": (8.5, 0.4)}


class Camera:
    """Where it is looked from. Each order starts at its second and lasts; between orders the camera rests, unless it follows somebody."""

    def __init__(self, scene: Scene) -> None:
        self.scene = scene
        self.keys: list[tuple[float, float, dict, str]] = []
        self.shakes: list[tuple[float, float, float]] = []
        self.first = {"eye": lambda t: np.array([4.0, 3.0, 8.0]), "look": lambda t: np.array([0.0, 1.0, 0.0]), "fov": 50.0, "roll": 0.0}
        self.handheld = 0.0

    def _spot(self, p, high: float = 0.6):
        if isinstance(p, Thing):
            return lambda t: p.pos(t) + (0, p.height * p.size(t) * high, 0)
        if callable(p):
            return lambda t: np.asarray(p(t), float)
        q = np.array([float(v) for v in p])
        if q.shape != (3,):
            raise ValueError(f"a point for the camera is (x, y, z), an actor or a function of t, not {p!r}")
        return lambda t: q

    def go(self, eye=None, look=None, *, at=0.0, seconds: float = 0.0, fov: float | None = None, roll: float | None = None, how: str = "smooth") -> Camera:
        """Travel to an eye that looks at something, in `seconds` (0 = cut). What is not given stays as it was. eye and look: (x, y, z), an actor or a function of t."""
        ease(how)
        t = self.scene.time(at)
        new: dict = {}
        if eye is not None:
            new["eye"] = self._spot(eye)
        if look is not None:
            new["look"] = self._spot(look)
        if fov is not None:
            new["fov"] = float(fov)
        if roll is not None:
            new["roll"] = float(roll)
        self.keys.append((t, float(seconds), new, how))
        self.keys.sort(key=lambda k: k[0])
        return self

    def shot(self, who: Thing | list | tuple, size: str | float = "medium", *, angle: float = 25.0, height: float = 0.25, at=0.0, seconds: float = 0.0, fov: float = 42.0, how: str = "smooth",
             follow: bool = False, side=None) -> Camera:
        """Frame somebody, or a list of actors together, without calculating anything. size: close, medium, full, wide, far, or how many times its height fits in the picture.
        angle: 0 = in front of its face, 90 = its left side, 180 = behind. height: how much the eye rises (0 level, 1 from above, -0.2 from the ground).
        follow: go with it when it moves. side: use this direction of the compass as its front, instead of the way it faces."""
        t0 = self.scene.time(at)
        group = list(who) if isinstance(who, (list, tuple)) and any(isinstance(w, Thing) for w in who) else None
        if group and not all(isinstance(w, Thing) for w in group):
            raise ValueError("shot() takes one actor, a point (x, y, z), or a list with only actors")
        if group:
            who = group[0]
        if isinstance(size, str) and size not in SHOTS:
            raise ValueError(f"no shot {size!r}: use {', '.join(SHOTS)}, or a number (2 = twice its height)")
        k, high = SHOTS[size] if isinstance(size, str) else (float(size), 0.5)
        thing = isinstance(who, Thing)
        big = max(who.size(t0 + max(seconds, 0.5)), 0.3) if thing else 1.0
        tall, wide = (max(who.height * big, 0.5), who.reach * big) if thing else (1.0, 0.5)
        lens = math.tan(math.radians(fov) / 2)                                 # the picture is narrow: a long body has to fit too
        dist = max(tall * k / 2 / lens, max(tall * 0.32, wide * 0.42) * k / (lens * self.scene.video.width / self.scene.video.height))
        if thing:
            front = who._angle(side, t0) if side is not None else who.yaw(t0 + 1e-3)
        else:
            front = 0.0
        a = math.radians(front + angle)

        def middle(u: float) -> np.ndarray:                                    # of all of them, at the height of the lowest
            p = np.array([w.pos(u) for w in group])
            c = (p.min(0) + p.max(0)) / 2
            c[1] = p[:, 1].min()
            return c

        if group:
            u = max(t0, 0.0) + seconds
            c, right = middle(u), np.array([math.cos(a), 0, math.sin(a)])
            sizes = [max(w.size(t0 + max(seconds, 0.5)), 0.3) for w in group]
            tall = max(max(w.pos(u)[1] - c[1] + w.height * s for w, s in zip(group, sizes, strict=True)), 0.5)
            span = max(abs(float((w.pos(u) - c) @ right)) + max(w.reach * s, 0.6) for w, s in zip(group, sizes, strict=True))
            deep = max(abs(float((w.pos(u) - c) @ (-right[2], 0, right[0]))) for w in group)
            dist = max(tall * k / 2 / lens, span * 1.1 / (lens * self.scene.video.width / self.scene.video.height) + deep)
        away = np.array([-math.sin(a), 0, math.cos(a)]) * dist
        away[1] = dist * height

        def aim(t: float) -> np.ndarray:
            u = t if follow else max(t0, 0.0)
            base = middle(u) if group else who.pos(u) if thing else np.asarray(who, float)
            return base + (0, tall * high - dist * lens * 0.10, 0)                # a bit over the middle: the subtitles go below

        room: list[float] = []

        def eye(t: float) -> np.ndarray:
            if not room:                                                       # once, when everything is written
                room.append(self._room(aim(t0), away, t0))
            return self._free(aim(t) + away * room[0])

        self.keys.append((t0, float(seconds), {"eye": eye, "look": aim, "fov": fov, "roll": 0.0}, how))
        self.keys.sort(key=lambda x: x[0])
        return self

    def _room(self, look: np.ndarray, away: np.ndarray, t: float) -> float:
        """The share of the way to the eye that is free: a shot comes closer rather than hide behind a tree. Under half of it, it stays and `check` tells."""
        w = self.scene.world
        if w is None:
            return 1.0
        n = float(np.linalg.norm(away))
        for d in np.arange(1.0, n, 0.2):
            if w.hides(look + away / n * d, t):
                return float((d - 0.6) / n) if d - 0.6 > n * 0.5 else 1.0
        return 1.0

    def _free(self, eye: np.ndarray) -> np.ndarray:
        """Not under the ground."""
        w = self.scene.world
        if w is not None:
            floor = self.scene.floor(eye[0], eye[2])
            if w.rooms and not any((lo <= eye).all() and (eye < hi).all() for lo, hi in w.rooms):
                floor = min(float(lo[1]) for lo, _ in w.rooms)                 # behind the walls
            if eye[1] < floor + 0.25:
                eye = np.array([eye[0], floor + 0.25, eye[2]])
        return eye

    def orbit(self, around, *, at=0.0, seconds: float = 4.0, degrees: float = 90.0, start: float | None = None, radius: float | None = None, height: float | None = None, fov: float | None = None,
              how: str = "smooth") -> Camera:
        """Go around something. Without start, radius and height it begins where the camera is."""
        ease(how)
        t0 = self.scene.time(at)
        c = self._spot(around)
        e, m = self.eye(t0, still=True), c(t0)
        d = e - m
        r = math.hypot(d[0], d[2]) if radius is None else radius
        a0 = math.degrees(math.atan2(d[0], d[2])) if start is None else start
        h = d[1] if height is None else height

        def eye(t: float) -> np.ndarray:
            a = math.radians(a0 + degrees * EASES[how](min(max((t - t0) / seconds, 0), 1)))
            return self._free(c(t) + (math.sin(a) * r, h, math.cos(a) * r))

        self.keys.append((t0, 0.0, {"eye": eye, "look": c, **({"fov": fov} if fov else {})}, "linear"))
        self.keys.sort(key=lambda x: x[0])
        return self

    def zoom(self, fov: float, at=0.0, seconds: float = 0.5, how: str = "smooth") -> Camera:
        """Only the lens: 20 is a telephoto, 50 normal, 90 wide."""
        return self.go(fov=fov, at=at, seconds=seconds, how=how)

    def push(self, share: float = 0.2, at=0.0, seconds: float = 3.0, how: str = "smooth") -> Camera:
        """Come closer (or away, if it is negative) by a share of the distance. A slow push keeps a still shot alive."""
        t0 = self.scene.time(at)
        s = self._state(t0)
        eye, look = s["eye"], s["look"]
        return self.go(lambda t: eye(t) + (look(t) - eye(t)) * share, at=t0, seconds=seconds, how=how)

    def shake(self, at=0.0, seconds: float = 0.5, power: float = 1.0) -> Camera:
        self.shakes.append((self.scene.time(at), seconds, power))
        return self

    def _state(self, t: float) -> dict:
        """The functions in force at t, already mixed if it is travelling."""
        cur = dict(self.first)
        for at, sec, new, how in self.keys:
            if at > t + 1e-9:
                break
            if sec > 0 and t < at + sec:
                u = EASES[how]((t - at) / sec)
                old = dict(cur)
                for k, v in new.items():
                    cur[k] = (lambda x, a=old[k], b=v, u=u: a(x) + (b(x) - a(x)) * u) if k in ("eye", "look") else old[k] + (v - old[k]) * u
            else:
                cur.update(new)
        return cur

    def eye(self, t: float, still: bool = False) -> np.ndarray:
        return self.view(t, still)[0]

    def view(self, t: float, still: bool = False) -> tuple[np.ndarray, np.ndarray, float, float]:
        """(eye, point it looks at, vertical field, roll)."""
        s = self._state(t)
        eye, look, fov, roll = np.array(s["eye"](t), float), np.array(s["look"](t), float), s["fov"], s["roll"]
        if not still:
            d = float(np.linalg.norm(look - eye))
            if self.handheld:
                look = look + np.array([math.sin(t * 1.1) + math.sin(t * 2.3) * 0.5, math.sin(t * 1.4 + 1) + math.sin(t * 2.9) * 0.4, 0]) * 0.006 * d * self.handheld
            for a, sec, p in self.shakes:
                if a <= t < a + sec:
                    k = (1 - (t - a) / sec) ** 2 * p * 0.035 * d
                    look = look + np.array([math.sin(t * 71), math.sin(t * 89 + 2), math.sin(t * 63 + 1)]) * k
                    roll += math.sin(t * 57) * (1 - (t - a) / sec) ** 2 * p * 1.6
        return eye, look, fov, roll


class Scene:
    """A place, who is in it, a camera and what is heard."""

    def __init__(self, video: Video, seconds: float, words: list, voice, transition: str, start: float) -> None:
        self.video, self.seconds, self.words, self.voice, self.transition, self.start = video, seconds, words, voice, transition, start
        self.textures: Textures = video.textures
        self._world: World | None = None
        self.things: list[Thing] = []
        self.bursts: list = []
        self.overlays: list[overlay.Overlay] = []
        self.cues: list[tuple[float, str, float, float, object, float]] = []
        self.steps: list[tuple[float, Actor]] = []
        self.points: list[tuple[float, float, object, tuple, float]] = []
        self.cracks: list[tuple[float, float, tuple]] = []
        self.flashes: list[tuple[float, float, tuple]] = []
        self.hour = Channel(10.0)
        self.dimension, self.fog, self.sky_colour = "overworld", None, None
        self.shadows, self.clouds, self.sun_from = 1.0, None, 35.0
        self.grade = dict(video.grade)
        self.rain: list[tuple[str, Channel]] = []
        self.under_water = False
        self.water_colour: str | tuple | None = None                           # under the water: its colour, and from where to where it hides things
        self.water_far: tuple[float, float] | None = None
        self.lamps: str | tuple | None = None
        self.camera = Camera(self)
        self._lib = None

    # ------------------------------------------------------------------ time
    def time(self, at) -> float:
        """A second of the scene. "word" is when that word is said, "word+0.3" a bit later, "word#2" its second time, "end" the end of the scene, "end-1" one before."""
        if isinstance(at, (int, float, np.floating, np.integer)):
            return float(at)
        if not isinstance(at, str):
            raise TypeError(f"`at` is a second or a word of the narration, not {at!r}")
        s, extra = at.strip(), 0.0
        for sign in "+-":
            head, sep, tail = s.rpartition(sign)
            if sep and tail.replace(".", "", 1).isdigit() and head:
                s, extra = head.strip(), float(sign + tail)
                break
        if s in ("end", "start"):
            return (self.seconds if s == "end" else 0.0) + extra
        s, _, nth = s.partition("#")
        want = [_bare(w) for w in s.split()]
        said = [_bare(w.text) for w in self.words]
        hits = [i for i in range(len(said) - len(want) + 1) if said[i : i + len(want)] == want]
        n = int(nth) if nth else 1
        if not want or len(hits) < n:
            if not self.words:
                raise ValueError(f"at={at!r} is a word, but this scene says nothing: give seconds, or v.scene(say=...)")
            raise ValueError(f"at={at!r}: the scene does not say it{f' {n} times' if n > 1 else ''}. It says: {' '.join(w.text for w in self.words)}")
        return self.words[hits[n - 1]].start + extra

    def beat(self, n: float) -> float:
        """The second of this scene in which the beat n of the music falls, counting from the first beat inside it."""
        if not self.video.bpm:
            raise ValueError(self.video._no_beats("beat()"))
        b = 60 / self.video.bpm
        return math.ceil((self.start - 0.5 / self.video.fps) / b - 1e-6) * b - self.start + n * b

    # ------------------------------------------------------------------ the place
    @property
    def world(self) -> World | None:
        return self._world

    @world.setter
    def world(self, w: World | None) -> None:
        if w is not None and not isinstance(w, World):
            raise ValueError("scene.world is a World: World.flat(), World.terrain('plains'), World(size, origin)")
        self._world = w

    def stage(self, name: str, *, time=None, life: bool = True, seed: int = 1, **options) -> Stage:
        """A place ready to film in: village, mine, tunnel, portal, nether, house, house_inside, lab, enchanting, farm, ancient_city, end, river, desert (`minecraftframes stages` tells what each one has).
        It sets the world, the hour, the light and a first view. time: another hour. life: with its inhabitants. seed: another landscape."""
        from minecraftframes import stages

        return stages.build(self, name, time=time, life=life, seed=seed, **options)

    def floor(self, x: float, z: float) -> float:
        """The top of the ground of a column, with what there was at the beginning."""
        w = self._world
        if w is None:
            return -1e9
        k = (w.version, math.floor(x), math.floor(z))
        cache = w._cache.setdefault("floor", {})
        if k not in cache:
            c = w._cell((x, w.origin[1], z))
            cache[k] = float(w.surface(x, z)) if c else float(w.origin[1])
        return cache[k]

    def ground(self, path, t: float) -> float:
        """The height of somebody who walks: on the highest block under its feet, as in the game, and the steps taken as a slope that starts just before. path: its position in time."""
        r, out = 0.28, 0.0
        for dt in (-0.12, -0.06, 0.0, 0.06, 0.12):
            u = max(t + dt, 0.0)
            x, _, z = path(u)
            under = self._height(x, z, u)
            out += max(h for dx in (-r, 0, r) for dz in (-r, 0, r) if (h := self._height(x + dx, z + dz, u)) <= under + 1.01 or self._world.deck is None) / 5     # more than a step is a wall
        return out

    def _height(self, x: float, z: float, t: float) -> float:
        w = self._world
        if not w.changes:
            return self.floor(x, z)
        k = ("t", w.key(t), math.floor(x), math.floor(z))
        cache = w._cache.setdefault("floor", {})
        if k not in cache:
            cache[k] = float(w.surface(x, z, t))
        return cache[k]

    def place_time(self, value, at=None, seconds: float = 0.0) -> Scene:
        """The hour: 0 to 24, or dawn, morning, day, noon, afternoon, sunset, dusk, night. With `at` and `seconds`, time runs until it."""
        h = light.hour(value)
        if at is None:
            self.hour.start = h
        else:
            t = self.time(at)
            now = self.hour(t)
            while h < now and seconds > 0:
                h += 24
            self.hour.to(h, t, seconds, "smooth")
        return self

    def weather(self, kind: str = "rain", at=0.0, strength: float = 1.0, seconds: float = 1.0) -> Scene:
        if kind not in ("rain", "snow"):
            raise ValueError("weather is 'rain' or 'snow'")
        ch = Channel(0.0)
        ch.to(strength, self.time(at), seconds if self.time(at) > 0 else 0.0)
        self.rain.append((kind, ch))
        if kind == "rain":
            t = self.time(at)
            while t < self.seconds:
                self.sound("ambient.weather.rain", t, 0.5 * strength)
                t += 1.4
        return self

    def light(self, pos, colour="#FFB060", power: float = 2.0, radius: float = 8.0, at=0.0, until=None) -> Scene:
        """A lamp that is not a block: to fill a face or to colour a corner. pos may be an actor."""
        a, b = self.time(at), 1e9 if until is None else self.time(until)
        self.points.append((a, b, pos, tuple(c * power for c in linear(colour)), radius))
        return self

    # ------------------------------------------------------------------ who
    def _add(self, thing):
        self.things.append(thing)
        return thing

    def mob(self, kind: str, pos=(0, 0), **look) -> Actor:
        """A mob: "creeper", "pig", "villager"... pos: (x, z) on the ground, or (x, y, z). look: face, scale, variant, baby, dye (sheep), profession (villager), skin (player)."""
        return self._add(Actor(self, kind, pos, **look))

    def player(self, pos=(0, 0), skin: str | None = None, **look) -> Actor:
        """Steve, or the skin of a PNG file. look: variant="alex" for the thin arms."""
        if skin and not Path(skin).is_file() and self.video.folder and (self.video.folder / skin).is_file():
            skin = str(self.video.folder / skin)
        if skin and not Path(skin).is_file():
            raise ValueError(f"no skin file {skin!r}: it is the 64x64 PNG of the player")
        return self._add(Actor(self, "player", pos, skin=skin, **look))

    def item(self, name: str, pos=(0, 0), **look) -> Item:
        """An item that floats and turns: "diamond", "diamond_sword", "golden_apple"... look: scale, turning (degrees a second), bob, shine."""
        return self._add(Item(self, name, pos, **look))

    def block(self, name: str, pos=(0, 0), **look) -> Block:
        """A loose block that can fall, turn and fly. For one that belongs to the place: `place`."""
        return self._add(Block(self, name, pos, **look))

    def picture(self, file, pos=(0, 0), **look) -> Picture:
        """An image file standing in the world. look: height in blocks, face, glow."""
        return self._add(Picture(self, self.video.load_image(file), pos, **look))

    def block_shape(self, name: str) -> Quads:
        """One block as quads, from (0, 0, 0) to (1, 1, 1)."""
        if self._lib is None:
            self._lib = Library(self.textures, self._world.biome if self._world else "plains")
        lib = self._lib
        i = lib.id(name)
        start, p, uv, tint, meta, *_ = lib.arrays()
        a, b = start[i], start[i + 1]
        return Quads.make(p[a:b], uv[a:b], meta[a:b, 0], tint=tint[a:b], flag=meta[a:b, 1])

    # ------------------------------------------------------------------ what happens to the blocks
    def _need_world(self) -> World:
        if self._world is None:
            raise ValueError("give the scene a world first: s.world = World.terrain('plains')")
        return self._world

    def place(self, pos, block: str, at=0.0, sound: bool = True, puff: bool = True) -> Scene:
        """A block appears, with its sound."""
        t = self.time(at)
        self._need_world().set(pos, block, at=t)
        if sound and split(block)[0] != "air":
            self.sound(f"dig.{sound_of(block)}", t, 0.8, 0.8, where=_mid(pos))
        if puff:
            self.burst("poof", _mid(pos), t, count=6, spread=0.5, size=0.5)
        return self

    def break_block(self, pos, at=0.0, seconds: float = 0.0, sound: bool = True) -> Scene:
        """A block breaks. seconds: how long it cracks before."""
        t = self.time(at)
        w = self._need_world()
        name = w.get(pos, t)
        if name == "air":
            raise ValueError(f"there is no block to break in {tuple(pos)} at {t:g} s")
        end = t + seconds
        if seconds > 0:
            self.cracks.append((t, end, tuple(math.floor(v) for v in pos)))
            if sound:
                for i in range(int(seconds / 0.25)):
                    self.sound(f"hit.{sound_of(name)}" if f"hit.{sound_of(name)}" in _sound_names() else f"dig.{sound_of(name)}", t + i * 0.25, 0.35, 0.7, where=_mid(pos))
        w.set(pos, "air", at=end)
        self._bits(name, _mid(pos), end)
        if sound:
            self.sound(f"dig.{sound_of(name)}", end, 1.0, 0.8, where=_mid(pos))
        return self

    def open(self, pos, at=0.0, seconds: float = 0.35, shut: bool = False, sound: bool = True) -> Scene:
        """Open a chest, a door, a gate or a trapdoor of the world; shut=True closes it."""
        t, w = self.time(at), self._need_world()
        pos = tuple(math.floor(v) for v in pos)
        name = w.get(pos, t)
        n, st = split(name)
        chest = n.endswith("chest")
        if not (chest or n.endswith(("door", "fence_gate"))):
            raise ValueError(f"{name} in {pos} cannot be opened: it takes a chest, a door, a gate or a trapdoor")

        def put(p, block: str, when: float, **more) -> None:
            b, old = split(block)
            keep = {**{k: v for k, v in old if k not in ("open", "lid")}, **more}
            w.set(p, f"{b}[{','.join(f'{k}={v}' for k, v in keep.items())}]", at=when)

        if chest:                                                              # the lid turns in steps
            for i in range(1, 6):
                u = i / 5
                put(pos, name, t + seconds * u, lid=round(1 - u if shut else u, 2))
        else:
            put(pos, name, t, open="false" if shut else "true")
            if n.endswith("_door"):                                            # both halves
                other = (pos[0], pos[1] + (-1 if dict(st).get("half") in ("upper", "top") else 1), pos[2])
                if split(w.get(other, t))[0] == n:
                    put(other, w.get(other, t), t, open="false" if shut else "true")
        if sound:
            self.sound(f"random.{'chest' if chest else 'door_'}{('closed' if chest else 'close') if shut else 'open'}", t, 0.8, where=_mid(pos))
        return self

    def _bits(self, name: str, p, t: float, count: int = 34, power: float = 1.0) -> None:
        n = split(name)[0]
        from minecraftframes.blocks import BIOMES, GRASS_TINT, LEAF_PLAIN, _faces

        path = texture_path(_faces(n)[0 if n == "grass" else 2])
        biome = BIOMES[self._world.biome if self._world else "plains"]
        tint = linear(biome[0]) if n in GRASS_TINT else linear(biome[1]) if n.endswith("_leaves") and n not in LEAF_PLAIN else (1, 1, 1)
        im = assets.image(path)
        b = particles.bits(path, p, t, count=count, tint=tint, power=power, floor=self.floor(p[0], p[2]) if self._world else -1e9)
        b.cells = [(x * im.shape[1] / 16, y * im.shape[1] / 16, w, h) for x, y, w, h in b.cells]
        self.bursts.append(b)

    def build(self, pos, layers: list[str], key: dict[str, str], at=None, every: float = 0.05, sound: bool = True) -> Scene:
        """A building drawn with letters (see World.build). at: it is built block by block from that second; without it, it was already there."""
        w = self._need_world()
        t = None if at is None else self.time(at)
        last = -1.0
        for when, p, block in w.build(pos, layers, key, at=t, every=every):
            if t is not None and sound and when - last >= 0.07 and split(block)[0] != "air":
                self.sound(f"dig.{sound_of(block)}", when, 0.6, 0.8 + 0.3 * ((when * 7) % 1), where=_mid(p))
                last = when
        return self

    def explode(self, pos, at=0.0, power: float = 3.0, blocks: bool = True, sound: bool = True, seed: int = 1) -> Scene:
        """An explosion: light, smoke, a crater, flying pieces, a shake and the sound. pos: (x, y, z), or an actor, which disappears."""
        t = self.time(at)
        if isinstance(pos, Thing):
            who, pos = pos, tuple(pos.centre(t))
            who.shown.append((t, False))
        p = np.asarray(pos, float)
        self.bursts += particles.explosion(p, t, power, seed)
        self.points.append((t, t + 0.45, tuple(p + (0, 0.5, 0)), (9.0, 6.0, 3.0), power * 4.5))
        self.camera.shake(t, 0.7, power / 2.2)
        self.flash(t, 0.22, "#FFF4D8", 0.55)
        if sound:
            self.sound("random.explode", t, 1.4, where=tuple(p))
        if blocks and self._world is not None:
            w, r = self._world, np.random.default_rng(seed)
            now = w.cells(t - 1e-3)
            n = 0
            for x in range(math.floor(p[0] - power), math.floor(p[0] + power) + 1):
                for y in range(math.floor(p[1] - power), math.floor(p[1] + power) + 1):
                    for z in range(math.floor(p[2] - power), math.floor(p[2] + power) + 1):
                        c = w._cell((x, y, z))
                        d = math.dist((x + 0.5, y + 0.5, z + 0.5), p)
                        if c is None or d > power * r.uniform(0.62, 0.95) or not now[c]:
                            continue
                        name = w.names[now[c]]
                        if split(name)[0] in ("bedrock", "obsidian", "water", "lava"):
                            continue
                        w.set((x, y, z), "air", at=t)
                        n += 1
                        if n % 3 == 0:
                            self._bits(name, (x + 0.5, y + 0.6, z + 0.5), t, 6, 2.6)
        return self

    # ------------------------------------------------------------------ effects
    def burst(self, kind: str, pos, at=0.0, **more) -> Scene:
        """Particles: smoke, poof, flame, soul, lava, heart, angry, happy, crit, spark, star, bubble, portal, redstone, note, magic, glyph, spore, splash.
        more: count, spread, seconds (they keep coming), colour (r, g, b), size, speed, to (a point where they fly). pos: a point or an actor."""
        t = self.time(at)
        self.bursts.append(_Later(kind, pos, t, more) if callable(pos) or isinstance(pos, Thing) else particles.burst(kind, pos, t, **more))
        if kind not in particles.KINDS:
            raise ValueError(assets.suggest(kind, particles.KINDS, "particle"))
        return self

    def flash(self, at=0.0, seconds: float = 0.3, colour="#FFFFFF", strength: float = 1.0) -> Scene:
        self.flashes.append((self.time(at), seconds, (*(overlay.rgb(colour) / 255), strength)))
        return self

    def sound(self, name: str, at=0.0, volume: float = 1.0, pitch: float = 1.0, where=None, note: float = 440.0) -> Scene:
        """A sound of the game ("random.levelup", "mob.creeper.say"; find them with `minecraftframes assets sounds <word>`), or a made one ("synth:whoosh")."""
        self.cues.append((self.time(at), check_name(name), volume, pitch, where, note))
        return self

    # ------------------------------------------------------------------ over the picture
    def _until(self, at, until, seconds) -> tuple[float, float]:
        a = self.time(at)
        return a, self.time(until) if until is not None else a + seconds if seconds else self.seconds

    def _over(self, o: overlay.Overlay) -> overlay.Overlay:
        self.overlays.append(o)
        return o

    def text(self, content, at=0.0, until=None, seconds: float | None = None, **style) -> overlay.Overlay:
        """A title. Colours of the game inside ("§eOro"). style: x and y (0..1), size (pixels of each dot; without it, the biggest that fits), colour, bold, outline, enter (pop, fade, drop, slam, left,
        right, type, none), width, lines, back. content may be a function of the seconds since it appears: a counter."""
        return self._over(overlay.text(content, *self._until(at, until, seconds), **style))

    def hearts(self, value=20, at=0.0, until=None, seconds=None, **style) -> overlay.Overlay:
        """Life. value: a number, or [(second, value), ...]."""
        return self._over(overlay.hearts(self._steps(value), *self._until(at, until, seconds), **style))

    def hotbar(self, items: list, selected=0, at=0.0, until=None, seconds=None, **style) -> overlay.Overlay:
        f = self._steps(selected)
        return self._over(overlay.hotbar(items, *self._until(at, until, seconds), selected=lambda t: int(f(t)), **style))

    def toast(self, label: str, item: str, title: str = "¡Progreso realizado!", at=0.0, seconds: float = 3.0, sound: bool = True, **style) -> overlay.Overlay:
        """An advancement."""
        a = self.time(at)
        if sound:
            self.sound("random.toast" if "random.toast" in _sound_names() else "random.levelup", a, 0.8)
        return self._over(overlay.toast(title, label, item, a, a + seconds, **style))

    def tooltip(self, name: str, lines: list[str] = (), at=0.0, until=None, seconds=None, **style) -> overlay.Overlay:
        return self._over(overlay.tooltip(name, list(lines), *self._until(at, until, seconds), **style))

    def bossbar(self, name: str, value=1.0, at=0.0, until=None, seconds=None, **style) -> overlay.Overlay:
        """value: 0..1, or [(second, value), ...], between which it moves."""
        return self._over(overlay.bossbar(name, self._steps(value, True), *self._until(at, until, seconds), **style))

    def chat(self, lines: list, at=0.0, until=None, seconds=None, **style) -> overlay.Overlay:
        """lines: [(second or word, "<Steve> hola"), ...]."""
        return self._over(overlay.chat([(self.time(a), s) for a, s in lines], *self._until(at, until, seconds), **style))

    def image(self, file, at=0.0, until=None, seconds=None, **style) -> overlay.Overlay:
        """A real picture over the video: a screenshot, a cover."""
        return self._over(overlay.image(self.video.load_image(file), *self._until(at, until, seconds), **style))

    def crosshair(self, at=0.0, until=None, seconds=None) -> overlay.Overlay:
        return self._over(overlay.crosshair(*self._until(at, until, seconds)))

    # ------------------------------------------------------------------ news and technology
    def headline(self, title: str, at=0.0, until=None, seconds=None, **style) -> overlay.Overlay:
        """A news card. style: kicker ("NOTICIA"), source, accent, x, y, width, enter."""
        return self._over(news.headline(title, *self._until(at, until, seconds), **style))

    def versus(self, left: str, right: str, rows: list, at=0.0, until=None, seconds=None, times: list | None = None, **style) -> overlay.Overlay:
        """Two things side by side. rows: (what, left, right) or (what, left, right, "left"/"right" who wins). times: one second or word for each row; without it, one every `every`."""
        a, b = self._until(at, until, seconds)
        return self._over(news.versus(left, right, rows, a, b, times=self._since(a, times), **style))

    def timeline(self, events: list, at=0.0, until=None, seconds=None, times: list | None = None, **style) -> overlay.Overlay:
        """events: (date, what happened). times: one second or word for each one."""
        a, b = self._until(at, until, seconds)
        return self._over(news.timeline(events, a, b, times=self._since(a, times), **style))

    def stat(self, value: float, label: str, at=0.0, until=None, seconds=None, **style) -> overlay.Overlay:
        """One big figure that counts up."""
        return self._over(news.stat(value, label, *self._until(at, until, seconds), **style))

    def bars(self, data: list, at=0.0, until=None, seconds=None, times: list | None = None, **style) -> overlay.Overlay:
        """A bar chart of (name, value)."""
        a, b = self._until(at, until, seconds)
        return self._over(news.bars(data, a, b, times=self._since(a, times), **style))

    def source(self, text: str, at=0.0, until=None, seconds=None, **style) -> overlay.Overlay:
        """A small tag that says where a fact comes from."""
        return self._over(news.source(text, *self._until(at, until, seconds), **style))

    def _since(self, start: float, times: list | None) -> list | None:
        return None if times is None else [self.time(t) - start for t in times]

    def _steps(self, value, slide: bool = False):
        if callable(value):
            return value
        if isinstance(value, (int, float)):
            return lambda t: value
        pts = sorted((self.time(a), float(v)) for a, v in value)
        if slide:
            return lambda t: float(np.interp(t, [a for a, _ in pts], [v for _, v in pts]))
        return lambda t: next((v for a, v in reversed(pts) if a <= t + 1e-6), pts[0][1])

    # ------------------------------------------------------------------ drawing
    def light_at(self, p, t: float) -> tuple[float, float]:
        if self._world is None:
            return 1.0, 0.0
        return self._world.light_at(p, t, self.textures)

    def sky(self, t: float, eye) -> light.Sky:
        s = light.sky(self.hour(t), dimension=self.dimension, fog=self.fog, sun_from=self.sun_from)
        wet = max((ch(t) for k, ch in self.rain), default=0.0)
        if wet > 0:
            g = lambda c, k: tuple(a + (sum(c) / 3 * 0.75 - a) * k for a in c)
            s = replace(s, sun=tuple(a * (1 - 0.75 * wet) for a in s.sun), zenith=g(s.zenith, wet * 0.8), horizon=g(s.horizon, wet * 0.8), fog=g(s.fog, wet * 0.8), clouds=s.clouds * (1 - wet), disc=s.disc * (1 - wet))
        if self.sky_colour is not None:
            c = linear(self.sky_colour)
            s = replace(s, zenith=c, horizon=c, fog=c, under=1.0, stars=0.0, clouds=0.0)
        if self.lamps is not None:                                             # the colour of the light of torches and lanterns: blue for those of souls
            s = replace(s, torch=tuple(v * 2.4 for v in linear(self.lamps)))
        if self.clouds is not None:
            s = replace(s, clouds=float(self.clouds))
        s = replace(s, shadow=s.shadow * self.shadows)
        pts = []
        for a, b, p, c, r in self.points:
            if a <= t < b:
                k = (1 - (t - a) / (b - a)) if b - a < 1 else 1.0
                pts.append((*(p.centre(t) if isinstance(p, Thing) else p), *(v * k for v in c), r))
        w = self._world
        water = w is not None and w.get(eye, t).startswith("water")
        s = replace(s, points=pts)
        return light.underwater(s, linear(self.water_colour) if self.water_colour else None, self.water_far) if water or self.under_water else s

    def geometry(self, t: float, right, up, eye) -> tuple[Quads, Quads]:
        still = self._world.mesh(t, self.textures)[0] if self._world else Quads.empty()
        parts = [x.quads(t, self.textures) for x in self.things if x.visible(t)]
        for b in self.bursts:
            if isinstance(b, _Later):
                b = b.make()
            parts.append(b.quads(t, self.textures, right, up))
        for a, b, pos in self.cracks:
            if a <= t < b:
                n = min(9, int((t - a) / (b - a) * 10))
                tex = self.textures.add(("crack", n), assets.image(f"textures/environment/destroy_stage_{n}"))
                from minecraftframes.blocks import box

                q = box(-0.05, -0.05, -0.05, 16.05, 16.05, 16.05, tex, uv={k: (0, 0, 16, 16) for k in range(6)}, cull=False)
                parts.append(Quads.make(np.array([x[0] for x in q]) + pos, np.array([x[1] for x in q]), tex, tint=(0.05, 0.05, 0.05, 1), flag=CUTOUT | NOSHADOW))
        for kind, ch in self.rain:
            parts.append(particles.weather(kind, eye, t, self.textures, right, ch(t)))
        return still, Quads.join(parts)

    def render(self, t: float, engine: Engine) -> np.ndarray:
        """The picture at the second t of the scene (uint8), without transition."""
        eye, look, fov, roll = self.camera.view(t)
        basis = look_at(eye, look, roll)
        still, moving = self.geometry(t, basis[0], basis[1], eye)
        s = self.sky(t, eye)
        d = float(np.linalg.norm(look - eye))
        radius = min(max(d * 1.6, 14.0), 48.0)
        centre = eye + basis[2] * min(d, radius)
        img, m, _ = engine.draw(still, moving, self.textures, s, eye=eye, basis=basis, fov=fov, t=t, still_key=self._world.key(t) if self._world else None, shadow_centre=tuple(np.round(centre / 4) * 4),
                                shadow_radius=radius, sky_images=self.video.sky_images(), seen=self._world.seen_from(eye, still) if self._world else None)
        self.projection = m
        fl, col = 0.0, (1.0, 1.0, 1.0)
        for a, sec, (r, g, b, k) in self.flashes:
            if a <= t < a + sec:
                v = k * (1 - (t - a) / sec) ** 1.5
                if v > fl:
                    fl, col = v, (float(r), float(g), float(b))
        out = light.finish(img, **{**self.grade, "flash": fl, "flash_colour": col}, seed=round(t * 1000))
        c = overlay.Canvas(out)
        for o in sorted([*self.overlays, *self.subtitles()], key=lambda o: o.layer):
            if o.start <= t + 1e-6 < o.end:
                o.draw(c, t - o.start, o.end - t)
        return out

    def subtitles(self) -> list[overlay.Overlay]:
        if not self.words or not self.video.captions:
            return []
        if not hasattr(self, "_subs"):
            self._subs = overlay.captions(self.words, **(self.video.captions if isinstance(self.video.captions, dict) else {}))
        return self._subs

    def all_cues(self) -> list[Cue]:
        """What is heard, with its place in the stereo and its distance, in seconds of the video."""
        out = []
        rows = [*self.cues, *((t, f"step.{self._under(a, t)}", 0.22, 1.0, a, 440.0) for t, a in self.steps if a.visible(t))]
        for t, name, vol, pitch, where, note in rows:
            if t < -1e-6 or t >= self.seconds:
                continue
            pan = 0.0
            if where is not None:
                p = where.pos(t) if isinstance(where, Thing) else np.asarray(where, float)
                eye, look, _, _ = self.camera.view(t, still=True)
                b = look_at(eye, look)
                d = p - eye
                n = float(np.linalg.norm(d)) + 1e-6
                pan = float(b[0] @ d) / n * 0.7
                vol *= min(1.0, (9 / n) ** 0.6)
            out.append(Cue(self.start + t, name, vol, pitch, pan, note))
        return out

    def _under(self, a: Thing, t: float) -> str:
        p = a.pos(t)
        n = sound_of(self._world.get((p[0], p[1] - 0.5, p[2]), t)) if self._world else "stone"
        return n if f"step.{n}" in _sound_names() else "stone"

    def on_screen(self, p, t: float) -> tuple[float, float, float]:
        """Where a point of the world is seen: x and y from 0 to 1, and its distance (negative = behind)."""
        eye, look, fov, roll = self.camera.view(t, still=True)
        b = look_at(eye, look, roll)
        fy = math.tan(math.radians(fov) / 2)
        m = np.zeros((3, 4))
        m[0, :3], m[1, :3], m[2, :3] = b[0] / (fy * self.video.width / self.video.height), b[1] / fy, b[2]
        m[:, 3] = -m[:, :3] @ eye
        return project(m, p, 1, 1)


class _Later:
    """Particles whose place is known when everything is written: those of an actor that moves."""

    def __init__(self, kind: str, pos, t: float, more: dict) -> None:
        self.kind, self.pos, self.t, self.more, self.made = kind, pos, t, more, None

    def make(self):
        if self.made is None:
            if isinstance(self.pos, Thing):
                who = self.pos
                self.made = particles.burst(self.kind, (0, 0, 0), self.t, follow=who.centre, **{"spread": 0.45, **self.more})
            else:
                self.made = particles.burst(self.kind, self.pos(), self.t, **self.more)
        return self.made


def _mid(pos) -> tuple:
    return tuple(math.floor(v) + 0.5 for v in pos)


def _bare(w: str) -> str:
    w = unicodedata.normalize("NFD", w.lower())
    return "".join(c for c in w if c.isalnum())


def _sound_names() -> dict:
    from minecraftframes.sound import definitions

    return definitions()


class Video:
    """name: of the project. music: a style (`assets music` lists them), a file, a Song or None. captions: False, or options of `overlay.captions`.
    A file needs nothing else: its tempo and its first beat are heard, and the video starts there. bpm: the tempo, when you know it. music_from: the second of the file where the video starts
    (without it, the first beat; with your own bpm, 0). size: 1080x1920 unless you say so. grade: exposure, contrast, saturation, vignette, bloom."""

    def __init__(self, name: str = "video", *, fps: int = 30, size: tuple[int, int] = (1080, 1920), music=None, bpm: float | None = None, music_from: float | None = None, music_level: float = 0.5, music_parts: list | None = None,
                 captions=True, language: str = "es", grade: dict | None = None) -> None:
        import inspect

        self.name, self.fps, (self.width, self.height) = name, fps, size
        self.music, self.music_level, self.music_parts, self.captions, self.language = music, music_level, music_parts, captions, language
        self.grade = grade or {}
        caller = next((f.filename for f in inspect.stack()[1:] if Path(f.filename).name == "video.py"), None)
        self.folder = Path(caller).resolve().parent if caller else None
        own = isinstance(music, (str, Path)) and music not in _TEMPO              # a recording: its tempo is as it is
        self.bpm = bpm or (_TEMPO[music] if isinstance(music, str) and music in _TEMPO else None)
        if self.bpm and not own:                                               # a bar lasts whole frames, so that hits and pictures never drift apart
            self.bpm = 240 * fps / round(240 / self.bpm * fps)
        self.heard: tempo.Tempo | None = None
        self.no_tempo = ""
        if own and not bpm and (file := self.music_file()):
            try:
                self.heard = tempo.of_file(file, memory=self.folder / "build" / "tempo.json" if self.folder else None)
                self.bpm = self.heard.bpm
            except RuntimeError as e:
                self.no_tempo = str(e)
        self.music_from = music_from if music_from is not None else self.heard.first if self.heard else 0.0
        self.textures = Textures()
        self.scenes: list[Scene] = []
        self.script: list[str] = []
        self.narration = Narration(self.folder)
        self._sky = None

    def music_file(self) -> Path | None:
        """The file of the music, beside the video.py or wherever it says."""
        return next((p for p in (Path(self.music), (self.folder or Path()) / self.music) if p.is_file()), None)

    def scene(self, seconds: float | None = None, *, say: str | None = None, transition: str = "cut", before: float = 0.1, after: float = 0.35, beats: float | None = None) -> Scene:
        """The next scene. It lasts `seconds`, or some `beats` of the music, or what its narration needs (`say`), with a breath `before` and `after`.
        transition: how it comes in: cut, fade, flash, blocks, pixels, portal, zoom."""
        if transition not in TRANSITIONS:
            raise ValueError(f"no transition {transition!r}: use {', '.join(TRANSITIONS)}")
        words, voice = [], None
        if beats is not None:
            if not self.bpm:
                raise ValueError(self._no_beats("beats"))
            seconds = beats * 60 / self.bpm
            near = round(self.duration * self.bpm / 60) * 60 / self.bpm            # a cut falls on a whole frame: count from the beat it stands for
            if abs(near - self.duration) <= 0.5 / self.fps + 1e-9:
                seconds += near - self.duration
        if say:
            self.script.append(say)
            words, length, file = self.narration.scene(len(self.script), say)
            words = [replace(w, start=w.start + before, end=w.end + before) for w in words]
            voice = (before, file) if file else None
            seconds = max(seconds or 0.0, length + before + after)
        if not seconds or seconds <= 0:
            raise ValueError("a scene needs seconds, beats, or a narration: v.scene(4) or v.scene(say='...')")
        start = self.duration
        seconds = round((start + seconds) * self.fps) / self.fps - start               # whole frames
        s = Scene(self, seconds, words, voice, transition, start)
        self.scenes.append(s)
        return s

    def _no_beats(self, what: str) -> str:
        if isinstance(self.music, (str, Path)) and self.music not in _TEMPO and not self.music_file():
            return f"no music {str(self.music)!r}: a style ({', '.join(_TEMPO)}), or a file in {self.folder}"
        return f"{what} needs music with a tempo: " + (f"{self.no_tempo}. Write it: Video(..., bpm=120)" if self.no_tempo else "Video(..., music='arcade'), or a file of yours")

    @property
    def duration(self) -> float:
        return self.scenes[-1].start + self.scenes[-1].seconds if self.scenes else 0.0

    @property
    def frames(self) -> int:
        return round(self.duration * self.fps)

    def at(self, t: float) -> tuple[int, Scene]:
        for i, s in reversed(list(enumerate(self.scenes))):
            if t >= s.start - 1e-6:
                return i, s
        return 0, self.scenes[0]

    def load_image(self, file) -> np.ndarray:
        from PIL import Image

        p = Path(file)
        if not p.is_file() and self.folder:
            p = self.folder / file
        if not p.is_file():
            raise ValueError(f"no image {file!r} (looked in {self.folder or Path.cwd()})")
        key = str(p.resolve())
        cache = self.__dict__.setdefault("_images", {})
        if key not in cache:
            with Image.open(p) as im:
                im = im.convert("RGBA")
                if max(im.size) > 1600:
                    im.thumbnail((1600, 1600))
                cache[key] = np.array(im)
        return cache[key]

    def sky_images(self):
        if self._sky is None:
            moon = assets.image("textures/environment/moon_phases")
            self._sky = (np.ascontiguousarray(assets.image("textures/environment/clouds")), np.ascontiguousarray(assets.image("textures/environment/sun")),
                         np.ascontiguousarray(moon[: moon.shape[0] // 2, : moon.shape[1] // 4]))
        return self._sky

    def frame(self, t: float, engine: Engine) -> np.ndarray:
        """The finished picture at the second t of the video."""
        i, s = self.at(t)
        local = t - s.start
        out = s.render(local, engine)
        if i and s.transition != "cut":
            out = _transition(self, s.transition, i, local, out, engine)
        nxt = self.scenes[i + 1] if i + 1 < len(self.scenes) else None
        if nxt and nxt.transition in ("fade", "blocks", "pixels", "portal", "zoom"):
            left = s.seconds - local
            if left < HALF:
                out = _leave(self, nxt.transition, 1 - left / HALF, out)
        return out


HALF = 0.25
_TEMPO = {name: style.bpm for name, style in STYLES.items()}


def _transition(v: Video, kind: str, i: int, t: float, out: np.ndarray, engine: Engine) -> np.ndarray:
    if kind == "flash":
        if t < 0.3:
            k = (1 - t / 0.3) ** 2
            return (out + (255 - out) * k).astype(np.uint8)
        return out
    return _leave(v, kind, 1 - t / HALF, out) if t < HALF else out


def _leave(v: Video, kind: str, k: float, out: np.ndarray) -> np.ndarray:
    """k: 0 = the picture as it is, 1 = covered. Both halves meet there."""
    k = max(0.0, min(1.0, k))
    H, W = out.shape[:2]
    if kind == "fade":
        return (out * (1 - k)).astype(np.uint8)
    if kind == "pixels":
        n = max(1, int(2 ** (k * 6.6) * W / 1080))
        ys, xs = np.minimum(np.arange(H) // n * n + n // 2, H - 1), np.minimum(np.arange(W) // n * n + n // 2, W - 1)
        return out[ys[:, None], xs[None]]
    if kind == "zoom":
        z = 1 + 2.2 * k * k
        ys, xs = ((np.arange(H) - H / 2) / z + H / 2).astype(int), ((np.arange(W) - W / 2) / z + W / 2).astype(int)
        return (out[ys[:, None], xs[None]] * (1 - 0.25 * k)).astype(np.uint8)
    if kind == "portal":
        p = assets.image("textures/blocks/portal")
        f = p[: p.shape[1]]
        art = overlay.scaled(f, W / 4 / f.shape[1])
        tile = np.tile(art, (math.ceil(H / art.shape[0]), 4, 1))[:H, :W, :3]
        return (out * (1 - k) + tile * k).astype(np.uint8)
    side = W // 6                                                              # blocks that fill the picture, in an order that looks like chance
    f = overlay.scaled(assets.image("textures/blocks/dirt"), side / 16)[..., :3]
    out = out.copy()
    r = np.random.default_rng(3)
    for y in range(0, H, side):
        for x in range(0, W, side):
            if r.random() * 0.98 < k:
                a = f[: H - y, : W - x]
                out[y : y + side, x : x + side] = (a * 0.7).astype(np.uint8)
    return out
