"""What sounds the notes Filament plays itself: a soft piano voice on Kiln's synth, or another instrument over MIDI."""

from __future__ import annotations

import kiln


class Piano:
    """Sixteen voices of a quiet piano. ``strike`` a note, ``damp`` it when it stops ringing."""

    def __init__(self) -> None:
        synth = kiln.Synth(polyphony=16)
        synth.osc1_wave, synth.osc2_wave = "triangle", "sine"
        synth.osc2_octave, synth.osc2_level, synth.detune, synth.drift = 1, 0.3, 2.0, 2.0
        synth.filter_type, synth.cutoff, synth.keytrack, synth.drive = "lp24", 800.0, 0.7, 0.1
        # The hammer: the filter opens for an instant, more the harder the key is hit.
        synth.filter_env_amount, synth.filter_attack, synth.filter_decay = 3.0, 0.001, 0.45
        synth.filter_sustain, synth.filter_release = 0.1, 0.3
        # The string: it only fades, and stops when damped.
        synth.attack, synth.decay, synth.sustain, synth.release = 0.003, 3.2, 0.0, 0.3
        synth.volume = 0.9
        synth.fx = [kiln.Reverb(size=0.85, decay=3.5, damping=0.5, mix=0.3)]
        self.synth = synth

    def strike(self, note: int, velocity: float) -> None:
        # Recorded playing sits near velocity 0.35: the 0.6 lifts it, so soft pieces are still heard.
        self.synth.note_on(kiln.note_to_freq(note), velocity**0.6)

    def damp(self, note: int) -> None:
        self.synth.note_off(kiln.note_to_freq(note))

    def silence(self) -> None:
        self.synth.note_off()


class Remote:
    """Another instrument plays the notes: a MIDI output, such as a digital piano or Ableton Live.

    It is sent each note when it is struck and its note-off when it stops ringing, so the pedal
    is already in the notes' lengths and no controller is sent.

    Args:
        name: The MIDI output's name, or a part of it that only one output has.
    """

    def __init__(self, name: str) -> None:
        self.out = kiln.MidiOutput(name)

    def strike(self, note: int, velocity: float) -> None:
        self.out.note_on(note, velocity)

    def damp(self, note: int) -> None:
        self.out.note_off(note)

    def silence(self) -> None:
        self.out.all_notes_off()
