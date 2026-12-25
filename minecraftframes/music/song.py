"""Songs on the clock of the picture: a groove that starts, grows, stops and loops with it. Needs numpy.

`Song(clock, style, root=...)` plays `sections`: from which bar, which instruments. A part that adds instruments is announced by a riser and a fill, and lands on a crash.
The instruments are those of `studio.py`. The sound never stops: where no pad is asked for, a quiet one holds the harmony.
`song.hz(beat, step)` gives a note of the chord that sounds in that beat, so that the events of the picture belong to the music.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from minecraftframes.music import studio, synth
from minecraftframes.music.clock import Clock

MODES = {"minor": (0, 2, 3, 5, 7, 8, 10), "dorian": (0, 2, 3, 5, 7, 9, 10), "major": (0, 2, 4, 5, 7, 9, 11), "phrygian": (0, 1, 3, 5, 7, 8, 10)}
GAIN = 1.3                                   # brings the sum to the strength the events were balanced against
KEYS, WIDE = 0.45, 0.8                       # melody and pad under the events: their hits live at 900-3000 Hz and have to be heard over the music
LAYERS = ("kick", "snare", "hat", "shaker", "bass", "arp", "pad", "lead", "bell", "stab", "answer")


@dataclass(frozen=True)
class Style:
    use: str
    mode: str
    chords: tuple[int, ...]              # degree of each bar
    kick: str                            # sixteenths of a bar: x hit, o soft
    snare: str
    hat: str                             # O open
    bass: str                            # number = degree over the chord, - holds, . silence
    arp: tuple[int, ...]                 # degrees over the chord, in sixteenths; -9 = silence
    arp_shape: str
    lead: tuple[tuple[float, int, float], ...]   # beat in a phrase of two bars, degree, beats
    clap: bool = False
    voices: tuple[str, str, str, str, str] = ("pad", "bass_pluck", "pluck", "chip", "bell")   # pad, bass, arp, lead, bell: names of studio.VOICES
    seventh: bool = False                # the chords carry their seventh
    swing: float = 0.0                   # share of a sixteenth that the even ones wait
    stab: str = ""                       # short whole chords, sixteenths of a bar: x hit, o soft. What makes a groove dance. Silent while it is empty
    stab_voice: str = "piano"
    answer: tuple[tuple[float, int, float], ...] = ()    # a second tune, for the rests of the first
    answer_voice: str = "marimba"
    phrase: int = 2                      # bars of `lead` and of `answer` before they repeat: 4 gives a real melody
    tune: str = "chord"                  # degrees of both: over the "chord" of each bar, or over the "key", as a singer thinks
    lead_double: str = ""                # another voice that plays the lead with it, an octave lower
    bpm: float = 100.0                   # a video rounds it so that a bar lasts whole frames
    root: float = 110.0                  # frequency of the tonic: the key of the style


STYLES = {
    "engine": Style("machines, how it works inside: dry and hypnotic, with a bass that walks", "minor", (0, 0, 5, 6), "x...x...x...x...", "....x.......x..o", "..x...x...x...Ox",
                    "0..0..7.0..0.375", (0, 2, 4, 7, 4, 2, 4, 9, 0, 2, 4, 7, 9, 7, 4, 2), "pulse", ((0, 7, 0.5), (0.75, 9, 0.5), (1.5, 7, 0.5), (2.5, 4, 1), (4, 5, 0.5), (4.75, 7, 0.5), (5.5, 9, 0.5), (6.5, 11, 1)), True, ("pad", "bass_pluck", "pluck", "chip", "bell"), True, bpm=112.5),
    "arcade": Style("videogames, repositories, a list of wins: bright and quick", "major", (0, 4, 5, 3), "x..x..x.x..x..x.", "....x.......x...", "x.x.x.x.x.x.x.xx",
                    "0.0.7.0.0.0.7.4.", (0, 4, 7, 4, 2, 4, 7, 9, 0, 4, 7, 4, 9, 7, 4, 2), "square", ((0, 9, 0.5), (0.5, 8, 0.5), (1, 9, 0.75), (2, 11, 0.5), (2.5, 9, 1), (4, 7, 0.5), (4.5, 8, 0.5), (5, 9, 0.75), (6, 7, 1.5)), False, ("chip_soft", "bass_pluck", "chip", "marimba", "bell"), bpm=128.5714),
    "curious": Style("the body, nature, a small mystery: round, light, with air", "dorian", (0, 3, 0, 6), "x.....x...x.....", "....o.......o...", "..x...x...x...x.",
                     "0.....0...4.....", (0, -9, 4, -9, 7, -9, 4, 2, -9, 4, -9, 9, -9, 7, 4, -9), "triangle", ((0.5, 7, 0.5), (1.5, 9, 0.5), (2, 7, 1), (4.5, 4, 0.5), (5.5, 5, 0.5), (6, 4, 1.5)), False, ("pad", "bass", "marimba", "whistle", "bell"), True, 0.12, bpm=100.0),
    "tension": Style("a dispute, a risk, a countdown: low, few notes, it pushes", "phrygian", (0, 0, 1, 0), "x.......x.x.....", "........x.......", "x.xxx.xxx.xxx.xx",
                     "0.0.0.0.0.0.1.0.", (0, 7, -9, 0, 7, -9, 0, 8, 0, 7, -9, 0, 7, -9, 1, 0), "saw", ((0, 7, 1.5), (2, 8, 1), (4, 7, 1.5), (6, 5, 1.5)), False, ("strings", "bass", "pluck", "epiano", "bell"), bpm=90.0),
    "news": Style("news and trends of videogames: a newsroom pulse, direct and urgent", "minor", (0, 5, 2, 6), "x.....x.x.....x.", "....x.......x...", "xxxxxxxxxxxxxxxx",
                  "0.00..0.0.00..0.", (7, -9, 7, -9, 9, -9, 7, -9, 7, -9, 7, -9, 11, -9, 9, -9), "pulse",
                  ((0, 7, 0.75), (1, 7, 0.5), (1.5, 9, 1.5), (4, 9, 0.75), (5, 11, 2), (8, 11, 0.75), (9, 9, 0.5), (9.5, 7, 1.5), (12, 8, 1), (13, 10, 2.5)),
                  voices=("strings", "bass_pluck", "pluck", "epiano", "bell"), stab="x.........o.....", stab_voice="brass", phrase=4, tune="key", bpm=120.0, root=73.42),
    "chill": Style("a long explanation with a voice over it: slow, warm, with swing", "major", (1, 4, 0, 5), "x......x..x.....", "....o.......o...", "x.x.x.x.x.x.x.x.",
                   "0-----....4.....", (0, -9, -9, 4, -9, -9, 7, -9, -9, 6, -9, -9, 4, -9, 2, -9), "sine",
                   ((2, 9, 1.5), (6, 8, 1), (10, 7, 1.5), (13, 6, 0.5), (14, 5, 2)),
                   voices=("pad", "bass", "epiano", "chip_soft", "bell"), seventh=True, swing=0.22, phrase=4, tune="key", bpm=80.0, root=87.31),
    "dance": Style("music videos and dancing: a kick on every beat, piano and a big chorus", "minor", (0, 5, 2, 6), "x...x...x...x...", "....x.......x...", "..O...O...O...O.",
                   "..0...0...0...07", (0, 4, 7, -9, 4, 7, -9, 4, 0, 4, 7, -9, 9, 7, -9, 4), "square",
                   ((0, 11, 0.75), (0.75, 11, 0.75), (1.5, 9, 1), (3, 7, 1), (4, 9, 1.5), (6, 7, 2), (8, 11, 0.75), (8.75, 11, 0.75), (9.5, 13, 1), (11, 11, 1), (12, 10, 1.5), (14, 8, 2)), True,
                   ("pad", "bass_pluck", "pluck", "super", "bell"), stab="x..x..x...x..x..", phrase=4, tune="key", lead_double="chip", bpm=124.0, root=92.5),
    "funk": Style("rankings, humour, a light controversy: funk with brass and a bass that talks", "dorian", (0, 0, 3, 3), "x.........x..x..", "....x..o.o..x...", "x.xxx.xxx.xxx.xx",
                  "0..07.0...0.6.7.", (0, -9, -9, 4, -9, 7, -9, -9, 0, -9, 4, -9, -9, 6, -9, -9), "pulse",
                  ((1.5, 7, 0.5), (2, 9, 0.5), (2.75, 7, 1), (6, 4, 0.5), (6.5, 6, 1)), voices=("pad", "bass_pluck", "pluck", "epiano", "bell"), seventh=True, swing=0.08,
                  stab="..x...x....x.o..", stab_voice="brass", answer=((5, 11, 0.5), (5.5, 9, 0.5), (7, 7, 0.75)), tune="key", bpm=106.0, root=82.41),
    "epic": Style("history, records, a great reveal: strings and brass, solemn and wide", "minor", (0, 5, 2, 6), "x.......x..x....", "........x.......", "x...x...x...x...",
                  "0-------0---0-0-", (0, -9, 4, -9, 7, -9, 4, -9, 0, -9, 4, -9, 7, -9, 9, -9), "saw",
                  ((0, 7, 3), (3, 9, 1), (4, 9, 4), (8, 11, 3), (11, 9, 1), (12, 10, 2), (14, 8, 2)),
                  voices=("strings", "bass", "pluck", "brass", "bell"), stab="x...............", stab_voice="brass", phrase=4, tune="key", lead_double="strings", bpm=86.0, root=65.41),
    "sunny": Style("happy curiosities, pets, the sea: steel drums, light and warm", "major", (0, 3, 4, 3), "x..x....x..x....", "....x.....x.x...", "..x...x...x...x.",
                   "0..4..0.0..4..2.", (0, -9, 4, 7, -9, 4, -9, 2, 0, -9, 4, 7, -9, 9, 7, -9), "triangle",
                   ((0, 9, 0.75), (0.75, 11, 0.75), (1.5, 9, 0.5), (2.5, 7, 1.5), (4, 10, 0.75), (4.75, 12, 0.75), (5.5, 10, 0.5), (6.5, 7, 1.5),
                    (8, 8, 0.75), (8.75, 11, 0.75), (9.5, 8, 0.5), (10.5, 6, 1.5), (12, 7, 1), (13, 5, 1), (14, 3, 2)),
                   voices=("pad", "bass", "marimba", "steel", "bell"), phrase=4, tune="key", bpm=96.0, root=98.0),
    "mystery": Style("caves, legends, what nobody knows: slow and hollow, with room between the notes", "minor", (0, 0, 5, 3), "x..o............", "............o...", "......x.......x.",
                     "0-----------0---", (0, -9, -9, -9, 7, -9, -9, -9, 8, -9, -9, -9, 4, -9, -9, -9), "sine",
                     ((2, 11, 2), (6, 8, 1.5), (10, 9, 2), (14, 7, 2)), voices=("strings", "bass", "marimba", "whistle", "bell"), phrase=4, tune="key", bpm=75.0, root=77.78),
}


class Song:
    """sections: [(bar, "kick bass hat")]: from that bar on, those instruments ("" = silence, "all" = every one).
    A third item changes the style of that part only: (6, "kick snare bell pad", {"kick": "x...............", "snare": "........x......."}) is a half-time part.

    root: frequency of the tonic; without it, the one of the style. Give the one of the machine (its hits per second, any octave) and the music is in tune with what it moves.
    stops: a breath before a hit: [(beat, beats)]. Drums and melody hold back and only the pad sounds; it is never silence.
    builds: a roll that climbs into a hit: [(beat, beats)]: claps on the quarters, then eighths, then sixteenths, louder and louder.
    sweep: the music heard through a filter that opens or closes: [(beat, hz), ...]; it travels between them. 400 is "behind a wall", 18000 is open.
    """

    def __init__(self, clock: Clock, style: str | Style, sections: list[tuple], *, root: float | None = None, seed: int = 1, stops: list[tuple[float, float]] | None = None,
                 fills: bool = True, volume: float = 1.0, builds: list[tuple[float, float]] | None = None, sweep: list[tuple[float, float]] | None = None) -> None:
        if isinstance(style, str) and style not in STYLES:
            raise ValueError(f"no style of song {style!r}: use {', '.join(STYLES)}")
        self.clock, self.seed, self.stops, self.fills, self.volume = clock, seed, stops or [], fills, volume
        self.style = STYLES[style] if isinstance(style, str) else style      # a Style of its own: dataclasses.replace(STYLES["engine"], chords=..., lead=...)
        self.name = style if isinstance(style, str) else "custom"
        root = root or self.style.root
        while root >= 98:
            root /= 2
        while root < 49:
            root *= 2
        self.root = root                                                     # the octave of the bass
        self.builds, self.sweep = builds or [], sorted(sweep or [])
        self.sections = []
        self.looks: list[tuple[float, Style]] = []                           # the style of each part
        for bar, names, *more in sorted(sections, key=lambda s: s[0]):
            changes = more[0] if more else {}
            if wrong := set(changes) - set(Style.__dataclass_fields__):
                raise ValueError(f"no field {', '.join(sorted(wrong))} in a Style: use {', '.join(Style.__dataclass_fields__)}")
            self.looks.append((bar, replace(self.style, **changes)))
            on = set(LAYERS) if names.strip() == "all" else set(names.split())
            if bad := on - set(LAYERS):
                raise ValueError(f"no instrument {', '.join(sorted(bad))}: use {', '.join(LAYERS)}")
            self.sections.append((bar, on))

    def at(self, beat: float) -> Style:
        """The style in this beat: the one of the song with the changes of its part."""
        return next((s for bar, s in reversed(self.looks) if beat >= bar * self.clock.per_bar - 1e-6), self.style)

    def layers(self, beat: float) -> set[str]:
        on: set[str] = set()
        for bar, names in self.sections:
            if beat >= bar * self.clock.per_bar - 1e-6:
                on = names
        return on

    def held(self, beat: float) -> bool:
        """Is this beat inside a breath, where only the pad sounds?"""
        return any(a - 1e-6 <= beat < a + n - 1e-6 for a, n in self.stops)

    def chord(self, bar: int) -> list[int]:
        """Degrees of the chord of a bar, over the root of the style, each voice as near as it can be to the chord before: the pad moves little."""
        st = self.at(bar * self.clock.per_bar)
        degrees = (0, 2, 4, 6) if st.seventh else (0, 2, 4)
        base = st.chords[bar % len(st.chords)]
        first = self.style.chords[0]
        centre = first + sum(degrees) / len(degrees)
        return sorted(min((base + d + k for k in (-7, 0, 7)), key=lambda x: abs(x - centre)) for d in degrees)

    def hz(self, beat: float, step: int, octave: int = 2) -> float:
        """A note over the chord of this beat: step 0, 2, 4, 7... are its own notes. octave 2 is where a phone is loudest."""
        chords = self.at(beat).chords
        chord = chords[int(beat // self.clock.per_bar) % len(chords)]
        return self._degree(chord + step, octave)

    def _degree(self, d: int, octave: int) -> float:
        m = MODES[self.style.mode]
        return self.root * 2 ** (octave + d // 7 + m[d % 7] / 12)

    def render(self) -> tuple[np.ndarray, np.ndarray]:
        """The music (n, 2) and the curve with which its kick pushes everything else. Everything closes on itself, so the video loops without a seam."""
        ck, sr = self.clock, synth.SR
        rng = np.random.default_rng(self.seed)
        drums, low, keys, wide = (synth.Track(ck.duration) for _ in range(4))
        push = np.ones(drums.n)
        six, per = ck.beat / 4, ck.per_bar
        cache: dict = {}

        def note(tr, name, hz, sec, t, gain, pan=0.0, vel=0.7, side=0):
            key = (name, round(hz, 2), round(sec, 3), vel, side)
            if key not in cache:
                x = studio.VOICES[name][0](hz, sec, vel, side)
                k = min(len(x), int(0.004 * sr))
                x[-k:] *= np.linspace(1, 0, k)
                cache[key] = x
            tr.put(cache[key], t, gain * studio.VOICES[name][1], pan)

        def hit(name, t, gain, pan=None, take=0):
            _, level, _, at = studio.DRUMS[name]
            drums.put(studio.drum(name, take), t, gain * level, at if pan is None else pan)

        starts = {b * per: on for b, on in self.sections}
        rises = {b for b, on in starts.items() if 0 < b < ck.beats and len(on) > len(self.layers(b - 1))}
        for b in rises:                                                       # air that climbs one bar and ends on the new part
            sec = ck.beat * per
            drums.put(studio.riser(round(sec * 100)), ck.at(b) - round(sec * 100) / 100, 0.09, 0.0)
            if self.layers(b) & {"kick", "snare", "hat"}:
                hit("crash", ck.at(b), 0.9)

        for s in range(ck.beats * 4):
            beat, k = s / 4, s % (4 * per) % 16
            bar, on, held, st = int(beat // per), self.layers(beat), self.held(beat), self.at(beat)
            pad, bass, arp, _, bell = st.voices
            if k == 0 or (held and not self.held(beat - 0.25)):               # the harmony, once a bar, and again where a breath opens
                level = 1.0 if "pad" in on or held else 0.45                  # never silence: a quiet bed when no pad was asked for
                left = ck.beat * (per - (beat % per))
                for i, d in enumerate(self.chord(bar)):
                    for side, pan in ((-1, -0.5), (1, 0.5)):
                        note(wide, pad, self._degree(d, 1), left * 0.98, ck.at(beat), 0.62 * level / (1 + 0.15 * i), pan * (0.6 + 0.2 * i), 0.6, side)
            if held:
                continue
            t = ck.at(beat) + (six * st.swing if s % 2 else 0)
            fill = self.fills and any(0 < b - beat <= 1 and len(self.layers(b)) > len(on) for b in starts) and not any(a - 1e-6 <= beat < a + n for a, n in self.builds)
            turn = bar % 4 == 3 and k >= 14                                    # the end of a phrase of four bars
            if "kick" in on and st.kick[k] in "xo" and not fill:
                hit("kick", t, 1.6 if st.kick[k] == "x" else 1.0, take=s % 2)
                i = np.arange(int(0.2 * sr)) + round(t * sr)
                push[i % drums.n] = np.minimum(push[i % drums.n], 1 - 0.6 * np.exp(-np.arange(len(i)) / sr / 0.07))
            if "snare" in on and not fill:
                if st.snare[k] in "xo":
                    hit("clap" if st.clap else "snare", t, 1.5 if st.snare[k] == "x" else 0.7, take=bar % 3)
                elif k == 15 and bar % 2:                                      # a ghost that leans into the next bar
                    hit("snare", t, 0.3, take=1)
            if fill:
                hit("snare", t, 0.45 + 0.2 * (s % 4), 0.1, take=s % 3)
            if "hat" in on and st.hat[k] != ".":
                hit("open_hat" if st.hat[k] == "O" else "hat", t, (1.1 if s % 4 == 2 else 0.7) * rng.uniform(0.85, 1.1), take=s % 3)
            elif "hat" in on and turn:
                hit("hat", t, 0.45, take=s % 3)
            if "shaker" in on:
                hit("shaker", t, (0.6 if s % 2 else 1.0) * rng.uniform(0.85, 1.1), take=s % 3)
            ch = st.bass[k]
            if "bass" in on and ch not in ".-":
                n = 1
                while k + n < 16 and st.bass[k + n] == "-":
                    n += 1
                note(low, bass, self.hz(beat, int(ch), 0), six * n * 0.9, t, 1.8, vel=0.8 if k % 4 == 0 else 0.6)
            elif "bass" in on and turn:                                        # it walks to the chord of the next bar
                after = self.at((bar + 1) * per % ck.beats).chords
                goal = after[(bar + 1) % len(after)]
                note(low, bass, self._degree(goal + (-2 if k == 14 else -1), 0), six * 0.9, t, 1.4)
            if "arp" in on and (d := st.arp[k]) > -9:
                up = 1 if bar % 8 >= 4 and k >= 8 else 0                       # every other phrase answers an octave higher
                note(keys, arp, self.hz(beat, d, 2 + up), six * 1.6, t, (0.34 if s % 4 == 0 else 0.25) * (0.75 if up else 1), 0.45 * math.sin(s * 0.7), 0.8 if s % 4 == 0 else 0.5)
            if "bell" in on and k in (0, 6, 12):
                note(keys, bell, self.hz(beat, {0: 7, 6: 9, 12: 4}[k], 2), 0.5, t, 0.5, -0.25)
            if "stab" in on and st.stab and st.stab[k] in "xo":
                for i, d in enumerate(self.chord(bar)):
                    note(keys, st.stab_voice, self._degree(d, 2), six * (1.5 if st.stab[k] == "x" else 0.8), t, (0.5 if st.stab[k] == "x" else 0.3) / (1 + 0.1 * i), -0.35 + 0.23 * i, 0.8 if st.stab[k] == "x" else 0.5)
        for name in ("lead", "answer"):
            self._sing(name, note, keys)
        for a, n in self.builds:                                               # quarters, eighths, sixteenths: each half of what is left is twice as fast
            b, i = 0.0, 0
            while b < n - 1e-6:
                u = b / n
                hit("clap", ck.at(a + b), 0.35 + 0.95 * u, 0.2 * (-1) ** i, take=i % 3)
                hit("snare", ck.at(a + b), 0.2 + 0.7 * u, 0.0, take=i % 3)
                b, i = b + (1.0 if u < 0.5 else 0.5 if u < 0.75 else 0.25), i + 1
            drums.put(studio.riser(round(ck.beat * n * 100)), ck.at(a), 0.1, 0.0)
        keys.echo(ck.beat * 0.75, 0.3)
        keys.room(0.16)
        wide.room(0.3, 1.4)
        x = self._swept(drums.a + (low.a + keys.a * KEYS + wide.a * WIDE) * push[:, None])
        return x * GAIN * self.volume, push

    def _sing(self, name: str, note, keys) -> None:
        """`lead` and `answer`, phrase by phrase, each part with its own."""
        ck = self.clock
        for bar in range(ck.bars):
            st = self.at(bar * ck.per_bar)
            tune, size = getattr(st, name), st.phrase * ck.per_bar
            start = bar * ck.per_bar // size * size
            for i, (b, d, n) in enumerate(tune):
                beat = start + b
                if not bar * ck.per_bar - 1e-6 <= beat < (bar + 1) * ck.per_bar - 1e-6 or name not in self.layers(beat) or self.held(beat):
                    continue
                if name == "lead" and st.phrase == 2 and st.tune == "chord" and start // size % 2 and i == len(tune) - 1:     # the second time the phrase comes home
                    d = 7
                hz = lambda octave, beat=beat, d=d, st=st: self._degree(d, octave) if st.tune == "key" else self.hz(beat, d, octave)
                if name == "answer":
                    note(keys, st.answer_voice, hz(2), ck.beat * n * 0.9, ck.at(beat), 0.5, -0.35)
                    continue
                note(keys, st.voices[3], hz(2), ck.beat * n * 0.9, ck.at(beat), 0.55, 0.1)
                if st.lead_double:
                    note(keys, st.lead_double, hz(1), ck.beat * n * 0.9, ck.at(beat), 0.4, -0.1)

    def _swept(self, x: np.ndarray) -> np.ndarray:
        """The mix through a low-pass that moves: copies closed at fixed points, and at each instant the two nearest ones."""
        if not self.sweep:
            return x
        hz = np.interp(np.arange(len(x)) / synth.SR, [self.clock.at(b) for b, _ in self.sweep], [math.log2(max(120.0, min(h, 18000.0))) for _, h in self.sweep])
        knots = np.linspace(hz.min(), hz.max(), max(2, math.ceil((hz.max() - hz.min()) * 1.5) + 1))
        step = max(knots[1] - knots[0], 1e-9)
        out = np.zeros_like(x)
        for k in knots:
            share = np.clip(1 - np.abs(hz - k) / step, 0, 1)[:, None]
            out += share * (x if 2**k > 17000 else np.stack([synth.band(x[:, c], 0, 2**k, 0.3) for c in (0, 1)], 1))
        return out


__all__ = ["LAYERS", "MODES", "STYLES", "Song", "Style"]
