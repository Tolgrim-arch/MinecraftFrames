"""Graphics for news and technology: headline, comparison, timeline, figure, bar chart and source.

Their design is our own: a dark slate card with cut corners and a stripe of colour. Every card picks the biggest letters with which it fits between the title and the subtitles, and says
what to shorten when it cannot. Positions and sizes are thought for 1080x1920.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from minecraftframes import font
from minecraftframes.overlay import ENTRANCES, FREE, Canvas, Overlay, _pop, _wrap_coded, keep, line_art, plain, rgb, scaled, slide

INK, DIM, SLATE, EDGE, TRACK = "#FFFFFF", "#AEB9CC", "#161C2B", "#05070D", "#2C354A"
DOTS = (7, 6, 5, 4)                                  # sizes of a dot of the font, from the biggest to the smallest that a phone still reads
TALL = 880                                           # the tallest card: from under the top of the phone to over the subtitles
REVEAL = 0.28


# ----------------------------------------------------------------------------- pieces
def _over(dst: np.ndarray, src: np.ndarray, x: float, y: float, alpha: float = 1.0) -> None:
    """RGBA over RGBA."""
    x, y = round(x), round(y)
    h, w = src.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, dst.shape[1]), min(y + h, dst.shape[0])
    if x0 >= x1 or y0 >= y1 or alpha <= 0:
        return
    s = src[y0 - y : y1 - y, x0 - x : x1 - x].astype(np.float32)
    d = dst[y0:y1, x0:x1].astype(np.float32)
    sa = s[..., 3:] * (min(alpha, 1.0) / 255)
    da = d[..., 3:] / 255
    out = sa + da * (1 - sa)
    colour = (s[..., :3] * sa + d[..., :3] * da * (1 - sa)) / np.maximum(out, 1e-6)
    dst[y0:y1, x0:x1] = (np.dstack([colour, out * 255]) + 0.5).astype(np.uint8)


def _block(w: float, h: float, colour, cut: int = 0) -> np.ndarray:
    """A rectangle with its corners cut in two steps of `cut` pixels, like a pixel drawing."""
    a = np.zeros((max(1, round(h)), max(1, round(w)), 4), np.uint8)
    a[...] = (*rgb(colour), 255)
    for i, n in enumerate((cut * 2, cut) if cut else ()):
        rows = slice(i * cut, (i + 1) * cut)
        for r in (a[rows], a[::-1][rows]):
            r[:, :n, 3] = 0
            r[:, r.shape[1] - n :, 3] = 0
    return a


def _card(w: int, h: int, px: int, accent) -> np.ndarray:
    a = _block(w, h, EDGE, px)
    _over(a, _block(w - 2 * px, h - 2 * px, SLATE, px), px, px)
    _over(a, _block(w - 6 * px, 2 * px, accent), 3 * px, px)
    return a


def _text(s: str, px: int, colour=INK) -> np.ndarray:
    return line_art(s, px, colour, shadow=False)


def _width(s: str, px: int) -> int:
    return (font.width(plain(s)) + 4) * px


def _lines(s: str, px: int, room: float, *, most: int = 3) -> list[str] | None:
    """The lines of a text that must fit in `room` pixels, or None when it does not."""
    got = _wrap_coded(s, int(room / px) - 4, False)
    return got if len(got) <= most and all(_width(x, px) <= room for x in got) else None


STEP = font.LINE                                      # dots from one line of text to the next
MARGIN = 2                                            # empty dots that line_art leaves around the letters


def _paragraph(dst: np.ndarray, lines: list[str], px: int, x: float, y: float, w: float, colour=INK, *, align="left", alpha=1.0) -> None:
    for i, s in enumerate(lines):
        art = _text(s, px, colour)
        dx = -MARGIN * px if align == "left" else (w - art.shape[1]) / 2 if align == "center" else w - art.shape[1] + MARGIN * px
        _over(dst, art, x + dx, y + (i * STEP - MARGIN) * px, alpha)


def _ease(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) ** 3


def number(value: float, decimals: int = 0, *, group: bool = True) -> str:
    """As it is written in Spanish: 2009, 1.234.567,5"""
    s = f"{value:,.{decimals}f}" if group and abs(value) >= 10000 else f"{value:.{decimals}f}"   # in Spanish, four figures are not split
    return s.translate(str.maketrans(",.", ".,"))


def _decimals(value: float) -> int:
    return next(d for d in (0, 1, 2) if d == 2 or abs(value - round(value, d)) < 1e-9)


def moments(n: int, times: Sequence[float] | None, every: float, first: float = 0.35) -> list[float]:
    """When each row of a graphic appears, in seconds since the graphic does."""
    if times is None:
        return [first + i * every for i in range(n)]
    if len(times) != n:
        raise ValueError(f"times has {len(times)} moments and there are {n} rows: give one for each")
    return [float(t) for t in times]


def _cannot(what: str, advice: str) -> ValueError:
    return ValueError(f"the {what} does not fit even with the smallest letters that a phone reads: {advice}")


# ----------------------------------------------------------------------------- the card
@dataclass
class _Plan:
    w: int
    h: int
    paint: object                                     # paint(card, seconds since it appeared): what is on the card


def _overlay(plan: _Plan, name: str, start: float, end: float, *, x: float, y: float, enter: str, px: int, accent, rows: list[float]) -> Overlay:
    if enter not in ENTRANCES or enter == "type":
        raise ValueError(f"no entrance {enter!r}: use {', '.join(e for e in ENTRANCES if e != 'type')}")
    base = _card(plan.w, plan.h, px, accent)
    cy = keep(y * 1920, plan.h / 2, plan.h / 2)                                # between the top bar and the description
    cx = slide(x * 1080, plan.w, cy + plan.h / 2)                             # and aside from the buttons

    def draw(c: Canvas, t: float, left: float) -> None:
        k, a, dx, dy = _pop(t, left, enter, "fade")
        art = base.copy()
        plan.paint(art, t)
        k *= c.k
        if k != 1:
            art = scaled(art, k)
        c.paste(art, cx * c.k + dx * c.W - art.shape[1] / 2, cy * c.k + dy * c.H - art.shape[0] / 2, a)

    o = Overlay(start, end, draw, name, lambda t: (cx - plan.w / 2, cy - plan.h / 2, cx + plan.w / 2, cy + plan.h / 2), 4)
    o.solid, o.rows = True, [start + r for r in rows]
    return o


def _room(width: float) -> int:
    if not 0.3 <= width <= 0.9:
        raise ValueError(f"width is a share of the screen from 0.3 to 0.9, not {width}")
    return min(round(width * 1080), FREE)                                      # never wider than what the apps leave free


# ----------------------------------------------------------------------------- headline
def headline(title: str, start: float, end: float, *, kicker: str = "NOTICIA", source: str | None = None, x: float = 0.5, y: float = 0.36, width: float = 0.71, accent="#FF5A4E",
             enter: str = "drop") -> Overlay:
    W = _room(width)
    for px, big in ((px, big) for big in (11, 10, 9, 8, 7, 6, 5) for px in (6, 5, 4)):
        if big <= px:
            continue
        room = W - 12 * px
        head = _lines(title, big, room, most=5)
        foot = _lines(source, px, room, most=2) if source else []
        if head is None or foot is None or (kicker and _width(kicker, px) + 4 * px > room):
            continue
        top = 8 * px + (18 * px if kicker else 0)
        h = top + len(head) * STEP * big + (len(foot) * STEP * px + 5 * px if foot else 0) + 6 * px
        if h <= TALL:
            break
    else:
        raise _cannot(f"headline {plain(title)[:30]!r}", "shorten the title to about 12 words, or the source to a name and a date")

    def paint(art: np.ndarray, t: float) -> None:
        if kicker:
            tag = _width(kicker, px)
            _over(art, _block(tag + 2 * px, 16 * px, accent, px), 6 * px, 6 * px)
            _over(art, _text(kicker, px, INK), 7 * px, 8 * px)
        _paragraph(art, head, big, 6 * px, top, room)
        if foot:
            yy = top + len(head) * STEP * big + 3 * px
            _over(art, _block(room * _ease((t - 0.2) / 0.4) or 1, px, TRACK), 6 * px, yy - 2 * px)
            _paragraph(art, foot, px, 6 * px, yy, room, DIM)

    return _overlay(_Plan(W, h, paint), f"headline {plain(title)[:30]!r}", start, end, x=x, y=y, enter=enter, px=px, accent=accent, rows=[])


# ----------------------------------------------------------------------------- comparison
def versus(left: str, right: str, rows: Sequence[tuple], start: float, end: float, *, title: str | None = None, times: Sequence[float] | None = None, every: float = 0.6, x: float = 0.5,
           y: float = 0.40, width: float = 0.71, colours: tuple[str, str] = ("#3FA9F5", "#FFB03A"), enter: str = "pop") -> Overlay:
    """rows: (what, left value, right value) and, to mark who wins, a fourth "left" or "right". Numbers are written in Spanish."""
    W = _room(width)
    data = []
    for r in rows:
        if len(r) not in (3, 4) or (len(r) == 4 and r[3] not in ("left", "right", None)):
            raise ValueError(f'a row of versus is (what, left, right) or (what, left, right, "left" or "right"), not {r!r}')
        a, b = (number(v, _decimals(v)) if isinstance(v, (int, float)) else str(v) for v in r[1:3])
        data.append((str(r[0]), a, b, r[3] if len(r) == 4 else None))
    if not data:
        raise ValueError("versus needs at least one row")
    when = moments(len(data), times, every)

    worst = ""
    for px, big in ((px, px + more) for px in DOTS for more in (2, 1, 0)):
        room = W - 12 * px
        half = (room - 4 * px) // 2
        head = _lines(title, px, room, most=2) if title else []
        names = [_lines(n, px, half - 2 * px, most=2) for n in (left, right)]
        body = [(_lines(k, px, room, most=2), _lines(a, big, half, most=2), _lines(b, big, half, most=2), win) for k, a, b, win in data]
        if head is None or None in names or any(None in r[:3] for r in body):
            cells = [(title, head), (left, names[0]), (right, names[1]), *((t, ln) for r, got in zip(data, body, strict=True) for t, ln in zip(r[:3], got[:3], strict=True))]
            worst = next(t for t, got in cells if got is None)
            continue
        heights = [(len(k) * STEP + 2) * px + max(len(a), len(b)) * STEP * big + 4 * px for k, a, b, _ in body]
        banner = (max(len(n) for n in names) * STEP + 4) * px
        top = 8 * px + (len(head) * STEP * px + 4 * px if head else 0)
        h = top + banner + 4 * px + sum(heights) + 4 * px
        if h <= TALL:
            break
    else:
        why = f"shorten {plain(worst)!r}" if worst else f"it has {len(data)} rows: keep 4 or fewer"
        raise _cannot("comparison", f"{why} (values of one or two short words)")

    def paint(art: np.ndarray, t: float) -> None:
        if head:
            _paragraph(art, head, px, 6 * px, 8 * px, room, align="center")
        xs = (6 * px, 6 * px + half + 4 * px)
        for side in (0, 1):
            _over(art, _block(half, banner, colours[side], px), xs[side], top)
            _paragraph(art, names[side], px, xs[side], top + (banner - len(names[side]) * STEP * px) / 2, half, align="center")
        yy = top + banner + 4 * px
        for i, ((what, a, b, win), tall) in enumerate(zip(body, heights, strict=True)):
            u = _ease((t - when[i]) / REVEAL)
            if u > 0:
                shift = (1 - u) * 6 * px
                _over(art, _block(room, px, TRACK), 6 * px, yy, u)
                _paragraph(art, what, px, 6 * px, yy + 2 * px + shift, room, DIM, align="center", alpha=u)
                vy = yy + (len(what) * STEP + 3) * px + shift
                for side, value in enumerate((a, b)):
                    won = win == ("left", "right")[side]
                    if won:
                        _over(art, _block(half, tall - (len(what) * STEP + 4) * px, colours[side], px), xs[side], vy - px, u * 0.3)
                    _paragraph(art, value, big, xs[side], vy + px, half, colours[side] if won else INK, align="center", alpha=u * (1.0 if win is None or won else 0.55))
            yy += tall

    return _overlay(_Plan(W, h, paint), f"comparison {plain(left)} / {plain(right)}"[:40], start, end, x=x, y=y, enter=enter, px=px, accent="#FFFFFF", rows=when)


# ----------------------------------------------------------------------------- timeline
def timeline(events: Sequence[tuple[str, str]], start: float, end: float, *, title: str | None = None, times: Sequence[float] | None = None, every: float = 0.9, x: float = 0.5,
             y: float = 0.40, width: float = 0.71, accent="#4ADE80", enter: str = "fade") -> Overlay:
    """events: (when, what happened), from the oldest. The one that has just appeared is lit."""
    W = _room(width)
    data = [(str(a), str(b)) for a, b in events]
    if not data:
        raise ValueError("timeline needs at least one event")
    when = moments(len(data), times, every)

    for px in DOTS:
        left = 18 * px
        room = W - left - 6 * px
        head = _lines(title, px, W - 12 * px, most=2) if title else []
        body = [(_lines(a, px + 1, room, most=1), _lines(b, px, room, most=3)) for a, b in data]
        if head is None or any(a is None or b is None for a, b in body):
            continue
        heights = [(STEP + 1) * (px + 1) + len(b) * STEP * px + 6 * px for _, b in body]
        top = 8 * px + (len(head) * STEP * px + 6 * px if head else 0)
        h = top + sum(heights) + 2 * px
        if h <= TALL:
            break
    else:
        raise _cannot("timeline", f"it has {len(data)} events: keep 4 or 5 of one short line, or split them into two scenes")

    def paint(art: np.ndarray, t: float) -> None:
        if head:
            _paragraph(art, head, px, 6 * px, 8 * px, W - 12 * px, align="center")
        now = max((i for i, w in enumerate(when) if w <= t), default=-1)
        yy = top
        for i, ((date, what), tall) in enumerate(zip(body, heights, strict=True)):
            u = _ease((t - when[i]) / REVEAL)
            dot = yy + 4 * (px + 1)
            if u > 0:
                if i:                                  # the line grows from the event before
                    above = heights[i - 1]
                    _over(art, _block(2 * px, max(1, above * u - 6 * px), TRACK), 9 * px, dot - above + 3 * px)
                side = (6 if i == now else 4) * px
                _over(art, _block(side, side, accent if i == now else DIM, px), 10 * px - side / 2, dot - side / 2, u)
                dx = (1 - u) * 8 * px
                _paragraph(art, date, px + 1, left + dx, yy, room, accent, alpha=u)
                _paragraph(art, what, px, left + dx, yy + (STEP + 1) * (px + 1), room, INK if i == now else DIM, alpha=u)
            yy += tall

    return _overlay(_Plan(W, h, paint), f"timeline {plain(data[0][0])}-{plain(data[-1][0])}", start, end, x=x, y=y, enter=enter, px=px, accent=accent, rows=when)


# ----------------------------------------------------------------------------- one figure
def stat(value: float, label: str, start: float, end: float, *, prefix: str = "", suffix: str = "", decimals: int | None = None, since: float = 0.0, count: float = 1.0,
         group: bool = True, x: float = 0.5, y: float = 0.36, width: float = 0.71, accent="#FFD84A", enter: str = "pop") -> Overlay:
    """One big figure that counts from `since` to `value` in `count` seconds. group=False for a year."""
    W = _room(width)
    d = _decimals(value) if decimals is None else decimals
    final, first = (f"{prefix}{number(v, d, group=group)}{suffix}" for v in (value, since))
    for px in DOTS:
        room = W - 12 * px
        big = next((s for s in range(30, px + 2, -1) if max(_width(final, s), _width(first, s)) <= room), None)
        foot = _lines(label, px, room, most=3)
        if big and foot is not None:
            h = 8 * px + STEP * big + len(foot) * STEP * px + 7 * px
            if h <= TALL:
                break
    else:
        raise _cannot(f"figure {final!r}", 'write the big number shorter (3,2 with suffix=" M") or cut the label')

    def paint(art: np.ndarray, t: float) -> None:
        v = since + (value - since) * _ease(t / count if count > 0 else 1.0)
        shown = f"{prefix}{number(v, d, group=group)}{suffix}"
        _paragraph(art, [shown], big, 6 * px, 8 * px, room, accent, align="center")
        _paragraph(art, foot, px, 6 * px, 8 * px + STEP * big + 2 * px, room, align="center")

    return _overlay(_Plan(W, h, paint), f"figure {final!r}", start, end, x=x, y=y, enter=enter, px=px, accent=accent, rows=[])


# ----------------------------------------------------------------------------- bars
def bars(data: Sequence[tuple[str, float]], start: float, end: float, *, title: str | None = None, unit: str = "", highlight: int | str | None = None, times: Sequence[float] | None = None,
         every: float = 0.4, decimals: int | None = None, x: float = 0.5, y: float = 0.40, width: float = 0.71, accent="#3FA9F5", mark="#FFD84A", enter: str = "fade") -> Overlay:
    """data: (name, value). Every bar starts at zero, so that their lengths can be compared. highlight: the name or number of the one of another colour."""
    W = _room(width)
    items = [(str(a), float(b)) for a, b in data]
    if not items or any(not math.isfinite(v) or v < 0 for _, v in items):
        raise ValueError("bars needs (name, value) pairs with values of zero or more")
    names = [a for a, _ in items]
    if isinstance(highlight, str) and highlight not in names:
        raise ValueError(f"highlight={highlight!r} is none of the bars: {', '.join(names)}")
    chosen = names.index(highlight) if isinstance(highlight, str) else highlight
    d = max(_decimals(v) for _, v in items) if decimals is None else decimals
    top_value = max(v for _, v in items) or 1.0
    when = moments(len(items), times, every)

    for px in DOTS:
        room = W - 12 * px
        head = _lines(title, px, room, most=2) if title else []
        figures = max(_width(number(v, d) + unit, px) for _, v in items)
        labels = [_lines(a, px, room, most=2) for a in names]
        if head is None or None in labels or figures > room * 0.5:
            continue
        heights = [len(a) * STEP * px + 15 * px for a in labels]
        top = 8 * px + (len(head) * STEP * px + 5 * px if head else 0)
        h = top + sum(heights) + 3 * px
        if h <= TALL:
            break
    else:
        raise _cannot("bar chart", f"it has {len(items)} bars: keep 6 or fewer, with short names")
    track = room - figures - 2 * px

    def paint(art: np.ndarray, t: float) -> None:
        if head:
            _paragraph(art, head, px, 6 * px, 8 * px, room, align="center")
        yy = top
        for i, ((_, v), name, tall) in enumerate(zip(items, labels, heights, strict=True)):
            u = _ease((t - when[i]) / 0.5)
            colour = mark if i == chosen else accent
            if t >= when[i]:
                _paragraph(art, name, px, 6 * px, yy, room, INK if chosen in (None, i) else DIM, alpha=_ease((t - when[i]) / REVEAL))
                by = yy + len(name) * STEP * px + px
                _over(art, _block(track, 9 * px, TRACK, px), 6 * px, by)
                length = track * v / top_value * u
                if length >= 1:
                    _over(art, _block(length, 9 * px, colour, px if length > 6 * px else 0), 6 * px, by)
                _paragraph(art, [number(v * u, d) + unit], px, 6 * px + track + 2 * px, by - px, figures, colour, align="right")
            yy += tall

    return _overlay(_Plan(W, h, paint), f"bars {plain(names[0])!r}", start, end, x=x, y=y, enter=enter, px=px, accent=accent, rows=when)


# ----------------------------------------------------------------------------- source
def source(text: str, start: float, end: float, *, label: str = "Fuente", x: float = 0.5, y: float = 0.75, width: float = 0.71, accent="#AEB9CC", enter: str = "fade") -> Overlay:
    """A small tag under everything that says where a fact comes from."""
    W = _room(width)
    s = f"{label}: {text}" if label else text
    px = next((p for p in (4, 3) if _lines(s, p, W - 8 * p, most=2)), None)
    if px is None:
        raise _cannot(f"source {plain(s)[:30]!r}", "name the medium and the date; the full link goes in the docstring of video.py")
    lines = _lines(s, px, W - 8 * px, most=2)
    w = max(_width(line, px) for line in lines) + 8 * px
    h = len(lines) * STEP * px + 4 * px

    def paint(art: np.ndarray, t: float) -> None:
        _paragraph(art, lines, px, 4 * px, 2 * px, w - 8 * px, INK, align="center")

    o = _overlay(_Plan(w, h, paint), f"source {plain(text)[:30]!r}", start, end, x=x, y=y, enter=enter, px=max(1, px // 2), accent=accent, rows=[])
    return o
