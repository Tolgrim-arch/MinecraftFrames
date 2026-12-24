"""Word-level timing.

Two paths, same output (`list[Word]`):

1. **ASR + script** (`transcribe`): an optional speech recognizer (faster-whisper or vosk, if installed and
   its model is available) gives word timestamps; `match_to_script` then maps them onto the script so
   every script word has a time and its exact spelling/punctuation.
2. **Script-only forced alignment** (`align_script`), stdlib only and offline: silences are matched to the
   script's punctuation/pauses, and inside every spoken phrase the words are placed on detected syllable
   nuclei (vowel energy peaks), splitting at the energy valleys between them.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from minecraftframes.audio import envelopes, frame_features, load_pcm, smooth
from minecraftframes.text import ScriptWord, normalize, phone_classes, spoken_units, tokenize_script


def _weight(text: str) -> float:
    """Expected relative duration: syllables plus a share for consonant clusters."""
    letters = sum(c.isalnum() for c in text)
    return 0.55 * spoken_units(text) + 0.45 * letters / 2.4 + 0.25


HOP = 0.01


@dataclass
class Word:
    text: str
    start: float
    end: float
    sentence: int = 0
    pause_after: float = 0.0
    question: bool = False
    exclaim: bool = False
    source: str = "align"  # align | asr | interpolated

    @property
    def mid(self) -> float:
        return (self.start + self.end) / 2


# ----------------------------------------------------------------------------- analysis
@dataclass
class Analysis:
    db: list[float]
    voc_db: list[float]
    speech: list[bool]
    silences: list[tuple[int, int]]   # [start, end) in hops, only internal silences
    span: tuple[int, int]             # first/last speech hop
    nuclei: list[int]


def analyze(samples, sr: int, *, min_silence: float = 0.11) -> Analysis:
    db, voc = envelopes(samples, sr, HOP)
    db = smooth(db, 3)
    voc_db = smooth([10 * math.log10(v + 1e-10) for v in voc], 5)
    srt = sorted(db)
    floor = srt[int(len(srt) * 0.1)]
    peak = srt[int(len(srt) * 0.98)]
    thr = max(floor + 0.35 * (peak - floor), peak - 38)
    speech = [d > thr for d in db]
    idx = [i for i, s in enumerate(speech) if s]
    if not idx:
        raise ValueError("no speech detected in audio")
    first, last = idx[0], idx[-1]
    sil, i, ms = [], first, round(min_silence / HOP)
    while i <= last:
        if not speech[i]:
            j = i
            while j <= last and not speech[j]:
                j += 1
            if j - i >= ms:
                sil.append((i, j))
            i = j
        else:
            i += 1
    # syllable nuclei: local maxima of the voicing envelope with some prominence
    nuclei, min_gap = [], round(0.075 / HOP)
    for k in range(first + 1, last):
        if not speech[k] or not (voc_db[k] >= voc_db[k - 1] and voc_db[k] > voc_db[k + 1]):
            continue
        lo = min(voc_db[max(first, k - 12):k + 1])
        ro = min(voc_db[k:min(last, k + 12) + 1])
        if voc_db[k] - max(lo, ro) < 1.5:
            continue
        if nuclei and k - nuclei[-1] < min_gap:
            if voc_db[k] > voc_db[nuclei[-1]]:
                nuclei[-1] = k
            continue
        nuclei.append(k)
    return Analysis(db, voc_db, speech, sil, (first, last + 1), nuclei)


# ----------------------------------------------------------------------------- script-only alignment
def _phrase_breaks(words: list[ScriptWord], an: Analysis) -> list[tuple[int, int, int]]:
    """Assign silences to word gaps. Returns [(gap_after_word_index, sil_start, sil_end)]."""
    W, sils = len(words), an.silences
    units = [_weight(w.text) for w in words]
    cum = [0]
    for u in units:
        cum.append(cum[-1] + u)
    a, b = an.span
    speech_hops = (b - a) - sum(e - s for s, e in sils)
    rate = speech_hops / max(1, cum[-1])  # hops per syllable
    INF = float("inf")

    def chunk_cost(w0: int, w1: int, h0: int, h1: int) -> float:  # words [w0, w1) spoken over hops [h0, h1)
        exp = (cum[w1] - cum[w0]) * rate
        return (math.log((h1 - h0 + 1) / (exp + 1))) ** 2 * (cum[w1] - cum[w0]) ** 0.5

    def gap_bonus(k: int) -> float:  # cost of putting a silence after word k
        p = words[k].pause_after
        return -1.5 * p if p > 0 else 0.6

    S = len(sils)
    # dp[j][k]: silence j sits after word k (k in 0..W-2); prev boundary chain
    dp = [[INF] * W for _ in range(S)]
    back: list[list[tuple[int, int] | None]] = [[None] * W for _ in range(S)]
    for j, (s0, s1) in enumerate(sils):
        for k in range(W - 1):
            # start: words [0, k+1) from speech start to s0, possibly skipping earlier silences
            best, arg = chunk_cost(0, k + 1, a, s0) + gap_bonus(k) + 0.8 * j, None
            for jp in range(j):
                for kp in range(k):
                    v = dp[jp][kp]
                    if v == INF:
                        continue
                    c = v + chunk_cost(kp + 1, k + 1, sils[jp][1], s0) + gap_bonus(k) + 0.8 * (j - jp - 1)
                    if c < best:
                        best, arg = c, (jp, kp)
            dp[j][k], back[j][k] = best, arg
    # unassigned strong pauses are penalized
    strong = [k for k in range(W - 1) if words[k].pause_after >= 1.0]
    best, end = chunk_cost(0, W, a, b) + 1.5 * len(strong) + 0.8 * S, None
    for j in range(S):
        for k in range(W - 1):
            if dp[j][k] == INF:
                continue
            c = dp[j][k] + chunk_cost(k + 1, W, sils[j][1], b) + 0.8 * (S - j - 1)
            if c < best:
                best, end = c, (j, k)
    out = []
    while end is not None:
        j, k = end
        out.append((k, *sils[j]))
        end = back[j][k]
    return sorted(out)


def _place_chunk(words: list[ScriptWord], h0: int, h1: int, an: Analysis) -> list[tuple[int, int]]:
    """Split hops [h0, h1) among `words`.

    Dynamic programming over candidate boundaries (energy valleys, inner silences): each word should last
    about its syllable share of the phrase, and boundaries prefer deep valleys (consonants/pauses).
    """
    m = len(words)
    if m == 1:
        return [(h0, h1)]
    units = [_weight(w.text) for w in words]
    rate = (h1 - h0) / sum(units)
    inner_sil = [(s, e) for s, e in an.silences if h0 < s and e < h1]
    db = an.db
    cand: dict[int, float] = {}
    for h in range(h0 + 2, h1 - 2):
        w = db[max(h0, h - 6):min(h1, h + 7)]
        if db[h] <= min(w):
            depth = (max(db[max(h0, h - 10):h + 1]) + max(db[h:min(h1, h + 11)])) / 2 - db[h]
            cand[h] = min(12.0, depth)
    for s, e in inner_sil:
        cand[s] = 20.0
    for h in range(h0 + 3, h1 - 3, 4):  # sparse fallback grid so a path always exists
        cand.setdefault(h, 0.0)
    pts = sorted(cand)
    nodes = [h0, *pts, h1]
    depth = [0.0, *(cand[h] for h in pts), 0.0]
    INF = float("inf")
    N = len(nodes)
    dp = [[INF] * N for _ in range(m + 1)]
    bk = [[-1] * N for _ in range(m + 1)]
    dp[0][0] = 0.0
    for i in range(1, m + 1):
        exp = units[i - 1] * rate
        lo_d, hi_d = max(3.0, exp * 0.35), exp * 2.8 + 8
        for b in range(1, N):
            if (i == m) != (b == N - 1):
                continue
            best, arg = INF, -1
            for a in range(b - 1, -1, -1):
                d = nodes[b] - nodes[a]
                if d > hi_d:
                    break
                if d < lo_d or dp[i - 1][a] == INF:
                    continue
                c = dp[i - 1][a] + 2.0 * math.log(d / exp) ** 2 - (0.6 * depth[b] if b < N - 1 else 0.0)
                if c < best:
                    best, arg = c, a
            dp[i][b], bk[i][b] = best, arg
    if dp[m][N - 1] == INF:  # fallback: proportional split
        bounds, c = [h0], 0
        for u in units[:-1]:
            c += u
            bounds.append(h0 + round((h1 - h0) * c / sum(units)))
        bounds.append(h1)
    else:
        bounds, b = [h1], N - 1
        for i in range(m, 0, -1):
            b = bk[i][b]
            bounds.append(nodes[b])
        bounds.reverse()
    spans = []
    for i in range(m):
        s, e = bounds[i], bounds[i + 1]
        for ss, se in inner_sil:  # a word does not own the pause that follows it
            if s <= ss < e and se <= e:
                e = ss
        spans.append((s, max(e, s + 3)))
    return spans


# ----------------------------------------------------------------------------- phone-class HMM (Viterbi)
def _emissions(feats: list[tuple[float, float, float]]) -> list[dict[str, float]]:
    """Log-likelihood-like scores of every broad phone class for each frame (file-normalized features)."""
    def pct(xs: list[float], q: float) -> float:
        s = sorted(xs)
        return s[min(len(s) - 1, int(q * len(s)))]

    E = [f[0] for f in feats]
    L = [f[1] for f in feats]
    Hh = [f[2] for f in feats]
    e0, e1 = pct(E, 0.05), pct(E, 0.97)
    l0, l1 = pct(L, 0.05), pct(L, 0.95)
    h0, h1 = pct(Hh, 0.05), pct(Hh, 0.95)
    out = []
    for e, lo, hi in feats:
        e = min(1.2, max(-0.2, (e - e0) / (e1 - e0 + 1e-9)))
        lo = min(1.2, max(-0.2, (lo - l0) / (l1 - l0 + 1e-9)))
        hi = min(1.2, max(-0.2, (hi - h0) / (h1 - h0 + 1e-9)))
        out.append({
            "V": -(4 * (1 - e) ** 2 + 1.5 * (1 - lo) ** 2 + 1.5 * hi ** 2),
            "N": -(4 * (e - 0.62) ** 2 + 1.5 * (1 - lo) ** 2 + 1.5 * hi ** 2),
            "A": -(4 * (e - 0.72) ** 2 + 1.0 * (0.8 - lo) ** 2 + 1.0 * hi ** 2),
            "F": -(3 * (1 - hi) ** 2 + 2 * (e - 0.45) ** 2 + 1.0 * lo ** 2),
            "S": -(3 * (e - 0.2) ** 2 + 0.5 * (0.5 - hi) ** 2),
            "_": -(6 * e ** 2),
        })
    return out


_MEAN_FRAMES = {"V": 8, "N": 6, "A": 5, "F": 8, "S": 6, "_": 10}
SUB = 3


def _viterbi_chunk(words: list[ScriptWord], h0: int, h1: int, em: list[dict[str, float]]) -> list[tuple[int, int]] | None:
    """Left-to-right HMM over the words' phone classes (optional short pause between words). Returns word spans."""
    states: list[tuple[str, int, bool]] = []  # (class, word index, optional)
    first_state: list[int] = []
    for wi, w in enumerate(words):
        if wi:
            states.append(("_", wi, True))
        first_state.append(len(states))
        for c in phone_classes(w.text):
            states.extend([(c, wi, False)] * SUB)  # SUB sub-states: minimum phone duration = SUB frames
    S, T = len(states), h1 - h0
    if T < S // 2 + 2:
        return None
    INF = -1e18
    def mean(c: str, opt: bool) -> float:
        return _MEAN_FRAMES[c] / (1 if opt else SUB)

    stay = [math.log(1 - 1 / max(1.5, mean(c, o))) for c, _, o in states]
    move = [math.log(1 / max(1.5, mean(c, o))) for c, _, o in states]
    prev = [INF] * S
    prev[0] = em[h0][states[0][0]]
    bp: list[bytearray] = []  # 0 stay, 1 from s-1, 2 from s-2 (skip optional pause)
    for t in range(1, T):
        cur = [INF] * S
        b = bytearray(S)
        et = em[h0 + t]
        for s in range(S):
            best, arg = prev[s] + stay[s], 0
            if s >= 1 and prev[s - 1] + move[s - 1] > best:
                best, arg = prev[s - 1] + move[s - 1], 1
            if s >= 2 and states[s - 1][2] and prev[s - 2] + move[s - 2] - 0.3 > best:
                best, arg = prev[s - 2] + move[s - 2] - 0.3, 2
            if best > INF / 2:
                cur[s] = best + et[states[s][0]] + (0.0 if not states[s][2] else -0.2)
            b[s] = arg
        bp.append(b)
        prev = cur
    if prev[S - 1] < INF / 2:
        return None
    path = [S - 1]
    s = S - 1
    for t in range(T - 1, 0, -1):
        s -= bp[t - 1][s]
        path.append(s)
    path.reverse()
    enter = {}
    for t, s in enumerate(path):
        enter.setdefault(s, t)
    spans = []
    for wi in range(len(words)):
        st = h0 + enter.get(first_state[wi], 0)
        if wi + 1 < len(words):
            ps = first_state[wi + 1] - 1  # optional pause state
            en = h0 + enter[ps] if ps in enter else h0 + enter.get(first_state[wi + 1], T)
        else:
            en = h1
        spans.append((st, max(en, st + 2)))
    return spans


