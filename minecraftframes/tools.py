"""ffmpeg without a system install, and the folders where MinecraftFrames keeps what it downloads."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def cache_dir() -> Path:
    return Path(os.environ.get("MCF_CACHE", Path.home() / ".cache" / "minecraftframes"))


def ffmpeg() -> str:
    """Path of ffmpeg: the system's, else the one inside the `imageio-ffmpeg` wheel."""
    if exe := shutil.which("ffmpeg"):
        return exe
    try:
        from imageio_ffmpeg import get_ffmpeg_exe

        return get_ffmpeg_exe()
    except (ImportError, RuntimeError):
        raise RuntimeError("ffmpeg not found: run `python -m minecraftframes setup`") from None


def require(name: str) -> str:
    if name != "ffmpeg":
        raise RuntimeError(f"MinecraftFrames only uses ffmpeg, not {name}")
    return ffmpeg()
