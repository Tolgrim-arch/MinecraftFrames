"""Témpera: a second look, chosen with `Video(..., style="tempera")`. Everything here is drawn by this file, with nothing taken from the assets of the game:
flat paint of two or three tones, warm light, blades and leaves with volume, and a cast of its own that moves with weight.

It is small on purpose. BLOCKS and CAST say what it has, and any other name is an error that tells so.

The movement has no memory, so any frame can be drawn on its own: `spring` answers where something that hangs would be now, from where its owner was a moment ago.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import lru_cache

import numpy as np

from minecraftframes.actors import EASES, Actor, Channel, Thing
from minecraftframes.blocks import BLEND, CUTOUT, FLAT, TWOSIDED, UP, WATER, box, linear
from minecraftframes.raster import Quads, Sky, Textures

GRADE = {"exposure": 0.60, "contrast": 0.03, "saturation": 1.08, "vignette": 0.10, "bloom": 0.6}
PAINT = {"leaf": "#76A852", "leaf_light": "#98BF66", "leaf_dark": "#57894C", "soil": "#A9704B", "soil_dark": "#8F5A41", "soil_light": "#C08A5E", "rock": "#A39AA8", "rock_dark": "#877F92",
         "rock_light": "#BDB4BC", "bark": "#8A5A44", "bark_dark": "#6E4439", "wood": "#D9A86C", "wood_dark": "#BD8650", "crown": "#5B9858", "crown_light": "#79B062", "crown_dark": "#4B8553",
         "sand": "#EFD3A0", "sand_dark": "#DDB97F", "water": "#4FB3BF"}
FLOWERS = {"dandelion": "#FFC94A", "poppy": "#EE6A55", "azure_bluet": "#F7EBDD", "oxeye_daisy": "#FFF3DA", "cornflower": "#7C8CE0"}
BLOCKS = {"grass", "dirt", "stone", "sand", "water", "oak_log", "oak_planks", "oak_leaves", "short_grass", "tall_grass", *FLOWERS}
PX = 64                                                                        # the paint is finer than the blocks: its shapes are round


# ----------------------------------------------------------------------------- paint
def _rgb(c: str) -> tuple[int, int, int]:
    return tuple(int(c[i : i + 2], 16) for i in (1, 3, 5))


def _canvas(base: str | None, draw: Callable) -> np.ndarray:
    """A square of paint, drawn four times bigger so that its edges are soft. draw(pen, k): k = pixels of a sixteenth of a block."""
    from PIL import Image, ImageDraw

    n = PX * 4
    im = Image.new("RGBA", (n, n), (*_rgb(base), 255) if base else (0, 0, 0, 0))
    draw(ImageDraw.Draw(im), n / 16)
    return np.array(im.resize((PX, PX), Image.BOX))


def _spots(colours: list[str], count: int, size: tuple[float, float], seed: int, flat: float = 0.6) -> Callable:
    """Round patches that never touch the border, so that the block repeats without a seam."""
    def draw(d, k) -> None:
        r = np.random.default_rng(seed)
        for i in range(count):
            a = r.uniform(*size)
            b = a * flat
            x, y = r.uniform(a + 0.3, 15.7 - a), r.uniform(b + 0.3, 15.7 - b)
            d.ellipse([(x - a) * k, (y - b) * k, (x + a) * k, (y + b) * k], fill=_rgb(colours[i % len(colours)]))

    return draw


def _turf(d, k) -> None:
    """The side of the meadow: grass that hangs in tongues over the soil."""
    _spots([PAINT["soil_dark"], PAINT["soil_light"]], 5, (0.7, 1.5), 4)(d, k)
    for colour, low in (("leaf_dark", 1.0), ("leaf", 0.0)):
        d.rectangle([0, 0, 16 * k, 3 * k], fill=_rgb(PAINT[colour]))
        for i, deep in enumerate((11.0, 8.4, 12.2, 9.4)):
            d.rounded_rectangle([i * 4 * k, -4 * k, (i + 1) * 4 * k, (deep + low) * k], 2 * k, fill=_rgb(PAINT[colour]))


def _bark(d, k) -> None:
    for x, y, h in ((2, 0, 16), (6.4, 2, 7), (6.4, 11, 4), (10.5, 0, 16), (14, 4, 9)):
        d.rounded_rectangle([(x - 0.55) * k, y * k, (x + 0.55) * k, (y + h) * k], 0.5 * k, fill=_rgb(PAINT["bark_dark"]))


def _rings(d, k) -> None:
    for r, c in ((8.0, "bark"), (6.6, "wood"), (4.6, "wood_dark"), (3.9, "wood"), (1.7, "wood_dark")):
        d.ellipse([(8 - r) * k, (8 - r) * k, (8 + r) * k, (8 + r) * k], fill=_rgb(PAINT[c]))


def _boards(d, k) -> None:
    for i in range(4):
        d.rectangle([0, (i * 4 + 3.6) * k, 16 * k, (i * 4 + 4) * k], fill=_rgb(PAINT["wood_dark"]))
        x = (3, 11, 6, 13)[i]
        d.rounded_rectangle([(x - 2) * k, (i * 4 + 1.6) * k, (x + 2) * k, (i * 4 + 2.1) * k], 0.25 * k, fill=_rgb(PAINT["wood_dark"]))


def _foliage(d, k) -> None:
    """A bunch of leaves with nothing behind."""
    r = np.random.default_rng(8)
    for colour, count, far in (("crown_dark", 26, 5.6), ("crown", 24, 4.8), ("crown_light", 9, 3.6)):
        for _ in range(count):
            a, q = r.uniform(0, math.tau), far * math.sqrt(r.uniform(0, 1))
            x, y, s = 8 + math.cos(a) * q, 8 + math.sin(a) * q - (0.8 if colour == "crown_light" else 0), r.uniform(1.0, 1.7)
            d.ellipse([(x - s) * k, (y - s * 0.75) * k, (x + s) * k, (y + s * 0.75) * k], fill=_rgb(PAINT[colour]))


def _bloom(colour: str) -> Callable:
    def draw(d, k) -> None:
        for i in range(5):
            a = i / 5 * math.tau - math.pi / 2
            x, y = 8 + math.cos(a) * 4, 8 + math.sin(a) * 4
            d.ellipse([(x - 3.1) * k, (y - 3.1) * k, (x + 3.1) * k, (y + 3.1) * k], fill=_rgb(colour))
        d.ellipse([5.8 * k, 5.8 * k, 10.2 * k, 10.2 * k], fill=_rgb("#E08A3C" if colour != "#EE6A55" else "#5A3148"))

    return draw


@lru_cache(maxsize=64)
def painting(name: str) -> np.ndarray:
    p = PAINT
    if name in FLOWERS:
        return _canvas(None, _bloom(FLOWERS[name]))
    return {
        "turf_top": lambda: _canvas(p["leaf"], _spots([p["leaf_light"], p["leaf_dark"]], 5, (0.9, 1.9), 3, 0.45)), "turf_side": lambda: _canvas(p["soil"], _turf),
        "soil": lambda: _canvas(p["soil"], _spots([p["soil_dark"], p["soil_light"]], 7, (0.6, 1.6), 5)), "rock": lambda: _canvas(p["rock"], _spots([p["rock_dark"], p["rock_light"]], 5, (1.4, 3.0), 6, 0.4)),
        "sand": lambda: _canvas(p["sand"], _spots([p["sand_dark"]], 4, (1.0, 2.4), 7, 0.22)), "water": lambda: _canvas("#FFFFFF", _spots(["#DDF4F2"], 4, (1.4, 3.0), 9, 0.2)),
        "bark": lambda: _canvas(p["bark"], _bark), "rings": lambda: _canvas(p["bark"], _rings), "boards": lambda: _canvas(p["wood"], _boards),
        "crown": lambda: _canvas(p["crown"], _spots([p["crown_dark"], p["crown_light"]], 4, (1.6, 2.8), 10, 0.5)), "foliage": lambda: _canvas(None, _foliage),
    }[name]()


def _brush() -> np.ndarray:
    """The paint of the cast: one tone, and a darker one at the foot of each piece."""
    a = np.full((16, 16, 4), 255, np.uint8)
    a[12:, :, :3] = 224
    return a


def _puffs() -> np.ndarray:
    """The sheet of the particles: puffs that shrink in the first row, and a round dot in every other cell."""
    from PIL import Image, ImageDraw

    im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for y in range(16):
        for x in range(16):
            r = 1.0 + 2.6 * min(x, 7) / 7 if y == 0 else 2.4
            d.ellipse([x * 8 + 3.5 - r, y * 8 + 3.5 - r, x * 8 + 3.5 + r, y * 8 + 3.5 + r], fill=(255, 255, 255, 255))
    return np.array(im)


def dress(tx: Textures) -> None:
    """Leave the textures of a video ready for this look."""
    tx.style = "tempera"
    tx.add("textures/particle/particles", _puffs())


def sky_images() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(clouds, sun, moon)."""
    y, x = np.mgrid[:32, :32] / 15.5 - 1
    disc = np.zeros((32, 32, 4), np.uint8)
    disc[np.hypot(x, y) < 0.8] = (255, 232, 190, 255)
    r = np.random.default_rng(12)
    sky = np.zeros((64, 64, 4), np.uint8)
    for _ in range(26):                                                        # long banks, stretched to one side
        a, b, w, h = *r.integers(0, 64, 2), r.integers(3, 8), r.integers(1, 3)
        for i in range(-w, w + 1):
            for j in range(-h, h + 1):
                if (i / (w + 0.5)) ** 2 + (j / (h + 0.5)) ** 2 < 1:
                    sky[(b + j) % 64, (a + i) % 64] = 255
    return np.ascontiguousarray(sky), disc, disc.copy()


