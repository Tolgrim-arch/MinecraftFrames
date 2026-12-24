"""Animated vertical shorts with the real blocks, mobs and sounds of Minecraft."""

from typing import TYPE_CHECKING

__version__ = "0.2.0"

if TYPE_CHECKING:
    from minecraftframes.scene import Scene, Video
    from minecraftframes.world import World

__all__ = ["Scene", "Video", "World"]


def __getattr__(name: str):
    """Loaded when it is asked for: `python -m minecraftframes setup` has to run before numpy is there."""
    if name in ("Scene", "Video"):
        from minecraftframes import scene

        return getattr(scene, name)
    if name == "World":
        from minecraftframes.world import World

        return World
    raise AttributeError(f"module 'minecraftframes' has no attribute {name!r}")
