"""What is drawn over the picture: titles, subtitles and the interface of the game. Sizes are thought for 1080x1920 and scale with the video.

Texts accept the colour codes of the game: "§aGreen §lBold §rnormal". Everything stays inside SAFE, the part that the buttons of TikTok, Reels and Shorts do not cover.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from minecraftframes import assets, font

SAFE = (60, 210, 960, 1500)                      # left, top, right, bottom, at 1080x1920
CODES = {"0": "#000000", "1": "#0000AA", "2": "#00AA00", "3": "#00AAAA", "4": "#AA0000", "5": "#AA00AA", "6": "#FFAA00", "7": "#AAAAAA", "8": "#555555", "9": "#5555FF", "a": "#55FF55",
         "b": "#55FFFF", "c": "#FF5555", "d": "#FF55FF", "e": "#FFFF55", "f": "#FFFFFF"}


def rgb(colour) -> np.ndarray:
    if isinstance(colour, str):
        c = CODES.get(colour.lstrip("§"), colour).lstrip("#")
        if not re.fullmatch(r"[0-9a-fA-F]{6}", c):
            raise ValueError(f"a colour is #RRGGBB or a code of the game (0-9, a-f), not {colour!r}")
        return np.array([int(c[i : i + 2], 16) for i in (0, 2, 4)], np.float32)
    return np.asarray(colour, np.float32)


class Canvas:
    """The picture (H, W, 3) uint8 on which it is drawn."""

    def __init__(self, img: np.ndarray) -> None:
        self.img, self.H, self.W = img, img.shape[0], img.shape[1]
        self.k = self.W / 1080

    def paste(self, art: np.ndarray, x: float, y: float, alpha: float = 1.0) -> None:
        """RGBA uint8 with its top left corner at x, y (pixels of the video)."""
        x, y = round(x), round(y)
        h, w = art.shape[:2]
        x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, self.W), min(y + h, self.H)
        if x0 >= x1 or y0 >= y1 or alpha <= 0:
            return
        a = art[y0 - y : y1 - y, x0 - x : x1 - x]
        d = self.img[y0:y1, x0:x1]
        k = a[..., 3:].astype(np.float32) * (alpha / 255)
        d[:] = (d * (1 - k) + a[..., :3] * k + 0.5).astype(np.uint8)

    def rect(self, x: float, y: float, w: float, h: float, colour="#000000", alpha: float = 1.0) -> None:
        x0, y0, x1, y1 = max(round(x), 0), max(round(y), 0), min(round(x + w), self.W), min(round(y + h), self.H)
        if x0 < x1 and y0 < y1:
            d = self.img[y0:y1, x0:x1]
            d[:] = (d * (1 - alpha) + rgb(colour) * alpha + 0.5).astype(np.uint8)


def scaled(art: np.ndarray, k: float) -> np.ndarray:
    """Bigger or smaller without blur."""
    h, w = max(1, round(art.shape[0] * k)), max(1, round(art.shape[1] * k))
    return art[(np.arange(h) * art.shape[0] // h)[:, None], (np.arange(w) * art.shape[1] // w)[None]]


def plain(text: str) -> str:
    return re.sub(r"§.", "", text)


_CACHE: dict = {}


def line_art(text: str, px: int, colour="#FFFFFF", *, bold: bool = False, shadow: bool = True, outline: str | None = None) -> np.ndarray:
    """RGBA of a line. px: size of one pixel of the font. With a shadow like the game's, or an outline, which reads over anything."""
    key = (text, px, str(colour), bold, shadow, outline)
    if key in _CACHE:
        return _CACHE[key]
    base = rgb(colour)
    runs, col, b = [], base, bold
    for part in re.split(r"(§.)", text):
        if len(part) == 2 and part[0] == "§":
            c = part[1].lower()
            col, b = (rgb(CODES[c]), b) if c in CODES else (col, True) if c == "l" else (base, bold)
        elif part:
            runs.append((font.ink(part, bold=b), col))
    if not runs:
        runs = [(font.ink(" "), base)]
    m = 2
    w = sum(r.shape[1] for r, _ in runs)
    out = np.zeros((font.LINE + 2 * m, w + 2 * m, 4), np.float32)
    mask = np.zeros(out.shape[:2], bool)
    x = m
    for ink, c in runs:
        reg = out[m : m + font.LINE, x : x + ink.shape[1]]
        reg[ink] = (*c, 255)
        mask[m : m + font.LINE, x : x + ink.shape[1]] |= ink
        x += ink.shape[1]
    under = np.zeros_like(out)
    if shadow:
        under[1:, 1:] = out[:-1, :-1]
        under[..., :3] *= 0.25
    if outline:
        fat = mask.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                fat |= np.roll(np.roll(mask, dy, 0), dx, 1)
        fat |= np.roll(fat, 1, 0)                                              # heavier below, like a letter with a body
        under[fat] = (*rgb(outline), 255)
    out[~mask] = under[~mask]
    art = scaled(out.astype(np.uint8), px)
    if len(_CACHE) > 900:
        _CACHE.clear()
    _CACHE[key] = art
    return art


