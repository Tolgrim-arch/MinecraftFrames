"""The blocks of Marea. They are used as any other: world.set((0, 0, 0), "pearl_stone"). Those that are whole cubes also come cut: "dusk_brick[cut=low]", "[cut=high]"."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from minecraftframes.originals.paint import Paint, _image, bands, edged, plain, rgb, soft, spots
from minecraftframes.raster import BLEND, GLOW, TWOSIDED, WATER

SIDE = 32                                                                      # texels of each face


@dataclass(frozen=True)
class Own:
    side: Paint
    top: Paint | None = None
    low: Paint | None = None
    shape: str = "cube"                                                        # cube, plant, water, glass, post, crate
    light: int = 0
    sound: str = "stone"
    tall: float = 1.0


# ------------------------------------------------------------------------------ paints
def _bricks(colour: str, joint: str, high: int = 8, long: int = 16) -> Paint:
    def f(w, h, r):
        out = plain(joint, 5, 0)(w, h, r).astype(float)[..., :3]
        for j in range(0, h, high):
            for i in range(-long, w, long):
                x = i + (long // 2 if (j // high) % 2 else 0)
                a = rgb(colour) * r.uniform(0.86, 1.12)
                for yy in range(j, j + high - 1):
                    for xx in range(max(x, 0), min(x + long - 1, w)):
                        out[yy, xx] = a * (1.16 if yy == j else 0.84 if yy == j + high - 2 else 1) + r.uniform(-4, 4)
        return _image(out)

    return f


def _scales(colour: str, light: str, edge: str, size: int = 8) -> Paint:
    """Rows of round scales, each one over the next."""
    def f(w, h, r):
        y, x = np.mgrid[0:h, 0:w]
        out = np.zeros((h, w, 3))
        tone = r.uniform(-0.1, 0.1, (h // size + 2, w // size + 2))
        for row in range(-1, h // size + 1):                                   # from the top: each row is covered by the one that follows
            cx = (x + (size // 2 if row % 2 else 0)) % size - size / 2 + 0.5
            d = np.hypot(cx, y - row * size) / (size * 0.62)
            on = (y >= row * size) & (d < 1.75)
            k = np.clip(d / 1.6, 0, 1)[..., None]
            c = rgb(light) * (1 - k) + rgb(colour) * k
            c = np.where((d > 1.5)[..., None], rgb(edge), c * (1 + tone[row % len(tone), (x // size) % tone.shape[1]])[..., None])
            out[on & (y < (row + 2) * size)] = c[on & (y < (row + 2) * size)]
        return _image(out + r.uniform(-3, 3, (h, w, 1)))

    return f


def _pearl(w, h, r):
    """Mother of pearl: cream that turns to pink and to green."""
    a, b = soft(w, h, r, 11)[..., None], soft(w, h, r, 7)[..., None]
    c = rgb("#F3E6D8") + np.clip(a, 0, 1) * (rgb("#F2B9C0") - rgb("#F3E6D8")) + np.clip(-a, 0, 1) * (rgb("#BFE3DA") - rgb("#F3E6D8")) + b * 7
    c[0], c[:, 0] = c[0] * 1.05, c[:, 0] * 1.04
    c[-1], c[:, -1] = c[-1] * 0.80, c[:, -1] * 0.84
    return _image(c)


def _flutes(w, h, r):
    k = 0.80 + 0.24 * np.sin(np.arange(w) / w * np.pi * 8) ** 2
    return _image(np.ones((h, w, 1)) * k[None, :, None] * rgb("#EFE0C4") + r.uniform(-4, 4, (h, w, 1)))


def _lamp(w, h, r):
    y, x = np.mgrid[0:h, 0:w]
    d = np.maximum(abs(x - w / 2 + 0.5) / w, abs(y - h / 2 + 0.5) / h)[..., None] * 2
    c = rgb("#FFF0B8") * (1 - d) + rgb("#FF9A30") * d
    bar = (d[..., 0] > 0.86) | (abs(x - w / 2 + 0.5) < 1) | (abs(y - h / 2 + 0.5) < 1)
    c[bar] = rgb("#9A4E22")
    return _image(c)


def _ripples(w, h, r):
    y, x = np.mgrid[0:h, 0:w]
    k = np.sin((y + 2.2 * np.sin(x / w * np.pi * 2)) / h * np.pi * 8)[..., None]
    return _image(rgb("#EAD3A4") + k * 7 + r.uniform(-7, 7, (h, w, 1)))


def _turf(w, h, r):
    out = spots("#4C9A5E", "#5CAA66", 0.45, 8, 6)(w, h, r)
    for _ in range(5):                                                         # little clovers of three leaves
        x, y = r.integers(1, w - 2), r.integers(1, h - 2)
        for i, j in ((0, 0), (-1, 1), (1, 1)):
            out[y + j, x + i, :3] = rgb("#93D08A" if r.random() < 0.8 else "#FFF2C4")
    return out


def _turf_side(w, h, r):
    out, g = spots("#8C5B4A", "#75483E", 0.4, 5, 8)(w, h, r), _turf(w, h, r)
    drop = 27 + (soft(w, 1, r, 3)[0] * 3 + r.uniform(0, 4, w)).astype(int)
    on = np.arange(h)[:, None] < drop[None]
    out[on] = g[on]
    return out


def _planks(colour: str) -> Paint:
    def f(w, h, r):
        grain = soft(w, h * 6, r, 6)[::6]
        k = np.array([r.uniform(0.9, 1.1) for _ in range(4)])[np.arange(h) * 4 // h][:, None, None]
        c = rgb(colour) * k + grain[..., None] * 12 + r.uniform(-3, 3, (h, w, 1))
        c[:: h // 4] *= 0.68
        for i in range(4):
            c[i * h // 4 : (i + 1) * h // 4, (i * 13 + 5) % w] *= 0.72
        return _image(c)

    return f


def _plant(colour: str, light: str, kind: str) -> Paint:
    """A picture with holes: fronds, a fan, a bulb, a flower or grass."""
    def f(w, h, r):
        out = np.zeros((h, w, 4), np.uint8)

        def dot(x, y, c, wide=1):
            x, y = int(round(x)), int(round(y))
            out[max(y, 0) : max(y + wide, 0), max(x, 0) : max(x + wide, 0)] = (*np.clip(rgb(c) * r.uniform(0.88, 1.1), 0, 255).astype(int), 255)

        mid = w / 2
        if kind == "frond":
            for s in range(3):
                x0, lean = mid + (s - 1) * 8, r.uniform(0, 6)
                for y in range(h):
                    x = x0 + 2.6 * np.sin(y / h * np.pi * 2 + lean)
                    dot(x, y, colour, 2)
                    if y % 5 == s:
                        for k in range(1, 5):
                            dot(x + (k if (y // 5) % 2 else -k), y - k * 0.6, light)
        elif kind == "fan":
            for a in np.linspace(-1.25, 1.25, 13):
                for k in np.arange(2, h * 0.92 * np.cos(a * 0.45), 0.5):
                    b = a * (0.25 + 0.75 * k / h) + 0.06 * np.sin(k * 0.8)
                    dot(mid + np.sin(b) * k * 0.56, h - 1 - np.cos(b * 0.8) * k, light if k > h * 0.66 or int(k) % 6 == 0 else colour)
        elif kind in ("bulb", "bloom"):
            for s, tall in ((-7, 0.62), (1, 0.92), (8, 0.48)):
                y0 = h - h * tall
                for y in np.arange(y0, h):
                    dot(mid + s + 1.5 * np.sin(y / 5), y, "#3F8F5E" if kind == "bloom" else "#2F7F86")
                rad = 3.4 if kind == "bulb" else 3
                for j in range(-4, 5):
                    for i in range(-4, 5):
                        if np.hypot(i, j) < rad and (kind == "bulb" or i * j == 0 or abs(i) == abs(j)):
                            dot(mid + s + i, y0 + j + 3, light if np.hypot(i, j) < 1.5 else colour)
        else:
            for x in range(3, w - 3, 3):
                tall, lean = r.uniform(0.35, 0.9) * h, r.uniform(-5, 5)
                for k in np.arange(0, tall):
                    dot(x + lean * (k / tall) ** 2, h - 1 - k, light if k > tall * 0.7 else colour)
        return out

    return f


def _tide(w, h, r):
    n = soft(w, h, r, 8) + 0.6 * soft(w, h, r, 4)
    crest = np.exp(-(n / 0.13) ** 2)[..., None]                                # thin lines where the noise crosses zero, as light on water
    return _image(rgb("#A9C9CC") + crest * 60 + n[..., None] * 8)


def _glass(w, h, r):
    out = edged(plain("#A58BE8", 3, 0), "#E9DDF5", 2, 2, 2)(w, h, r)
    out[2:-2, 2:-2, 3] = 96
    for i in range(5, 13):
        out[i, 18 - i : 21 - i, :] = (*rgb("#F4EEFF").astype(int), 190)
    return out


OWN: dict[str, Own] = {
    "pearl_stone": Own(_pearl), "dusk_brick": Own(_bricks("#454173", "#2B2850")), "dusk_scale": Own(_scales("#3A3D74", "#6F74B8", "#23254B")), "shell_tile": Own(_scales("#E58A80", "#FFD3C2", "#B25F63", 16)),
    "rib_stone": Own(_flutes, _pearl, _pearl), "amber_lamp": Own(_lamp, light=15), "sea_glass": Own(_glass, shape="glass"),
    "silt": Own(_ripples, sound="sand"), "reef_rock": Own(spots("#7D6C86", "#A2849A", 0.4, 6, 9)), "loam": Own(spots("#8C5B4A", "#75483E", 0.4, 5, 8), sound="gravel"),
    "clover_turf": Own(_turf_side, _turf, spots("#8C5B4A", "#75483E", 0.4, 5, 8), sound="grass"), "trail": Own(spots("#C9A27A", "#B58A66", 0.4, 5, 8), sound="gravel"),
    "driftwood": Own(_planks("#B99C80"), sound="wood"), "driftwood_post": Own(bands("#8F7660", "#A58B72", "#99806A", each=3, across=True), shape="post", sound="wood"),
    "palm_trunk": Own(edged(bands("#B08A5E", "#9A744C", each=4), "#7E5C3C"), shape="post", sound="wood"), "palm_leaf": Own(bands("#3E9E6E", "#58BC80", "#348A62", each=2, across=True, grain=9), sound="grass"),
    "awning_coral": Own(bands("#EE6A5B", "#FBEBD0", each=8, across=True), sound="cloth"), "awning_teal": Own(bands("#1F9A92", "#FBEBD0", each=8, across=True), sound="cloth"),
    "crate": Own(edged(_planks("#C98F52"), "#7C5030", 3, 3, 3), sound="wood"), "fruit_crate": Own(edged(_planks("#C98F52"), "#7C5030", 3, 3, 3), spots("#F2B33A", "#E5533F", 0.45, 5, 10), sound="wood"),
    "pearl_crate": Own(edged(_planks("#C98F52"), "#7C5030", 3, 3, 3), spots("#F7ECE4", "#C9A9C0", 0.4, 4, 6), sound="wood"),
    "frond": Own(_plant("#2E8C74", "#6FD3A0", "frond"), shape="plant", sound="grass"), "fan_rose": Own(_plant("#D9487A", "#FF9DB4", "fan"), shape="plant"), "fan_gold": Own(_plant("#D98A20", "#FFD768", "fan"), shape="plant"),
    "glow_bulb": Own(_plant("#3FD0C0", "#EAFFF4", "bulb"), shape="plant", light=9), "meadow_bloom": Own(_plant("#F07FA8", "#FFE58A", "bloom"), shape="plant", sound="grass", tall=0.8),
    "wisp_grass": Own(_plant("#4C9A5E", "#A6DB8C", "grass"), shape="plant", sound="grass", tall=0.7), "tide": Own(_tide, shape="water"),
}
WATER_COLOUR = "#2C9FB0"


def soft_ones() -> set[str]:
    """Those that one goes through."""
    return {k for k, b in OWN.items() if b.shape in ("plant", "water")}


def model(lib, name: str, st: dict) -> tuple[list, bool, int]:
    """(quads, is it a full opaque cube, how much light it takes), as every block."""
    from minecraftframes.blocks import DOWN, UP, box, cross, linear

    b = OWN[name]
    r = lambda what: np.random.default_rng(sum(map(ord, name + what)))

    def tex(what: str, paint: Paint) -> int:
        return lib.tx.add(("own block", name, what), paint(SIDE, SIDE, r(what)))

    fine = lambda quads: [(p, tuple((u * SIDE / 16, v * SIDE / 16) for u, v in uv), *more) for p, uv, *more in quads]
    side = tex("side", b.side)
    if b.shape == "plant":
        return fine(cross(side, flag=GLOW if b.light else 0, height=b.tall, wide=1.0)), False, 0
    if b.shape == "water":
        return fine(box(0, 0, 0, 16, 14.2 if st.get("top", "yes") == "yes" else 16, 16, side, tint=(*linear(WATER_COLOUR), 0.66), flag=BLEND | WATER | TWOSIDED)), False, 0
    if b.shape == "glass":
        return fine(box(0, 0, 0, 16, 16, 16, side, flag=BLEND | TWOSIDED)), False, 0
    faces = [tex("low", b.low or b.top or b.side), tex("top", b.top or b.side), side, side, side, side]
    if b.shape == "post":
        return fine(box(4, 0, 4, 12, 16, 12, faces)), False, 0
    cut = st.get("cut")
    if cut not in (None, "low", "high"):
        raise ValueError(f"{name}[cut={cut}]: use low or high")
    quads = box(0, 8 if cut == "high" else 0, 0, 16, 8 if cut == "low" else 16, 16, faces, flag=GLOW if b.light else 0)
    assert DOWN == 0 and UP == 1
    return fine(quads), cut is None, 0 if cut else 15


# ------------------------------------------------------------------------------ sky and particles
def sky_images() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Clouds, sun and moon of its own: long soft banks, a round sun and a ringed moon."""
    r = np.random.default_rng(4)
    n = soft(128, 128, r, 16) + 0.5 * soft(128, 128, r, 7)
    clouds = np.full((128, 128, 4), 255, np.uint8)
    clouds[..., 3] = np.where(np.repeat(n[:, ::2], 2, 1) > 0.42, 255, 0)
    y, x = np.mgrid[0:32, 0:32] - 15.5
    d = np.hypot(x, y)
    disc = lambda on, c: _image(np.where(on[..., None], rgb(c), 0.0))
    return np.ascontiguousarray(clouds), np.ascontiguousarray(disc(d < 11, "#FFF3C8")), np.ascontiguousarray(disc((d < 8) | (d > 11) & (d < 12.5), "#DDE8FF"))


