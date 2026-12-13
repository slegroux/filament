"""The bulbs: one per piano key, what each is told to do, and how its filament answers.

A piano has 88 keys (MIDI notes 21 to 108) and the room has 88 bulbs. ``Bulbs`` turns the
keys and the sustain pedal into ``level``, one number per bulb from 0 (off) to 1 (full):
what a dimmer would be sent. That is the part a real installation shares with the
simulation. ``heat`` belongs to the simulation: the filament, which lags behind its dimmer.

A struck key lights its bulb at once, as bright as the key was hit. While the note rings
(the key is down, or the pedal holds it) the light falls slowly, as the string's sound does,
longer in the bass than in the treble. Once the note is damped it falls quickly.

``scatter`` places the bulbs over the room's floor. The piano itself is not in the room: it is the
real one being played.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

LOW, HIGH = 21, 108  # the piano's keys as MIDI notes: A0 to C8
COUNT = HIGH - LOW + 1

SOFTEST = 0.4  # the level of the softest note: a dull orange glow, well above the preheat
CURVE = 0.7  # the exponent a note's velocity is raised to: under 1 lifts soft playing (recorded performances sit near velocity 0.35)
CATCH, LET_GO = (
    0.5,
    0.3,
)  # how far down the pedal starts to hold, and how far up it stops: a half pedal does not chatter
RING_BASS, RING_TREBLE = 10.0, 2.0  # seconds a ringing note's level takes to fall to 37 %, at A0 and at C8
DAMP = 0.35  # seconds, the same once the note is damped: the light it leaves behind
PREHEAT = 0.08  # the level a bulb rests at when the resting glow is on: the filament a dull red point
REST = 0.0  # the level a bulb rests at unless told otherwise: an unplayed bulb is out
RESONANCE = 0.5  # with resonance on: the share of a struck note's level that its octaves take up
# The strings a struck one sets off, in keys from it, and how much of that share each takes.
PARTIALS = ((12, 1.0), (-12, 1.0), (19, 0.75), (-19, 0.75), (24, 0.7), (-24, 0.7), (7, 0.5), (-7, 0.5))
OUT = 0.01  # a fading note below this level is out: a dimmer is sent 0, not an endless tail
WARM, COOL = (
    0.035,
    0.25,
)  # seconds a filament takes to follow its dimmer up, and down: it cools slower than it heats

# The room, in metres: x across it (left to right from the audience), y up, z into it. The field's
# middle is near the origin and the camera's home is CAMERA_BACK in front of it.
CAMERA_BACK = 12.5
NEAR, FAR = -6.0, 6.5  # the field's depth, in z
SPREAD = 0.47  # the field's half width at a depth, over that depth's distance from the camera
STAND = (0.5, 1.5)  # how high a bulb on a stand is
LOW_STAND = (0.14, 0.4)  # and one near the floor
LOW_SHARE = 0.3  # how many of the bulbs are near the floor


def strike(velocity: float) -> float:
    """The level a key hit at ``velocity`` (0 to 1) lights its bulb to."""
    return SOFTEST + (1.0 - SOFTEST) * min(max(float(velocity), 0.0), 1.0) ** CURVE


class Bulbs:
    """The 88 bulbs' levels, from the keys and the pedal.

    Call ``note_on``, ``note_off`` and ``pedal_to`` as the piano plays, and ``step`` once a frame.

    Attributes:
        level: What each bulb's dimmer is sent, 0 to 1, lowest key first: an (88,) array.
        heat: Each simulated filament, 0 to 1: ``level`` a few hundredths of a second late.
        ringing: Which notes still sound (the key is down, or the pedal holds the note).
        preheat: The level a bulb rests at, 0 to 1 (0: an unplayed bulb is out).
    """

    def __init__(self, preheat: float = REST) -> None:
        self.preheat = preheat
        self.resonance = (
            0.0  # RESONANCE turns it on: a struck note sets off the free strings that share its partials
        )
        self.level = np.full(COUNT, float(preheat))
        self.heat = self.level.copy()
        self.down = np.zeros(COUNT, dtype=bool)
        self.ringing = np.zeros(COUNT, dtype=bool)
        self.pedal = False
        self._note = np.zeros(COUNT)  # each note's own light, without the preheat
        self._ring = RING_BASS * (RING_TREBLE / RING_BASS) ** (np.arange(COUNT) / (COUNT - 1))

    def note_on(self, note: int, velocity: float) -> None:
        """A key goes down: its bulb lights to ``strike(velocity)``. Notes off the piano are ignored."""
        i = note - LOW
        if not 0 <= i < COUNT:
            return
        self._note[i] = max(self._note[i], strike(velocity))
        self.level[i] = max(self.level[i], self._note[i])
        self.down[i] = self.ringing[i] = True
        for step, share in PARTIALS if self.resonance > 0 else ():
            j = i + step
            # A string is free to sound when its key is held or the pedal lifts every damper.
            if 0 <= j < COUNT and (self.pedal or self.down[j]):
                self._note[j] = max(self._note[j], self.resonance * share * strike(velocity))
                self.level[j] = max(self.level[j], self._note[j])
                self.ringing[j] = True

    def note_off(self, note: int) -> None:
        """A key comes up: its note is damped, unless the pedal holds it."""
        i = note - LOW
        if not 0 <= i < COUNT:
            return
        self.down[i] = False
        if not self.pedal:
            self.ringing[i] = False

    def sustain(self, down: bool) -> None:
        """The sustain pedal goes down or comes up; coming up damps every note whose key is up."""
        self.pedal = bool(down)
        if not self.pedal:
            self.ringing = self.down.copy()

    def pedal_to(self, position: float) -> None:
        """The sustain pedal moves to ``position``, 0 up to 1 down: it holds from ``CATCH`` down and lets go above ``LET_GO``."""
        self.sustain(position >= (LET_GO if self.pedal else CATCH))

    def clear(self) -> None:
        """Every key up and the pedal up, as after an "all notes off"."""
        self.down[:] = False
        self.ringing[:] = False
        self.pedal = False

    def step(self, dt: float) -> None:
        """Lets ``dt`` seconds pass: the notes fall, and the filaments follow their dimmers."""
        self._note *= np.exp(-dt / np.where(self.ringing, self._ring, DAMP))
        self._note[self._note < OUT] = 0.0
        np.maximum(self._note, self.preheat, out=self.level)
        lag = np.where(self.level > self.heat, WARM, COOL)
        self.heat += (self.level - self.heat) * (1.0 - np.exp(-dt / lag))


@dataclass(frozen=True)
class Layout:
    """Where each bulb is, in metres, lowest key first: three (88,) arrays.

    Attributes:
        x: Across the room, left to right from the audience; 0 is the middle.
        y: The bulb's height above the floor.
        z: Into the room, away from the audience; the field runs from ``NEAR`` to ``FAR``.
    """

    x: np.ndarray
    y: np.ndarray
    z: np.ndarray


def scatter(seed: int = 7) -> Layout:
    """88 bulbs spread evenly over the floor, low keys to the left.

    Each new bulb goes to the freest of 30 random places, so no two crowd each other. The field
    widens with depth, as the camera's view does, and the keys run across it from left to right
    as the audience sees it, a little shuffled.
    """
    rng = np.random.default_rng(seed)

    def candidates(n: int) -> np.ndarray:
        z = rng.uniform(NEAR, FAR, n)
        x = rng.uniform(-1.0, 1.0, n) * SPREAD * (z + CAMERA_BACK)
        return np.column_stack([x, z])

    spots = candidates(1)
    while len(spots) < COUNT:
        tries = candidates(30)
        room = np.linalg.norm(tries[:, None, :] - spots[None, :, :], axis=2).min(axis=1)
        spots = np.vstack([spots, tries[np.argmax(room)]])

    across = spots[:, 0] / (spots[:, 1] + CAMERA_BACK)  # left to right on screen
    order = np.argsort(across + rng.normal(0.0, 0.03, COUNT))
    x, z = spots[order, 0], spots[order, 1]
    low = rng.random(COUNT) < LOW_SHARE
    y = np.where(low, rng.uniform(*LOW_STAND, COUNT), rng.uniform(*STAND, COUNT))
    return Layout(x, y, z)