def block_of_text(lines: list[str], px: int, colour="#FFFFFF", *, bold=False, shadow=True, outline=None, align: str = "center", leading: int = 1) -> np.ndarray:
    arts = [line_art(t, px, colour, bold=bold, shadow=shadow, outline=outline) for t in lines]
    step = (font.LINE - 1 + leading) * px
    W, H = max(a.shape[1] for a in arts), step * (len(arts) - 1) + arts[0].shape[0]
    out = np.zeros((H, W, 4), np.uint8)
    for i, a in enumerate(arts):
        x = (W - a.shape[1]) // 2 if align == "center" else 0 if align == "left" else W - a.shape[1]
        reg = out[i * step : i * step + a.shape[0], x : x + a.shape[1]]
        on = a[..., 3] > 0
        reg[on] = a[on]
    return out


def fit(text: str, px: int | None, room: float, *, bold: bool = False, most: int = 3, biggest: int = 14, k: float = 1.0) -> tuple[list[str], int]:
    """(lines, size): the biggest size with which the text takes at most `most` lines. room: pixels of the video."""
    clean = plain(text)
    sizes = [max(1, round(px * k))] if px else [max(1, round(s * k)) for s in range(biggest, 3, -1)]
    for s in sizes:
        lines = _wrap_coded(text, int(room / s) - 4, bold)
        if (len(lines) <= most or len(sizes) == 1) and max(font.width(plain(x), bold=bold) for x in lines) <= room / s - 4:
            return lines, s
    return _wrap_coded(text, int(room / sizes[-1]) - 4, bold), sizes[-1] if clean else 1


def _wrap_coded(text: str, limit: int, bold: bool) -> list[str]:
    """Wrap that keeps the colour of each line."""
    lines = font.wrap(plain(text), limit, bold=bold)
    if "§" not in text:
        return lines
    out, i, state = [], 0, ""
    src = text
    for ln in lines:
        cur = state
        for ch in ln:
            while i < len(src) and src[i] == "§":
                state = "" if src[i + 1] == "r" else state + src[i : i + 2]
                cur += src[i : i + 2]
                i += 2
            while i < len(src) and src[i].isspace() and not ch.isspace():
                i += 1
                while i < len(src) and src[i] == "§":
                    state = "" if src[i + 1] == "r" else state + src[i : i + 2]
                    cur += src[i : i + 2]
                    i += 2
            cur += ch
            i += 1
        out.append(cur)
    return out


@dataclass
class Overlay:
    """Something drawn from `start` to `end`. draw(canvas, seconds since it began, seconds left)."""

    start: float
    end: float
    draw: Callable[[Canvas, float, float], None]
    name: str = ""
    box: Callable[[float], tuple[float, float, float, float]] | None = None     # left, top, right, bottom at 1080x1920, for `check`
    layer: int = 0
    solid: bool = False                                                        # a card that hides what is under it
    rows: tuple | list = ()                                                    # seconds of the scene in which its parts appear


