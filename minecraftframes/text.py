"""Script text utilities: tokenizing, normalizing and Spanish/English syllable estimates."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_WORD = re.compile(r"[\wÀ-ÿ'’]+(?:[-/][\wÀ-ÿ]+)*", re.UNICODE)
_DIRECTION = re.compile(r"\[[^\]]*\]")  # stage directions such as [pausa breve]
_VOWELS = "aeiouáéíóúüy"
_STRONG = "aeoáéíóú"


@dataclass
class ScriptWord:
    text: str           # as written in the script (keeps accents/case)
    norm: str           # normalized for matching
    index: int
    sentence: int
    pause_after: float  # 0 none, 0.5 comma, 1 sentence end, 1.5 explicit [pausa]
    question: bool = False
    exclaim: bool = False


def normalize(word: str) -> str:
    w = unicodedata.normalize("NFKD", word.lower())
    w = "".join(c for c in w if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", w)


def syllables(word: str) -> int:
    """Approximate syllable count (tuned for Spanish; fine for English brand words)."""
    w = word.lower()
    if any(c.isdigit() for c in w):
        return max(1, 2 * sum(c.isdigit() for c in w))
    if w.isupper() and len(w) <= 4 and len(word) > 1 and word.isupper():  # acronyms: AI, PNG, GIF
        return len(w)
    n, prev_v, prev_c = 0, False, ""
    for c in w:
        v = c in _VOWELS
        if v and not prev_v or v and prev_v and c in _STRONG and prev_c in _STRONG:
            n += 1
        prev_v, prev_c = v, c
    return max(1, n)


def spoken_units(word: str) -> int:
    """Syllables, splitting CamelCase/mixed tokens (PixelAI -> pi-xel-A-I)."""
    parts = re.findall(r"[A-Z]{2,}(?=[A-Z][a-z]|$)|[A-Z]?[a-z]+|[A-Z]+|\d+", word) or [word]
    return sum(syllables(p) for p in parts)


def tokenize_script(script: str) -> list[ScriptWord]:
    text = _DIRECTION.sub(" ⏸ ", script)
    words: list[ScriptWord] = []
    sentence = 0
    pos = 0
    q = ex = False
    for m in re.finditer(r"⏸|[¿¡?!.,;:…—]|" + _WORD.pattern, text):
        tok = m.group(0)
        pos = m.end()
        if tok in "¿":
            q = True
            continue
        if tok in "¡":
            ex = True
            continue
        if not words and tok in "⏸?!.,;:…—":
            continue
        if tok == "⏸":
            words[-1].pause_after = max(words[-1].pause_after, 1.5)
        elif tok in "?!.…":
            words[-1].pause_after = max(words[-1].pause_after, 1.0)
            if tok == "?":
                for w in reversed(words):
                    if w.sentence != sentence:
                        break
                    w.question = True
            if tok == "!":
                for w in reversed(words):
                    if w.sentence != sentence:
                        break
                    w.exclaim = True
            sentence += 1
            q = ex = False
        elif tok in ",;:—":
            words[-1].pause_after = max(words[-1].pause_after, 0.5)
        else:
            nw = normalize(tok)
            if nw:
                words.append(ScriptWord(tok, nw, len(words), sentence, 0.0, q, ex))
    _ = pos
    return words


_FRIC = set("sfjzx")
_SON = set("mnñlr")


def phone_classes(word: str) -> list[str]:
    """Rough Spanish grapheme -> broad phone class: V vowel, F fricative/sibilant, S stop, N nasal/liquid, A approximant.

    Good enough for forced alignment (we only need the energy/spectral 'shape' of each word).
    """
    w = re.sub(r"[^a-zñáéíóúü0-9]", "", word.lower())
    if word.isupper() and 1 < len(word) <= 4:  # spelled acronym: PNG -> pe ene ge, IA -> i a
        spell = {"a": "a", "b": "be", "c": "se", "d": "de", "e": "e", "f": "efe", "g": "je", "h": "ache", "i": "i", "j": "jota",
                 "k": "ka", "l": "ele", "m": "eme", "n": "ene", "o": "o", "p": "pe", "q": "ku", "r": "erre", "s": "ese", "t": "te",
                 "u": "u", "v": "uve", "w": "doble", "x": "equis", "y": "ye", "z": "seta"}
        w = "".join(spell.get(c, c) for c in w)
    elif len(w) == 1 and w not in "aeiouyáéíóú":
        w = {"d": "de", "b": "be", "c": "se", "x": "equis"}.get(w, w + "e")
    out: list[str] = []
    i = 0
    while i < len(w):
        c, nx = w[i], w[i + 1] if i + 1 < len(w) else ""
        if c == "h":
            i += 1
            continue
        if c == "c" and nx == "h":
            out += ["S", "F"]
            i += 2
            continue
        if c == "l" and nx == "l":
            out.append("A")
            i += 2
            continue
        if c == "q" and nx == "u":
            out.append("S")
            i += 2
            continue
        if c in "aeiouáéíóúü" or (c == "y" and (i == len(w) - 1 or nx not in "aeiouáéíóú")):
            if not (out and out[-1] == "V" and c in "iuü" ) and not (out and out[-1] == "V" and w[i - 1] in "iuü"):
                out.append("V")
        elif c == "y":
            out.append("A")
        elif c == "c":
            out.append("F" if nx in "eiéí" else "S")
        elif c == "g":
            out.append("F" if nx in "eiéí" else ("S" if i == 0 else "A"))
        elif c in "bdv":
            out.append("S" if i == 0 or (out and out[-1] in "N") else "A")
        elif c in "ptk":
            out.append("S")
        elif c == "x":
            out += ["S", "F"]
        elif c in _FRIC:
            out.append("F")
        elif c in _SON:
            out.append("N")
        elif c.isdigit():
            out += ["S", "V", "N", "V"]
        elif c == "w":
            out.append("A")
        i += 1
    return out or ["V"]
