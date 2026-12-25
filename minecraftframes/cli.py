"""python -m minecraftframes <command>. Every command prints little, says what to do next, and ends with 1 if something is wrong."""

from __future__ import annotations

import argparse
import difflib
import re
import shutil
import sys
from pathlib import Path

from minecraftframes.tools import ROOT

START = '''"""{title}: what this video tells, in one line."""

from minecraftframes import Video, World

v = Video("{name}", music="curious")

# 1. the hook: the first second decides whether they stay
s = v.scene(3)
s.world = World.terrain("plains", seed=3)
hero = s.mob("creeper", (0, 0))
hero.look_at("camera")
s.camera.shot(hero, "full", angle=25).push(0.25, seconds=3)
s.text("§a¿Sabías esto?", y=0.2)

# 2. the narration sets the length, and any `at` can be one of its words
s = v.scene(say="El creeper no habla. Solo se acerca, y explota.", transition="blocks")
s.world = World.terrain("forest", seed=5)
steve = s.player((0, 0))
creeper = s.mob("creeper", (5, 0), face="west")
creeper.walk((1.6, 0), at=0, seconds=s.time("acerca"))
steve.turn(creeper, at="habla").look_at(creeper, at="habla")
s.camera.shot(steve, "wide", angle=-20)
creeper.swell(at="acerca", seconds=s.time("explota") - s.time("acerca"))
s.explode(creeper, at="explota")
steve.hurt(at="explota", by=creeper)
'''


def _span(text: str) -> tuple[float, float]:
    a, sep, b = text.partition("-")
    try:
        out = float(a), float(b) if sep and b else 1e9
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r}: two seconds, such as 3-7.5") from None
    if out[1] <= out[0]:
        raise argparse.ArgumentTypeError(f"{text!r}: the second one has to be later, such as 3-7.5")
    return out


KINDS = ("blocks", "mobs", "items", "sounds", "particles", "music", "worlds", "synths", "stages", "templates")


def _kind(text: str) -> str:
    return f"{text}s" if f"{text}s" in KINDS else text


class _Parser(argparse.ArgumentParser):
    """An error of the command line that says the right word."""

    def error(self, message: str):
        if m := re.search(r"invalid choice: '([^']*)' \(choose from (.*)\)", message):
            options = re.findall(r"[\w-]+", m[2])
            near = difflib.get_close_matches(m[1], options, 2, 0.5)
            message = f"no {m[1]!r}: " + (f"did you mean {' or '.join(near)}?" if near else f"there are {', '.join(options)}")
        elif self.prog.count(" "):
            message += f"\n{self.format_usage().strip()}"
        self.exit(2, f"error: {message}\nHelp: python -m {self.prog} --help\n")


