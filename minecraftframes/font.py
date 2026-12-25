"""A pixel font in the manner of the game's, drawn for this project: the assets do not bring the letters. Spanish, English, Portuguese, French, German and Italian.

A pixel of the font is `scale` pixels of the video. `render` draws a line; `wrap` cuts a text to a width.
"""

from __future__ import annotations

import unicodedata
from functools import lru_cache

import numpy as np

# seven rows from the top of the capitals to the base line, then up to two below it; "1" is ink
_RAW = """
A 01110/10001/11111/10001/10001/10001/10001
B 11110/10001/11110/10001/10001/10001/11110
C 01110/10001/10000/10000/10000/10001/01110
D 11110/10001/10001/10001/10001/10001/11110
E 11111/10000/11100/10000/10000/10000/11111
F 11111/10000/11100/10000/10000/10000/10000
G 01111/10000/10011/10001/10001/10001/01110
H 10001/10001/11111/10001/10001/10001/10001
I 111/010/010/010/010/010/111
J 00001/00001/00001/00001/00001/10001/01110
K 10001/10010/11100/10010/10001/10001/10001
L 10000/10000/10000/10000/10000/10000/11111
M 10001/11011/10101/10001/10001/10001/10001
N 10001/11001/10101/10011/10001/10001/10001
O 01110/10001/10001/10001/10001/10001/01110
P 11110/10001/11110/10000/10000/10000/10000
Q 01110/10001/10001/10001/10001/10010/01101
R 11110/10001/11110/10001/10001/10001/10001
S 01111/10000/01110/00001/00001/10001/01110
T 11111/00100/00100/00100/00100/00100/00100
U 10001/10001/10001/10001/10001/10001/01110
V 10001/10001/10001/10001/01010/01010/00100
W 10001/10001/10001/10001/10101/11011/10001
X 10001/01010/00100/01010/10001/10001/10001
Y 10001/01010/00100/00100/00100/00100/00100
Z 11111/00001/00010/00100/01000/10000/11111
a 0/0/01110/00001/01111/10001/01111
b 10000/10000/10110/11001/10001/10001/11110
c 0/0/01110/10001/10000/10001/01110
d 00001/00001/01101/10011/10001/10001/01111
e 0/0/01110/10001/11111/10000/01111
f 0011/0100/1111/0100/0100/0100/0100
g 0/0/01111/10001/10001/01111/00001/11110
h 10000/10000/10110/11001/10001/10001/10001
i 1/0/1/1/1/1/1
j 00001/0/00001/00001/00001/00001/10001/01110
k 1000/1000/1001/1010/1100/1010/1001
l 10/10/10/10/10/10/01
m 0/0/11010/10101/10101/10001/10001
n 0/0/11110/10001/10001/10001/10001
o 0/0/01110/10001/10001/10001/01110
p 0/0/10110/11001/10001/11110/10000/10000
q 0/0/01101/10011/10001/01111/00001/00001
r 0/0/10110/11001/10000/10000/10000
s 0/0/01111/10000/01110/00001/11110
t 010/010/111/010/010/010/001
u 0/0/10001/10001/10001/10001/01111
v 0/0/10001/10001/10001/01010/00100
w 0/0/10001/10001/10101/10101/01111
x 0/0/10001/01010/00100/01010/10001
y 0/0/10001/10001/10001/01111/00001/11110
z 0/0/11111/00010/00100/01000/11111
0 01110/10001/10011/10101/11001/10001/01110
1 00100/01100/00100/00100/00100/00100/11111
2 01110/10001/00001/00110/01000/10001/11111
3 01110/10001/00001/00110/00001/10001/01110
4 00011/00101/01001/10001/11111/00001/00001
5 11111/10000/11110/00001/00001/10001/01110
6 00110/01000/10000/11110/10001/10001/01110
7 11111/10001/00001/00010/00100/00100/00100
8 01110/10001/10001/01110/10001/10001/01110
9 01110/10001/10001/01111/00001/00010/01100
. 0/0/0/0/0/1/1
, 0/0/0/0/0/1/1/1
: 0/1/1/0/0/1/1
; 0/1/1/0/0/1/1/1
! 1/1/1/1/1/0/1
? 01110/10001/00001/00010/00100/0/00100
¡ 1/0/1/1/1/1/1
¿ 00100/0/00100/01000/10000/10001/01110
' 1/1/0/0/0/0/0
" 101/101/0/0/0/0/0
( 001/010/100/100/100/010/001
) 100/010/001/001/001/010/100
[ 111/100/100/100/100/100/111
] 111/001/001/001/001/001/111
{ 001/010/010/100/010/010/001
} 100/010/010/001/010/010/100
< 0001/0010/0100/1000/0100/0010/0001
> 1000/0100/0010/0001/0010/0100/1000
+ 0/00100/00100/11111/00100/00100/0
- 0/0/0/11111/0/0/0
= 0/0/11111/0/0/11111/0
_ 0/0/0/0/0/0/0/11111
/ 00001/00010/00010/00100/01000/01000/10000
\\ 10000/01000/01000/00100/00010/00010/00001
| 1/1/1/1/1/1/1
* 0/101/010/101/0/0/0
# 01010/01010/11111/01010/11111/01010/01010
$ 00100/01111/10000/01110/00001/11110/00100
% 10001/10010/00010/00100/01000/01001/10001
& 00100/01010/00100/01101/10110/10010/01101
@ 011110/100001/101101/101101/101111/100000/011110
^ 00100/01010/10001/0/0/0/0
~ 0/0/011001/100110/0/0/0
° 010/101/010/0/0/0/0
€ 00111/01000/11110/01000/11110/01000/00111
£ 00110/01001/01000/11100/01000/01000/11111
ß 01100/10010/10010/10100/10010/10010/10100
æ 0/0/01110100/00001010/01111110/10010000/01111110
× 0/0/10001/01010/00100/01010/10001
÷ 0/00100/0/11111/0/00100/0
• 0/0/11/11/0/0/0
· 0/0/0/1/0/0/0
« 0/0/00101/01010/10100/01010/00101
» 0/0/10100/01010/00101/01010/10100
→ 0/00100/00010/11111/00010/00100/0
← 0/00100/01000/11111/01000/00100/0
↑ 00100/01110/10101/00100/00100/00100/00100
↓ 00100/00100/00100/00100/10101/01110/00100
♥ 0/01010/11111/11111/01110/00100/0
★ 00100/00100/11111/01110/01110/11011/10001
✓ 0/00001/00001/00010/10100/01000/0
♪ 00100/00110/00101/00100/01100/11100/01000
… 0/0/0/0/0/10101/10101
"""
_MARKS = {"\u0301": ("001", "010"), "\u0300": ("100", "010"), "\u0302": ("010", "101"), "\u0308": ("101", "000"), "\u0303": ("0101", "1010"), "\u030a": ("010", "010")}
ABOVE, BODY, BELOW = 3, 7, 2
LINE = ABOVE + BODY + BELOW
_SAME = {"“": '"', "”": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "\u00a0": " ", "º": "°"}