def sky(s: Sky) -> Sky:
    """The light of the hour, warmer and softer, with a sky that goes from peach to blue."""
    warm = lambda c, k: tuple(a * b for a, b in zip(c, k, strict=True))
    return replace(s, sun=warm(s.sun, (1.02, 0.93, 0.76)), ambient=warm(s.ambient, (1.18, 1.0, 0.92)), zenith=warm(s.zenith, (1.3, 1.45, 1.15)), horizon=warm(s.horizon, (2.3, 1.2, 0.66)),
                   fog=warm(s.fog, (1.9, 1.15, 0.72)), shadow=s.shadow * 0.8, clouds=s.clouds * 0.85)


# ----------------------------------------------------------------------------- blocks
def _fine(quads: list) -> list:
    """The texels of `box` go by sixteenths of a block, and this paint has more."""
    k = PX / 16
    return [(p, tuple((u * k, v * k) for u, v in uv), tint, meta) for p, uv, tint, meta in quads]


def _blade(x: float, z: float, turned: float, high: float, wide: float, bend: float, tex: int, root, tip) -> list:
    """A blade of grass: two pieces that narrow and bow."""
    c, s = math.cos(turned), math.sin(turned)
    at = lambda w, y, out: (x + c * w - s * out, y, z + s * w + c * out)
    a, b, m = wide / 2, wide * 0.36, high * 0.55
    f = FLAT | TWOSIDED
    uv = ((0, 4), (4, 4), (4, 0), (0, 0))
    return [((at(-a, 0, 0), at(a, 0, 0), at(b, m, bend * 0.3), at(-b, m, bend * 0.3)), uv, root, (tex, f, -1, UP)),
            ((at(-b, m, bend * 0.3), at(b, m, bend * 0.3), at(wide * 0.06, high, bend), at(-wide * 0.06, high, bend)), uv, tip, (tex, f, -1, UP))]


