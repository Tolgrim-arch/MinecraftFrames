"""What can be written in a video.py, read from the code itself: `minecraftframes api`, and the hints of the errors."""

from __future__ import annotations

import difflib
import inspect
import re
from collections.abc import Callable


def classes() -> dict[str, type]:
    from minecraftframes.actors import Actor, Block, Item, Picture, Thing
    from minecraftframes.scene import Camera, Scene, Video
    from minecraftframes.stages import Stage
    from minecraftframes.world import World

    return {"Video": Video, "Scene": Scene, "Camera": Camera, "World": World, "Stage": Stage, "Actor": Actor, "Thing": Thing, "Item": Item, "Block": Block, "Picture": Picture}


ABOUT = {"Video": "v = Video('name')", "Scene": "s = v.scene(4)", "Camera": "s.camera", "World": "s.world = World.terrain('plains')", "Stage": "p = s.stage('village')",
         "Actor": "s.mob('pig'), s.player()", "Thing": "what every actor, item and block can do", "Item": "s.item('diamond')", "Block": "s.block('tnt')", "Picture": "s.picture('photo.png')"}
INNER = {"Scene": {"time", "ground", "all_cues", "render", "on_screen", "subtitles", "block_shape", "floor", "light_at", "sky", "geometry"}, "Camera": {"eye", "view"}, "Video": {"at", "frame", "load_image", "sky_images"},
         "World": {"build", "hides", "seen_from", "surface", "moments", "key", "cells", "mesh", "light_at", "land"},
         "Stage": {"world", "land", "plants", "spot", "look", "live", "stroll", "hum", "air"}, "Thing": {"pos", "centre", "visible", "matrix", "quads", "lit"},
         "Actor": {"centre", "bounce", "hand", "quads"}, "Item": {"centre", "quads", "held_quads"}, "Block": {"quads", "held_quads"}, "Picture": {"quads"}}


def _more(cls: str, name: str) -> Callable | None:
    """Where the options that a method receives as **something are written."""
    from minecraftframes import actors, news, overlay, particles

    if cls != "Scene":
        return {"run": actors.Actor.walk}.get(name) if cls == "Actor" else None
    look = {"mob": actors.Actor, "player": actors.Actor, "item": actors.Item, "block": actors.Block, "picture": actors.Picture, "burst": particles.burst}
    return look.get(name) or getattr(news, name, None) or getattr(overlay, name, None)


def _parameters(f: Callable, bare: bool = False) -> list[inspect.Parameter]:
    ps = [p.replace(annotation=inspect.Parameter.empty) for p in inspect.signature(f).parameters.values() if p.name not in ("self", "cls")]
    return [p for p in ps if p.kind is not p.VAR_KEYWORD] if bare else ps


def usage(cls: str, name: str) -> str:
    """name(what it takes), with the options that it hands to others."""
    f = inspect.getattr_static(classes()[cls], name)
    f = f.__func__ if isinstance(f, (classmethod, staticmethod)) else f
    more = _more(cls, name)
    own = _parameters(f, bare=more is not None)
    text = ", ".join(str(p) for p in own)
    if more:
        known = {p.name for p in own} | {"scene", "start", "end"}
        extra = [p for p in _parameters(more) if p.name not in known and p.kind is not p.VAR_KEYWORD and (p.default is not p.empty)]
        text += "".join(f", {p}" for p in extra)
    return f"{name}({text})"


def methods(cls: str) -> list[str]:
    c = classes()[cls]
    return [k for k, f in vars(c).items() if not k.startswith("_") and k not in INNER[cls] and isinstance(f, (classmethod, staticmethod)) | inspect.isfunction(f)]


def tell(words: list[str]) -> str:
    """The whole language, a class, or whatever has that name."""
    every = {c: methods(c) for c in classes()}
    if not words:
        return "\n".join(f"{c}  ({ABOUT[c]}): {' '.join(names)}" for c, names in every.items()) + "\n\nThe options of one: python -m minecraftframes api walk text camera.shot"
    out = []
    for w in words:
        cls, _, name = w.rpartition(".")
        cls = next((c for c in every if c.lower() == cls.lower()), {"s": "Scene", "v": "Video", "w": "World", "p": "Stage"}.get(cls, ""))
        whole = next((c for c in every if c.lower() == name.lower() and not (cls or name in every["Scene"] and name.islower())), None)
        hits = [(c, name) for c, names in every.items() if name in names and cls in ("", c)]
        if whole:
            doc = inspect.getdoc(classes()[whole]) or ""
            out.append(f"{whole}  ({ABOUT[whole]})\n{doc}")
            if whole == "Video":
                out.append("  Video(" + ", ".join(str(p) for p in _parameters(classes()["Video"].__init__)) + ")")
            out += [f"  {usage(whole, m)}" for m in every[whole]]
            if whole in ("Actor", "Item", "Block", "Picture"):
                out.append(f"  and what every Thing does: {' '.join(every['Thing'])}")
        elif hits:
            for c, m in hits:
                doc = " ".join((inspect.getdoc(getattr(classes()[c], m)) or "").split())
                out.append(f"{c}.{usage(c, m)}" + (f"\n  {doc}" if doc else ""))
        else:
            raise RuntimeError(near(name, {m for names in every.values() for m in names} | set(every)) or f"nothing is called {w!r}: `python -m minecraftframes api` lists everything")
    return "\n".join(out)


def near(word: str, options, what: str = "method") -> str:
    hits = difflib.get_close_matches(word, sorted(options), 3, 0.55)
    return f"no {what} {word!r}: did you mean {', '.join(hits)}?" if hits else ""


def explain(e: BaseException, called: str | None = None) -> str:
    """The text of an error of Python with what a person or an agent needs to correct it. called: the function that failed."""
    if isinstance(e, SyntaxError):
        return f"{e.msg}: {(e.text or '').strip()}"
    if isinstance(e, AttributeError) and getattr(e, "name", None) and getattr(e, "obj", None) is not None:
        c = next((k for k, x in classes().items() if x in (type(e.obj), e.obj)), None)
        if c is None:
            return str(e)
        kin = [k for k, x in classes().items() if issubclass(classes()[c], x)]
        names = [m for k in kin for m in methods(k)]
        fields = [k for k in (vars(e.obj) if not isinstance(e.obj, type) else ()) if not k.startswith("_")]
        elsewhere = [k for k in classes() if k not in kin and e.name in methods(k)]
        hint = near(e.name, {*names, *fields}).partition(": ")[2] or f"it has {' '.join(names)}"
        if elsewhere:
            hint = f"{e.name} belongs to {elsewhere[0]} ({ABOUT[elsewhere[0]]})"
        return f"{c} has no {e.name!r}: {hint}  (python -m minecraftframes api {c})"
    if isinstance(e, TypeError):
        m = re.match(r"(?:(\w+)\.)?(\w+)\(\) ", str(e))
        name = m[2] if m else called
        hits = [c for c in classes() if name and name in methods(c) and (not m or m[1] in (None, c))]
        return f"{e}" + "".join(f"\n  {c}.{usage(c, name)}" for c in hits)
    if isinstance(e, ModuleNotFoundError):
        return f"{e}. A video.py uses only minecraftframes, numpy, Pillow and what is beside it"
    return f"{type(e).__name__}: {e}" if not isinstance(e, (RuntimeError, ValueError, NameError)) else str(e)
