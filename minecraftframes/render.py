"""From a video.py to an mp4: loading, sound, frames in parallel, sheets to look at and an automatic check."""

from __future__ import annotations

import importlib.util
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from minecraftframes import font, overlay, sound
from minecraftframes.actors import Actor, Thing
from minecraftframes.raster import Engine
from minecraftframes.scene import Scene, Video
from minecraftframes.tools import ffmpeg

QUALITY = {"draft": (0.5, 1, 27, "veryfast"), "final": (1.0, 2, 17, "medium")}     # share of the size, samples, crf, preset


def load(folder: str | Path) -> Video:
    """The Video of projects/name/video.py: the file runs, and has to leave it in a variable."""
    p = Path(folder)
    f = p if p.suffix == ".py" else p / "video.py"
    if not f.is_file():
        raise RuntimeError(f"no {f}. A project is a folder with a video.py: `python -m minecraftframes new my-video`")
    f = f.resolve()
    spec = importlib.util.spec_from_file_location("video", f)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(f.parent))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(f.parent))
    v = next((x for x in vars(mod).values() if isinstance(x, Video)), None)
    if v is None:
        raise RuntimeError(f"{f} has no Video: write `v = Video('name')` and its scenes")
    if not v.scenes:
        raise RuntimeError(f"{f}: the Video has no scenes: write `s = v.scene(4)`")
    v.folder = v.folder or f.parent
    return v


# ----------------------------------------------------------------------------- sound
def song(v: Video) -> np.ndarray | None:
    """The music of the video, (n, 2): composed to its length, or read from a file and repeated."""
    if v.music is None:
        return None
    from minecraftframes.music.clock import Clock
    from minecraftframes.music.song import STYLES, Song

    n = math.ceil(v.duration * sound.SR)
    if isinstance(v.music, Song):
        return _composed(v.music)
    if v.music in STYLES:
        bar = 240 / v.bpm
        bars = max(1, math.ceil(v.duration / bar - 1e-6))
        parts = v.music_parts or _parts(bars)
        return _composed(Song(Clock(v.bpm, bars, fps=v.fps), v.music, parts))
    x = sound.read_audio(_music_file(v))
    x = x[max(0, round(v.music_from * sound.SR)) :]
    if not len(x):
        raise RuntimeError(f"music_from={v.music_from:g} is after the end of {v.music}")
    return np.tile(x, (math.ceil(n / len(x)), 1))[:n]


def _composed(song) -> np.ndarray:
    """A composed song at the rate of the mix: the synthesizer works at another one. It is a loop, so it is changed as a whole circle."""
    from minecraftframes.music.synth import SR

    x = song.render()[0]
    n = round(len(x) * sound.SR / SR)
    return np.fft.irfft(np.fft.rfft(x, axis=0), n, axis=0) * (n / len(x))


def _music_file(v: Video) -> Path:
    from minecraftframes.music.song import STYLES

    p = v.music_file()
    if p is None:
        raise RuntimeError(f"no music {v.music!r}: a style ({', '.join(STYLES)}), or a file in {v.folder}")
    return p


def _parts(bars: int) -> list:
    """A song that grows: it begins with the groove, adds the melody, breathes past the middle and ends full."""
    if bars < 4:
        return [(0, "kick snare hat bass arp pad stab")]
    a, b, c = max(1, round(bars * 0.2)), round(bars * 0.55), round(bars * 0.7)
    rows = [(0, "kick hat bass pad arp"), (a, "kick snare hat bass arp pad lead stab"), (b, "bass pad arp bell"), (c, "kick snare hat shaker bass arp pad lead bell stab answer")]
    return [r for i, r in enumerate(rows) if i == 0 or r[0] > rows[i - 1][0]]


def audio(v: Video, out: Path) -> dict:
    cues = [c for s in v.scenes for c in s.all_cues()]
    voice = [(s.start + s.voice[0], s.voice[1]) for s in v.scenes if s.voice]
    tracks = sound.mix(v.duration, cues, voice, song(v), music_level=v.music_level)
    return {**sound.master(tracks, out), "cues": len(cues), "voice": bool(voice)}


