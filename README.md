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
uv run filament --file midi/song.mid     # a MIDI file plays the room instead, over and over, with sound
uv run filament --list                   # the MIDI inputs, then exit
uv run filament --demo --at 88 --still out/88s.png   # the picture 88 seconds into the piece, to a file
```

| Option | Does |
| --- | --- |
| `--input NAME` | Listens only to the MIDI input with `NAME` in its name. Give it again for each further input, as `--input "Digital Piano" --input IAC` for a piano and a clip played in Ableton Live (a track whose MIDI goes to the IAC Driver). Default: every input. |
| `--demo` | Plays the piece that plays itself. On by default when no MIDI input is found. |
| `--file PATH` | A standard MIDI file plays the room in place of that piece: every track as one piano, with its pedal and tempo changes, starting again four seconds after its end. |
| `--to NAME` | The piece's or the file's notes sound on the MIDI output with `NAME` in its name (a digital piano, or Ableton Live through the IAC Driver) in place of Filament's own piano voice. |
| `--sound` | A soft piano sounds for the notes the MIDI input plays (for a keyboard with no sound of its own). |
| `--ordered` | The keys run across the room from left to right, low to high, instead of being scattered over it. |
| `--mute` | No sound at all, not even the piece's. |
| `--preheat LEVEL` | The level every bulb rests at, 0 to 1. Default 0: unplayed bulbs are out. 0.08 is a dull red point in each, which `p` turns on and off in the window. |
| `--resonance` | Starts with resonance on (see `r` below). |
| `--no-rain` | Starts on a dry night: it rains unless this is given (see `w` below). |
| `--seed N` | Which scatter of the bulbs over the floor. Default 7. |
| `--fullscreen`, `--size WxH` | As they say. The window is 1280x720 unless `--size`. |
| `--still PATH` | Renders to an image file instead of opening a window, with `--at` and `--size`. |
| `--record PATH` | Saves what the MIDI inputs play to this MIDI file, as it was played (notes and pedal), to film it later. |
| `--film PATH` | Renders the piece or the `--file` to a video file (`.mp4`) instead of opening a window, with `--seconds`, `--fade`, `--audio` and `--audio-lead`: see Filming it. |
| `--at SECONDS` | Starts this far into the piece. |

Keys in the window:

| Key | Does |
| --- | --- |
| `space` | Stops and starts the piece that plays itself, or the MIDI file, when the room plays one (`--demo`, `--file`, or no MIDI input found). Otherwise it does nothing, so the key cannot set a piece going over what a keyboard or Ableton Live plays. |
| `m` | Moves the keys between their order across the room and a scatter. |
| `p` | Turns the bulbs' resting glow off and on. |
| `r` | Turns resonance on and off: a struck note also lights, dimly, the octaves and fifths that the pedal or a held key leaves free to sound. Off at the start. |
| `d` | Turns the dust in the air near the brightest bulbs off and on. |
| `w` | Turns the rain off and on: small rings all over the water, and streaks where a bulb lights the air. On at the start. |
| `f` | Fullscreen on and off. |
| `Esc` | Quits. |

## What it listens to

- **Note on** (MIDI notes 21 to 108, a piano's A0 to C8): the key's bulb lights. The softest note gives a dull orange glow and the hardest the full bulb, on a curve that lifts soft playing. Notes off the piano are ignored.
- **Note off**: the note is damped and its bulb falls dark in about a second.
- **Sustain pedal** (controller 64): holds released notes; their bulbs keep fading slowly until the pedal comes up. It holds from half way down and lets go above a third, so a half pedal does not chatter.
- **All notes off** (controllers 120 and 123): every key and the pedal up.

While a note rings, its bulb fades as the string does: about ten seconds to a third of its level at the lowest key, two at the highest. The keys are scattered over the room, so any music lights all of it; with `--ordered` (or `m`) they run across it from left to right as you look at it, low to high, and most music then plays in the middle.

## Playing it from Ableton Live

A clip in Live plays the room through the IAC Driver, macOS's own MIDI cable between programs (turned on in Audio MIDI Setup).

1. In Live's Settings, under Link, Tempo & MIDI, turn **Track** on for the *output* port "IAC Driver (Bus 1)", and leave it off for the *input* port of the same name.
2. Send the clip's notes there. A MIDI track with no instrument: set its **MIDI To** to the IAC Driver. A track with an instrument has no MIDI output, so add a second MIDI track with **MIDI From** the instrument's track, **Monitor** on **In**, and **MIDI To** the IAC Driver.
3. Run `uv run filament --input IAC`. The room makes no sound of its own for a MIDI input: Live's instrument is what is heard.

If the IAC Driver is also on as an input, a track that listens to "All Ins" hears its own notes come back and sends them out again, for ever: thousands of messages a second, and the room flickers instead of following the music. Turning the input port's **Track** off, or giving that track one named input, ends it.

## Filming it

A film is drawn frame by frame, not captured from the screen, so it never stutters; it needs `ffmpeg` (`brew install ffmpeg`).

```sh
uv run filament --input IAC --record midi/take.mid       # play; the take is saved as you go, and when the window closes
uv run filament --file midi/take.mid --film out/take.mp4 --audio take.wav
```

The film is 1920x1080 at 60 frames a second unless `--size`, and runs to the end of the MIDI file and through its last notes' fading (or `--seconds N`; 60 for the piece that plays itself). Picture and sound fade out over its last second, or over `--fade SECONDS`. The sound is whatever played the notes, recorded or exported apart (from Ableton Live: Export Audio/Video). The first note is lit half a second into the film; `--audio-lead SECONDS` says how far into the sound file that note sounds (default 0: the file starts on it), and the sound is moved to meet the light.

## How it is made

| File | Holds |
| --- | --- |
| `src/filament/bulbs.py` | `Bulbs`: the keys and the pedal to a level per bulb, 0 to 1 (what a dimmer would be sent), and the simulated filament that lags behind it. `scatter`: where the bulbs stand. |
| `src/filament/scene.py` | `Scene`: the picture. A dimmed incandescent bulb is both darker and redder, which `emission` computes; `Look` holds the picture's settings. |
| `src/filament/shaders/room.glsl` | The room, traced per pixel: dark water under a night sky and its reflections, the rain on it and in the lit air, the drop and the ring of ripples each struck key sends out, the stands and their reflections, each bulb's glass, filament and brass socket, lit by the bulbs round it, the steam off a lit bulb in the rain, and its halo in the mist, through a lens that focuses where the light is. No walls. |
| `src/filament/shaders/grade.glsl` | The camera: lens flare, exposure, grain. |
| `src/filament/demo.py` | `Player`: the piece that plays itself. |
| `src/filament/film.py` | `film`: the room rendered to a video file through ffmpeg. |
| `src/filament/midifile.py` | `FilePlayer`: a MIDI file as the same kind of performance (read with `mido`). `Take`: what a MIDI input played, saved as such a file. |
| `src/filament/sound.py` | `Piano`: the soft piano voice the piece is heard on. `Remote`: a MIDI output that sounds it instead. |
| `src/filament/__main__.py` | The app and its options. |

The numbers to tune are the constants at the top of `bulbs.py` (how bright, how long a note rings, the resting glow) and the fields of `Look` in `scene.py` (haze, exposure, flare).

## Tests

```sh
uv run pytest
```

Two of the tests open a hidden window and are marked `gpu`.

## MIDI files

`midi/` is ignored by git: put files of your own there. Any standard MIDI file of piano music works. Recorded performances (with real velocities and pedalling) show the room best; the MAESTRO dataset holds 1276 of them (CC BY-NC-SA 4.0), and the Mutopia Project has public-domain scores as MIDI.
