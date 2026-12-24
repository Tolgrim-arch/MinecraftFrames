"""The sound of a video: the real sounds of the game, original music, and the voice, mixed at the loudness of social networks."""

from __future__ import annotations

import json
import math
import re
import subprocess
import wave
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from minecraftframes import assets, fsb
from minecraftframes.tools import ffmpeg

SR = 44100
LUFS = -14.0
SYNTH = "synth:"


@dataclass
class Cue:
    at: float
    name: str
    volume: float = 1.0
    pitch: float = 1.0
    pan: float = 0.0
    note: float = 440.0


@lru_cache(maxsize=1)
def definitions() -> dict:
    return assets.data("sounds/sound_definitions.json")["sound_definitions"]


def _files(name: str) -> list[tuple[str, float, float]]:
    out = []
    for s in definitions()[name]["sounds"]:
        s = {"name": s} if isinstance(s, str) else s
        if assets.path(s["name"] + ".fsb").is_file():
            out.append((s["name"], float(s.get("volume", 1.0)), float(s["pitch"]) if isinstance(s.get("pitch"), (int, float)) else 1.0))
    return out


def check_name(name: str) -> str:
    """The name of a sound, or an error that says which one it could be."""
    if name.startswith(SYNTH):
        from minecraftframes.music import synth

        if name[len(SYNTH) :] not in synth.EVENTS:
            raise ValueError(assets.suggest(name[len(SYNTH) :], synth.EVENTS, "synth"))
        return name
    if name in definitions() and _files(name):
        return name
    if name.startswith("dig."):                                                # families of blocks without a sound of their own
        return "dig.stone"
    raise ValueError(assets.suggest(name, [n for n in definitions() if _files(n)], "sound"))      # some are named and their file does not come


def mob_sound(kind: str, event: str) -> str | None:
    ents = assets.data("sounds.json")["entity_sounds"]["entities"]
    e = ents.get(kind) or ents.get(kind.replace("_v2", "")) or {}
    ev = e.get("events", {})
    v = ev.get(event) or (ev.get("say") or ev.get("ambient.in.water") or ev.get("ambient.in.air")) if event == "ambient" else ev.get(event)
    if v is None and "variants" in e:
        v = e["variants"].get("map", {}).get("default", {}).get("events", {}).get(event)
    v = v.get("sound") if isinstance(v, dict) else v
    if kind == "player" and event == "hurt":
        v = "game.player.hurt" if "game.player.hurt" in definitions() else "random.hurt"
    if kind == "creeper" and event == "ambient":                               # a creeper has no voice of its own when it is calm
        return "mob.creeper.say"
    return v if v and v in definitions() and _files(v) else None


@lru_cache(maxsize=256)
def load(file: str) -> np.ndarray:
    x, rate = fsb.decode(assets.path(file + ".fsb").read_bytes())
    return resample(x.mean(1), rate / SR)


def resample(x: np.ndarray, step: float) -> np.ndarray:
    if abs(step - 1) < 1e-6:
        return x
    n = int(len(x) / step)
    return np.interp(np.arange(n) * step, np.arange(len(x)), x)


def sample(cue: Cue, seed: int) -> np.ndarray:
    r = np.random.default_rng(seed)
    if cue.name.startswith(SYNTH):
        from minecraftframes.music import synth

        return synth.EVENTS[cue.name[len(SYNTH) :]](cue.note * cue.pitch, 0.6, r) * 0.6 * cue.volume
    files = _files(cue.name)
    f, vol, pitch = files[int(r.integers(len(files)))]
    x = resample(load(f), cue.pitch * pitch)
    e = np.abs(x)
    loud = math.sqrt(float((x[e > 0.1 * e.max()] ** 2).mean())) if len(x) and e.max() > 0 else 1.0
    gain = min(0.2 / loud, 1.8 / float(e.max() or 1.0), 20.0)                 # the files of the game go from a whisper to a roar: all to the same strength, and `volume` decides
    return np.tanh(x * gain) * math.sqrt(vol) * cue.volume