def _parser() -> argparse.ArgumentParser:
    from minecraftframes import __version__

    p = _Parser(prog="minecraftframes", description="Animated vertical shorts with the real blocks, mobs and sounds of Minecraft.",
                epilog="A video, step by step: new, (edit video.py), check, sheet and look at it, render, render --final. The guide is AGENTS.md.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True, metavar="command")

    def cmd(name: str, about: str, folder: bool = True) -> argparse.ArgumentParser:
        c = sub.add_parser(name, help=about, description=about)
        if folder:
            c.add_argument("project", help="folder of the project, or just its name inside projects/")
        return c

    cmd("help", "this", False)
    c = cmd("setup", "install what is missing (in .venv, if no environment is active) and download the official assets", False)
    c.add_argument("--no-voice", action="store_true", help="without edge-tts, the test voice")
    cmd("doctor", "what is ready and what is missing", False)
    c = cmd("new", "create a project that already works", False)
    c.add_argument("project")
    c.add_argument("--type", "--tipo", dest="type", help="a whole short of one kind to start from: curiosidad, explicacion, noticia, polemica or musical")
    c = cmd("api", "what can be written in video.py: all of it, or the options of some, such as `api walk text camera.shot`", False)
    c.add_argument("names", nargs="*")
    c = cmd("tempo", "the beats per minute of a song and the second of its first beat", False)
    c.add_argument("file")
    c.add_argument("--bpm", type=float, help="if you know it: only the first beat is looked for")
    c = cmd("music", "hear the styles of composed music without making a video: an mp3 of each one, or of those you name", False)
    c.add_argument("styles", nargs="*")
    c.add_argument("--seconds", type=float, default=16.0)
    c.add_argument("--out", default="build/music", help="folder")
    c = cmd("assets", "find names: blocks, mobs, items, sounds, particles, music, worlds, templates", False)
    c.add_argument("what", type=_kind, choices=("install", *KINDS))
    c.add_argument("word", nargs="*", help="only those that contain every word")
    c = cmd("look", "a picture of mobs, blocks or items, to choose them by eye. Options after a colon: horse:white,markings=whitedots,armor=gold", False)
    c.add_argument("names", nargs="+")
    c.add_argument("--out", default="build/look.png")
    c = cmd("stages", "places ready to film in. With names: their places, blocks, views and inhabitants, and a picture of each view", False)
    c.add_argument("names", nargs="*")
    c.add_argument("--out", default="build/stages.jpg")
    c = cmd("bones", "the bones of a mob, for actor.pose()", False)
    c.add_argument("mob")
    c = cmd("skills", "for whoever changes the skills of this repository: copy .agents/skills to .claude/skills", False)
    c.add_argument("--check", action="store_true", help="only tell if they differ")
    c = cmd("sheet", "many instants of the video in one picture: look at this first")
    c.add_argument("--count", type=int, default=12)
    c.add_argument("--scene", type=int)
    c.add_argument("--span", type=_span, help="seconds, such as 3-7.5")
    c = cmd("frame", "one instant, or several, as PNG")
    c.add_argument("seconds", nargs="+", type=float)
    c.add_argument("--final", action="store_true", help="at full size")
    cmd("check", "find what spoils the video: cameras inside blocks, cut texts, late actions")
    cmd("times", "each scene with its seconds, and the second of each word")
    c = cmd("render", "the mp4. A quick draft, or --final")
    c.add_argument("--final", action="store_true", help="1080x1920 with smooth edges")
    c.add_argument("--span", type=_span, help="only these seconds, such as 3-7.5")
    c.add_argument("--workers", type=int)
    c.add_argument("--out")
    c.add_argument("--force", action="store_true", help="also with errors of `check`")
    c = cmd("light", "a copy of the final mp4 under 7 MB, to send it or to save it in Google Drive")
    c.add_argument("--megabytes", type=float, default=6.6)
    c = cmd("gif", "an animated GIF of a scene or of some seconds, or one for each scene: for a README, a chat or a demonstration")
    c.add_argument("--scene", type=int, action="append", help="only this scene; it can be repeated")
    c.add_argument("--span", type=_span, help="one GIF of these seconds, such as 3-7.5")
    c.add_argument("--width", type=int, default=360)
    c.add_argument("--fps", type=int, default=12)
    c.add_argument("--out", help="folder; without it, build/")
    cmd("audio", "only the sound, in build/audio.wav")
    cmd("script", "the text to record, scene by scene")
    c = cmd("voice", "take the recording audio/voice.* and cut it by scenes; --test makes a synthetic one")
    c.add_argument("--test", action="store_true", help="edge-tts, needs internet")
    c.add_argument("--voice", help="a voice of edge-tts, such as es-MX-DaliaNeural")
    return p


def _home() -> Path:
    """The folder that has `projects/`: this one or one above it, and else the repository if we are inside of it."""
    here = Path.cwd()
    for p in (here, *here.parents):
        if any((p / "projects").glob("*/video.py")):
            return p
    return ROOT if ROOT in here.parents else here


def _project(name: str) -> Path:
    places = list(dict.fromkeys([_home() / "projects", ROOT / "projects"]))
    for p in (Path(name), *(x / name for x in places)):
        if p.suffix == ".py" and p.is_file():
            return p.parent
        if (p / "video.py").is_file():
            return p
    known = sorted({f.parent.name for x in places for f in x.glob("*/video.py")})
    near = difflib.get_close_matches(name, known, 1, 0.6)
    raise RuntimeError(f"no project {name!r}: " + (f"did you mean {near[0]}? " if near else "") + (f"there are {', '.join(known)}. " if known else "") + f"To create it: python -m minecraftframes new {name}")


def _setup(a) -> None:
    import importlib.util
    import subprocess

    from minecraftframes import assets, bootstrap
    from minecraftframes.tools import ffmpeg

    if lost := bootstrap.missing():                                            # by the command `minecraftframes`, which does not pass by __main__
        raise RuntimeError(f"{', '.join(lost)} missing: run `python -m minecraftframes setup`")
    if not a.no_voice and importlib.util.find_spec("edge_tts") is None:
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "edge-tts"], check=False)
        print("test voice: installed" if r.returncode == 0 else "test voice: could not be installed (it is optional)")
    if not assets.installed():
        print("downloading the official assets (about 270 MB, only this time)", flush=True)
    print("assets:", assets.install())
    print("ffmpeg:", ffmpeg())
    print("ready. Next: python -m minecraftframes new my-video")


