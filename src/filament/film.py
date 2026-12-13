"""A film of the room: its frames drawn one by one, however long each takes, and encoded by ffmpeg."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import kiln
import kiln.testing
import numpy as np

from .midifile import LEAD

FPS = 60  # frames a second
FADE = 1.0  # seconds the picture and the sound take to fade out at the end, unless told otherwise


def command(
    ffmpeg: str,
    width: int,
    height: int,
    seconds: float,
    path: Path,
    audio: Path | None = None,
    audio_lead: float = 0.0,
    fade: float = FADE,
) -> list[str]:
    """The ffmpeg command that encodes raw frames from its standard input into ``path``."""
    fade = min(max(fade, 0.01), seconds)
    fade = f"st={seconds - fade:.3f}:d={fade:.3f}"
    args = [ffmpeg, "-loglevel", "error", "-y"]
    args += ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(FPS), "-i", "-"]
    sound: list[str] = []
    if audio is not None:
        # The film's first note is LEAD seconds in; the sound file's is audio_lead seconds in.
        late = LEAD - audio_lead
        if late < 0:
            args += ["-ss", f"{-late:.4f}"]
        args += ["-i", str(audio)]
        delay = f"adelay={round(late * 1000)}:all=1," if late > 0 else ""
        sound = ["-af", f"{delay}afade=t=out:{fade}", "-c:a", "aac", "-b:a", "256k"]
    # H.264 as every player reads it, which wants even sides.
    picture = ["-vf", f"fade=t=out:{fade},pad=ceil(iw/2)*2:ceil(ih/2)*2"]
    picture += ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p"]
    return args + picture + sound + ["-movflags", "+faststart", "-t", f"{seconds:.3f}", str(path)]


def film(
    app: kiln.App,
    path: str | Path,
    seconds: float,
    size: tuple[int, int] = (1920, 1080),
    audio: str | Path | None = None,
    audio_lead: float = 0.0,
    fade: float = FADE,
) -> None:
    """Renders ``seconds`` of ``app`` to the video file ``path`` (an ``.mp4``), with ``audio`` under it.

    The app must advance by 1/60 of a second a frame whatever the clock says (``Filament(step=1 / FPS)``):
    the frames are drawn as fast as the machine can, not in real time.

    Args:
        app: The room, about to play what is to be filmed.
        path: The file to write.
        seconds: How long the film is.
        size: The picture's width and height in pixels.
        audio: A sound file to lay under the picture.
        audio_lead: Seconds into that file at which the first note sounds. The first note is
            lit ``LEAD`` seconds into the film, and the sound is moved to meet it.
        fade: Seconds the picture and the sound take to fade out at the end.

    Raises:
        RuntimeError: ffmpeg is not installed, or it failed.
    """
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("a film needs ffmpeg (brew install ffmpeg)")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = max(1, round(seconds * FPS))
    encoder: subprocess.Popen | None = None
    done = 0

    def keep(frame: np.ndarray) -> None:
        nonlocal encoder, done
        if encoder is None:
            height, width = frame.shape[:2]
            sound = None if audio is None else Path(audio)
            encoder = subprocess.Popen(
                command(ffmpeg, width, height, frames / FPS, path, sound, audio_lead, fade),
                stdin=subprocess.PIPE,
            )
        encoder.stdin.write(np.ascontiguousarray(frame[..., :3]).tobytes())
        done += 1
        if done % (FPS * 10) == 0:
            print(f"filament: filmed {done / FPS:.0f} of {frames / FPS:.0f} seconds", flush=True)

    try:
        kiln.testing.render_frames(app, frames=frames, size=size, on_frame=keep, background=0)
    finally:
        failed = 0
        if encoder is not None:
            encoder.stdin.close()
            failed = encoder.wait()
    if failed:
        raise RuntimeError(f"ffmpeg failed writing {path} (exit code {failed})")
