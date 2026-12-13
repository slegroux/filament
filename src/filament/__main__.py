"""Filament: run it.

    uv run filament                  the room, lit by every MIDI input found; with none, a piece that plays itself
    uv run filament --demo           the piece that plays itself, with sound, whatever is plugged in
    uv run filament --input Piano    only the MIDI input whose name has "Piano" in it
    uv run filament --list           the MIDI inputs, then exit
    uv run filament --sound          a soft piano sounds for what the MIDI input plays
    uv run filament --fullscreen     for a projector
    uv run filament --demo --at 40 --still out/40s.png    the picture 40 seconds into the piece, to a file

Each key of the piano (MIDI notes 21 to 108) lights one bulb, as bright as the key is hit; the
light fades as the note does, and the sustain pedal (controller 64) holds it. Keys in the
window: f fullscreen, space starts and stops the piece that plays itself, p turns the bulbs'
resting glow off and on, esc quits.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import kiln
import kiln.testing
import numpy as np

from .bulbs import LOW, PREHEAT, Bulbs, scatter
from .demo import Player
from .scene import Scene
from .sound import Piano

MAX_DT = 0.1  # seconds: the longest step the bulbs are given, after a stalled frame
TRACE_ROWS = 1080  # the room is traced at the window's own pixels, up to this many rows
STILL_STEP = 1 / 60  # seconds a frame, when rendering to a file


class Filament(kiln.App):
    """The room and what plays it.

    Args:
        inputs: The names of the MIDI inputs to listen to.
        demo: Whether the piece that plays itself starts playing.
        sound: Whether a piano sounds for the MIDI inputs' notes (the piece's own always sound).
        mute: No sound at all.
        preheat: The level every bulb rests at, 0 to 1.
        seed: Which scatter of the bulbs.
        at: Seconds played before the first frame is drawn.
        step: Seconds a frame; None takes the real time between frames.
    """

    def __init__(
        self,
        inputs: tuple[str, ...] = (),
        *,
        demo: bool = False,
        sound: bool = False,
        mute: bool = False,
        preheat: float = PREHEAT,
        seed: int = 7,
        at: float = 0.0,
        step: float | None = None,
    ) -> None:
        self.input_names = tuple(inputs)
        self.sound, self.mute = sound, mute
        self.rest = preheat if preheat > 0 else PREHEAT  # what p turns back on
        self.bulbs = Bulbs(preheat)
        self.layout = scatter(seed)
        self.player = Player() if demo else None
        self.piano: Piano | None = None
        self.sounding: set[int] = set()  # the notes the piano holds
        self.step = step
        self.time = 0.0
        for _ in range(round(at / STILL_STEP)):
            self.advance(STILL_STEP, quiet=True)

    def setup(self) -> None:
        kiln.window.title = "filament"
        self.scene = Scene(self.layout, *self.trace_size())
        self.inputs = [kiln.MidiInput(name) for name in self.input_names]

    def trace_size(self) -> tuple[int, int]:
        width, height = kiln.window.pixel_size
        scale = min(1.0, TRACE_ROWS / height)
        return max(16, round(width * scale)), max(16, round(height * scale))

    def play(self, kind: str, note: int = 0, value: float = 0.0, sound: bool = False) -> None:
        """One thing the pianist does: ``"on"`` (a key down, ``value`` its velocity), ``"off"``,
        ``"pedal"`` (down from 0.5 up) or ``"clear"`` (everything up). With ``sound`` the piano plays it."""
        if kind == "on":
            self.bulbs.note_on(note, value)
            if sound and not self.mute and LOW <= note < LOW + len(self.bulbs.level):
                self.piano = self.piano or Piano()
                self.piano.strike(note, value)
                self.sounding.add(note)
        elif kind == "off":
            self.bulbs.note_off(note)
        elif kind == "pedal":
            self.bulbs.sustain(value >= 0.5)
        elif kind == "clear":
            self.bulbs.clear()
        for held in [n for n in self.sounding if not self.bulbs.ringing[n - LOW]]:
            self.piano.damp(held)
            self.sounding.discard(held)

    def midi_received(self, message) -> None:
        if message.type == "note_on":
            self.play("on", message.note, message.value, self.sound)
        elif message.type == "note_off":
            self.play("off", message.note)
        elif message.type == "control_change" and message.control == 64:
            self.play("pedal", value=message.value)
        elif message.type == "control_change" and message.control in (120, 123):
            self.play("clear")

    def advance(self, dt: float, quiet: bool = False) -> None:
        """Lets ``dt`` seconds pass; ``quiet`` keeps the piece's notes from sounding."""
        self.time += dt
        if self.player is not None:
            for kind, note, value in self.player.step(dt):
                self.play(kind, note, value, sound=not quiet)
        self.bulbs.step(dt)

    def update(self) -> None:
        self.advance(self.step if self.step is not None else min(kiln.clock.dt, MAX_DT))

    def draw(self) -> None:
        self.scene.render(self.bulbs.heat, self.time)
        width, height = kiln.window.size
        self.scene.show(0, 0, width, height, self.time)

    def window_resized(self, w: int, h: int) -> None:
        self.scene.resize(*self.trace_size())

    def key_pressed(self, key: int) -> None:
        letter = chr(key).lower() if 0 < key < 128 else ""
        if letter == "f":
            kiln.window.fullscreen = not kiln.window.fullscreen
        elif letter == "p":
            self.bulbs.preheat = 0.0 if self.bulbs.preheat > 0 else self.rest
        elif letter == " ":
            self.player = None if self.player is not None else Player(seed=int(self.time * 1000) % 9973)
            self.play("clear")