def _pop(t: float, left: float, enter: str, leave: str) -> tuple[float, float, float, float]:
    """(size, opacity, move x, move y) of an entrance and an exit. Moves in shares of the width."""
    k, a, dx, dy = 1.0, 1.0, 0.0, 0.0
    if enter == "pop" and t < 0.24:
        u = t / 0.24
        k = max(0.05, 1 + 2.7 * (u - 1) ** 3 + 1.7 * (u - 1) ** 2)
    elif enter == "fade" and t < 0.3:
        a = t / 0.3
    elif enter == "drop" and t < 0.35:
        u = t / 0.35
        dy = -(1 - u) ** 2 * 0.5
    elif enter == "slam" and t < 0.16:
        u = t / 0.16
        k, a = 1 + 1.6 * (1 - u) ** 2, u
    elif enter in ("left", "right") and t < 0.3:
        dx = (1 - t / 0.3) ** 3 * (-1 if enter == "left" else 1)
    if leave != "none" and left < 0.15:
        a *= max(0.0, left / 0.15)
        if leave == "pop":
            k *= 0.6 + 0.4 * max(0.0, left / 0.15)
    return k, a, dx, dy


ENTRANCES = ("pop", "fade", "drop", "slam", "left", "right", "type", "none")


def text(content, start: float, end: float, *, x: float = 0.5, y: float = 0.2, size: int | None = None, colour="#FFFFFF", bold: bool = False, outline: str | None = "#000000", shadow: bool = True,
         enter: str = "pop", leave: str = "fade", width: float = 0.80, lines: int = 3, align: str = "center", back: float = 0.0) -> Overlay:
    if enter not in ENTRANCES:
        raise ValueError(f"no entrance {enter!r}: use {', '.join(ENTRANCES)}")
    live, shift = callable(content), 0.0
    first = content(0.0) if live else content

    def art(t: float, k: float) -> np.ndarray:
        s = str(content(t)) if live else content
        if enter == "type":
            s = _typed(s, int(t * 28) + 1)
        ls, px = fit(first if not live else s, size, width * 1080 * k, bold=bold, most=lines, k=k)
        if enter == "type":
            ls = _wrap_like(ls, s)
        return block_of_text(ls, px, colour, bold=bold, shadow=shadow, outline=outline, align=align)

    def draw(c: Canvas, t: float, left: float) -> None:
        im = art(t, c.k)
        k, a, dx, dy = _pop(t, left, enter, leave)
        if k != 1:
            im = scaled(im, k)
        h, w = im.shape[:2]
        px, py = (x + dx) * c.W - w / 2, (y + shift + dy) * c.H - h / 2
        if back:
            c.rect(px - 10 * c.k, py - 4 * c.k, w + 20 * c.k, h + 8 * c.k, "#000000", back * a)
        c.paste(im, px, py, a)

    def box(t: float):
        h, w = art(1e3 if enter == "type" else t, 1.0).shape[:2]
        return x * 1080 - w / 2, (y + shift) * 1920 - h / 2, x * 1080 + w / 2, (y + shift) * 1920 + h / 2

    _, high, _, low = box(1e3)
    shift = (max(0.0, SAFE[1] - high) if high > 0 else 0.0) / 1920 or -max(0.0, low - SAFE[3]) / 1920 * (y < 0.85)     # a tall text moves down until it is safe
    return Overlay(start, end, draw, f"text {plain(str(first))[:40]!r}", box, 5)


def _typed(s: str, n: int) -> str:
    out, seen = "", 0
    for m in re.finditer(r"§.|.", s, re.DOTALL):
        if len(m[0]) == 1:
            seen += 1
        if seen > n:
            break
        out += m[0]
    return out


