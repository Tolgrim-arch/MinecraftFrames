"""One ready video for each kind of short: `minecraftframes new my-video --type noticia`.

Each file is a whole video.py. Its texts go on top and the montage below, so that who writes a new one changes only the texts.
"""

from __future__ import annotations

import difflib
import unicodedata
from pathlib import Path

TEMPLATES = {
    "curiosidad": "a surprising fact: hook, context, the fact revealed, why, and an ending that loops",
    "explicacion": "how something works: a question, three steps that pile up, and the summary",
    "noticia": "news: headline, what happened, before and after, what it changes, and the source on screen",
    "polemica": "a controversy: the clash, each side with the same time and framing, what is proven, and a question",
    "musical": "cut to the music: a hit on the first beat, one block per beat, a dance, the drop and a loop",
}
_OTHER = {"curiosity": "curiosidad", "curiosidades": "curiosidad", "explainer": "explicacion", "explicativo": "explicacion", "news": "noticia", "noticias": "noticia",
          "controversy": "polemica", "debate": "polemica", "music": "musical", "musica": "musical"}
FOLDER = Path(__file__).resolve().parent


def find(name: str) -> str:
    plain = unicodedata.normalize("NFD", name.lower()).encode("ascii", "ignore").decode()
    kind = _OTHER.get(plain, plain)
    if kind not in TEMPLATES:
        near = difflib.get_close_matches(kind, [*TEMPLATES, *_OTHER], 1, 0.6)
        raise RuntimeError(f"no type {name!r}: " + (f"did you mean {_OTHER.get(near[0], near[0])}? " if near else "") + f"there are {', '.join(TEMPLATES)}")
    return kind


def source(kind: str, name: str) -> str:
    """The video.py of a new project of this kind."""
    text = (FOLDER / f"{find(kind)}.py").read_text(encoding="utf-8")
    return text.replace(f'"plantilla-{find(kind)}"', f'"{name}"')