def parse_size(text: str) -> tuple[int, int]:
    try:
        width, height = (int(part) for part in text.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"a size is WIDTHxHEIGHT, as 1280x720; got {text!r}") from None
    return width, height


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="filament", description="A room of light bulbs played by a piano, one bulb per key."
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="play the piece that plays itself (the default when no MIDI input is found)",
    )
    parser.add_argument(
        "--input",
        metavar="NAME",
        help="listen only to the MIDI input with NAME in its name (default: every input)",
    )
    parser.add_argument("--list", action="store_true", help="list the MIDI inputs and exit")
    parser.add_argument("--sound", action="store_true", help="a soft piano sounds for the MIDI input's notes")
    parser.add_argument("--mute", action="store_true", help="no sound, not even the piece's")
    parser.add_argument(
        "--preheat",
        type=float,
        default=PREHEAT,
        metavar="LEVEL",
        help=f"the level a bulb rests at, 0 to 1 (default {PREHEAT}; 0: out)",
    )
    parser.add_argument("--seed", type=int, default=7, help="which scatter of the bulbs (default 7)")
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument(
        "--size",
        type=parse_size,
        default=(1280, 720),
        metavar="WxH",
        help="the window's size (default 1280x720)",
    )
    parser.add_argument(
        "--still", type=Path, metavar="PATH", help="render to an image file instead of opening a window"
    )
    parser.add_argument(
        "--frames",
        type=int,
        default=2,
        help="with --still: the frames rendered before the one saved (default 2)",
    )
    parser.add_argument(
        "--at", type=float, default=0.0, metavar="SECONDS", help="start this far into the piece"
    )
    args = parser.parse_args(argv)

    names = tuple(kiln.midi.inputs())
    if args.list:
        print("\n".join(names) if names else "no MIDI input found")
        return
    if args.still is not None:
        app = Filament(
            demo=True, mute=True, preheat=args.preheat, seed=args.seed, at=args.at, step=STILL_STEP
        )
        frame = kiln.testing.render_frames(app, frames=max(1, args.frames), size=args.size, background=0)
        args.still.parent.mkdir(parents=True, exist_ok=True)
        from PIL import Image

        Image.fromarray(np.ascontiguousarray(frame[..., :3])).save(args.still)
        print(f"filament: wrote {args.still}")
        return

    listen = (args.input,) if args.input else names
    demo = args.demo or not listen
    if listen:
        print(
            f"filament: listening to {', '.join(listen)}"
            + (", and playing the piece (space stops it)" if demo else " (space plays a piece)")
        )
    else:
        print("filament: no MIDI input found, so the room plays a piece of its own (space stops it)")
    app = Filament(
        listen, demo=demo, sound=args.sound, mute=args.mute, preheat=args.preheat, seed=args.seed, at=args.at
    )
    kiln.run(app, *args.size, title="filament", fullscreen=args.fullscreen, background=0)


if __name__ == "__main__":
    main()