def _tuft(tx: Textures, count: int, high: float, seed: int, spread: float = 0.42) -> list:
    r, white, out = np.random.default_rng(seed), tx.add("tempera white", np.full((8, 8, 4), 255, np.uint8)), []
    tones = [(*linear(PAINT[c]), 1) for c in ("leaf_dark", "leaf", "leaf_light")]
    for i in range(count):
        out += _blade(0.5 + r.uniform(-spread, spread), 0.5 + r.uniform(-spread, spread), r.uniform(0, math.tau), high * r.uniform(0.6, 1.0), r.uniform(0.09, 0.15), r.uniform(0.08, 0.28), white,
                      tones[i % 2], tones[1 + i % 2])
    return out


def block(lib, name: str, st: dict) -> tuple[list, bool, int]:
    """(quads, is it a full opaque cube, how much light it takes), as `blocks._model`."""
    if name not in BLOCKS:
        raise ValueError(f"the style tempera has no block {name!r} yet: it has {', '.join(sorted(BLOCKS))}")
    tx = lib.tx
    T = lambda key: tx.add(("tempera", key), painting(key))
    full = lambda *t: (_fine(box(0, 0, 0, 16, 16, 16, [t[0], t[1], *[t[2]] * 4])), True, 15)
    if name == "grass":
        return full(T("soil"), T("turf_top"), T("turf_side"))
    if name in ("dirt", "stone", "sand", "oak_planks"):
        return full(*[T({"dirt": "soil", "stone": "rock", "sand": "sand", "oak_planks": "boards"}[name])] * 3)
    if name == "oak_log":
        return full(T("rings"), T("rings"), T("bark"))
    if name == "water":
        return _fine(box(0, 0, 0, 16, 14.2 if st.get("top", "yes") == "yes" else 16, 16, T("water"), tint=(*linear(PAINT["water"]), 0.72), flag=BLEND | WATER | TWOSIDED)), False, 1
    if name == "oak_leaves":
        out, t, n = _fine(box(0, 0, 0, 16, 16, 16, T("crown"))), T("foliage"), PX
        uv = ((0, n), (n, n), (n, 0), (0, 0))
        a, b = -0.42, 1.42                                                     # bunches that come out of the block: the crown is not a pile of cubes
        for p in (((a, a, a), (b, a, b), (b, b, b), (a, b, a)), ((a, a, b), (b, a, a), (b, b, a), (a, b, b)), ((a, 0.2, b), (b, 0.8, b), (b, 0.8, a), (a, 0.2, a))):
            out.append((p, uv, (1, 1, 1, 1), (t, CUTOUT | TWOSIDED | FLAT, -1, UP)))
        return out, False, 1
    if name == "tall_grass":
        return (_tuft(tx, 9, 0.75, 5, 0.3), False, 0) if st.get("half") in ("upper", "top") else (_tuft(tx, 14, 1.15, 4), False, 0)
    if name == "short_grass":
        return _tuft(tx, 13, 0.62, 3), False, 0
    out, t, n = _tuft(tx, 5, 0.34, len(name)), T(name), PX                     # flowers: three heads that look up, each to its side
    for x, z, h, lean in ((0.3, 0.36, 0.52, 0.10), (0.68, 0.5, 0.66, -0.08), (0.42, 0.74, 0.42, 0.06)):
        out += _blade(x, z, 0.4, h, 0.06, 0.0, tx.add("tempera white", np.full((8, 8, 4), 255, np.uint8)), *[(*linear(PAINT["leaf_dark"]), 1)] * 2)
        r = 0.17
        out.append((((x - r, h - lean, z + r), (x + r, h + lean, z + r), (x + r, h + lean + 0.08, z - r), (x - r, h - lean + 0.08, z - r)), ((0, n), (n, n), (n, 0), (0, 0)), (1, 1, 1, 1),
                    (t, CUTOUT | TWOSIDED | FLAT, -1, UP)))
    return out, False, 0


# ----------------------------------------------------------------------------- the cast: shapes
@dataclass
class Part:
    """A piece that turns around its pivot. Sizes in sixteenths of a block; it looks north (-z), and its right is +x."""

    name: str
    parent: str
    pivot: tuple[float, float, float]
    boxes: list


def _solid(centre, size, colour: str, narrow: float = 1.0, axis: int = 1, end: int = 1):
    """A box one of whose ends is narrower: the shapes of this cast are wedges, not cubes. end: which side of the axis."""
    c, h = np.array(centre, float), np.array(size, float) / 2
    q = np.array([v[0] for v in box(0, 0, 0, 16, 16, 16, 0)], float) * 2 - 1
    far = q[..., axis] * end > 0
    for k in range(3):
        if k != axis:
            q[..., k] = np.where(far, q[..., k] * narrow, q[..., k])
    return q * h + c, colour


def _both(make: Callable[[int, str], list[Part]]) -> list[Part]:
    return make(1, "right") + make(-1, "left")


