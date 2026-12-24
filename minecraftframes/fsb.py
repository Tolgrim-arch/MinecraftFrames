"""The sounds of the game: FSB5 files (FMOD) with one mono or stereo sample, in FADPCM or PCM16. Decoded here, without FMOD."""

from __future__ import annotations

import struct

import numpy as np
from numba import njit

RATES = {1: 8000, 2: 11000, 3: 11025, 4: 16000, 5: 22050, 6: 24000, 7: 32000, 8: 44100, 9: 48000, 10: 96000}
CHANNELS = {0: 1, 1: 2, 2: 6, 3: 8}


@njit(cache=True)
def _fadpcm(raw: np.ndarray, channels: int) -> np.ndarray:
    C1 = (0, 60, 122, 115, 98, 0, 0)
    C2 = (0, 0, 60, 52, 55, 0, 0)
    frames = len(raw) // 140 // channels
    out = np.zeros((frames * 256, channels), np.int16)
    for f in range(frames):
        for c in range(channels):
            p = (f * channels + c) * 140
            h1 = np.int64(np.int16(raw[p + 8] | (np.int64(raw[p + 9]) << 8)))
            h2 = np.int64(np.int16(raw[p + 10] | (np.int64(raw[p + 11]) << 8)))
            n = f * 256
            for i in range(8):
                co = ((raw[p + i // 2] >> (4 * (i % 2))) & 15) % 7
                sh = 22 - ((raw[p + 4 + i // 2] >> (4 * (i % 2))) & 15)
                for j in range(32):
                    b = (np.int64(raw[p + 12 + 16 * i + j // 2]) >> (4 * (j % 2))) & 15
                    if b > 7:
                        b -= 16
                    s = ((b << 28) >> sh) - h2 * C2[co] + h1 * C1[co]
                    s = max(-32768, min(32767, s >> 6))
                    out[n, c] = s
                    n += 1
                    h2, h1 = h1, s
    return out


def decode(blob: bytes) -> tuple[np.ndarray, int]:
    """(samples as float (n, channels), rate)."""
    if blob[:4] != b"FSB5":
        raise ValueError("not an FSB5 file")
    version, _count, heads, names, size, codec = struct.unpack_from("<6I", blob, 4)
    base = 60 if version == 1 else 64
    word = struct.unpack_from("<Q", blob, base)[0]
    more, rate = word & 1, RATES.get(word >> 1 & 15, 44100)
    channels, samples = CHANNELS[word >> 5 & 3], word >> 34
    p = base + 8
    while more:                                                                # extra chunks: 1 = channels, 2 = rate
        c = struct.unpack_from("<I", blob, p)[0]
        more, length, kind = c & 1, c >> 1 & 0xFFFFFF, c >> 25
        if kind == 1:
            channels = blob[p + 4]
        elif kind == 2:
            rate = struct.unpack_from("<I", blob, p + 4)[0]
        p += 4 + length
    body = np.frombuffer(blob, np.uint8, offset=base + heads + names)
    body = body[:size]
    if codec == 16:
        pcm = _fadpcm(body, channels)
    elif codec == 2:
        pcm = body[: len(body) // (2 * channels) * 2 * channels].view("<i2").reshape(-1, channels)
    else:
        raise ValueError(f"FSB codec {codec} is not supported")
    return pcm[:samples].astype(np.float64) / 32768, rate
