# Filament

A dark room of 88 incandescent bulbs, one for each key of a piano. Play the piano and each key lights its own bulb, as bright as the key was hit; the light fades as the note does. It is a simulation, built on Kiln (a separate repo: the creative-coding framework it runs on), of a show where a pianist plays in a field of bulbs. The piano is not in the picture: it is the real one you play. The same levels are meant to drive real bulbs in a garden later.

## Install

Filament depends on Kiln (`kiln-gl`, with its `midi` and `sound` extras) by path, `../kiln-main` (see `pyproject.toml`): keep a checkout of Kiln's `main` there, next to this repo. Python 3.13 or later.

```sh
uv sync
```

## Run

```sh
uv run filament                          # every MIDI input found lights the room; with none, a piece plays itself
uv run filament --input "Digital Piano"  # only the MIDI input with that in its name
uv run filament --demo                   # the piece that plays itself, with sound, whatever is plugged in
uv run filament --list                   # the MIDI inputs, then exit
uv run filament --demo --at 88 --still out/88s.png   # the picture 88 seconds into the piece, to a file
```

| Option | Does |
| --- | --- |
| `--input NAME` | Listens only to the MIDI input with `NAME` in its name. Default: every input. |
| `--demo` | Plays the piece that plays itself. On by default when no MIDI input is found. |
| `--sound` | A soft piano sounds for the notes the MIDI input plays (for a keyboard with no sound of its own). |
| `--mute` | No sound at all, not even the piece's. |
| `--preheat LEVEL` | The level every bulb rests at, 0 to 1. Default 0.08, a dull red point; 0 puts unplayed bulbs out. |
| `--seed N` | Which scatter of the bulbs over the floor. Default 7. |
| `--fullscreen`, `--size WxH` | As they say. The window is 1280x720 unless `--size`. |
| `--still PATH` | Renders to an image file instead of opening a window, with `--at` and `--size`. |
| `--at SECONDS` | Starts this far into the piece. |

Keys in the window:

| Key | Does |
| --- | --- |
| `space` | Starts and stops the piece that plays itself. |
| `p` | Turns the bulbs' resting glow off and on. |
| `f` | Fullscreen on and off. |
| `Esc` | Quits. |

## What it listens to

- **Note on** (MIDI notes 21 to 108, a piano's A0 to C8): the key's bulb lights. The softest note gives a dull orange glow and the hardest the full bulb. Notes off the piano are ignored.
- **Note off**: the note is damped and its bulb falls dark in about a second.
- **Sustain pedal** (controller 64): holds released notes; their bulbs keep fading slowly until the pedal comes up.
- **All notes off** (controllers 120 and 123): every key and the pedal up.

While a note rings, its bulb fades as the string does: about ten seconds to a third of its level at the lowest key, two at the highest. The keys run across the room from left to right as you look at it, low to high, and are spread in depth at random.

## How it is made

| File | Holds |
| --- | --- |
| `src/filament/bulbs.py` | `Bulbs`: the keys and the pedal to a level per bulb, 0 to 1 (what a dimmer would be sent), and the simulated filament that lags behind it. `scatter`: where the bulbs stand. |
| `src/filament/scene.py` | `Scene`: the picture. A dimmed incandescent bulb is both darker and redder, which `emission` computes; `Look` holds the picture's settings. |
| `src/filament/shaders/room.glsl` | The room, traced per pixel: the floor and its reflections, the wall, the stands, each bulb's glass and its halo in the haze. |
| `src/filament/shaders/grade.glsl` | The camera: lens flare, exposure, grain. |
| `src/filament/demo.py` | `Player`: the piece that plays itself. |
| `src/filament/sound.py` | `Piano`: the soft piano voice the piece is heard on. |
| `src/filament/__main__.py` | The app and its options. |

The numbers to tune are the constants at the top of `bulbs.py` (how bright, how long a note rings, the resting glow) and the fields of `Look` in `scene.py` (haze, exposure, flare).

## Tests

```sh
uv run pytest
```

Two of the tests open a hidden window and are marked `gpu`.