def read_audio(path: Path) -> np.ndarray:
    """Any file that ffmpeg reads, as (n, 2)."""
    r = subprocess.run([ffmpeg(), "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=False)
    if r.returncode:
        raise RuntimeError(f"cannot read {path}: {r.stderr.decode(errors='replace').strip()[-200:]}")
    return np.frombuffer(r.stdout, "<f4").reshape(-1, 2).astype(np.float64)


def _follow(x: np.ndarray, attack: float, release: float) -> np.ndarray:
    """How strong a sound is, 0..1, by steps of 10 ms: to lower the music under it."""
    hop = SR // 100
    n = len(x) // hop
    e = np.sqrt((x[: n * hop].reshape(n, -1) ** 2).mean(1))
    out, v = np.empty(n), 0.0
    for i, a in enumerate(e):
        k = attack if a > v else release
        v += (a - v) * min(1.0, 0.01 / k)
        out[i] = v
    return np.repeat(out, hop)


def mix(duration: float, cues: list[Cue], voice: list[tuple[float, Path]] = (), music: np.ndarray | None = None, *, music_level: float = 0.5, fade: float = 0.6) -> dict[str, np.ndarray]:
    """The tracks of the video, each one (n, 2), already balanced between them."""
    n = round(duration * SR)
    fx, vo, mu = (np.zeros((n, 2)) for _ in range(3))
    for i, c in enumerate(cues):
        x = sample(c, 1000 + i)
        k = round(c.at * SR)
        if k < 0:
            x, k = x[-k:], 0
        x = x[: max(0, n - k)]
        a = (max(-1.0, min(1.0, c.pan)) + 1) * math.pi / 4
        fx[k : k + len(x)] += x[:, None] * np.array([math.cos(a), math.sin(a)]) * math.sqrt(2)
    for at, f in voice:
        x = read_audio(f)
        k = round(at * SR)
        x = x[: max(0, n - k)]
        vo[k : k + len(x)] += x
    if vo.any():
        vo *= 0.13 / (np.sqrt((vo[np.abs(vo).max(1) > 0.01] ** 2).mean()) + 1e-9)
    if music is not None:
        m = np.zeros((n, 2))
        m[: min(n, len(music))] = music[:n]
        m *= 0.10 * music_level / 0.5 / (np.sqrt((m**2).mean()) + 1e-9)
        duck = np.zeros(n)
        if vo.any():
            e = _follow(vo, 0.03, 0.35)
            duck[: len(e)] = np.clip(e / 0.06, 0, 1) * 0.62
        e = _follow(fx, 0.01, 0.25)
        duck[: len(e)] = np.maximum(duck[: len(e)], np.clip(e / 0.25, 0, 1) * 0.35)
        k = min(n, round(fade * SR))
        m[-k:] *= np.linspace(1, 0, k)[:, None] ** 1.5
        mu = m * (1 - duck)[:, None]
    return {"effects": fx * 0.75, "voice": vo, "music": mu}


def master(tracks: dict[str, np.ndarray], out: Path) -> dict:
    """Write a WAV at -14 LUFS with its peaks under -1 dB, and tell what was measured."""
    x = sum(tracks.values())
    raw = out.with_suffix(".raw.wav")
    _write(raw, x / max(1.0, np.abs(x).max()))
    before = measure(raw)
    raw.unlink()
    if before["lufs"] is None or before["lufs"] < -60:
        _write(out, x)
        return {"lufs": None, "peak": 0.0}
    x = x / max(1.0, np.abs(x).max())
    for _ in range(3):                                                         # the limiter takes a little loudness away: it is given back
        y = _limit(x * 10 ** ((LUFS - before["lufs"]) / 20), 10 ** (-1.9 / 20))
        _write(out, y)
        got = measure(out)
        if got["lufs"] is None or abs(got["lufs"] - LUFS) < 0.4:
            break
        before["lufs"] -= LUFS - got["lufs"]
    return got


def _limit(x: np.ndarray, top: float) -> np.ndarray:
    peak = np.abs(x).max(1)
    need = np.minimum(1.0, top / np.maximum(peak, 1e-9))
    w = int(0.004 * SR)
    pad = np.pad(need, (w, w), constant_values=1.0)
    low = np.lib.stride_tricks.sliding_window_view(pad, 2 * w + 1).min(1)      # it starts to go down before the peak
    k = np.hanning(2 * w + 1)
    smooth = np.convolve(np.pad(low, (w, w), mode="edge"), k / k.sum(), "valid")
    return np.clip(x * np.minimum(smooth, 1.0)[:, None], -top, top)


def _write(path: Path, x: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def measure(path: Path) -> dict:
    r = subprocess.run([ffmpeg(), "-hide_banner", "-nostats", "-i", str(path), "-map", "0:a", "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True, check=False)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)
    if not m:
        return {"lufs": None, "peak": None}
    d = json.loads(m[0])
    v = float(d["input_i"])
    return {"lufs": None if math.isinf(v) else v, "peak": float(d["input_tp"])}