def align_script(audio: str | Path, script: str, *, method: str = "hmm") -> list[Word]:
    """Offline forced alignment of `script` onto `audio`. Returns one `Word` per script word."""
    words = tokenize_script(script)
    if not words:
        raise ValueError("script has no words")
    samples, sr = load_pcm(audio)
    an = analyze(samples, sr)
    breaks = _phrase_breaks(words, an)
    em = _emissions(frame_features(samples, sr, HOP)) if method == "hmm" else None
    out: list[Word] = []
    w0, h0 = 0, an.span[0]
    for k, s0, s1 in [*breaks, (len(words) - 1, an.span[1], an.span[1])]:
        chunk = words[w0:k + 1]
        spans = _viterbi_chunk(chunk, h0, s0, em) if em is not None else None
        for sw, (s, e) in zip(chunk, spans or _place_chunk(chunk, h0, s0, an), strict=True):
            out.append(Word(sw.text, round(s * HOP, 3), round(e * HOP, 3), sw.sentence, sw.pause_after,
                            sw.question, sw.exclaim, "align"))
        w0, h0 = k + 1, s1
    return out


# ----------------------------------------------------------------------------- ASR (optional) + script matching
def asr_words(audio: str | Path, *, language: str = "es", model: str = "small", backend: str = "auto") -> list[Word]:
    """Speech-to-text with per-word timestamps through an optional engine.

    backend: "faster-whisper" (pip install faster-whisper; model from a local path or the HF hub),
             "vosk" (pip install vosk; `model` must be a local model directory) or "auto".
    """
    errors = []
    if backend in ("auto", "faster-whisper"):
        try:
            from faster_whisper import WhisperModel  # type: ignore

            from minecraftframes.models import find_model

            local = find_model(model)
            # never reach the network unless explicitly allowed: offline and reproducible by default
            m = WhisperModel(local or model, device="cpu", compute_type="int8",
                             local_files_only=local is None and not os.environ.get("VECTORFRAMES_ALLOW_DOWNLOAD"))
            import numpy as np  # faster-whisper dependency

            pcm, _sr = load_pcm(audio, sample_rate=16000, force=True)  # our ffmpeg decode, avoids PyAV version issues
            segs, _ = m.transcribe(np.asarray(pcm, dtype=np.float32) / 32768.0, language=language, word_timestamps=True,
                                   vad_filter=False)
            out = []
            for si, seg in enumerate(segs):
                for w in seg.words or []:
                    out.append(Word(w.word.strip(), round(w.start, 3), round(w.end, 3), si, source="asr"))
            return out
        except Exception as exc:  # noqa: BLE001 - report every engine failure together
            errors.append(f"faster-whisper: {exc}")
    if backend in ("auto", "vosk"):
        try:
            import vosk  # type: ignore

            samples, sr = load_pcm(audio)
            rec = vosk.KaldiRecognizer(vosk.Model(model), sr)
            rec.SetWords(True)
            raw = samples.tobytes()
            res = []
            for i in range(0, len(raw), 8000):
                if rec.AcceptWaveform(raw[i:i + 8000]):
                    res.append(json.loads(rec.Result()))
            res.append(json.loads(rec.FinalResult()))
            return [Word(w["word"], w["start"], w["end"], si, source="asr") for si, r in enumerate(res) for w in r.get("result", [])]
        except Exception as exc:  # noqa: BLE001
            errors.append(f"vosk: {exc}")
    raise RuntimeError("no speech recognizer available (" + "; ".join(errors) + ")")