def _nilo() -> list[Part]:
    """A traveller: poncho, a scarf that flies behind, and a crest of hair."""
    skin, hair, wool, band, cloth, boot, red, ink = "#C98A5E", "#4A3560", "#F0B04A", "#F7E2B0", "#2F7F86", "#6B4038", "#E0604E", "#2C2140"
    limbs = _both(lambda k, n: [
        Part(f"{n}leg", "hips", (2.1 * k, 11, 0), [_solid((2.1 * k, 8.4, 0), (3.6, 6, 3.8), cloth, 0.85, 1, -1)]),
        Part(f"{n}shin", f"{n}leg", (2.1 * k, 5.6, 0), [_solid((2.1 * k, 3.7, 0), (3.0, 4.4, 3.2), cloth, 0.9, 1, -1), _solid((2.1 * k, 1.1, -0.6), (3.7, 2.4, 5.2), boot, 0.8)]),
        Part(f"{n}arm", "body", (4.0 * k, 18, 0), [_solid((4.7 * k, 15.8, 0), (3.0, 5.4, 3.4), wool, 0.8)]),
        Part(f"{n}hand", f"{n}arm", (4.7 * k, 13.4, 0), [_solid((4.7 * k, 11.6, 0), (2.3, 4.2, 2.5), skin, 1.12, 1, -1)]),
    ])
    eyes = [_solid((2.1 * k, 24.1, -4.45), (1.5, 2.6, 0.3), ink) for k in (1, -1)] + [_solid((2.1 * k + 0.35, 24.8, -4.65), (0.6, 0.8, 0.2), "#FFFFFF") for k in (1, -1)]
    return [
        Part("hips", "", (0, 11, 0), [_solid((0, 11.4, 0), (7.0, 2.6, 4.6), cloth)]),
        Part("body", "hips", (0, 11.5, 0), [_solid((0, 15.2, 0), (9.4, 8.2, 6.8), wool, 0.62), _solid((0, 12.4, 0), (9.6, 1.3, 7.0), band, 0.94)]),
        *limbs,
        Part("head", "body", (0, 19.2, 0), [_solid((0, 23.7, 0), (9.2, 8.6, 8.4), skin, 0.94), _solid((0, 27.3, 0.8), (10.2, 3.4, 9.2), hair, 0.78), _solid((0, 24.6, 3.2), (9.9, 6.4, 3.2), hair, 0.95),
                                           _solid((2.6, 27.0, -4.0), (4.4, 2.2, 1.8), hair, 0.7, 0), _solid((-2.4, 27.3, -3.9), (4.0, 1.8, 1.6), hair, 0.7, 0, -1),
                                           _solid((0, 22.6, -4.6), (1.5, 1.3, 1.0), "#B9774C", 0.7), *[_solid((3.6 * k, 22.2, -4.3), (1.6, 0.9, 0.2), "#E48A66") for k in (1, -1)]]),
        Part("eyes", "head", (0, 24.0, -4.4), eyes),
        Part("brows", "head", (0, 26.0, -4.4), [_solid((2.2 * k, 26.0, -4.55), (2.2, 0.6, 0.5), hair) for k in (1, -1)]),
        Part("mouth", "head", (0, 21.2, -4.4), [_solid((0, 21.0, -4.45), (2.8, 1.0, 0.3), "#7E3140", 0.8, 1, -1)]),
        Part("crest", "head", (0, 28.4, 1), [_solid((0, 30.2, 1.6), (4.2, 4.6, 5.4), hair, 0.45)]),
        Part("crest2", "crest", (0, 31.5, 2), [_solid((0, 32.6, 3.2), (2.4, 3.4, 3.4), hair, 0.3)]),
        Part("scarf", "body", (0, 19.2, 0), [_solid((0, 19.2, 0), (7.4, 2.4, 7.0), red, 0.86)]),
        Part("tail1", "scarf", (1.4, 19.2, 3.2), [_solid((1.4, 19.0, 6.4), (3.0, 1.0, 6.6), red, 1.1, 2)]),
        Part("tail2", "tail1", (1.4, 19.0, 9.4), [_solid((1.4, 19.0, 12.4), (3.3, 0.9, 6.4), red, 1.1, 2)]),
        Part("tail3", "tail2", (1.4, 19.0, 15.4), [_solid((1.4, 19.0, 17.8), (3.6, 0.8, 5.0), "#F08A6A", 0.7, 2)]),
    ]