def preview(style: str, seconds: float, out: Path) -> float:
    """A style of music on its own, as an mp3, arranged as in a video of that length: to choose it by ear. Returns its seconds."""
    v = Video("preview", music=style)
    v.scene(beats=4 * max(1, round(seconds * v.bpm / 240)))
    wav = out.with_suffix(".wav")
    sound.master({"music": song(v)}, wav)
    r = subprocess.run([ffmpeg(), "-y", "-v", "error", "-i", str(wav), "-b:a", "160k", str(out)], check=False, capture_output=True, text=True)
    wav.unlink()
    if r.returncode:
        raise RuntimeError(f"ffmpeg could not write {out}: {r.stderr.strip()}")
    return v.duration


# ----------------------------------------------------------------------------- picture
def engine(v: Video, quality: str = "draft") -> Engine:
    k, samples, *_ = QUALITY[quality]
    return Engine(round(v.width * k) // 2 * 2, round(v.height * k) // 2 * 2, samples=samples, shadow_size=2048 if quality == "final" else 1024)


def _encode(v: Video, a: int, b: int, quality: str, out: Path, say=None) -> None:
    e = engine(v, quality)
    _, _, crf, preset = QUALITY[quality]
    cmd = [ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{e.W}x{e.H}", "-r", str(v.fps), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264",
           "-crf", str(crf), "-preset", preset, "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-threads", "2", str(out)]
    with tempfile.TemporaryFile() as err:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=err)
        try:
            for n in range(a, b):
                p.stdin.write(v.frame(n / v.fps, e).tobytes())
                if say:
                    say(n - a + 1)
            p.stdin.close()
        except BrokenPipeError:
            pass
        if p.wait():
            err.seek(0)
            raise RuntimeError(f"ffmpeg failed: {err.read().decode(errors='replace')[-400:]}")


