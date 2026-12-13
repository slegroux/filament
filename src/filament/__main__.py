"""Filament: run it.

    uv run filament                  the room, lit by every MIDI input found; with none, a piece that plays itself
    uv run filament --demo           the piece that plays itself, with sound, whatever is plugged in
    uv run filament --file song.mid  a MIDI file plays the room instead, over and over, with sound
    uv run filament --file song.mid --to "Digital Piano"    the file's notes sound on that MIDI output instead
    uv run filament --input Piano    only the MIDI input whose name has "Piano" in it
    uv run filament --list           the MIDI inputs, then exit
    uv run filament --sound          a soft piano sounds for what the MIDI input plays
    uv run filament --fullscreen     for a projector
    uv run filament --demo --at 40 --still out/40s.png    the picture 40 seconds into the piece, to a file
    uv run filament --record midi/take.mid                saves what is played, to film it later
    uv run filament --file midi/take.mid --film out/take.mp4 --audio take.wav    a film of it, with its sound

Each key of the piano (MIDI notes 21 to 108) lights one bulb, as bright as the key is hit; the
light fades as the note does, and the sustain pedal (controller 64) holds it. Keys in the
window: f fullscreen, space stops and starts the piece that plays itself (when the room plays
one: ``--demo``, ``--file``, or no MIDI input), m moves the keys
between their order across the room and a scatter, p turns the bulbs' resting glow off and on,
esc quits.
"""

from __future__ import annotations

import argparse
from collections import deque
from pathlib import Path

import kiln
import kiln.testing
import numpy as np

from .bulbs import LOW, PREHEAT, RESONANCE, REST, Bulbs, scatter
from .demo import Player
from .film import FADE, film
from .midifile import TAIL, FilePlayer, Take
from .scene import RIPPLES, Scene
from .sound import Piano, Remote

MAX_DT = 0.1  # seconds: the longest step the bulbs are given, after a stalled frame
TRACE_ROWS = 1080  # the room is traced at the window's own pixels, up to this many rows
RAIN = 0.6  # how hard it rains when it does, 0 to 1
RIPPLE_LIFE = 9.0  # seconds a ripple is drawn for
STILL_STEP = 1 / 60  # seconds a frame, when rendering to a file
TAKE_EVERY = 2.0  # seconds between writes of a take being recorded
FILM_SECONDS = 60.0  # a film of the piece that plays itself, unless --seconds