@lru_cache(maxsize=1)
def _table() -> dict[str, list[str]]:
    out = {}
    for line in _RAW.strip().split("\n"):
        ch, rows = line.split(" ", 1)
        out["\\" if ch == "\\\\" else ch] = rows.split("/")
    return out


@lru_cache(maxsize=2048)
def glyph(ch: str) -> np.ndarray:
    """The ink of a letter: (LINE, width) of booleans."""
    ch = _SAME.get(ch, ch)
    if ch == " ":
        return np.zeros((LINE, 3), bool)
    base, *marks = unicodedata.normalize("NFD", ch)
    rows = _table().get(ch) or _table().get(base)
    if rows is None:
        rows, marks = ["11111", "10001", "10001", "10001", "10001", "10001", "11111"], []
    if ch in _table():
        marks = []
    w = max(len(r) for r in rows)
    if base == "i" and marks:
        rows, w = ["0", "0", "01", "01", "01", "01", "01"], 3
    out = np.zeros((LINE, w), bool)
    for y, r in enumerate(rows):
        for x, c in enumerate(r.ljust(w, "0")):
            out[ABOVE + y, x] = c == "1"
    for m in marks:
        if m == "\u0327":
            out[ABOVE + BODY, w // 2] = out[ABOVE + BODY + 1, max(w // 2 - 1, 0)] = True
            continue
        art = _MARKS.get(m)
        if art:
            top = ABOVE - 3 if base.isupper() else ABOVE - 1
            x0 = max(0, (w - len(art[0]) + 1) // 2)
            for y, r in enumerate(art):
                for x, c in enumerate(r):
                    if c == "1" and x0 + x < w:
                        out[top + y, x0 + x] = True
    return out


def known(text: str) -> str:
    """The letters of a text that this font does not have."""
    t = _table()
    return "".join(sorted({c for c in text if not c.isspace() and _SAME.get(c, c) not in t and unicodedata.normalize("NFD", _SAME.get(c, c))[0] not in t}))


# the bold letters whose gaps of one pixel would close when thickened: drawn apart, already bold
_HEAVY = {
    "M": "11000011/11100111/11111111/11011011/11000011/11000011/11000011",
    "N": "1100011/1110011/1111011/1101111/1100111/1100011/1100011",
    "W": "11000011/11000011/11000011/11000011/11011011/11111111/01100110",
    "m": "0/0/11101110/11111111/11011011/11011011/11000011",
    "w": "0/0/11000011/11000011/11011011/11111111/01100110",
}


@lru_cache(maxsize=2048)
def heavy(ch: str) -> np.ndarray:
    """The ink of a bold letter."""
    g = glyph(ch)
    out = np.zeros((LINE, g.shape[1] + 1), bool)
    out[:, : g.shape[1]] |= g
    out[:, 1:] |= g
    base = unicodedata.normalize("NFD", _SAME.get(ch, ch))[0] if ch != " " else ch
    if base not in _HEAVY:
        return out
    rows = _HEAVY[base].split("/")
    w = max(len(r) for r in rows)
    art = np.zeros((LINE, w), bool)
    shift = (w - out.shape[1]) // 2
    art[:ABOVE, shift : shift + out.shape[1]] = out[:ABOVE]                    # its accent or tilde
    for y, r in enumerate(rows):
        for x, c in enumerate(r.ljust(w, "0")):
            art[ABOVE + y, x] = c == "1"
    return art


def width(text: str, *, bold: bool = False) -> int:
    """Pixels of the font."""
    draw = heavy if bold else glyph
    return sum(draw(c).shape[1] + 1 for c in text) - 1 if text else 0


def ink(text: str, *, bold: bool = False) -> np.ndarray:
    """(LINE, width) of booleans for a line."""
    out = np.zeros((LINE, max(1, width(text, bold=bold) + 1)), bool)
    x = 0
    for c in text:
        g = heavy(c) if bold else glyph(c)
        out[:, x : x + g.shape[1]] |= g
        x += g.shape[1] + 1
    return out


def wrap(text: str, limit: int, *, bold: bool = False) -> list[str]:
    """Lines of at most `limit` pixels of the font, cut between words and as even as they can be."""
    out = []
    for para in text.split("\n"):
        words, lines = para.split(), []
        if not words:
            out.append("")
            continue

        def cut(room: int, words=words) -> list[str]:
            got, cur = [], words[0]
            for w in words[1:]:
                if width(f"{cur} {w}", bold=bold) <= room:
                    cur += f" {w}"
                else:
                    got.append(cur)
                    cur = w
            return [*got, cur]

        lines = cut(limit)
        room = limit
        while len(lines) > 1 and room > limit * 0.5:                           # the narrowest box with the same number of lines
            tighter = cut(room - 4)
            if len(tighter) > len(lines) or max(width(x, bold=bold) for x in tighter) > limit:
                break
            lines, room = tighter, room - 4
        out += lines
    return out
