"""A MIDI file as a performance: the same events as the piece that plays itself, read from a file."""

from __future__ import annotations

from pathlib import Path

import mido

from .demo import Event

LEAD = 0.5  # seconds before the file's first note
TAIL = 4.0  # seconds after its last event before it starts again


class FilePlayer:
    """Plays a standard MIDI file over and over: ``step(dt)`` returns what fell in the last ``dt`` seconds.

    Every track and channel is played as one piano: the notes, and the sustain pedal (controller
    64). The file's tempo changes are followed; any silence before its first note is skipped.

    Args:
        path: The ``.mid`` file.

    Raises:
        ValueError: The file holds no note.

    Attributes:
        time: Seconds into the file.
        length: Seconds from the start to the file's last event.
    """

    def __init__(self, path: str | Path) -> None:
        events: list[tuple[float, str, int, float]] = []
        at = 0.0
        for message in mido.MidiFile(str(path), clip=True):
            at += message.time
            if message.type == "note_on" and message.velocity > 0:
                events.append((at, "on", message.note, message.velocity / 127))
            elif message.type in ("note_on", "note_off"):
                events.append((at, "off", message.note, 0.0))
            elif message.type == "control_change" and message.control == 64:
                events.append((at, "pedal", 0, message.value / 127))
        first = next((when for when, kind, _, _ in events if kind == "on"), None)
        if first is None:
            raise ValueError(f"{path}: this MIDI file holds no note")
        shift = LEAD - first
        self.events = [(max(when + shift, 0.0), kind, note, value) for when, kind, note, value in events]
        self.length = self.events[-1][0]
        self.time = 0.0
        self._next = 0

    def step(self, dt: float) -> list[Event]:
        """Plays ``dt`` seconds on and returns the events that fell in them, in order."""
        self.time += dt
        played: list[Event] = []
        while self._next < len(self.events) and self.events[self._next][0] <= self.time:
            _, kind, note, value = self.events[self._next]
            played.append((kind, note, value))
            self._next += 1
        if self._next == len(self.events) and self.time > self.length + TAIL:
            self.time, self._next = 0.0, 0
            played.append(("clear", 0, 0.0))
        return played