def render(folder: str | Path, *, quality: str = "draft", span: tuple[float, float] | None = None, workers: int | None = None, out: str | Path | None = None, tell=print) -> Path:
    """The whole video, or the seconds of `span`. The frames are shared between processes: each one draws a stretch of the video."""
    v = load(folder)
    build = v.folder / "build"
    build.mkdir(parents=True, exist_ok=True)
    a, b = (0, v.frames) if span is None else (max(0, round(span[0] * v.fps)), min(v.frames, round(span[1] * v.fps)))
    if b <= a:
        raise RuntimeError(f"nothing to render: the video lasts {v.duration:.1f} s")
    if quality == "final" and (bad := [str(p) for p in check(v) if COVERED in p.text]):   # not even with --force: it would be published
        raise RuntimeError("\n".join([*bad, "no final video while something is under what the apps draw: move it inside the free part (`frame --zones` shows it)"]))
    t0 = time.time()
    info = audio(v, build / "audio.wav")
    cpus = os.cpu_count() or 2
    n = workers or max(1, min(cpus // 2, (b - a) // 60 + 1))
    target = Path(out) if out else build / (f"{v.name}.mp4" if quality == "final" and span is None else f"{v.name}-{quality if span is None else 'part'}.mp4")
    target.parent.mkdir(parents=True, exist_ok=True)
    tell(f"{(b - a) / v.fps:.1f} s, {b - a} frames, {quality}, {n} process(es)")
    cuts = [a + (b - a) * i // n for i in range(n + 1)]
    with tempfile.TemporaryDirectory(dir=build) as tmp:
        parts = [Path(tmp) / f"{i}.mp4" for i in range(n)]
        env = {**os.environ, "NUMBA_NUM_THREADS": str(max(1, cpus // n))}
        jobs = []
        for i, f in enumerate(parts):
            log = open(Path(tmp) / f"{i}.log", "w+", encoding="utf-8")        # noqa: SIM115
            jobs.append((subprocess.Popen([sys.executable, "-m", "minecraftframes.render", str(folder), str(cuts[i]), str(cuts[i + 1]), quality, str(f)], env=env, stdout=log, stderr=subprocess.STDOUT), log))
        shown = 0.0
        try:
            while any(j.poll() is None for j, _ in jobs):
                time.sleep(0.5)
                if any(j.poll() not in (None, 0) for j, _ in jobs):
                    break
                if time.time() - shown > 15:
                    shown = time.time()
                    done = sum(_last(Path(tmp) / f"{i}.log") for i in range(n))
                    if done:
                        tell(f"  {done}/{b - a} frames, {time.time() - t0:.0f} s")
        finally:
            for j, _ in jobs:
                if j.poll() is None and any(x.poll() not in (None, 0) for x, _ in jobs):
                    j.terminate()
            for j, log in jobs:
                j.wait()
                log.close()
        for i, (j, _) in enumerate(jobs):
            if j.returncode > 0:
                raise RuntimeError("a stretch failed:\n" + (Path(tmp) / f"{i}.log").read_text(encoding="utf-8")[-1500:])
        (Path(tmp) / "list.txt").write_text("".join(f"file '{f.name}'\n" for f in parts), encoding="utf-8")
        r = subprocess.run([ffmpeg(), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(Path(tmp) / "list.txt"), "-ss", f"{a / v.fps:.4f}", "-t", f"{(b - a) / v.fps:.4f}", "-i",
                            str(build / "audio.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(target)], capture_output=True, text=True, check=False)
        if r.returncode:
            raise RuntimeError(f"ffmpeg could not join the video: {r.stderr[-400:]}")
    loud = f"{info['lufs']:.1f} LUFS" if info["lufs"] is not None else "silent"
    tell(f"{target}  ({target.stat().st_size / 1e6:.1f} MB, {loud}, {time.time() - t0:.0f} s)")
    return target


def light(src: Path, megabytes: float = 6.6) -> Path:
    """A copy that weighs less than `megabytes`, at 720 wide: Google Drive takes about 7 MB from an agent. The good one stays beside it."""
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(src)], capture_output=True, text=True, check=False)
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    if not m:
        raise RuntimeError(f"{src} is not a video: render it first with --final")
    seconds = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    rate = int(megabytes * 8e6 / seconds * 0.97 - 128_000)
    if rate < 250_000:
        raise RuntimeError(f"{seconds:.0f} s do not fit in {megabytes:g} MB with a picture worth seeing: upload {src} by hand")
    out = src.with_name(f"{src.stem}-light.mp4")
    with tempfile.TemporaryDirectory() as tmp:
        base = [ffmpeg(), "-v", "error", "-y", "-i", str(src), "-vf", "scale=720:-2:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-b:v", str(rate), "-passlogfile", str(Path(tmp) / "x")]
        for end in (["-pass", "1", "-an", "-f", "null", os.devnull], ["-pass", "2", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)]):
            r = subprocess.run([*base, *end], capture_output=True, text=True, check=False)
            if r.returncode:
                raise RuntimeError(f"ffmpeg failed: {r.stderr[-400:]}")
    return out


def gifs(folder: str | Path, *, scenes: list[int] | None = None, span: tuple[float, float] | None = None, width: int = 360, fps: int = 12, out: str | Path | None = None, tell=print) -> list[Path]:
    """Animated GIFs: one of `span`, or one for each scene. They repeat for ever, and have no sound."""
    v = load(folder)
    into = Path(out) if out else v.folder / "build"
    into.mkdir(parents=True, exist_ok=True)
    if bad := [n for n in scenes or [] if not 1 <= n <= len(v.scenes)]:
        raise RuntimeError(f"no scene {bad[0]}: the video has {len(v.scenes)}")
    if span:
        jobs = [(into / f"{v.name}-{span[0]:g}-{min(span[1], v.duration):g}.gif", span)]
    else:
        jobs = [(into / f"{v.name}-{f'{n:02d}'}.gif", (s.start, s.start + s.seconds)) for n, s in enumerate(v.scenes, 1) if not scenes or n in scenes]
    colours, dither = (200, "bayer:bayer_scale=4") if width >= 300 else (128, "none")      # a small one is for a page with many: it has to weigh little
    look = f"fps={fps},scale={width}:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors={colours}:stats_mode=full[p];[b][p]paletteuse=dither={dither}:diff_mode=rectangle"
    with tempfile.TemporaryDirectory(dir=into) as tmp:
        clip = render(folder, span=(min(a for _, (a, _) in jobs), max(b for _, (_, b) in jobs)), out=Path(tmp) / "clip.mp4", quality="draft", tell=tell)
        first = min(a for _, (a, _) in jobs)
        for f, (a, b) in jobs:
            r = subprocess.run([ffmpeg(), "-v", "error", "-y", "-ss", f"{a - first:.4f}", "-t", f"{min(b, v.duration) - a:.4f}", "-i", str(clip), "-an", "-filter_complex", look, "-loop", "0", str(f)],
                               capture_output=True, text=True, check=False)
            if r.returncode:
                raise RuntimeError(f"ffmpeg failed: {r.stderr[-400:]}")
    return [f for f, _ in jobs]


def _last(log: Path) -> int:
    lines = log.read_text(encoding="utf-8").split()
    return int(lines[-1]) if lines and lines[-1].isdigit() else 0


def _name(t: float) -> str:
    return f"{t:06.2f}".replace(".", "_")


def frame(folder: str | Path, times: list[float], *, quality: str = "draft", out: str | Path | None = None, zones: bool = False) -> list[Path]:
    v = load(folder)
    if bad := [t for t in times if not 0 <= t <= v.duration]:
        raise RuntimeError(f"no second {bad[0]:g}: the video lasts {v.duration:.2f} s")
    e, files = engine(v, quality), []
    for t in times:
        t = min(max(t, 0.0), v.duration - 1 / v.fps)
        p = Path(out) if out and len(times) == 1 else v.folder / "build" / f"frame-{_name(t)}.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        im = v.frame(t, e)
        if zones:
            overlay.draw_zones(overlay.Canvas(im))
        Image.fromarray(im).save(p)
        files.append(p)
    return files


def sheet(folder: str | Path, *, count: int = 12, scene: int | None = None, span: tuple[float, float] | None = None, columns: int | None = None, out: str | Path | None = None, zones: bool = False) -> Path:
    """Many instants in one picture, each with its second: the cheapest way to see a whole video."""
    v = load(folder)
    if scene is not None:
        if not 1 <= scene <= len(v.scenes):
            raise RuntimeError(f"no scene {scene}: the video has {len(v.scenes)}")
        s = v.scenes[scene - 1]
        a, b = s.start, s.start + s.seconds
    else:
        a, b = span or (0.0, v.duration)
        if a >= v.duration:
            raise RuntimeError(f"no second {a:g}: the video lasts {v.duration:.2f} s")
        b = min(b, v.duration)
    e = Engine(270 * 2, 480 * 2, samples=1, shadow_size=1024)
    k = Engine(*(round(x * 540 / v.width) // 2 * 2 for x in (v.width, v.height)), samples=1, shadow_size=1024) if v.width * 16 != v.height * 9 else e
    cells = []
    for i in range(count):
        t = min(a + (b - a) * (i + 0.5) / count, v.duration - 1 / v.fps)
        im = v.frame(t, k)
        if zones:
            overlay.draw_zones(overlay.Canvas(im))
        im = np.array(Image.fromarray(im).resize((k.W * 2 // 3, k.H * 2 // 3), Image.LANCZOS))
        c = overlay.Canvas(im)
        c.rect(0, 0, 92, 24, "#000000", 0.75)
        c.paste(overlay.line_art(f"{t:.2f}", 2, "#FFFFFF"), 2, -2)
        cells.append(im)
    cols = columns or min(count, max(1, math.ceil(math.sqrt(count * v.height / v.width))) if v.height > v.width else math.ceil(math.sqrt(count)))
    cols = min(cols + (cols < count <= 12 and count % cols > 0 and count % (cols + 1) == 0), 6)
    cells += [np.zeros_like(cells[0])] * (-len(cells) % cols)
    img = np.concatenate([np.concatenate(cells[i : i + cols], 1) for i in range(0, len(cells), cols)], 0)
    p = Path(out) if out else v.folder / "build" / ("sheet.jpg" if scene is None else f"sheet-{scene:02d}.jpg")
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(p, quality=88)
    return p


# ----------------------------------------------------------------------------- check
@dataclass
class Problem:
    level: str                                                                 # error or warning
    where: str
    text: str

    def __str__(self) -> str:
        return f"{self.level.upper():7} {self.where}: {self.text}"


def check(v: Video) -> list[Problem]:
    """What usually spoils a video and is not seen in the code. It reads the geometry, it does not draw."""
    out: list[Problem] = []
    if v.duration > 180:
        out.append(Problem("warning", "video", f"lasts {v.duration:.0f} s: YouTube Shorts takes 180 at most"))
    if isinstance(v.music, (str, Path)):
        from minecraftframes.music.song import STYLES

        if v.music not in STYLES:
            try:
                _music_file(v)
            except RuntimeError as e:
                out.append(Problem("error", "video", str(e)))
    code = v.folder / "video.py" if v.folder else None
    if code and code.is_file() and re.search(r"(?m)^EJEMPLO\s*=\s*True", code.read_text(encoding="utf-8")):
        out.append(Problem("warning", "video", "it still has the example texts of its template: write yours and delete the line EJEMPLO = True"))
    if v.heard and not v.heard.sure:
        out.append(Problem("warning", "video", f"the tempo of {v.music} is not clear, {v.bpm:g} bpm is a guess: ask the person and write Video(..., bpm=...)"))
    for i, s in enumerate(v.scenes, 1):
        found: dict[str, tuple[float, Problem]] = {}

        def add(level: str, key: str, t: float, text: str, i=i, s=s, found=found) -> None:
            found.setdefault(key, (t, Problem(level, f"scene {i}, {s.start + t:.2f} s", text)))

        if s.world is None and s.sky_colour is None and s.dimension != "void":
            add("warning", "noworld", 0, "it has no world: only sky is seen (s.world = World.terrain('plains'))")
        times = np.arange(0, s.seconds, 0.2)
        seen: dict[int, bool] = {}
        for t in times:
            t = float(t)
            _camera(s, t, add)
            for n, x in enumerate(s.things):
                if x.visible(t):
                    seen[n] = seen.get(n, False) or _on_screen(s, x, t)
                    _buried(s, x, t, add)
        for n, x in enumerate(s.things):
            if n in seen and not seen[n] and not getattr(x, "extra", False):
                add("warning", f"unseen{n}", 0, f"{_who(x)} is never inside the picture")
        for t in (float(a) for a in times):
            _overlays(s, t, add)
            _covers(s, t, add)
        for o in s.overlays:
            if o.start >= s.seconds:
                add("error", f"late{id(o)}", s.seconds, f"{o.name} begins at {o.start:.2f} s of the scene, which lasts {s.seconds:.2f}")
            elif o.end <= o.start:
                add("error", f"never{id(o)}", o.start, f"{o.name} is never seen: it begins at {o.start:.2f} s and ends at {o.end:.2f}")
            elif (last := max(o.rows, default=o.start)) >= min(o.end, s.seconds) - 0.3:
                add("warning", f"row{id(o)}", last, f"{o.name}: its last row appears at {last:.2f} s of the scene and there is no time to read it (it ends at {min(o.end, s.seconds):.2f}): lower `every` or lengthen the scene")
        for n, x in enumerate(s.things):
            if getattr(x, "extra", False):                                     # the inhabitants of a stage come and go for ever
                continue
            late = [(a[0], a[2]) for a in getattr(x, "acts", ())] + [(k[0], "movement") for k in x.path.keys]
            if late := [k for k in late if s.seconds <= k[0] < 1e8]:
                t, what = min(late)
                add("warning", f"late{n}", s.seconds, f"{_who(x)}: its {what} begins at {t:.2f} s of the scene, which lasts {s.seconds:.2f}: it is not seen")
        for t, name, *_ in s.cues:
            if t >= s.seconds:
                add("warning", f"cue{name}", s.seconds, f"the sound {name} is at {t:.2f} s of the scene, which lasts {s.seconds:.2f}: it is not heard")
        out += [p for _, p in sorted(found.values(), key=lambda x: x[0])]
    said = [n + 1 for n in range(len(v.script)) if n + 1 not in v.narration.recorded]
    if said:
        out.append(Problem("warning", "voice", f"{len(said)} of {len(v.script)} scenes that speak have no recording: they are silent and their times are estimated"))
    return out


def _who(x: Thing) -> str:
    return getattr(x, "kind", None) or getattr(x, "name", None) or type(x).__name__.lower()


def _camera(s: Scene, t: float, add) -> None:
    w = s.world
    if w is None:
        return
    eye, look, *_ = s.camera.view(t, still=True)
    if w._cell(eye) is None:
        if w.rooms:
            return
        o, z = w.origin, w.size
        if eye[1] >= o[1] and not (eye[1] > o[1] + z[1] and o[0] <= eye[0] < o[0] + z[0] and o[2] <= eye[2] < o[2] + z[2]):
            add("warning", "outside", t, "the camera is outside the world: its edge may be seen (use a bigger `size`)")
        return
    if w.hides(eye, t):
        add("error", "inside", t, f"the camera is inside a block ({w.get(eye, t)}): move it, or w.set that block to air")
        return
    d = look - eye
    n = float(np.linalg.norm(d))
    for k in np.arange(0.3, max(n - 1.0, 0.3), 0.25):
        if w.hides(eye + d / n * k, t):
            add("warning", "covered", t, f"{w.get(eye + d / n * k, t)} is between the camera and what it looks at")
            break


def _on_screen(s: Scene, x: Thing, t: float) -> bool:
    for h in (0.1, 0.5, 0.9):
        a, b, d = s.on_screen(x.pos(t) + (0, x.height * x.size(t) * h, 0), t)
        if d > 0 and 0 <= a <= 1 and 0 <= b <= 1:
            return True
    return False


def _buried(s: Scene, x: Thing, t: float, add) -> None:
    if s.world is None or not isinstance(x, Actor) or x.ride:
        return
    p = x.pos(t) + (0, min(0.6, x.height * 0.5) * x.size(t), 0)
    if s.world.hides(p, t) and not s.world._free(p, t):
        add("error", f"buried{id(x)}", t, f"{_who(x)} is inside {s.world.get(x.pos(t) + (0, 0.5, 0), t)}: change its place, or give (x, z) so that it stands on the ground")


def _covers(s: Scene, t: float, add) -> None:
    """A card of news over another text: one of them is not read."""
    on = [o for o in [*s.overlays, *s.subtitles()] if o.start <= t < o.end and o.box]
    for i, a in enumerate(on):
        for b in on[i + 1 :]:
            if not (a.solid or b.solid):
                continue
            p, q = a.box(t - a.start), b.box(t - b.start)
            if min(p[2], q[2]) - max(p[0], q[0]) > 8 and min(p[3], q[3]) - max(p[1], q[1]) > 8:
                add("warning", f"over{id(a)}{id(b)}", t, f"{a.name} and {b.name} are one over the other: change the y of one, or its `at` and `until`")


COVERED = "goes under what the apps draw over the video"


def _overlays(s: Scene, t: float, add) -> None:
    on = [o for o in [*s.overlays, *s.subtitles()] if o.start <= t < o.end and o.box]
    boxes = [(o, o.box(t - o.start)) for o in on]
    left, top, right, low = overlay.SAFE
    for o, (a, b, c, d) in boxes:
        right = overlay.right_edge(d)
        if a < left - 8 or c > right + 8 or b < top - 8 or d > low + 8:
            add("error", f"safe{o.name}", t, f"{o.name} {COVERED}, see it with `frame --zones` ({a:.0f},{b:.0f} to {c:.0f},{d:.0f}; free: {left},{top} to {right},{low})")
        if a < 0 or c > 1080 or b < 0 or d > 1920:
            add("error", f"cut{o.name}", t, f"{o.name} is cut by the edge: make it smaller or shorter")
        if o.name.startswith("text") and (bad := font.known(o.name[6:-1])):
            add("error", f"font{o.name}", t, f"{o.name}: the font has no {' '.join(sorted(set(bad)))}")
    for i, (o, p) in enumerate(boxes):
        for q, r in boxes[i + 1 :]:
            w, h = min(p[2], r[2]) - max(p[0], r[0]), min(p[3], r[3]) - max(p[1], r[1])
            if w > 12 and h > 12:
                add("warning", f"over{o.name}{q.name}", t, f"{o.name} and {q.name} are one over the other")


if __name__ == "__main__":
    where, first, last, how, file = sys.argv[1:]
    _encode(load(where), int(first), int(last), how, Path(file), say=lambda n: print(n, flush=True) if n % 10 == 0 else None)