def _wrap_like(full: list[str], typed: str) -> list[str]:
    """The lines of the whole text, filled only as far as it has been typed, so that nothing jumps."""
    n, out = len(re.sub(r"\s", "", plain(typed))), []
    for ln in full:
        keep = ""
        for m in re.finditer(r"§.|.", ln):
            if len(m[0]) == 1 and not m[0].isspace():
                if n <= 0:
                    break
                n -= 1
            keep += m[0]
        out.append(keep or " ")
        if n <= 0:
            out += [" "] * (len(full) - len(out))
            break
    return out


def captions(words: list, *, y: float = 0.70, size: int = 11, colour="#FFFFFF", accent="#FFFF55", most: int = 3) -> list[Overlay]:
    """Subtitles by groups of a few words, with the one that is being said in another colour. words: with .text, .start, .end and .pause_after."""
    groups, cur = [], []
    for w in words:
        if cur and (len(cur) >= most or font.width(" ".join([*(c.text for c in cur), w.text]), bold=True) * size > 850):
            groups.append(cur)
            cur = []
        cur.append(w)
        if w.pause_after > 0:
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    out = []
    for i, g in enumerate(groups):
        end = groups[i + 1][0].start if i + 1 < len(groups) and groups[i + 1][0].start - g[-1].end < 0.45 else g[-1].end + 0.18
        out.append(_caption(g, g[0].start, end, y, size, colour, accent))
    return out


def _caption(g: list, start: float, end: float, y: float, size: int, colour, accent) -> Overlay:
    words = [w.text.upper() for w in g]
    room = 2 * min(540 - SAFE[0], SAFE[2] - 540)                             # centred, so the nearer side of the safe part rules

    def rows_of(widths: list, gap: float, wide: float) -> list[tuple[int, int]]:
        if sum(widths) + gap * (len(widths) - 1) <= wide or len(widths) < 2:
            return [(0, len(widths))]
        half = (len(widths) + 1) // 2
        return [(0, half), (half, len(widths))]

    def layout(at: int) -> tuple[list, int]:
        """(rows, size): the size goes down until the widest row, such as one very long word, fits."""
        widths = [font.width(w, bold=True) for w in words]
        for s in range(at, 0, -1):
            rows = rows_of([w * s for w in widths], s, room)
            wide = max(sum(widths[a:b]) * s + s * (b - a - 1) for a, b in rows)
            if wide + 4 * s <= room:
                break
        return rows, s

    def draw(c: Canvas, t: float, left: float) -> None:
        now = start + t
        spans, best = layout(size)
        px = max(1, round(best * c.k))
        i = max((j for j, w in enumerate(g) if w.start <= now + 0.02), default=0)
        arts = [line_art(w.text.upper(), px, accent if j == i else colour, bold=True, outline="#000000") for j, w in enumerate(g)]
        gap = 1 * px
        rows = [arts[a:b] for a, b in spans]
        k = min(1.0, 0.8 + 0.2 * t / 0.08)
        for r, row in enumerate(rows):
            w = sum(a.shape[1] for a in row) + gap * (len(row) - 1)
            x = c.W / 2 - w * k / 2
            for a in row:
                b = scaled(a, k) if k < 1 else a
                c.paste(b, x, y * c.H - a.shape[0] / 2 + r * 12 * px - (len(rows) - 1) * 6 * px)
                x += (a.shape[1] + gap) * k

    def box(t: float):
        rows, s = layout(size)
        w = max(sum(font.width(x, bold=True) for x in words[a:b]) * s + s * (b - a - 1) for a, b in rows)
        high = 60 + (len(rows) - 1) * 6 * s
        return 540 - w / 2, y * 1920 - high, 540 + w / 2, y * 1920 + high

    return Overlay(start, end, draw, "captions", box, 6)


# ----------------------------------------------------------------------------- the interface of the game
def ui(name: str) -> np.ndarray:
    return assets.image(f"textures/ui/{name}")


