"""The narration: what each scene says, when each word is heard, and the recording.

Without a recording the words get plausible times, so that the video can be written and seen before the voice exists.
`audio/voice.*` is one recording of the whole script; `audio/scene-01.*`, `scene-02.*`... are one for each scene that speaks.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import asdict
from pathlib import Path

from minecraftframes.align import Word, align_script, estimate_words

EXT = (".wav", ".mp3", ".m4a", ".ogg", ".opus", ".flac", ".aac", ".webm")
VOICES = {"es": "es-MX-JorgeNeural", "en": "en-US-GuyNeural", "pt": "pt-BR-AntonioNeural"}
TAIL = 0.15


def digest(text: str) -> str:
    return hashlib.sha1(" ".join(text.split()).encode()).hexdigest()[:12]


def _find(folder: Path, stem: str) -> Path | None:
    return next((folder / f"{stem}{e}" for e in EXT if (folder / f"{stem}{e}").is_file()), None)


def _stamp(f: Path) -> str:
    return hashlib.sha1(f.read_bytes()).hexdigest()[:12]


class Narration:
    """The times of the words of every scene, kept in build/words.json until the text or the recording change."""

    def __init__(self, folder: Path | None) -> None:
        self.folder = folder
        self.memory = folder / "build" / "words.json" if folder else None
        self.known: dict = {}
        if self.memory and self.memory.is_file():
            self.known = json.loads(self.memory.read_text(encoding="utf-8"))
        self.recorded: set[int] = set()

    def scene(self, n: int, text: str) -> tuple[list[Word], float, Path | None]:
        """(words with seconds of the scene, how long it speaks, its recording) of the scene that speaks in place n (from 1)."""
        if self.folder:
            audio = self.folder / "audio"
            f = _find(audio, f"scene-{n:02d}") or _find(self.folder / "build" / "voice", f"scene-{n:02d}")
            if f:
                key = f"{digest(text)}-{_stamp(f)}"
                if key not in self.known:
                    words = align_script(f, text)
                    self.known[key] = [asdict(w) for w in words]
                    self.memory.parent.mkdir(parents=True, exist_ok=True)
                    self.memory.write_text(json.dumps(self.known, ensure_ascii=False), encoding="utf-8")
                self.recorded.add(n)
                words = [Word(**w) for w in self.known[key]]
                return words, words[-1].end + TAIL, f
        words = estimate_words(text, wpm=165)
        return words, words[-1].end + TAIL if words else 0.0, None


def split_recording(folder: Path, scenes: list[str]) -> list[Path]:
    """Cut audio/voice.* in one file for each scene, in the silences between them."""
    from minecraftframes.sound import SR, _write, read_audio

    f = _find(folder / "audio", "voice")
    if not f:
        raise RuntimeError(f"no recording: put it in {folder / 'audio'} as voice.wav (or .mp3, .m4a...), or one for each scene as scene-01.wav")
    script = "\n\n".join(s if re.search(r"[.!?…]\s*$", s) else s.rstrip() + "." for s in scenes)
    words = align_script(f, script)
    counts = [len(estimate_words(s)) for s in scenes]
    if sum(counts) != len(words):
        raise RuntimeError("the words of the script and those of the recording cannot be matched: give one file for each scene (audio/scene-01.wav...)")
    x, out, i = read_audio(f), [], 0
    for n, c in enumerate(counts, 1):
        a, b = words[i].start, words[i + c - 1].end
        before = words[i - 1].end if i else max(0.0, a - 0.2)
        after = words[i + c].start if i + c < len(words) else b + 0.4
        lo, hi = max(a - 0.12, (before + a) / 2), min(b + 0.25, (b + after) / 2)
        p = folder / "build" / "voice" / f"scene-{n:02d}.wav"
        _write(p, x[round(lo * SR) : round(hi * SR)])
        out.append(p)
        i += c
    return out


def synthesize(folder: Path, scenes: list[str], language: str = "es", voice: str | None = None, rate: str = "+8%") -> list[Path]:
    """A test voice with edge-tts (free, online). To try timings and animation before the real recording."""
    from urllib.request import getproxies, proxy_bypass

    host = "speech.platform.bing.com"
    try:
        import edge_tts
        from aiohttp import ClientError
        from edge_tts.exceptions import EdgeTTSException
    except ImportError as exc:
        raise RuntimeError("edge-tts is not installed: run `python -m minecraftframes setup`") from exc
    if ca := os.environ.get("SSL_CERT_FILE"):
        from edge_tts import network

        network.SSL_CTX.load_verify_locations(ca)
    name = voice or VOICES.get(language.split("-")[0])
    if not name:
        raise RuntimeError(f"no default voice for {language!r}: choose one of `edge-tts --list-voices` and pass --voice")
    proxy = None if proxy_bypass(host) else getproxies().get("https")
    out = []
    for n, text in enumerate(scenes, 1):
        p = folder / "build" / "voice" / f"scene-{n:02d}.mp3"
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".part")
        try:
            edge_tts.Communicate(text, name, rate=rate, proxy=proxy).save_sync(str(tmp))
        except (EdgeTTSException, ClientError, OSError) as exc:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"the test voice needs internet access to {host}, and it failed ({type(exc).__name__}). The video still works: without a voice its times are estimated, "
                               "or put a recording in audio/voice.wav") from exc
        p.with_suffix(".wav").unlink(missing_ok=True)
        tmp.replace(p)
        out.append(p)
    return out
