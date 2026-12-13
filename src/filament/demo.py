"""A slow piano piece that plays itself, so the room can be seen and heard without a piano.

``Player`` writes the piece a bar at a time and hands out what the pianist does: keys down,
keys up, the pedal. It is in D minor, eight bars of harmony that come round four times, each
time played differently (``SECTIONS``): a few quiet notes, a flowing left hand under a melody,
the same loud and in octaves ending on a run up the keyboard, then one deep note and high
notes like stars over it. 32 bars, a little over two minutes, then again with other notes.
"""

from __future__ import annotations

import heapq
import math

import numpy as np

BPM = 58
BEATS = 4  # in a bar
SCALE = (2, 4, 5, 7, 9, 10, 0)  # D natural minor, as pitch classes
LEADING = (2, 4, 5, 7, 9, 10, 1)  # the same with C sharp, over the A major chord
SECTIONS = ("sparse", "flowing", "full", "stars")
SECTION_BARS = 8
LOUDNESS = {"sparse": 0.6, "flowing": 0.8, "full": 1.0, "stars": 0.55}

# The harmony, a bar each: the left hand's notes from the bass up, and the pitch classes the
# melody rests on. The last bar holds two chords, half a bar each: the A that leads home.
D_MINOR = ((38, 45, 50, 53, 57, 64), (2, 5, 9, 4))
B_FLAT = ((34, 41, 46, 50, 53, 57), (10, 2, 5, 9))
F_MAJOR = ((29, 41, 48, 52, 55, 57), (5, 9, 0, 4))
C_OVER_E = ((28, 40, 48, 52, 55, 62), (0, 4, 7, 2))
G_MINOR = ((31, 43, 50, 53, 57, 58), (7, 10, 2, 5))
D_OVER_F = ((29, 41, 45, 50, 53, 57), (2, 5, 9))
B_FLAT_HIGH = ((34, 46, 50, 53, 57, 62), (10, 2, 5, 9))
A_SUS = ((33, 45, 50, 52, 55, 57), (9, 2, 4))
A_MAJOR = ((33, 45, 49, 52, 55, 57), (9, 1, 4))
HARMONY = (
    (D_MINOR,), (B_FLAT,), (F_MAJOR,), (C_OVER_E,),
    (G_MINOR,), (D_OVER_F,), (B_FLAT_HIGH,), (A_SUS, A_MAJOR),
)  # fmt: skip

# The left hand in each section: (beat, which of the chord's six notes, loudness).
LEFT = {
    "sparse": ((0, 0, 0.38), (1, 2, 0.28), (2, 3, 0.3), (3, 4, 0.28)),
    "flowing": tuple((i / 2, n, 0.4 if i == 0 else 0.32) for i, n in enumerate((0, 1, 2, 3, 4, 3, 2, 3))),
    "full": tuple((i / 2, n, 0.6 if i == 0 else 0.45) for i, n in enumerate((0, 2, 3, 4, 5, 4, 3, 2))),
    "stars": ((0, 0, 0.34), (0, 1, 0.26), (2, 3, 0.24), (2, 4, 0.24)),
}
# The melody's rhythms a section draws from: (beat, length in beats) for each note of a bar.
RHYTHMS = {
    "sparse": (((0, 4),), ((1, 3),), ((0, 2), (2, 2))),
    "flowing": (((0, 2), (2, 1), (3, 1)), ((0, 1.5), (1.5, 0.5), (2, 2)), ((0, 3), (3, 1)), ((1, 1), (2, 2))),
    "full": (
        ((0, 1), (1, 1), (2, 1), (3, 1)),
        ((0, 0.5), (0.5, 0.5), (1, 1), (2, 2)),
        ((0, 1.5), (1.5, 0.5), (2, 1), (3, 1)),
        ((0, 2), (2, 0.5), (2.5, 0.5), (3, 1)),
    ),
    "stars": (((0, 4),), ((2, 2),)),
}
MELODY = (65, 91)  # the melody's range, F4 to G6
RUN = (
    57,
    61,
    64,
    67,
    69,
    73,
    76,
    79,
    81,
    85,
    88,
    91,
    93,
    97,
    100,
    105,
)  # the run that ends "full": A7 up the keyboard

Event = tuple[
    str, int, float
]  # ("on", note, velocity), ("off", note, 0.0), ("pedal", 0, 1.0 down / 0.0 up) or ("clear", 0, 0.0)