def _brisal() -> list[Part]:
    """A beast of the wind: a long back, wings of three bands, ears like leaves and a tail that ends in two petals."""
    back, belly, one, two, three, ink, horn = "#5B6FA8", "#F6DDB8", "#6F86C0", "#8FC9C4", "#F5B86B", "#2C2140", "#F29E6D"
    sides = _both(lambda k, n: [
        Part(f"{n}wing", "body", (4.6 * k, 15.5, -4), [_solid((12 * k, 15.5, -2), (15.5, 1.5, 11), one, 0.86, 0, k), _solid((12 * k, 15.4, 5), (14.5, 0.9, 5), two, 0.9, 0, k), _solid((12 * k, 16.0, -7.4), (15.5, 2.2, 2.0), back, 0.8, 0, k)]),
        Part(f"{n}tip", f"{n}wing", (19.4 * k, 15.5, -4), [_solid((27 * k, 15.5, -2.6), (15.5, 1.2, 9.4), two, 0.5, 0, k), _solid((25.5 * k, 15.4, 3.0), (12, 0.8, 5), three, 0.45, 0, k), _solid((26 * k, 15.9, -7.0), (13.5, 1.7, 1.7), back, 0.5, 0, k)]),
        Part(f"{n}ear", "head", (2.8 * k, 21.4, -17), [_solid((3.6 * k, 22.0, -13.6), (2.6, 1.2, 7.4), back, 1.25, 2)]),
        Part(f"{n}ear2", f"{n}ear", (3.6 * k, 22.0, -10.2), [_solid((3.6 * k, 22.0, -6.6), (3.2, 1.0, 7.4), two, 0.35, 2)]),
        Part(f"{n}fore", "body", (3.6 * k, 9.6, -7), [_solid((3.6 * k, 7.4, -7), (3.2, 5.4, 3.6), back, 0.75, 1, -1), _solid((3.6 * k, 4.6, -7.6), (3.0, 1.8, 4.2), belly, 0.8)]),
        Part(f"{n}hind", "body", (3.4 * k, 9.8, 7.5), [_solid((3.4 * k, 7.4, 7.6), (3.8, 5.8, 4.8), back, 0.65, 1, -1), _solid((3.4 * k, 4.4, 7.0), (3.0, 1.8, 4.6), belly, 0.8)]),
        Part(f"{n}petal", "tail3", (0, 13.4, 34), [_solid((2.6 * k, 13.4, 38), (4.6, 0.8, 9), three, 0.4, 2)]),
    ])
    return [
        Part("body", "", (0, 13, 0), [_solid((0, 13.4, -5.5), (10.4, 8.8, 11), back, 0.86), _solid((0, 13.2, 5), (9.6, 8.0, 11), back, 0.7, 2), _solid((0, 9.6, -3.5), (8.4, 2.0, 15), belly, 0.8, 1, -1),
                                      _solid((0, 18.0, -1.0), (6.6, 1.0, 6.4), horn, 0.85)]),
        *sides,
        Part("neck", "body", (0, 15, -10), [_solid((0, 16.4, -12.4), (6.4, 6.6, 7.0), back, 0.9, 2, -1)]),
        Part("head", "neck", (0, 18, -14.5), [_solid((0, 19.4, -17.6), (8.6, 7.4, 8.4), back, 0.9), _solid((0, 17.9, -22.6), (6.4, 4.2, 4.4), belly, 0.75, 2, -1), _solid((0, 19.6, -24.4), (2.6, 1.3, 1.0), ink),
                                              _solid((0, 23.6, -17.6), (1.8, 2.6, 3.6), horn, 0.3)]),
        Part("eyes", "head", (0, 20.2, -20), [*[_solid((4.15 * k, 20.2, -19.4), (0.5, 3.0, 2.2), ink) for k in (1, -1)], *[_solid((4.45 * k, 21.0, -19.9), (0.3, 0.9, 0.7), "#FFFFFF") for k in (1, -1)]]),
        Part("tail", "body", (0, 13.4, 10), [_solid((0, 13.4, 14.2), (6.0, 5.0, 9), back, 0.75, 2)]),
        Part("tail2", "tail", (0, 13.4, 18.4), [_solid((0, 13.4, 22.4), (4.3, 3.4, 8.6), one, 0.75, 2)]),
        Part("tail3", "tail2", (0, 13.4, 26.4), [_solid((0, 13.4, 30.4), (3.0, 2.2, 8.6), two, 0.7, 2)]),
    ]


CAST = {"nilo": {"parts": _nilo, "scale": 1.0, "flies": False, "seat": None, "about": "a traveller with a poncho and a scarf; `s.player()` in this style"},
        "brisal": {"parts": _brisal, "scale": 1.45, "flies": True, "seat": ("body", (0, 18.6, -1.0)), "about": "a beast of the wind, to fly on"}}


