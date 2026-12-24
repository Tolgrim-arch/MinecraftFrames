"""Audio I/O: format conversion (ffmpeg) and PCM analysis helpers (stdlib only)."""

from __future__ import annotations

import array
import math
import subprocess
import wave
from pathlib import Path

from minecraftframes.tools import require

FORMATS = {
    "wav": ["-c:a", "pcm_s16le"],
    "mp3": ["-c:a", "libmp3lame", "-q:a", "2"],
    "m4a": ["-c:a", "aac", "-b:a", "192k"],
    "aac": ["-c:a", "aac", "-b:a", "192k"],
    "ogg": ["-c:a", "libvorbis", "-q:a", "5"],
    "opus": ["-c:a", "libopus", "-b:a", "128k"],
    "flac": ["-c:a", "flac"],
}


def _ffmpeg() -> str:
    return require("ffmpeg")


def convert(src: str | Path, dst: str | Path, *, sample_rate: int | None = None, mono: bool = False,
            normalize: bool = False, start: float | None = None, duration: float | None = None) -> Path:
    """Convert any audio/video file ffmpeg can read into the format implied by `dst`'s extension."""
    dst = Path(dst)
    fmt = dst.suffix.lower().lstrip(".")
    if fmt not in FORMATS:
        raise ValueError(f"unsupported output format {fmt!r}; use one of {sorted(FORMATS)}")
    cmd = [_ffmpeg(), "-v", "error", "-y"]
    if start is not None:
        cmd += ["-ss", str(start)]
    cmd += ["-i", str(src), "-vn"]
    if duration is not None:
        cmd += ["-t", str(duration)]
    if sample_rate:
        cmd += ["-ar", str(sample_rate)]
    if mono:
        cmd += ["-ac", "1"]
    if normalize:
        cmd += ["-af", "loudnorm=I=-14:TP=-1.0:LRA=11"]  # social-media loudness target
    cmd += FORMATS[fmt] + [str(dst)]
    subprocess.run(cmd, check=True)
    return dst


def probe_duration(path: str | Path) -> float:
    p = Path(path)
    if p.suffix.lower() == ".wav":
        with wave.open(str(p)) as w:
            return w.getnframes() / w.getframerate()
    out = subprocess.run([require("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def load_pcm(path: str | Path, *, sample_rate: int = 16000, force: bool = False) -> tuple[array.array, int]:
    """Mono 16-bit samples. Non-WAV (or non-mono/16-bit) input is converted with ffmpeg first."""
    p = Path(path)
    try:
        if force:
            raise wave.Error("resample requested")
        with wave.open(str(p)) as w:
            if w.getnchannels() == 1 and w.getsampwidth() == 2:
                data = array.array("h")
                data.frombytes(w.readframes(w.getnframes()))
                return data, w.getframerate()
    except (wave.Error, EOFError):
        pass
    raw = subprocess.run([_ffmpeg(), "-v", "error", "-i", str(p), "-ac", "1", "-ar", str(sample_rate), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    data = array.array("h")
    data.frombytes(raw)
    return data, sample_rate


def envelopes(samples: array.array, sr: int, hop: float = 0.01) -> tuple[list[float], list[float]]:
    """Per-hop (default 10 ms) loudness in dB and a 'voicing' envelope.

    The voicing envelope is energy of a crude low band (one-pole low-pass, ~1 kHz) which peaks on vowels:
    good enough to find syllable nuclei without numpy.
    """
    n = max(1, int(sr * hop))
    a = math.exp(-2 * math.pi * 1000 / sr)
    lp = 0.0
    db, voc = [], []
    for i in range(0, len(samples) - n + 1, n):
        e = v = 0.0
        for s in samples[i:i + n]:
            x = s / 32768.0
            lp = (1 - a) * x + a * lp
            e += x * x
            v += lp * lp
        db.append(10 * math.log10(e / n + 1e-10))
        voc.append(v / n)
    return db, voc


def smooth(xs: list[float], w: int) -> list[float]:
    if w <= 1:
        return list(xs)
    out, acc, q = [], 0.0, []
    half = w // 2
    pad = [xs[0]] * half + list(xs) + [xs[-1]] * half
    for i, x in enumerate(pad):
        acc += x
        q.append(x)
        if len(q) > w:
            acc -= q.pop(0)
        if i >= w - 1:
            out.append(acc / len(q))
    return out[: len(xs)]


def frame_features(samples: array.array, sr: int, hop: float = 0.01) -> list[tuple[float, float, float]]:
    """Per hop: (energy dB, low-band share, high-band share).

    low = one-pole low-pass (~900 Hz) energy / total; high = second-difference (pre-emphasis^2) energy / total,
    both as ratios so they are loudness independent. Stdlib only.
    """
    n = max(1, int(sr * hop))
    a = math.exp(-2 * math.pi * 900 / sr)
    lp = p1 = p2 = 0.0
    out = []
    for i in range(0, len(samples) - n + 1, n):
        e = lo = hi = 0.0
        for s in samples[i:i + n]:
            x = s / 32768.0
            lp = (1 - a) * x + a * lp
            d2 = x - 2 * p1 + p2
            p2, p1 = p1, x
            e += x * x
            lo += lp * lp
            hi += d2 * d2
        e += 1e-10
        out.append((10 * math.log10(e / n), lo / e, hi / (4 * e)))
    return out
