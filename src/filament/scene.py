"""The room, drawn: the bulbs' heat in, a picture out.

``Scene.render`` traces the room (``shaders/room.glsl``) into a frame of linear light, and
blurs its bright part twice for the lens. ``Scene.show`` grades that onto whatever is being
drawn into (``shaders/grade.glsl``), at the size asked for.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import kiln
import numpy as np

from .bulbs import CAMERA_BACK, Layout

SHADERS = Path(__file__).parent / "shaders"

FULL_KELVIN = (
    2300.0  # a filament's colour temperature at full level: a vintage bulb, more amber than a household one
)
FIELD_OF_VIEW = 36.0  # degrees, top to bottom, in a frame at least as wide as FRAME
FRAME = 16 / 9  # a narrower frame widens its view to keep the whole field across
EYE_HEIGHT = 3.2  # metres: the camera looks down on the field
LOOK_AT = (0.0, 0.9, -2.5)  # aimed so the field fills the frame, with room above it for the halos
DRIFT = (1.1, 97.0, 0.2, 61.0)  # the camera's slow sway: metres and seconds across, then up and down
MOTES = 144  # the most specks drawn: falling drops first, then dust
MOTES_EACH = 3  # round each of the brightest bulbs
DROP = 7e-4  # how much of its bulb's light a falling drop glints with
SHUTTER = 1 / 50  # seconds: a falling drop is drawn as long as it falls in this time
SPLASH = 0.2  # seconds the droplets a landing drop throws up are in the air
DRIP = 0.05  # metres under a bulb's middle that its drop lets go
GRAVITY = 9.81
MOTE = 1e-4  # square metres: how much of its bulb's light a mote sends on
RIPPLES = 24  # the most ripples the water carries at once
RIPPLE_SPEED = 0.7  # metres a second a ripple's ring travels
RIPPLE_WIDTH = (
    0.22,
    0.1,
)  # metres from a ring's swell to its trough when it starts, and how much more a second
RIPPLE_FADE = 3.0  # seconds a ripple takes to fall to a third
DIM = 0.002  # a bulb with less light than this (of 1 at full) throws none on the room: only its glass shows


@dataclass
class Look:
    """The picture's settings; the defaults are tuned by eye against the reference photograph."""

    haze: float = 0.14  # how much of a bulb's light a metre of air sends to the eye
    focus: float = 12.0  # metres from the lens to what is sharp when nothing is lit: the middle of the field
    follow: float = 2.5  # seconds the focus takes to move to where the light is (0: it stays put)
    reach: float = 2.5  # metres the focus may move either way
    swell: float = 0.018  # the slope of the water's own slow waves
    ripple: float = 0.22  # the slope of the ring a key struck as hard as can be sends over the water
    motes: float = 1.0  # how brightly the dust near a bulb catches its light (0: no dust)
    drip: float = 1.0  # how brightly the drop that falls from a struck bulb catches its light
    rain: float = (
        0.0  # rain, 0 none to 1 heavy: small rings on the water, and streaks where a bulb lights the air
    )
    night: float = 0.0015  # the night sky's light at the horizon
    bokeh: float = 0.06  # metres of blur at a whole focus distance off: near and far bulbs soften, and still read as bulbs
    bounce: float = 0.008  # how much of all the bulbs' light the room returns everywhere
    exposure: float = 3.0
    flare: float = 0.05  # the tight glow a bright bulb gets from the lens
    veil: float = 0.14  # and the wide one
    flare_knee: float = 1.0  # light under this adds no flare
    flare_cap: float = 40.0  # and light over this adds no more
    vignette: float = 0.45
    grain: float = 0.02
    lift: tuple[float, float, float] = (0.012, 0.007, 0.005)


def emission(heat: np.ndarray) -> np.ndarray:
    """Each filament's light as linear red, green and blue, an (n, 3) array; (1, 0.31, 0.03) at full heat.

    An incandescent lamp's light rises as about the 3.4th power of its voltage and its colour
    temperature as the 0.42th, so a dimmed bulb is both far darker and redder: half heat gives
    a tenth of the light, at 1700 K instead of 2300 K.
    """
    heat = np.clip(np.asarray(heat, dtype=np.float64), 0.0, 1.0)
    kelvin = FULL_KELVIN * heat**0.42
    green = np.clip(0.15 + (kelvin - 1500.0) * 0.000197, 0.06, 1.0)
    blue = 0.095 * (np.maximum(kelvin - 1900.0, 0.0) / 800.0) ** 1.6
    return (heat**3.4)[:, None] * np.column_stack([np.ones_like(heat), green, blue])


