"""Run with any Python: an agent opens a new shell for each command, and there the .venv is not active.

If this Python has no numpy and company, the command continues in the .venv of the repository, and `setup` creates it. Only the standard library here.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

from minecraftframes.tools import ROOT

NEEDS = ("numpy", "numba", "PIL", "imageio_ffmpeg")
AGAIN = "MCF_BOOTSTRAPPED"


def missing() -> list[str]:
    return [m for m in NEEDS if importlib.util.find_spec(m) is None]


def venv_python(folder: Path) -> Path:
    return folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def ready(argv: list[str]) -> None:
    """Return if this Python can do the command; else do it with the one that can, and end."""
    if not argv or argv[0] in ("help", "-h", "--help", "--version", "skills") or not missing():
        return
    if sys.version_info < (3, 10):                                             # noqa: UP036
        sys.exit(f"error: Python 3.10 or newer is needed, and this is {sys.version.split()[0]}")
    own = venv_python(ROOT / ".venv")
    if argv[0] == "setup":
        own = _install(own)
    elif os.environ.get(AGAIN) or not own.is_file():
        sys.exit(f"error: MinecraftFrames is not installed ({', '.join(missing())} missing). Run, in {ROOT}: python3 -m minecraftframes setup")
    env = {**os.environ, AGAIN: "1", "PYTHONPATH": os.pathsep.join(x for x in (str(ROOT), os.environ.get("PYTHONPATH")) if x)}
    sys.exit(subprocess.run([str(own), "-m", "minecraftframes", *argv], env=env, check=False).returncode)


def _install(own: Path) -> Path:
    """The dependencies, in the virtual environment that is active or in the .venv of the repository."""
    if os.environ.get(AGAIN):
        sys.exit(f"error: {', '.join(missing())} cannot be loaded even after installing: delete {ROOT / '.venv'} and run setup again")
    if not (ROOT / "pyproject.toml").is_file():
        sys.exit("error: this copy has no pyproject.toml: clone the repository and run setup inside it")
    if sys.prefix != sys.base_prefix:
        own = Path(sys.executable)
    elif not own.is_file():
        print(f"creating {ROOT / '.venv'}", flush=True)
        if subprocess.run([sys.executable, "-m", "venv", str(ROOT / ".venv")], check=False).returncode:
            sys.exit("error: the virtual environment could not be created. In Debian or Ubuntu: apt install python3-venv")
    print("installing the dependencies", flush=True)
    if subprocess.run([str(own), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-e", f"{ROOT}[dev]"], check=False).returncode:
        sys.exit("error: pip could not install the dependencies (above it says why). It needs internet access to pypi.org: if the agent runs in a sandbox, allow the network for this command")
    return own