def match_to_script(asr: list[Word], script: str) -> list[Word]:
    """Map recognized words onto the script (edit-distance alignment); unmatched script words are interpolated."""
    sw = tokenize_script(script)
    a = [normalize(w.text) for w in asr]
    n, m = len(sw), len(a)

    def sub(i: int, j: int) -> float:
        x, y = sw[i].norm, a[j]
        if x == y:
            return 0.0
        if x[:4] == y[:4] or (len(x) > 3 and (x in y or y in x)):
            return 0.5
        return 1.2

    D = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        D[i][0] = i
    for j in range(1, m + 1):
        D[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i][j] = min(D[i - 1][j - 1] + sub(i - 1, j - 1), D[i - 1][j] + 1, D[i][j - 1] + 1)
    pairs: dict[int, int] = {}
    i, j = n, m
    while i > 0 and j > 0:
        if D[i][j] == D[i - 1][j - 1] + sub(i - 1, j - 1):
            if sub(i - 1, j - 1) < 1.0:
                pairs[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif D[i][j] == D[i - 1][j] + 1:
            i -= 1
        else:
            j -= 1
    out: list[Word] = []
    for k, w in enumerate(sw):
        if k in pairs:
            r = asr[pairs[k]]
            out.append(Word(w.text, r.start, r.end, w.sentence, w.pause_after, w.question, w.exclaim, "asr"))
        else:
            out.append(Word(w.text, -1, -1, w.sentence, w.pause_after, w.question, w.exclaim, "interpolated"))
    # interpolate runs of unmatched words by syllable weight
    k = 0
    while k < len(out):
        if out[k].start >= 0:
            k += 1
            continue
        e = k
        while e < len(out) and out[e].start < 0:
            e += 1
        t0 = out[k - 1].end if k > 0 else (out[e].start - 0.3 * (e - k) if e < len(out) else 0.0)
        t1 = out[e].start if e < len(out) else t0 + 0.3 * (e - k)
        t0 = max(0.0, t0)
        units = [spoken_units(w.text) for w in out[k:e]]
        tot, c = sum(units), 0
        for idx, u in zip(range(k, e), units, strict=True):
            out[idx].start = round(t0 + (t1 - t0) * c / tot, 3)
            c += u
            out[idx].end = round(t0 + (t1 - t0) * c / tot, 3)
        k = e
    return out


def transcribe(audio: str | Path, script: str | None = None, *, language: str = "es", model: str = "small",
               backend: str = "auto") -> tuple[list[Word], str]:
    """Word timings for `audio`. Returns (words, method).

    With an ASR engine available the recognition is matched to `script` (if given).
    Without one, a `script` is required and offline forced alignment is used.
    """
    if backend != "align":
        try:
            rec = asr_words(audio, language=language, model=model, backend=backend)
            return (match_to_script(rec, script) if script else rec), "asr+script" if script else "asr"
        except RuntimeError:
            if backend != "auto":
                raise
    if not script:
        raise RuntimeError("no speech recognizer installed: pass the script (offline alignment) or install faster-whisper/vosk")
    return align_script(audio, script), "align"


def estimate_words(script: str, *, wpm: float = 160, start: float = 0.1) -> list[Word]:
    """Plausible word times for a script that has not been recorded yet (animatics, length checks).

    `wpm` is the overall pace including pauses. Replace these times with `intake` once the voice exists.
    """
    toks = tokenize_script(script)
    if not toks:
        return []
    pause = {0.0: 0.0, 0.5: 0.16, 1.0: 0.34, 1.5: 0.6}
    gaps = [pause.get(w.pause_after, 0.34) for w in toks]
    total = len(toks) / wpm * 60
    units = [spoken_units(w.text) + 0.5 for w in toks]
    per = max(0.09, (total - sum(gaps[:-1])) / sum(units))
    out, t = [], start
    for w, u, g in zip(toks, units, gaps, strict=True):
        out.append(Word(w.text, round(t, 3), round(t + u * per, 3), w.sentence, w.pause_after, w.question, w.exclaim, "estimate"))
        t += u * per + g
    return out


def save_words(words: list[Word], path: str | Path, *, method: str = "") -> Path:
    p = Path(path)
    p.write_text(json.dumps({"method": method, "words": [asdict(w) for w in words]}, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


def load_words(path: str | Path) -> list[Word]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Word(**w) for w in data["words"]]


def to_srt(words: list[Word], *, max_words: int = 3) -> str:
    """One cue per short group of words (or per word with max_words=1)."""
    def ts(t: float) -> str:
        ms = round(t * 1000)
        return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"

    cues, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or w.pause_after > 0:
            cues.append(cur)
            cur = []
    if cur:
        cues.append(cur)
    return "\n".join(f"{i}\n{ts(c[0].start)} --> {ts(c[-1].end)}\n{' '.join(w.text for w in c)}\n" for i, c in enumerate(cues, 1))