class Figure:
    """The shape of one of the cast, with the names that `Actor` asks a model for."""

    def __init__(self, tx: Textures, name: str) -> None:
        about = CAST[name]
        self.name, self.scale, self.flies, self.seat = name, about["scale"], about["flies"], about["seat"]
        self.parts, left = {}, about["parts"]()
        while left:                                                            # each part after the one it hangs from
            ready = [p for p in left if not p.parent or p.parent in self.parts]
            self.parts.update({p.name: p for p in ready})
            left = [p for p in left if p.name not in self.parts]
        self.order, self.has, self.bones = list(self.parts), set(self.parts), self.parts
        self.pivot = {n: np.array(p.pivot, float) for n, p in self.parts.items()}
        p, tint, self.own = [], [], []
        for i, part in enumerate(self.parts.values()):
            for shape, colour in part.boxes:
                p += list(shape)
                tint += [(*linear(colour), 1)] * 6
                self.own += [i] * 6
        self.own = np.array(self.own)
        side, lid = ((0, 16), (16, 16), (16, 0), (0, 0)), ((0, 8), (8, 8), (8, 0), (0, 0))
        self.quads = Quads.make(np.array(p), np.array([lid, lid, side, side, side, side] * (len(p) // 6)), tx.add("tempera brush", _brush()), tint=np.array(tint))
        y = self.quads.p[..., 1]
        self.height, self.reach = float(y.max()) / 16 * self.scale, float(np.abs(self.quads.p[..., [0, 2]]).max()) / 16 * self.scale

    def place(self, pose: dict) -> np.ndarray:
        """The matrix of each part, in blocks. pose: {part: (turn x, y, z in degrees, move, scale)}. Turning in x is positive when what hangs swings ahead."""
        by, out = {}, np.empty((len(self.parts), 4, 4))
        for i, (n, part) in enumerate(self.parts.items()):
            turn, move, size = pose.get(n, ((0, 0, 0), (0, 0, 0), (1, 1, 1)))
            m, pv = np.eye(4), self.pivot[n] / 16
            m[:3, :3] = _turn(*turn) * np.array(size, float)
            m[:3, 3] = pv + np.array(move, float) / 16 - m[:3, :3] @ pv
            by[n] = out[i] = by[part.parent] @ m if part.parent else m
        return out

    def mesh(self, m: np.ndarray, parts: np.ndarray) -> Quads:
        k = (m @ np.diag([self.scale, self.scale, self.scale, 1.0]) @ parts)[self.own]
        return self.quads.with_(p=np.einsum("nij,nkj->nki", k[:, :3, :3], self.quads.p / 16) + k[:, None, :3, 3])


def _turn(x: float, y: float, z: float) -> np.ndarray:
    (a, b), (c, d), (e, f) = ((math.cos(math.radians(v)), math.sin(math.radians(v))) for v in (x, y, z))
    return np.array([[e, -f, 0], [f, e, 0], [0, 0, 1]]) @ np.array([[c, 0, d], [0, 1, 0], [-d, 0, c]]) @ np.array([[1, 0, 0], [0, a, -b], [0, b, a]])


# ----------------------------------------------------------------------------- the cast: movement
def spring(f: Callable[[float], float], t: float, hz: float = 2.0, damp: float = 0.35, n: int = 14) -> float:
    """What hangs from `f` by a spring: it is late, goes past, and comes back. It looks at the past of f instead of keeping a state."""
    w = math.tau * hz
    s = (np.arange(n) + 0.5) * (1.6 / (w * damp) / n)
    h = np.exp(-damp * w * s) * np.sin(w * math.sqrt(1 - damp * damp) * s)
    return float(sum(a * f(t - b) for a, b in zip(h / h.sum(), s, strict=True)))


def _bump(t: float, a: float, sec: float) -> float:
    return math.sin((t - a) / sec * math.pi) if a <= t < a + sec else 0.0


class Performer(Actor):
    """One of the cast of this style. It takes the orders of any actor, and two of its own: `fly` and `leap`."""

    def __init__(self, scene, kind: str, pos=(0, 0), *, face=None, scale: float = 1.0, **look) -> None:
        if kind == "player":
            kind = "nilo"
        if kind not in CAST:
            raise ValueError(f"the style tempera has its own cast, and {kind!r} is not in it: use {', '.join(CAST)}")
        if look:
            raise ValueError(f"{kind} has only one look: it does not take {', '.join(look)}")
        self.kind, self.look, self.model = kind, {"baby": False, "saddle": False}, Figure(scene.textures, kind)
        self.height, self.reach = self.model.height, self.model.reach
        self.leaps: list[tuple[float, float, float, Thing]] = []
        Thing.__init__(self, scene, pos, face=face, scale=scale, grounded=not self.model.flies and len(pos) == 2)
        self.eyes, self.acts, self.held, self.poses, self.questions, self.dead = [], [], [], [], [], None
        self.swims, self.own, self.up, self.blocks = [], False, 0.0, []
        self.swell_ch, self.seed = Channel(0.0), len(scene.things) * 1.37 + len(kind)

    # ------------------------------------------------------------------ writing
    def walk(self, *to, at=0.0, steps: bool = True, **more):
        return super().walk(*to, at=at, steps=steps and not self.model.flies, **more)

    def fly(self, *to, at=0.0, seconds: float = 3.0):
        """Go through points (x, y, z) by a curve, always looking ahead. It leans in the turns and flaps harder when it climbs."""
        t = self.scene.time(at)
        p = np.array([self.path(t), *[tuple(float(v) for v in q) for q in to]])
        far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        p = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
        n, before, yaw = max(12, int(seconds * 15)), np.array(self.path(t)), self.yaw(t)
        for i in range(1, n + 1):
            d = far[-1] * i / n
            k = min(int(np.searchsorted(far, d, side="right")) - 1, len(far) - 2)
            u = (d - far[k]) / (far[k + 1] - far[k])
            a, b, c, e = p[k : k + 4]
            now = 0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - e) * u * u + (3 * b - a - 3 * c + e) * u**3)
            go, when = now - before, t + seconds * (i - 1) / n
            yaw += (math.degrees(math.atan2(-go[0], go[2])) - yaw + 180) % 360 - 180
            if i == 1:
                self.yaw.to(yaw, when, 0)
            self.yaw.to(yaw, when, seconds / n, "linear")
            self.path.to(tuple(float(v) for v in now), when, seconds / n, "linear")
            before = now
        return self

    def leap(self, onto: Performer, at=0.0, seconds: float = 0.6, height: float = 1.2):
        """Jump onto the back of somebody that moves, and ride it."""
        if not isinstance(onto, Performer) or onto.model.seat is None:
            raise ValueError(f"nobody rides that: leap goes onto {', '.join(k for k, c in CAST.items() if c['seat'])}")
        t = self.scene.time(at)
        self.leaps.append((t, seconds, height, onto))
        self.ride, self.mounted = (onto, t + seconds, (0, 0, 0)), True
        return self

    def sit_on(self, other: Thing, at=0.0, offset=None):
        if isinstance(other, Performer) and other.model.seat:
            self.ride, self.mounted = (other, self.scene.time(at), (0, 0, 0)), True
            return self
        return super().sit_on(other, at, offset)

    def hold(self, item, at=0.0):
        if item is not None:
            raise ValueError(f"{self.kind} does not hold things yet")
        return self

    def swim(self, *to, at=0.0, **more):
        raise ValueError(f"{self.kind} does not swim yet: use one of the cast of Marea")

    # ------------------------------------------------------------------ reading
    def _on(self, t: float) -> Performer | None:
        return self.ride[0] if self.ride and t >= self.ride[1] and isinstance(self.ride[0], Performer) else None

    def saddle(self, t: float) -> np.ndarray:
        """Where its rider sits, with all that its back turns."""
        part, at = self.model.seat
        k = self.model.scale
        m = Thing.matrix(self, t) @ np.diag([k, k, k, 1.0]) @ self.model.place(self._pose(t))[self.model.order.index(part)]
        out = np.eye(4)
        out[:3, :3] = m[:3, :3] / np.linalg.norm(m[:3, :3], axis=0)
        out[:3, 3] = (m @ np.array([*np.array(at) / 16, 1.0]))[:3] - out[:3, 1] * 11 / 16      # the hips of the rider are eleven sixteenths over its feet
        return out

    def pos(self, t: float) -> np.ndarray:
        if on := self._on(t):
            return on.saddle(t)[:3, 3]
        for a, sec, h, onto in self.leaps:
            if a <= t < a + sec:
                u = (t - a) / sec
                p = Thing.pos(self, a)
                return p + (onto.saddle(t)[:3, 3] - p) * u + (0, 4 * h * u * (1 - u), 0)
        return super().pos(t)

    def matrix(self, t: float) -> np.ndarray:
        if on := self._on(t):
            return on.saddle(t) @ np.diag([*[self.size(t)] * 3, 1.0])
        return super().matrix(t)

    def _speed(self, t: float) -> np.ndarray:
        d = 0.04
        if self._on(t):
            return self.ride[0]._speed(t)
        return (np.asarray(self.path(t + d), float) - np.asarray(self.path(t - d), float)) / (2 * d)

    def _flat(self, t: float) -> float:
        v = self._speed(t)
        return math.hypot(v[0], v[2])

    def _hops(self) -> list[tuple[float, float]]:
        return [(a, s) for a, s, _ in self.hops] + [(a, s) for a, s, _, _ in self.leaps]

    def _squash(self, t: float) -> float:
        """Below 1 it is crouched, over 1 it is stretched: it gathers before a jump, and pays for it when it lands."""
        out = 1.0
        for a, sec in self._hops():
            x = t - a - sec
            out -= 0.24 * _bump(t, a - 0.2, 0.24)
            out += 0.17 * _bump(t, a, sec * 0.9)
            if x >= 0:
                out -= 0.24 * math.exp(-7 * x) * math.cos(17 * x)
        return max(0.6, out)

    def _doing(self, t: float, *names: str) -> tuple[float, float]:
        """(how much it is doing one of these, 0..1, and for how long)."""
        for a, sec, kind, _ in self.acts:
            if kind in names and a <= t < a + sec:
                return EASES["smooth"](max(0.0, min(1.0, (t - a) / 0.2, (a + sec - t) / 0.2))), t - a
        return 0.0, 0.0

    def _blink(self, t: float) -> float:
        k = (t + self.seed) / 2.3
        x = (k - math.floor(k)) * 2.3 - 0.9 * abs(math.sin(math.floor(k) * 12.9))
        return 1 - 0.92 * _bump(x, 0, 0.17)

    def _bank(self, t: float) -> float:
        d = 0.12
        return max(-42.0, min(42.0, (self.yaw(t + d) - self.yaw(t - d)) / (2 * d) * 0.42))

    def _pose(self, t: float) -> dict:
        pose: dict = {}

        def put(name: str, turn=(0, 0, 0), move=(0, 0, 0), size=(1, 1, 1)) -> None:
            a, b, c = pose.get(name, ((0, 0, 0), (0, 0, 0), (1, 1, 1)))
            pose[name] = (tuple(p + q for p, q in zip(a, turn, strict=True)), tuple(p + q for p, q in zip(b, move, strict=True)), tuple(p * q for p, q in zip(c, size, strict=True)))

        put("eyes", size=(1, self._blink(t), 1))
        (self._winged if self.model.flies else self._legged)(t, put)
        for at, sec, parts in self.poses:                                      # what is asked for by hand goes on top
            if at <= t:
                w = EASES["smooth"](min(1.0, (t - at) / sec))
                for n, ch in parts.items():
                    put(n, tuple(v * w for v in ch.get("rotation", (0, 0, 0))), tuple(v * w for v in ch.get("position", (0, 0, 0))))
        return pose

    def _winged(self, t: float, put) -> None:
        climb = lambda x: math.degrees(math.atan2(self._speed(x)[1], max(self._flat(x), 1.5)))
        effort = 0.55 + 0.45 * max(-0.6, min(1.0, spring(lambda x: self._speed(x)[1], t, 1.2, 0.7) / 3))
        beat = lambda x: math.sin(x * 8.2 + self.seed)
        flap, late = beat(t), beat(t - 0.13)
        weight = sum(1.4 * math.exp(-4.5 * x) * math.sin(11 * x) for r in self.scene.things if isinstance(r, Performer) and r.ride and r.ride[0] is self and (x := t - r.ride[1]) >= 0)      # somebody lands on it
        pitch, bank = spring(climb, t, 1.4, 0.55), spring(self._bank, t, 1.3, 0.5)
        put("body", (pitch * 0.8 + 3 * flap * effort, 0, -bank), (0, -3.0 * late * effort - 8 * weight, 0))
        for k, n in ((1, "right"), (-1, "left")):
            put(f"{n}wing", (4 * late, -10 * k * (1 - effort), k * (8 + 40 * effort * flap + 16 * weight)))
            put(f"{n}tip", (0, 0, k * (-6 + 36 * effort * late + 10 * weight)))
            put(f"{n}ear", (-14 - 10 * late * effort + pitch * 0.2, 9 * k, 0))
            put(f"{n}ear2", (-6 - 14 * beat(t - 0.24) * effort, 5 * k, 0))
            put(f"{n}fore", (-58 + 8 * late, 0, 0))
            put(f"{n}hind", (-68 + 8 * flap, 0, 0))
            put(f"{n}petal", (6 * beat(t - 0.5), 24 * k + 6 * flap * k, 0))
        put("neck", (-pitch * 0.35 - 4 * late, -bank * 0.35, 0))
        put("head", (-pitch * 0.3 + 5 * flap + 10 * weight, -bank * 0.4, bank * 0.4))
        sway = -spring(self._bank, t, 0.9, 0.35) * 0.5
        for i, n in enumerate(("tail", "tail2", "tail3")):
            wave = 0.18 * (i + 1)
            put(n, (9 * beat(t - wave) * (0.6 + 0.4 * effort) - pitch * 0.15, sway * (0.5 + 0.3 * i) + 5 * math.sin(t * 2.1 - i), 0))

    def _legged(self, t: float, put) -> None:
        riding = EASES["smooth"](min(1.0, max(0.0, (t - self.ride[1] + 0.12) / 0.25))) if self.ride and self.ride[1] - 0.12 <= t else 0.0
        air = max((_bump(t, a, s) for a, s in self._hops()), default=0.0)
        v = self._flat(t) if not riding else 0.0
        run = min(1.0, v / 5.0) * (1 - riding) * (1 - min(1.0, air * 1.6))
        far = sum((min(t, b) - a) * s for a, b, s in self._walks if t > a)
        step = far / (0.75 + 0.42 * min(v, 6.0)) * math.tau                    # longer strides when it runs
        s, c = math.sin(step), math.cos(step)
        idle = math.sin(t * 2.2 + self.seed) * (1 - run) * (1 - riding)
        pace = lambda x: min(1.0, self._flat(x) / 5.0) if not self._on(x) else 0.4
        lean = -(26 * spring(pace, t, 1.6, 0.4) - 10 * (pace(t + 0.18) - pace(t))) * (1 - riding)      # before it goes, it leans back
        sq = self._squash(t)
        put("hips", (0, 9 * s * run, 0), (0, 1.9 * abs(c) * run - 0.4 * run + 11 * (sq - 1) * 0.8, 0))
        put("body", (lean * (1 - 0.6 * air), -17 * s * run, 3 * s * run), (0, 0.2 * idle, 0), (1 / math.sqrt(sq), sq * (1 + 0.012 * idle), 1 / math.sqrt(sq)))
        hx, hy = self._head(t)
        put("head", (-lean * 0.75 - hx * 0.8 - 12 * air + 3 * abs(s) * run, -hy + 7 * s * run, 0), (0, 0, 0), (sq**0.25, 1 / math.sqrt(sq), sq**0.25))
        for k, n in ((1, "right"), (-1, "left")):
            q, w = s * k, c * k
            put(f"{n}leg", (58 * q * run + 8 * run + 62 * air * (0.9 if k > 0 else -0.35) + 74 * riding, 0, 26 * k * riding))
            put(f"{n}shin", (-(18 + 66 * max(0.0, w)) * run - 70 * air * (0.6 if k > 0 else 0.9) - 92 * riding - 60 * max(0.0, 1 - sq) * 2 * (1 - riding), 0, 0))
            put(f"{n}arm", (-62 * q * run - lean * 0.3 + 95 * air + (62 + 5 * math.sin(t * 8)) * riding + 3 * idle, 0, k * (7 + 10 * run + 42 * air + 3 * idle + 2 * riding)))
            put(f"{n}hand", ((78 + 22 * q) * run + 20 * air + 22 * riding + 12 * (1 - run), 0, 0))
        if riding:
            on = self.ride[0]
            back = spring(lambda x: on.path(x)[1] - on.path(x - 0.1)[1], t, 1.5, 0.4) * 60 if isinstance(on, Performer) else 0.0
            joy, _ = self._doing(t, "cheer", "wave")
            put("body", ((-30 + 24 * joy + back + 3 * math.sin(t * 8.2)) * riding, 0, 0))      # low against the wind, and up when it is happy
            put("head", ((20 - 8 * joy) * riding, 0, 0))
        k, x = self._doing(t, "cheer", "wave")
        if k:
            put("rightarm", ((172 - 60 * riding) * k, 0, 16 * math.sin(x * 11) * k))
            put("righthand", (-20 * riding * k + 14 * math.sin(x * 11 - 0.9) * k, 0, 0))
            if self._doing(t, "cheer")[0] and not riding:
                put("leftarm", (172 * k, 0, -16 * math.sin(x * 11 + 0.5) * k))
        k, x = self._doing(t, "nod")
        put("head", (-20 * k * math.sin(x * 14), 0, 0))
        k, x = self._doing(t, "shake")
        put("head", (0, 26 * k * math.sin(x * 15), 0))
        glee = max(air, self._doing(t, "cheer", "wave", "speak")[0], 0.45 * run)
        put("mouth", size=(1 + 0.25 * glee, 0.5 + 2.3 * glee, 1))
        put("brows", (0, 0, 0), (0, 0.9 * glee, 0))
        wind = min(1.0, spring(self._flat, t, 1.1, 0.5) / 5)                   # the scarf and the hair go where the air takes them
        rise = spring(lambda x: Thing.pos(self, x)[1] if not self._on(x) else 0.0, t, 1.6, 0.3) - Thing.pos(self, t)[1] if not self._on(t) else 0.0
        put("crest", (-14 - 26 * wind - lean * 0.3 + 26 * rise + 7 * math.sin(t * 11) * wind, 0, 0))
        put("crest2", (-12 * wind + 34 * rise + 12 * math.sin(t * 11 - 0.9) * wind, 0, 0))
        put("tail1", (-62 * (1 - wind) - lean * 0.8 + 30 * rise + 9 * math.sin(t * 9) * wind, 14 * math.sin(t * 5.2) * wind, 0))
        for i, n in ((1, "tail2"), (2, "tail3")):
            put(n, ((7 + 9 * i) * math.sin(t * 9 - i * 1.1) * wind - 8 * (1 - wind), 9 * math.sin(t * 5.2 - i) * wind, 0))

    def quads(self, t: float, tx: Textures) -> Quads:
        m = self.matrix(t)
        if self.dead is not None and t >= self.dead:
            m[:3, :3] = m[:3, :3] @ _turn(0, 0, 90 * EASES["bounce"](min(1.0, (t - self.dead) / 0.7)))
        return self.lit(self.model.mesh(m, self.model.place(self._pose(t))), t)


def about() -> str:
    return "\n".join(["blocks: " + ", ".join(sorted(BLOCKS)), *(f"{k}: {c['about']}" for k, c in CAST.items())])


__all__ = ["BLOCKS", "CAST", "GRADE", "Performer", "about", "block", "dress", "painting", "sky", "sky_images", "spring"]