def _doctor(_a) -> int:
    import importlib.util
    import os

    from minecraftframes import assets, bootstrap
    from minecraftframes.tools import ffmpeg

    bad = 0
    print(f"python {sys.version.split()[0]}, {os.cpu_count()} processors")
    for m in bootstrap.NEEDS:
        ok = importlib.util.find_spec(m) is not None
        bad += not ok
        print(f"{'ok     ' if ok else 'MISSING'} {m}")
    try:
        print("ok      ffmpeg", ffmpeg())
    except RuntimeError as e:
        bad += 1
        print("MISSING", e)
    ok = assets.installed()
    bad += not ok
    print(f"{'ok     ' if ok else 'MISSING'} assets {assets.VERSION} in {assets.root()}")
    print(f"{'ok     ' if importlib.util.find_spec('edge_tts') else 'none   '} test voice (optional)")
    if bad:
        print("fix it with: python -m minecraftframes setup")
    return bool(bad)


def _new(a) -> None:
    import unicodedata

    name = a.project.strip("/").split("/")[-1]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
        plain = unicodedata.normalize("NFD", name.lower()).encode("ascii", "ignore").decode()
        raise RuntimeError(f"{name!r}: a name has small letters, numbers and hyphens, such as {re.sub(r'[^a-z0-9]+', '-', plain).strip('-') or 'creeper-origin'}")
    f = _home() / "projects" / name / "video.py"
    if f.exists():
        raise RuntimeError(f"{f} already exists")
    from minecraftframes import templates

    text = templates.source(a.type, name) if a.type else START.format(name=name, title=name.replace("-", " "))
    (f.parent / "audio").mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    print(f"{f}\nNext: edit it, then `python -m minecraftframes check {name}`, `python -m minecraftframes sheet {name}`, and look at the picture")


def _assets(a) -> None:
    from minecraftframes import assets

    if a.what == "install":
        print(assets.install())
        return
    if a.what == "templates":
        from minecraftframes.templates import TEMPLATES

        print("\n".join(f"{k}: {about}" for k, about in TEMPLATES.items()) + "\nTo start from one: python -m minecraftframes new my-video --type " + next(iter(TEMPLATES)))
        return
    if a.what == "stages":
        from minecraftframes.stages import STAGES

        print("\n".join(k for k in STAGES if all(w.lower() in k for w in a.word)) or assets.suggest("_".join(a.word), STAGES, "stage"))
        return
    if a.what == "blocks":
        from minecraftframes.blocks import JAVA, table
        from minecraftframes.originals.blocks import OWN

        names = {*table(), *JAVA, *OWN}
    elif a.what == "mobs":
        from minecraftframes.mobs import JAVA, catalogue, options
        from minecraftframes.originals import creatures

        if len(a.word) == 1 and creatures.find(a.word[0]):
            print(creatures.tell(a.word[0]))
            return
        names = set(catalogue()) | {"player"} | set(creatures.CREATURES)
        if len(a.word) == 1 and (a.word[0] in names or a.word[0] in JAVA):
            print(f"{a.word[0]}\n{options(a.word[0])}".strip())
            names = {n for n in names if n != a.word[0]}
            if not any(a.word[0] in n for n in names):
                return
            print("\nalso:", end=" ")
    elif a.what == "items":
        from minecraftframes.originals.props import PROPS

        names = {*assets.item_paths(), *PROPS}
    elif a.what == "sounds":
        from minecraftframes.sound import definitions

        names = definitions()
    elif a.what == "synths":
        from minecraftframes.music.synth import EVENTS

        names = [f"synth:{x}" for x in EVENTS]
    elif a.what == "particles":
        from minecraftframes.particles import KINDS

        names = KINDS
    elif a.what == "worlds":
        from minecraftframes.world import KINDS

        names = KINDS
    else:
        from minecraftframes.music.song import STYLES

        print("\n".join(f"{k} ({s.bpm:.4g} bpm): {s.use}" for k, s in STYLES.items() if all(w.lower() in f"{k} {s.use}" for w in a.word)))
        return
    hits = sorted(n for n in names if all(w.lower() in n for w in a.word))
    if not hits and a.word:
        raise RuntimeError(assets.suggest("_".join(a.word), names, a.what[:-1]))
    print(" ".join(hits) if a.word or len(hits) < 400 else f"{len(hits)} {a.what}. Give a word: python -m minecraftframes assets {a.what} {hits[len(hits) // 2].split('.')[0].split('_')[0]}")