class Filament(kiln.App):
    """The room and what plays it.

    Args:
        inputs: The names of the MIDI inputs to listen to.
        demo: Whether the room plays the piece that plays itself (or ``file``). It starts at once, and
            space stops and starts it. Without it space does nothing: the key cannot set a piece
            going over what a MIDI input plays.
        file: A MIDI file to play in place of that piece.
        to: The MIDI output that sounds the notes, in place of Filament's own piano voice.
        sound: Whether a piano sounds for the MIDI inputs' notes (the piece's own always sound).
        scattered: Whether the keys are scattered over the room (any music then lights all of it) or run
            across it from left to right, low to high, as on the keyboard.
        mute: No sound at all.
        preheat: The level every bulb rests at, 0 to 1.
        rain: Whether it rains at the start.
        record: A MIDI file that what the MIDI inputs play is saved to, as it was played.
        seed: Which scatter of the bulbs.
        at: Seconds played before the first frame is drawn.
        step: Seconds a frame; None takes the real time between frames.
    """

    def __init__(
        self,
        inputs: tuple[str, ...] = (),
        *,
        demo: bool = False,
        file: Path | None = None,
        to: str | None = None,
        sound: bool = False,
        scattered: bool = True,
        mute: bool = False,
        preheat: float = REST,
        rain: bool = True,
        record: Path | None = None,
        seed: int = 7,
        at: float = 0.0,
        step: float | None = None,
    ) -> None:
        self.input_names = tuple(inputs)
        self.sound, self.mute = sound, mute
        self.rest = preheat if preheat > 0 else PREHEAT  # what p turns back on
        self.bulbs = Bulbs(preheat)
        self.layout = scatter(seed)
        self.scatter_of_keys = np.random.default_rng(seed).permutation(len(self.bulbs.level))
        self.scattered = scattered
        self.file, self.to = file, to
        self.piano: Piano | Remote | None = None
        self.sounding: set[int] = set()  # the notes the piano holds
        self.step = step
        self.time = 0.0
        self.rain = RAIN if rain else 0.0  # w turns it off and on
        self.drops: deque[tuple[int, float, float]] = deque(
            maxlen=RIPPLES
        )  # key, how hard, when; newest first
        self.take = Take(record) if record is not None else None
        self.take_saved = 0.0  # when the take was last written to its file
        self.piece = demo  # only then does space stop and start it
        self.player = self.new_player() if demo else None
        for _ in range(round(at / STILL_STEP)):
            self.advance(STILL_STEP, quiet=True)

    def setup(self) -> None:
        kiln.window.title = "filament"
        self.scene = Scene(self.layout, *self.trace_size())
        self.scene.look.rain = self.rain
        self.inputs = [kiln.MidiInput(name) for name in self.input_names]

    def new_player(self) -> Player | FilePlayer:
        """The MIDI file from its start, or the piece that plays itself (other notes each time)."""
        return FilePlayer(self.file) if self.file else Player(seed=3 + int(self.time * 1000) % 9973)

    def exit(self) -> None:
        if self.take is not None:
            self.take.save()
        if self.piano is not None:  # no note is left sounding on another instrument
            for note in self.sounding:
                self.piano.damp(note)
            self.piano.silence()

    def trace_size(self) -> tuple[int, int]:
        width, height = kiln.window.pixel_size
        scale = min(1.0, TRACE_ROWS / height)
        return max(16, round(width * scale)), max(16, round(height * scale))

    def play(self, kind: str, note: int = 0, value: float = 0.0, sound: bool = False) -> None:
        """One thing the pianist does: ``"on"`` (a key down, ``value`` its velocity), ``"off"``,
        ``"pedal"`` (``value`` how far down, 0 to 1) or ``"clear"`` (everything up). With ``sound`` the piano plays it."""
        if kind == "on":
            self.bulbs.note_on(note, value)
            if LOW <= note < LOW + len(self.bulbs.level):
                self.drops.appendleft((note - LOW, value**0.5, self.time))  # its ripple on the water
            if sound and not self.mute and LOW <= note < LOW + len(self.bulbs.level):
                self.piano = self.piano or (Remote(self.to) if self.to else Piano())
                self.piano.strike(note, value)
                self.sounding.add(note)
        elif kind == "off":
            self.bulbs.note_off(note)
        elif kind == "pedal":
            self.bulbs.pedal_to(value)
        elif kind == "clear":
            self.bulbs.clear()
        for held in [n for n in self.sounding if not self.bulbs.ringing[n - LOW]]:
            self.piano.damp(held)
            self.sounding.discard(held)

    def midi_received(self, message) -> None:
        if message.type == "note_on":
            self.play("on", message.note, message.value, self.sound)
            self.keep(message.time, "on", message.note, message.value)
        elif message.type == "note_off":
            self.play("off", message.note)
            self.keep(message.time, "off", message.note)
        elif message.type == "control_change" and message.control == 64:
            self.play("pedal", value=message.value)
            self.keep(message.time, "pedal", value=message.value)
        elif message.type == "control_change" and message.control in (120, 123):
            self.play("clear")

    def keep(self, when: float, kind: str, note: int = 0, value: float = 0.0) -> None:
        """Adds an event a MIDI input played to the take, when one is being recorded."""
        if self.take is not None:
            self.take.add(when, kind, note, value)

    def advance(self, dt: float, quiet: bool = False) -> None:
        """Lets ``dt`` seconds pass; ``quiet`` keeps the piece's notes from sounding."""
        self.time += dt
        if self.player is not None:
            for kind, note, value in self.player.step(dt):
                self.play(kind, note, value, sound=not quiet)
        self.bulbs.step(dt)

    def update(self) -> None:
        self.advance(self.step if self.step is not None else min(kiln.clock.dt, MAX_DT))
        if self.take is not None and self.time - self.take_saved > TAKE_EVERY:
            self.take.save()  # the take outlives a window that is killed, not closed
            self.take_saved = self.time

    def draw(self) -> None:
        heat = self.bulbs.heat
        if self.scattered:  # key k lights the bulb at place scatter_of_keys[k]
            heat = np.empty_like(heat)
            heat[self.scatter_of_keys] = self.bulbs.heat
        # Each ripple begins under the bulb its key lights, and is gone after RIPPLE_LIFE seconds.
        drops = [
            (int(self.scatter_of_keys[key]) if self.scattered else key, hard, self.time - at)
            for key, hard, at in self.drops
            if self.time - at < RIPPLE_LIFE
        ]
        self.scene.render(heat, self.time, drops)
        width, height = kiln.window.size
        self.scene.show(0, 0, width, height, self.time)

    def window_resized(self, w: int, h: int) -> None:
        self.scene.resize(*self.trace_size())

    def key_pressed(self, key: int) -> None:
        letter = chr(key).lower() if 0 < key < 128 else ""
        if letter == "f":
            kiln.window.fullscreen = not kiln.window.fullscreen
        elif letter == "m":
            self.scattered = not self.scattered
        elif letter == "r":  # the strings a struck note sets off glow too
            self.bulbs.resonance = 0.0 if self.bulbs.resonance > 0 else RESONANCE
        elif letter == "w":  # the weather: rain
            self.scene.look.rain = self.rain = 0.0 if self.rain > 0 else RAIN
        elif letter == "d":  # the dust
            self.scene.look.motes = 0.0 if self.scene.look.motes > 0 else 1.0
        elif letter == "p":
            self.bulbs.preheat = 0.0 if self.bulbs.preheat > 0 else self.rest
        elif letter == " " and self.piece:
            self.player = None if self.player is not None else self.new_player()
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
        help="play the piece that plays itself, which space stops and starts (the default when no MIDI "
        "input is found)",
    )
    parser.add_argument(
        "--file", type=Path, metavar="PATH", help="a MIDI file that plays the room in place of that piece"
    )
    parser.add_argument(
        "--to",
        metavar="NAME",
        help="the MIDI output that sounds the piece's or the file's notes, in place of Filament's own piano voice",
    )
    parser.add_argument(
        "--input",
        metavar="NAME",
        action="append",
        help="listen only to the MIDI input with NAME in its name; give it again for each further input "
        "(default: every input)",
    )
    parser.add_argument("--list", action="store_true", help="list the MIDI inputs and exit")
    parser.add_argument("--sound", action="store_true", help="a soft piano sounds for the MIDI input's notes")
    parser.add_argument("--mute", action="store_true", help="no sound, not even the piece's")
    parser.add_argument(
        "--ordered",
        action="store_true",
        help="run the keys across the room from left to right, low to high, instead of scattering them (m in the window)",
    )
    parser.add_argument(
        "--preheat",
        type=float,
        default=REST,
        metavar="LEVEL",
        help=f"the level a bulb rests at, 0 to 1 (default {REST:g}: out; {PREHEAT} is a dull red point, as p gives in the window)",
    )
    parser.add_argument(
        "--resonance",
        action="store_true",
        help="a struck note also lights, dimly, the octaves and fifths the pedal or a held key leaves free (r in the window)",
    )
    parser.add_argument(
        "--no-rain",
        dest="rain",
        action="store_false",
        help="a dry night: no rain on the water or in the lit air (w in the window)",
    )
    parser.add_argument("--seed", type=int, default=7, help="which scatter of the bulbs (default 7)")
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument(
        "--size",
        type=parse_size,
        metavar="WxH",
        help="the window's size (default 1280x720), or a film's (default 1920x1080)",
    )
    parser.add_argument(
        "--record",
        type=Path,
        metavar="PATH",
        help="save what the MIDI inputs play to this MIDI file, as played, to film it later with --file and --film",
    )
    parser.add_argument(
        "--film",
        type=Path,
        metavar="PATH",
        help="render the piece or the --file to a video file (.mp4) instead of opening a window; needs ffmpeg",
    )
    parser.add_argument(
        "--seconds",
        type=float,
        metavar="N",
        help=f"with --film: how long the film is (default: the --file and its last notes' fading, or {FILM_SECONDS:g})",
    )
    parser.add_argument(
        "--audio", type=Path, metavar="PATH", help="with --film: a sound file to lay under the picture"
    )
    parser.add_argument(
        "--audio-lead",
        type=float,
        default=0.0,
        metavar="SECONDS",
        help="with --audio: how far into the sound file the first note sounds (default 0)",
    )
    parser.add_argument(
        "--fade",
        type=float,
        default=FADE,
        metavar="SECONDS",
        help=f"with --film: how long the picture and the sound take to fade out at the end (default {FADE:g})",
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
    if args.file is not None and not args.file.is_file():
        parser.error(f"--file: no such file: {args.file}")
    if args.audio is not None and not args.audio.is_file():
        parser.error(f"--audio: no such file: {args.audio}")
    size = args.size or ((1920, 1080) if args.film is not None else (1280, 720))

    names = tuple(kiln.midi.inputs())
    if args.list:
        print("\n".join(names) if names else "no MIDI input found")
        return
    if args.still is not None or args.film is not None:
        app = Filament(
            demo=True,
            file=args.file,
            scattered=not args.ordered,
            mute=True,
            preheat=args.preheat,
            rain=args.rain,
            seed=args.seed,
            at=args.at,
            step=STILL_STEP,
        )
        app.bulbs.resonance = RESONANCE if args.resonance else 0.0
        if args.film is not None:
            # A file is filmed to its end and through its last notes' fading, where it would start again.
            whole = app.player.length + TAIL if args.file is not None else FILM_SECONDS + args.at
            seconds = args.seconds if args.seconds is not None else max(whole - args.at, 1.0)
            print(f"filament: filming {seconds:.0f} seconds to {args.film}", flush=True)
            film(app, args.film, seconds, size, args.audio, args.audio_lead, args.fade)
            print(f"filament: wrote {args.film}")
            return
        frame = kiln.testing.render_frames(app, frames=max(1, args.frames), size=size, background=0)
        args.still.parent.mkdir(parents=True, exist_ok=True)
        from PIL import Image

        Image.fromarray(np.ascontiguousarray(frame[..., :3])).save(args.still)
        print(f"filament: wrote {args.still}")
        return

    listen = tuple(args.input) if args.input else names
    demo = args.demo or args.file is not None or not listen
    playing = f"playing {args.file.name}" if args.file else "playing the piece"
    if listen:
        print(
            f"filament: listening to {', '.join(listen)}"
            + (f", and {playing} (space stops it)" if demo else "")
        )
    else:
        print(f"filament: no MIDI input found; {playing} (space stops it)")
    app = Filament(
        listen,
        demo=demo,
        file=args.file,
        to=args.to,
        sound=args.sound,
        scattered=not args.ordered,
        mute=args.mute,
        preheat=args.preheat,
        rain=args.rain,
        record=args.record,
        seed=args.seed,
        at=args.at,
    )
    if args.record is not None:
        print(f"filament: saving what it hears to {args.record}")
    app.bulbs.resonance = RESONANCE if args.resonance else 0.0
    kiln.run(app, *size, title="filament", fullscreen=args.fullscreen, background=0)


if __name__ == "__main__":
    main()