def camera(time: float) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Where the camera is and what it looks at, ``time`` seconds in: it sways a little, slowly."""
    across, across_period, rise, rise_period = DRIFT
    eye = (
        across * math.sin(2 * math.pi * time / across_period),
        EYE_HEIGHT + rise * math.sin(2 * math.pi * time / rise_period),
        -CAMERA_BACK,
    )
    return eye, LOOK_AT


class Scene:
    """The room's renderer. Make it in ``setup`` (it compiles shaders).

    Args:
        layout: Where the bulbs are.
        width: The traced frame's width in pixels.
        height: Its height.
        look: The picture's settings.
    """

    def __init__(self, layout: Layout, width: int, height: int, look: Look | None = None) -> None:
        self.look = look or Look()
        self.layout = layout
        self.room = kiln.Shader((SHADERS / "room.glsl").read_text())
        self.down = kiln.Shader((SHADERS / "down.glsl").read_text())
        self.blur = kiln.Shader((SHADERS / "blur.glsl").read_text())
        self.grade = kiln.Shader((SHADERS / "grade.glsl").read_text())
        self.places = np.column_stack([layout.x, layout.y, layout.z, np.zeros(len(layout.x))])
        # No two bulbs are quite alike: each gives up to an eighth more or less light.
        self.gain = np.random.default_rng(11).uniform(0.875, 1.125, len(layout.x))
        self.focus = self.look.focus
        # A drop lets go at the glass's edge, on a side of its own, so it falls clear of the stand.
        side = np.random.default_rng(19).uniform(0.0, 2 * math.pi, len(layout.x))
        self.drip_from = 0.045 * np.column_stack([np.cos(side), np.sin(side)])
        self.splash = side * 7.0  # which way each bulb's splash is thrown
        self.ring_width = np.random.default_rng(17).uniform(
            0.8, 1.25, len(layout.x)
        )  # no two bulbs' rings alike
        # Each bulb's motes wander round it, every one on a slow path of its own.
        dust = np.random.default_rng(13)
        shape = (len(layout.x), MOTES_EACH, 3)
        self.mote_phase = dust.uniform(0.0, 2 * math.pi, shape)
        self.mote_rate = dust.uniform(0.1, 0.35, shape)
        self.mote_reach = dust.uniform(0.12, 0.5, shape) * (1.0, 0.6, 1.0)
        self.rendered: float | None = None  # the time of the last render
        self.resize(width, height)

    def resize(self, width: int, height: int) -> None:
        """Sets the traced frame's size in pixels."""
        self.width, self.height = width, height
        half = kiln.TextureFormat.RGBA16F
        self.frame = kiln.Fbo(width, height, half)
        qw, qh = max(1, width // 4), max(1, height // 4)
        sw, sh = max(1, width // 16), max(1, height // 16)
        self.flare = [kiln.Fbo(qw, qh, half), kiln.Fbo(qw, qh, half)]
        self.veil = [kiln.Fbo(sw, sh, half), kiln.Fbo(sw, sh, half)]

    def render(self, heat: np.ndarray, time: float, drops: Sequence[tuple[int, float, float]] = ()) -> None:
        """Traces the room with its filaments at ``heat`` (0 to 1 each), ``time`` seconds in.

        ``drops`` are the ripples on the water, newest first: for each, the bulb that was struck,
        how hard (0 to 1) and how many seconds ago. Only the first 24 are drawn.
        """
        look, room = self.look, self.room
        light = emission(heat) * self.gain[:, None]
        eye, look_at = camera(time)
        aspect = self.width / self.height
        # The bulbs that throw light go first, so the shader's costly sums stop after them. One
        # coming up through DIM fades in over the next few DIMs instead of switching on.
        order = np.argsort(-light[:, 0], kind="stable")
        glow = light * np.clip((light[:, :1] - DIM) / (3 * DIM), 0.0, 1.0)
        room["bulbs"], room["core"], room["glow"] = self.places[order], light[order], glow[order]
        lit = int((light[:, 0] > DIM).sum())
        room["lit"] = lit
        room["room"] = glow.sum(axis=0) * look.bounce
        room["eye"], room["look"] = eye, look_at
        room["zoom"] = min(1.0, aspect / FRAME) / math.tan(math.radians(FIELD_OF_VIEW) / 2)
        room["haze"], room["clock"] = look.haze, time
        # The lens focuses where the light is, and takes its time getting there.
        weight = light[:, 0]
        if look.follow > 0 and weight.sum() > DIM:
            far = np.linalg.norm(self.places[:, :3] - np.array(eye), axis=1)
            target = float(
                np.clip((weight * far).sum() / weight.sum(), look.focus - look.reach, look.focus + look.reach)
            )
            lag = 0.0 if self.rendered is None else math.exp(-max(time - self.rendered, 0.0) / look.follow)
            self.focus = target + (self.focus - target) * lag
        self.rendered = time
        room["focus"], room["bokeh"] = self.focus, look.bokeh
        rings, steep, landed = np.zeros((RIPPLES, 4)), np.zeros(RIPPLES), 0
        motes, caught, count = np.zeros((MOTES, 4)), np.zeros((MOTES, 3)), 0
        for place, strength, age in list(drops)[:RIPPLES]:
            x, y, z = self.places[place, :3]
            x, z = x + self.drip_from[place, 0], z + self.drip_from[place, 1]
            height = y - DRIP  # a struck bulb lets a drop go from under its glass
            fall = math.sqrt(2 * height / GRAVITY)  # seconds until it lands
            # Water only glints: a little of its bulb's light, paler than the bulb.
            glint = (0.65 * glow[place] + 0.35 * glow[place].mean()) * (look.drip * DROP)
            if age < fall:
                # Still in the air: a thin streak as long as it falls while the shutter is open.
                fallen = 0.5 * GRAVITY * age**2
                motes[count] = x, height - fallen, z, max(0.5 * GRAVITY * age * SHUTTER, 0.004)
                caught[count] = glint / (fallen + DRIP + 0.25)
                count += 1
                continue
            age -= fall  # the ring starts where and when the drop lands
            if age < SPLASH:
                # It throws up three droplets, which fall back.
                for k in range(3):
                    angle, out = self.splash[place] + 2.1 * k, 0.3 * age
                    up = max(1.0 * age - 0.5 * GRAVITY * age**2, 0.0)
                    motes[count] = x + out * math.cos(angle), up, z + out * math.sin(angle), 0.004
                    caught[count] = 0.6 * glint / (y + 0.25)
                    count += 1
            width = (RIPPLE_WIDTH[0] + RIPPLE_WIDTH[1] * age) * self.ring_width[place]
            rings[landed] = x, z, RIPPLE_SPEED * age, width
            steep[landed] = look.ripple * strength * math.exp(-age / RIPPLE_FADE)
            landed += 1
        room["drops"], room["steep"], room["dropped"] = rings, steep, landed
        room["swell"], room["night"], room["rain"] = look.swell, look.night, look.rain
        top = order[: min(lit, (MOTES - count) // MOTES_EACH)] if look.motes > 0 else order[:0]
        if top.size:
            off = self.mote_reach[top] * np.sin(time * self.mote_rate[top] + self.mote_phase[top])
            at = self.places[top, None, :3] + off
            at[..., 1] = np.maximum(at[..., 1], 0.03)  # not under the water
            near = (off**2).sum(axis=2, keepdims=True) + 0.02
            dusty = slice(count, count + top.size * MOTES_EACH)
            motes[dusty, :3] = at.reshape(-1, 3)
            caught[dusty] = (glow[top, None, :] * (look.motes * MOTE / near)).reshape(-1, 3)
            count = dusty.stop
        room["motes"], room["mote_light"], room["moted"] = motes, caught, count
        with self.frame:
            kiln.clear(0, 0, 0, 255)
            with room:
                kiln.rect(0, 0, self.width, self.height)
        self._soften(self.frame, self.flare, look.flare_knee, look.flare_cap)
        self._soften(self.flare[0], self.veil, 0.0, 1e6)

    def _soften(self, source: kiln.Fbo, pair: list[kiln.Fbo], knee: float, cap: float) -> None:
        # A quarter-size copy of source into pair[0], blurred across then down.
        a, b = pair
        w, h = a.width, a.height
        self.down["src"], self.down["texel"] = source, (1.0 / source.width, 1.0 / source.height)
        self.down["knee"], self.down["cap"] = knee, cap
        with a:
            kiln.clear(0, 0, 0, 255)
            with self.down:
                kiln.rect(0, 0, w, h)
        for src, target, step in ((a, b, (1.0 / w, 0.0)), (b, a, (0.0, 1.0 / h))):
            self.blur["src"], self.blur["dir"] = src, step
            with target:
                kiln.clear(0, 0, 0, 255)
                with self.blur:
                    kiln.rect(0, 0, w, h)

    def show(self, x: float, y: float, w: float, h: float, time: float) -> None:
        """Grades the frame last rendered into the rectangle ``x, y, w, h`` of what is being drawn into."""
        look, grade = self.look, self.grade
        grade["scene"], grade["flare"], grade["veil"] = self.frame, self.flare[0], self.veil[0]
        grade["exposure"], grade["flare_gain"], grade["veil_gain"] = look.exposure, look.flare, look.veil
        grade["vignette"], grade["grain"], grade["lift"] = look.vignette, look.grain, look.lift
        grade["clock"] = time
        with grade:
            kiln.rect(x, y, w, h)
