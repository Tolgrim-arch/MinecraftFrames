"""The real Minecraft assets, from Mojang's own public repository (github.com/Mojang/bedrock-samples).

They are never in this repository: Mojang's licence does not allow handing them out again. `minecraftframes assets` downloads a
pinned version once into the cache of the machine, and everything else reads from there. MCF_ASSETS points to a folder of your own.
"""

from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import subprocess
from functools import cache, lru_cache
from pathlib import Path

import numpy as np

from minecraftframes.tools import cache_dir

REPO = "https://github.com/Mojang/bedrock-samples"
VERSION = "v1.26.70.3"
FOLDERS = ("animation_controllers", "animations", "entity", "models", "render_controllers", "sounds", "textures")


def root() -> Path:
    """The `resource_pack` folder in use."""
    if own := os.environ.get("MCF_ASSETS"):
        p = Path(own)
        return p / "resource_pack" if (p / "resource_pack").is_dir() else p
    return cache_dir() / "assets" / VERSION / "resource_pack"


def installed() -> bool:
    return (root() / "blocks.json").is_file() and (root() / "textures" / "terrain_texture.json").is_file()


def install(force: bool = False) -> Path:
    """Download the pinned version: only the folders that are used, only the last commit."""
    if installed() and not force:
        return root()
    if os.environ.get("MCF_ASSETS"):
        raise RuntimeError(f"MCF_ASSETS points to {root()}, which has no blocks.json: correct it, or unset it to download the official assets")
    git = shutil.which("git")
    if not git:
        raise RuntimeError("git is needed to download the assets: install it and run `python -m minecraftframes assets install`")
    target = cache_dir() / "assets" / VERSION
    tmp = target.with_name(f"{VERSION}.tmp-{os.getpid()}")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "GIT_LFS_SKIP_SMUDGE": "1", "GIT_TERMINAL_PROMPT": "0"}
    steps = (
        [git, "clone", "-q", "--depth", "1", "--branch", VERSION, "--filter=blob:none", "--no-checkout", REPO, str(tmp)],
        [git, "-C", str(tmp), "sparse-checkout", "set", "--no-cone", "/LICENSE.md", "/resource_pack/*.json", *(f"/resource_pack/{f}/" for f in FOLDERS)],
        [git, "-C", str(tmp), "-c", "advice.detachedHead=false", "checkout", "-q", VERSION],
    )
    try:
        for cmd in steps:
            r = subprocess.run(cmd, capture_output=True, text=True, env=env, check=False)
            if r.returncode:
                raise RuntimeError(f"cannot download the assets from {REPO}: {r.stderr.strip()[-400:]}")
        shutil.rmtree(tmp / ".git", ignore_errors=True)
        shutil.rmtree(target, ignore_errors=True)
        tmp.replace(target)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return root()


def path(*parts: str) -> Path:
    if not installed():
        raise RuntimeError("the Minecraft assets are not on this machine: run `python -m minecraftframes setup`")
    return root().joinpath(*parts)


_JUNK = re.compile(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', re.DOTALL)


def parse(text: str) -> dict:
    """JSON as Mojang writes it: with comments and commas at the end."""
    text = _JUNK.sub(lambda m: m.group(1) or "", text)
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", text), strict=False)


@cache
def data(name: str) -> dict:
    """A JSON file of the pack, by its path inside it."""
    return parse(path(name).read_text(encoding="utf-8-sig"))


def suggest(word: str, options, what: str) -> str:
    """The text of an error that already carries the answer."""
    options = sorted(options)
    near = difflib.get_close_matches(word, options, 5, 0.55) or [o for o in options if word in o][:5]
    return f"no {what} {word!r}" + (f": did you mean {', '.join(near)}?" if near else f": see `python -m minecraftframes assets {what}s`")


@lru_cache(maxsize=1024)
def image(name: str) -> np.ndarray:
    """RGBA uint8 of `textures/...`, without extension, as the files of the game name it."""
    from PIL import Image

    p = path(name)
    for f in ([p] if p.suffix in (".png", ".tga") else [p.with_name(p.name + ".png"), p.with_name(p.name + ".tga")]):
        if f.is_file():
            with Image.open(f) as im:
                out = np.array(im.convert("RGBA"))
            out.flags.writeable = False
            return out
    raise ValueError(suggest(p.name, {q.stem for q in p.parent.glob("*") if q.suffix in (".png", ".tga")} if p.parent.is_dir() else (), "texture"))


@lru_cache(maxsize=1)
def item_paths() -> dict[str, str]:
    """name of an item -> its texture, by the file name and by the names of the game."""
    out = {f.relative_to(root()).with_suffix("").name: str(f.relative_to(root()).with_suffix("")).replace("\\", "/")
           for f in sorted(path("textures", "items").rglob("*")) if f.suffix in (".png", ".tga") and not f.stem.endswith("_mers")}
    for k, v in data("textures/item_texture.json")["texture_data"].items():
        t = v["textures"]
        t = t[0] if isinstance(t, list) else t
        out.setdefault(k, t["path"] if isinstance(t, dict) else t)
    for tool in ("sword", "pickaxe", "axe", "shovel", "hoe"):                  # Java names: diamond_sword, golden_apple...
        for mat, java in (("wood", "wooden"), ("gold", "golden"), ("stone", "stone"), ("iron", "iron"), ("diamond", "diamond"), ("netherite", "netherite")):
            if f"{mat}_{tool}" in out:
                out.setdefault(f"{java}_{tool}", out[f"{mat}_{tool}"])
    for java, own in {"golden_apple": "apple_golden", "ender_pearl": "ender_pearl", "beef": "beef_raw", "cooked_beef": "beef_cooked", "porkchop": "porkchop_raw",
                      "cooked_porkchop": "porkchop_cooked", "golden_carrot": "carrot_golden", "gunpowder": "gunpowder", "redstone": "redstone_dust",
                      "enchanted_book": "book_enchanted", "book": "book_normal", "music_disc_cat": "record_cat", "music_disc_13": "record_13",
                      "totem_of_undying": "totem", "slime_ball": "slimeball", "ender_eye": "ender_eye", "water_bucket": "bucket_water", "lava_bucket": "bucket_lava",
                      "bucket": "bucket_empty", "cod": "fish_raw", "map": "map_empty", "fishing_rod": "fishing_rod_uncast", "bow": "bow_standby", "crossbow": "crossbow_standby"}.items():
        if own in out:
            out.setdefault(java, out[own])
    out.pop("shield", None)                                                    # its texture is the skin of a model, not a picture: see Shield in actors.py
    return out


def item(name: str) -> np.ndarray:
    table = item_paths()
    if name not in table:
        raise ValueError(suggest(name, table, "item"))
    im = image(table[name])
    return im[: im.shape[1]] if im.shape[0] > im.shape[1] else im