class Player:
    """The pianist: ``step(dt)`` returns what they did in the last ``dt`` seconds.

    Args:
        seed: Which performance: the same seed plays the same notes.

    Attributes:
        time: Seconds played so far.
        bar: The bar being written next, counted from 0.
    """

    def __init__(self, seed: int = 3) -> None:
        self.rng = np.random.default_rng(seed)
        self.time = 0.0
        self.bar = 0
        self.beat = 60.0 / BPM
        self._events: list[tuple[float, int, str, int, float]] = []
        self._count = 0
        self._voice = 74  # the melody's last note

    def step(self, dt: float) -> list[Event]:
        """Plays ``dt`` seconds on and returns the events that fell in them, in order."""
        self.time += dt
        while self.bar * BEATS * self.beat < self.time + 1.0:
            self._write(self.bar)
            self.bar += 1
        played = []
        while self._events and self._events[0][0] <= self.time:
            _, _, kind, note, value = heapq.heappop(self._events)
            played.append((kind, note, value))
        return played

    def _push(self, at: float, kind: str, note: int = 0, value: float = 0.0) -> None:
        self._count += 1
        heapq.heappush(self._events, (at, self._count, kind, note, value))

    def _note(self, bar: int, beat: float, note: int, length: float, velocity: float) -> None:
        start = (bar * BEATS + beat) * self.beat + abs(self.rng.normal(0.0, 0.008))
        velocity = float(np.clip(velocity + self.rng.normal(0.0, 0.03), 0.06, 1.0))
        self._push(start, "on", note, velocity)
        self._push(start + 0.95 * length * self.beat, "off", note)

    def _pedal(self, bar: int, beat: float) -> None:
        # The pedal comes up just as the new harmony is struck and goes down again under it.
        at = (bar * BEATS + beat) * self.beat
        self._push(at + 0.03, "pedal", 0, 0.0)
        self._push(at + 0.14, "pedal", 0, 1.0)

    def _write(self, bar: int) -> None:
        section = SECTIONS[(bar // SECTION_BARS) % len(SECTIONS)]
        place = bar % SECTION_BARS
        chords = HARMONY[place]
        loud = LOUDNESS[section]
        swell = 0.85 + 0.25 * math.sin(
            math.pi * (place + 0.5) / SECTION_BARS
        )  # each time round rises and falls

        def chord_at(beat: float):
            return chords[min(int(beat * len(chords) / BEATS), len(chords) - 1)]

        for i in range(len(chords)):
            self._pedal(bar, i * BEATS / len(chords))

        for beat, index, level in LEFT[section]:
            self._note(bar, beat, chord_at(beat)[0][index], 0.9, level * loud * swell)
        if section == "full" or (section == "stars" and place == 0):
            # A deep octave under the bar; the one that opens "stars" is the loudest note of the piece.
            bass = chords[0][0][0]
            deep = bass - 12 if bass - 12 >= 21 else bass
            self._note(bar, 0, deep, 3.5, 0.95 if section == "stars" else 0.62 * swell)

        if section == "full" and place == SECTION_BARS - 1:
            for i, note in enumerate(RUN):
                self._note(bar, i / 4, note, 0.5, 0.35 + 0.55 * i / (len(RUN) - 1))
            return
        if section == "stars":
            for _ in range(int(self.rng.integers(3, 6))):
                beat = float(self.rng.integers(0, 8)) / 2
                tones = [n for n in range(84, 105) if n % 12 in chord_at(beat)[1]]
                self._note(bar, beat, int(self.rng.choice(tones)), 1.0, float(self.rng.uniform(0.2, 0.42)))
        rhythms = RHYTHMS[section]
        for beat, length in rhythms[int(self.rng.integers(len(rhythms)))]:
            chord = chord_at(beat)
            note = self._sing(chord[1], LEADING if chord is A_MAJOR else SCALE, strong=beat in (0, 2))
            if section == "stars":
                note -= 12  # the melody goes under the stars
            level = (0.5 if section == "sparse" else 0.62) * loud * swell
            self._note(bar, beat, note, length, level)
            if section == "full":
                self._note(bar, beat, note + 12, length, level * 0.9)

    def _sing(self, tones: tuple[int, ...], scale: tuple[int, ...], strong: bool) -> int:
        """The melody's next note: a chord tone near the last one on a strong beat, else the next step of ``scale``."""
        low, high = MELODY
        pull = (78 - self._voice) / 6.0  # back toward the middle of its range
        if strong:
            aim = self._voice + float(self.rng.normal(pull, 3.0))
            fits = [n for n in range(low, high + 1) if n % 12 in tones]
        else:
            aim = self._voice + (1.5 if self.rng.random() < 0.5 + 0.1 * pull else -1.5)
            fits = [n for n in range(low, high + 1) if n % 12 in scale and n != self._voice]
        self._voice = min(fits, key=lambda n: abs(n - aim))
        return self._voice