def _look(a) -> None:
    import numpy as np
    from PIL import Image

    from minecraftframes import Video, World, assets, overlay
    from minecraftframes.mobs import catalogue
    from minecraftframes.originals import creatures
    from minecraftframes.originals.props import PROPS
    from minecraftframes.raster import Engine

    v = Video("look", captions=False)
    for n in a.names:
        s = v.scene(1)
        s.world = World.flat(24)
        name, _, variant = n.partition(":")
        if creatures.find(name):
            s.own_art, s.world = True, World.flat(24, "clover_turf", under="loam")
        if name == "player" or name in catalogue() or creatures.find(name):
            more = [p.partition("=") for p in variant.split(",") if p]
            x = s.mob(name, (0, 0), **{k if eq else "variant": {"True": True, "true": True}.get(v, int(v) if v.isdigit() and k == "level" else v) if eq else k for k, eq, v in more})
        elif name in PROPS or name in assets.item_paths():
            x = s.item(name, (0, 0), face=30, turning=0)
        else:
            from minecraftframes.blocks import JAVA, table
            from minecraftframes.originals.blocks import OWN

            mobs = {*catalogue(), *creatures.CREATURES, "player"}
            every = {*mobs, *assets.item_paths(), *PROPS, *table(), *JAVA, *OWN}
            if n.partition("[")[0] not in every and difflib.get_close_matches(name, mobs, 1, 0.8):
                raise RuntimeError(assets.suggest(name, every, "mob, item or block").partition(": see")[0])
            x = s.block(n, (0, 0))
        s.camera.shot(x, 2.2 if creatures.find(name) else max(1.9, 2.6 * x.reach / max(x.height, 0.1)), angle=30, height=0.7 if x.reach > 5 * x.height else 0.25)
    e, cells = Engine(360, 450, samples=2), []
    for s, n in zip(v.scenes, a.names, strict=True):
        im = s.render(0.3, e)
        overlay.Canvas(im).paste(overlay.line_art(n, max(1, min(2, 350 // (len(n) * 6))), "#FFFFFF", outline="#000000"), 4, 0)
        cells.append(im)
    cols = min(len(cells), 5)
    cells += [np.zeros_like(cells[0])] * (-len(cells) % cols)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.concatenate([np.concatenate(cells[i : i + cols], 1) for i in range(0, len(cells), cols)], 0)).save(out)
    print(out.resolve())


def _stages(a) -> None:
    from minecraftframes import stages

    if not a.names:
        for name, e in stages.STAGES.items():
            print(f"{name}: {e.about.split('. ')[0].rstrip('.')}")
        print("\nIn a video: place = s.stage('village'). More of one, with its pictures: python -m minecraftframes stages village")
        return
    import numpy as np
    from PIL import Image

    from minecraftframes import Video, overlay
    from minecraftframes.raster import Engine

    e, cells = Engine(360, 640, samples=2, shadow_size=2048), []
    for n in a.names:
        print(stages.tell(n) + "\n")
        v = Video("stages", captions=False)
        for i, view in enumerate(stages.build(v.scene(3), n).views):
            s = v.scene(3) if i else v.scenes[0]
            p = s.stage(n) if i else stages.build(s, n)
            p.view(view)
            im = s.render(1.0, e)
            c = overlay.Canvas(im)
            for k, spot in p.spots.items():                                    # where each place is
                x, y, d = s.on_screen((spot[0], spot[1] if len(spot) == 3 else s.floor(*spot), spot[-1]), 1.0)
                if 0 < d < 30 and 0.02 < x < 0.9 and 0.05 < y < 0.98:
                    c.paste(overlay.line_art(f"+{k}", 1, "#FFFF55", outline="#000000"), int(x * 360) - 3, int(y * 640) - 5)
            c.paste(overlay.line_art(f"{p.name}: {view}", 2, "#FFFFFF", outline="#000000"), 4, 2)
            cells.append(im)
    cols = min(len(cells), 4)
    cells += [np.zeros_like(cells[0])] * (-len(cells) % cols)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.concatenate([np.concatenate(cells[i : i + cols], 1) for i in range(0, len(cells), cols)], 0)).save(out, quality=90)
    print(out.resolve())


def _bones(a) -> None:
    from minecraftframes.mobs import Model
    from minecraftframes.originals.creatures import OwnModel, find
    from minecraftframes.raster import Textures

    print(" ".join((OwnModel if find(a.mob) else Model)(Textures(), a.mob).order))


def _tempo(a) -> None:
    from minecraftframes import tempo

    f = Path(a.file)
    if not f.is_file():
        raise RuntimeError(f"no file {a.file!r}")
    t = tempo.of_file(f, a.bpm)
    print(f"{t}  ({'clear' if t.sure else 'NOT CLEAR: ask the person for the tempo'}, trust {t.trust:.2f})")
    print(f"it could also be counted at {t.other:g} bpm. {t.seconds:.1f} s of music: {int((t.seconds - t.first) * t.bpm / 240)} bars from the first beat")
    print(f'in video.py: v = Video("name", music="audio/{f.name}")' + (f"  # or bpm={t.other:g}" if t.sure else "  # better with bpm=..."))


def _music(a) -> None:
    from minecraftframes import assets, render
    from minecraftframes.music.song import STYLES

    for name in a.styles:
        if name not in STYLES:
            raise RuntimeError(assets.suggest(name, list(STYLES), "style of music"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for name in a.styles or STYLES:
        f = out / f"{name}.mp3"
        seconds = render.preview(name, a.seconds, f)
        print(f"{f}  {seconds:.1f} s, {STYLES[name].bpm:.4g} bpm: {STYLES[name].use}")


def _skills(a) -> int:
    """Codex and Antigravity read .agents/skills, and Claude Code .claude/skills: they are copies, because a link breaks in Windows."""
    src, dst = ROOT / ".agents" / "skills", ROOT / ".claude" / "skills"
    if not src.is_dir():
        raise RuntimeError(f"no {src}: this command is for the repository")
    files = {f.relative_to(src): f.read_bytes() for f in sorted(src.rglob("*")) if f.is_file()}
    old = {f.relative_to(dst) for f in dst.glob("mcf-*/**/*") if f.is_file()}
    different = sorted({f for f, x in files.items() if not (dst / f).is_file() or (dst / f).read_bytes() != x} | (old - set(files)))
    if a.check:
        for f in different:
            print(f"not the same: {dst / f}")
        return int(bool(different))
    for f in different:
        if f in files:
            (dst / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src / f, dst / f)
        else:
            (dst / f).unlink()
    print(f"{len({f.parts[0] for f in files})} skills, {len(different)} files brought up to date in {dst}")
    return 0


def _check(p: Path) -> int:
    from minecraftframes import render

    v = render.load(p)
    found = render.check(v)
    for x in found:
        print(x)
    errors = sum(x.level == "error" for x in found)
    print(f"{v.duration:.1f} s, {len(v.scenes)} scenes: {errors} errors, {len(found) - errors} warnings")
    return errors


def _run(a) -> int:
    if a.command == "help":
        _parser().print_help()
        return 0
    if a.command == "api":
        from minecraftframes import reference

        print(reference.tell(a.names))
        return 0
    simple = {"music": _music, "tempo": _tempo, "skills": _skills, "setup": _setup, "doctor": _doctor, "new": _new, "assets": _assets, "look": _look, "stages": _stages, "bones": _bones}
    if a.command in simple:
        return int(simple[a.command](a) or 0)
    from minecraftframes import render

    p = _project(a.project)
    if a.command == "sheet":
        print(render.sheet(p, count=a.count, scene=a.scene, span=a.span))
    elif a.command == "frame":
        print("\n".join(str(f) for f in render.frame(p, a.seconds, quality="final" if a.final else "draft")))
    elif a.command == "check":
        return int(_check(p) > 0)
    elif a.command == "render":
        if a.final and not a.force and _check(p):
            raise RuntimeError("correct the errors above first, or use --force")
        render.render(p, quality="final" if a.final else "draft", span=a.span, workers=a.workers, out=a.out)
    elif a.command == "light":
        v = render.load(p)
        f = render.light(v.folder / "build" / f"{v.name}.mp4", a.megabytes)
        print(f"{f}  ({f.stat().st_size / 1e6:.1f} MB)")
    elif a.command == "gif":
        for f in render.gifs(p, scenes=a.scene, span=a.span, width=a.width, fps=a.fps, out=a.out):
            print(f"{f}  ({f.stat().st_size / 1e6:.1f} MB)")
    elif a.command == "audio":
        v = render.load(p)
        f = v.folder / "build" / "audio.wav"
        print(f, render.audio(v, f))
    elif a.command == "times":
        v = render.load(p)
        if v.heard:
            print(f"music: {v.heard}{'' if v.heard.sure else ' (not clear)'}; the video starts at second {v.music_from:.2f} of the file")
        for i, s in enumerate(v.scenes, 1):
            print(f"{i}. {s.start:.2f}-{s.start + s.seconds:.2f} ({s.seconds:.2f} s, {s.transition})" + (f"  music: {v.bpm:.4g} bpm, beat(0) = {s.beat(0):.2f}" if v.bpm else ""))
            if s.words:
                print("   " + " ".join(f"{w.text}@{w.start:.2f}" for w in s.words))
    elif a.command == "script":
        print("\n\n".join(render.load(p).script) or "no scene speaks: use v.scene(say='...')")
    elif a.command == "voice":
        from minecraftframes import voice

        v = render.load(p)
        if not v.script:
            raise RuntimeError("no scene speaks: use v.scene(say='...')")
        files = voice.synthesize(v.folder, v.script, v.language, a.voice) if a.test else voice.split_recording(v.folder, v.script)
        print(f"{len(files)} scenes with voice. Look at the new times: python -m minecraftframes times {a.project}")
    return 0


def main(argv: list[str] | None = None) -> int:
    for f in (sys.stdout, sys.stderr):
        if hasattr(f, "reconfigure"):
            f.reconfigure(encoding="utf-8", errors="replace")                  # the console of Windows
    argv = sys.argv[1:] if argv is None else argv
    a = _parser().parse_args(argv or ["help"])
    try:
        return _run(a)
    except KeyboardInterrupt:
        return 130
    except Exception as e:                                                     # noqa: BLE001
        return _failed(e)


def _failed(e: Exception) -> int:
    """One line with the file, the line and what to change. The whole traceback, only when the fault is of the tool, or with MCF_DEBUG=1."""
    import os
    import traceback

    from minecraftframes import reference

    trace = traceback.extract_tb(e.__traceback__)
    own = [i for i, x in enumerate(trace) if x.filename.endswith("video.py")]
    where, called = "", None
    if isinstance(e, SyntaxError) and e.filename:
        where = f"{e.filename}:{e.lineno}: "
    elif own:
        where = f"{trace[own[-1]].filename}:{trace[own[-1]].lineno}: "
        called = trace[own[-1] + 1].name if own[-1] + 1 < len(trace) else None
    print(f"error: {where}{reference.explain(e, called)}", file=sys.stderr)
    expected = isinstance(e, (RuntimeError, ValueError)) or bool(where)
    if os.environ.get("MCF_DEBUG") or not expected:
        traceback.print_exception(e)
    elif where and own and own[-1] + 1 < len(trace) and not isinstance(e, (RuntimeError, ValueError, TypeError, AttributeError)):
        print("  (the whole traceback: MCF_DEBUG=1)", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