def hearts(value: Callable[[float], float], start: float, end: float, *, x: float = 0.5, y: float = 0.78, size: int = 7, most: int = 20, food: float | None = None) -> Overlay:
    """The bar of life: 20 is full, 1 is half a heart. It trembles when little is left."""

    def draw(c: Canvas, t: float, left: float) -> None:
        v, px = value(start + t), size * c.k
        n = most // 2
        w = (n * 8 + 1) * px
        both = food is not None
        x0 = x * c.W - (w if not both else w + 2 * px)
        x0 = x * c.W - w / 2 if not both else x0
        for i in range(n):
            dy = (math.sin(t * 40 + i * 2.1) > 0.3) * px if v <= 4 else 0
            c.paste(scaled(ui("heart_background"), px), x0 + i * 8 * px, y * c.H + dy)
            if v >= 2 * i + 1.5:
                c.paste(scaled(ui("heart"), px), x0 + i * 8 * px, y * c.H + dy)
            elif v >= 2 * i + 0.5:
                c.paste(scaled(ui("heart_half"), px), x0 + i * 8 * px, y * c.H + dy)
            if both:
                xf = x * c.W + 2 * px + (n - 1 - i) * 8 * px
                c.paste(scaled(ui("hunger_background"), px), xf, y * c.H)
                if food >= 2 * i + 1.5:
                    c.paste(scaled(ui("hunger_full"), px), xf, y * c.H)
                elif food >= 2 * i + 0.5:
                    c.paste(scaled(ui("hunger_half"), px), xf, y * c.H)

    w = (most // 2 * 8 + 1) * size * (1 if food is None else 2)
    return Overlay(start, end, draw, "hearts", lambda t: (x * 1080 - w / 2, y * 1920, x * 1080 + w / 2, y * 1920 + 9 * size), 2)


def icon(name: str, side: int) -> np.ndarray:
    """An item, or the front of a block, at `side` pixels."""
    if name in assets.item_paths():
        im = assets.item(name)
    else:
        from minecraftframes.blocks import _faces, split, texture_path

        im = assets.image(texture_path(_faces(split(name)[0])[3]))
        im = im[: im.shape[1]]
    return scaled(im, side / im.shape[1])


def hotbar(items: list, start: float, end: float, *, selected: Callable[[float], int], x: float = 0.5, y: float = 0.84, size: int = 5) -> Overlay:
    """The nine boxes of the hand. items: names, ("name", amount) or None."""

    def draw(c: Canvas, t: float, left: float) -> None:
        px = size * c.k
        x0 = x * c.W - 91 * px
        for i in range(9):
            c.paste(scaled(ui(f"hotbar_{i}"), px), x0 + (1 + i * 20) * px, y * c.H)
            it = items[i] if i < len(items) else None
            if it:
                name, n = it if isinstance(it, tuple) else (it, 1)
                c.paste(icon(name, round(16 * px)), x0 + (3 + i * 20) * px, y * c.H + 3 * px)
                if n > 1:
                    a = line_art(str(n), max(1, round(px)), "#FFFFFF")
                    c.paste(a, x0 + (20 + i * 20) * px - a.shape[1] + 2 * px, y * c.H + 8 * px)
        s = selected(start + t)
        c.paste(scaled(ui("selected_hotbar_slot"), px), x0 + (-1 + s * 20) * px, y * c.H - px)

    return Overlay(start, end, draw, "hotbar", lambda t: (x * 1080 - 91 * size, y * 1920, x * 1080 + 91 * size, y * 1920 + 22 * size), 2)


def _whole(px: float, w: int, room: float) -> int:
    """A whole size with which w dots fit: letters and frames only match on whole pixels."""
    return max(1, min(round(px), int(room / w)))


def _panel(w: int, h: int, fill="#212121", light="#555555", dark="#000000") -> np.ndarray:
    a = np.zeros((h, w, 4), np.uint8)
    a[..., 3] = 255
    a[1:-1, 1:-1, :3] = rgb(light)
    a[2:-2, 2:-2, :3] = rgb(fill)
    a[:, :, :3][a[..., 0] == 0] = rgb(dark)
    a[0, 0, 3] = a[0, -1, 3] = a[-1, 0, 3] = a[-1, -1, 3] = 0
    return a


def toast(title: str, label: str, item: str, start: float, end: float, *, y: float = 0.15, size: int = 5, colour="#FFFF55") -> Overlay:
    """The notice of an advancement, that comes in from the right."""
    tw = max(font.width(plain(title)), font.width(plain(label)))
    w, h = max(160, tw + 38), 32

    def draw(c: Canvas, t: float, left: float) -> None:
        px = _whole(size * c.k, w, c.W * 0.92)
        slide = 1 - min(1.0, t / 0.35, max(0.0, left / 0.35))
        x0 = c.W - (w + 8) * px * (1 - slide**2) - (c.W - (w + 8) * px) / 2 * (1 - slide)
        c.paste(scaled(_panel(w, h), px), x0, y * c.H)
        c.paste(icon(item, round(16 * px)), x0 + 8 * px, y * c.H + 8 * px)
        f = px
        c.paste(line_art(title, f, colour), x0 + 28 * px, y * c.H + 2 * px)
        c.paste(line_art(label, f, "#FFFFFF"), x0 + 28 * px, y * c.H + 13 * px)

    return Overlay(start, end, draw, "toast", lambda t: (540 - min(w * size, 990) / 2, y * 1920, 540 + min(w * size, 990) / 2, y * 1920 + h * size), 7)


def tooltip(name: str, lines: list[str], start: float, end: float, *, x: float = 0.5, y: float = 0.3, size: int = 7, colour="#55FFFF", item: str | None = None) -> Overlay:
    """The purple box that describes an item."""
    ls = [name, *lines]
    w = max(font.width(plain(s)) for s in ls) + 12 + (20 if item else 0)
    h = 10 * len(ls) + 10 + (2 if lines else 0)
    h = max(h, 26) if item else h

    def draw(c: Canvas, t: float, left: float) -> None:
        k, a, _, _ = _pop(t, left, "pop", "fade")
        px = _whole(size * c.k, w, c.W * 0.92)
        art = Canvas(np.zeros((h * px, w * px, 3), np.uint8))
        art.paste(scaled(_panel(w, h, "#100010", "#2A0668", "#100010"), px), 0, 0)
        for i, s in enumerate(ls):
            art.paste(line_art(s, px, colour if i == 0 else "#AAAAAA"), 4 * px, (1 + 10 * i + (2 if i else 0)) * px)
        if item:
            art.paste(icon(item, 16 * px), (w - 21) * px, 5 * px)
        im = np.dstack([art.img, np.full(art.img.shape[:2], 245, np.uint8)])
        im = scaled(im, k) if k != 1 else im
        c.paste(im, x * c.W - im.shape[1] / 2, y * c.H - im.shape[0] / 2, a)

    ww = min(w * size, 994)
    return Overlay(start, end, draw, "tooltip", lambda t: (x * 1080 - ww / 2, y * 1920 - h * size / 2, x * 1080 + ww / 2, y * 1920 + h * size / 2), 4)


def bossbar(name: str, value: Callable[[float], float], start: float, end: float, *, y: float = 0.135, size: int = 5, colour="#EC00B8") -> Overlay:
    """The long bar on top. value: 0..1."""

    def draw(c: Canvas, t: float, left: float) -> None:
        px = size * c.k
        w = 182
        x0 = c.W / 2 - w * px / 2
        a = line_art(name, max(1, round(px * 1.2)), "#FFFFFF")
        c.paste(a, c.W / 2 - a.shape[1] / 2, y * c.H - a.shape[0])
        c.rect(x0, y * c.H, w * px, 5 * px, (rgb(colour) * 0.25))
        v = max(0.0, min(1.0, value(start + t)))
        c.rect(x0, y * c.H, w * px * v, 5 * px, colour)
        c.rect(x0, y * c.H, w * px * v, 1.4 * px, np.minimum(rgb(colour) * 1.2 + 30, 255))
        for i in range(1, 10):
            c.rect(x0 + w * px * i / 10, y * c.H, px * 0.8, 5 * px, "#000000", 0.35)

    return Overlay(start, end, draw, "bossbar", lambda t: (540 - 91 * size, y * 1920 - 80, 540 + 91 * size, y * 1920 + 5 * size), 3)


def chat(lines: list[tuple[float, str]], start: float, end: float, *, y: float = 0.72, size: int = 6, width: float = 0.86, keep: int = 5) -> Overlay:
    """Messages of the chat, each one from its second. "<Steve> hola" or with colours."""

    def draw(c: Canvas, t: float, left: float) -> None:
        px = max(1, round(size * c.k))
        rows: list[str] = []
        for at, s in lines:
            if at <= start + t:
                rows += _wrap_coded(s, int(width * c.W / px) - 6, False)
        rows = rows[-keep:]
        h = 10 * px
        for i, s in enumerate(rows):
            yy = y * c.H - (len(rows) - i) * h
            c.rect(0.05 * c.W, yy, width * c.W, h, "#000000", 0.5)
            c.paste(line_art(s, px, "#FFFFFF"), 0.05 * c.W + px, yy - 2.6 * px)

    return Overlay(start, end, draw, "chat", lambda t: (54, y * 1920 - 10 * size * keep, 54 + width * 1080, y * 1920), 3)


def image(art: np.ndarray, start: float, end: float, *, x: float = 0.5, y: float = 0.35, width: float = 0.6, enter: str = "pop", pixelated: bool = False, border: bool = True) -> Overlay:
    """A real picture (a screenshot, a cover, a logo). It never stretches."""
    from PIL import Image

    cache: dict = {}

    def draw(c: Canvas, t: float, left: float) -> None:
        k, a, dx, dy = _pop(t, left, enter, "fade")
        w = max(2, round(width * c.W * k))
        if w not in cache:
            h = max(2, round(w * art.shape[0] / art.shape[1]))
            cache.clear()
            cache[w] = np.array(Image.fromarray(art).resize((w, h), Image.NEAREST if pixelated else Image.LANCZOS))
        im = cache[w]
        x0, y0 = (x + dx) * c.W - im.shape[1] / 2, (y + dy) * c.H - im.shape[0] / 2
        if border:
            b = 6 * c.k
            c.rect(x0 - 2 * b, y0 - 2 * b, im.shape[1] + 4 * b, im.shape[0] + 4 * b, "#000000", a)
            c.rect(x0 - b, y0 - b, im.shape[1] + 2 * b, im.shape[0] + 2 * b, "#FFFFFF", a)
        c.paste(im, x0, y0, a)

    h = width * 1080 * art.shape[0] / art.shape[1]
    return Overlay(start, end, draw, "image", lambda t: (x * 1080 - width * 540, y * 1920 - h / 2, x * 1080 + width * 540, y * 1920 + h / 2), 1)


def crosshair(start: float, end: float, *, size: int = 6) -> Overlay:
    def draw(c: Canvas, t: float, left: float) -> None:
        p = size * c.k
        x0, y0, x1, y1 = (round(v) for v in (c.W / 2 - 4.5 * p, c.H / 2 - 4.5 * p, c.W / 2 + 4.5 * p, c.H / 2 + 4.5 * p))
        for a, b, d, e in ((x0, c.H / 2 - p / 2, x1, c.H / 2 + p / 2), (c.W / 2 - p / 2, y0, c.W / 2 + p / 2, c.H / 2 - p / 2), (c.W / 2 - p / 2, c.H / 2 + p / 2, c.W / 2 + p / 2, y1)):
            r = c.img[round(b) : round(e), round(a) : round(d)]
            r[:] = 255 - r

    return Overlay(start, end, draw, "crosshair", None, 1)