def particles() -> np.ndarray:
    """The sheet of particles, with each kind in the cell where `particles.py` looks for it."""
    im = np.zeros((128, 128, 4), np.uint8)
    y, x = np.mgrid[0:8, 0:8] - 3.5
    d = np.hypot(x, y)

    def put(row: int, col: int, on: np.ndarray, colour: str = "#FFFFFF") -> None:
        im[row * 8 : row * 8 + 8, col * 8 : col * 8 + 8][on] = (*rgb(colour).astype(int), 255)

    for i in range(8):
        put(0, i, d < 0.8 + i * 0.42)                                          # a puff that shrinks
        put(8, i, (abs(x) + abs(y) < 0.9 + i * 0.42))
        put(9, i, (np.minimum(abs(x), abs(y)) < 0.6) & (d < 0.9 + i * 0.4))
    for i in range(3, 7):
        put(1, i, d < 1.2 + (i - 3) * 0.6, "#D8F6F4")
    put(2, 0, (d < 3.9) & (d > 2.7), "#E6FFFB")
    put(2, 0, np.hypot(x + 1.3, y + 1.3) < 0.9)
    for i, c in enumerate(("#FFB648", "#FF7A30", "#7CF0D8")):
        put(3, i, (abs(x) < 2.2 - y * -0.35) & (d < 3.6), c)
    put(4, 0, (abs(x - 1) < 0.8) & (y < 2) | (np.hypot(x + 0.5, y - 2) < 1.6))
    put(4, 1, abs(abs(x) - abs(y)) < 0.8, "#FFF0B8")
    heart = (np.hypot(x + 1.6, y + 1.2) < 2) | (np.hypot(x - 1.6, y + 1.2) < 2) | (abs(x) + (y + 0.6) < 3.6) & (y > -0.6)
    put(5, 0, heart, "#FF5F7E")
    put(5, 1, (abs(x - y) < 1) & (d < 3.5), "#B5404A")
    put(5, 2, (abs(x) * abs(y) < 1.2) & (d < 3.8), "#FFE27A")
    put(6, 2, (abs(x) * abs(y) < 1.2) & (d < 3.8), "#FFF6CC")
    for row in (10, 14, 15):
        for i in range(16):
            put(row, i, (d < 3.8 - i * 0.18) if row == 10 else ((x.astype(int) * (i + 2) + y.astype(int) * 3) % 4 == 0) & (d < 3.4))
    return im


def paint_of(name: str) -> Callable[[], np.ndarray]:
    """The picture of its pieces when it breaks."""
    b = OWN[name]
    return lambda: b.side(SIDE, SIDE, np.random.default_rng(1))[::2, ::2]
