"""The demo's piano: a soft, felt-like voice on Kiln's synth, in a large room."""

from __future__ import annotations

import kiln


class Piano:
    """Sixteen voices of a quiet piano. ``strike`` a note, ``damp`` it when it stops ringing."""

    def __init__(self) -> None:
        synth = kiln.Synth(polyphony=16)
        synth.osc1_wave, synth.osc2_wave = "triangle", "sine"
        synth.osc2_octave, synth.osc2_level, synth.detune, synth.drift = 1, 0.3, 2.0, 2.0
        synth.filter_type, synth.cutoff, synth.keytrack, synth.drive = "lp24", 650.0, 0.7, 0.1
        # The hammer: the filter opens for an instant, more the harder the key is hit.
        synth.filter_env_amount, synth.filter_attack, synth.filter_decay = 3.0, 0.001, 0.45
        synth.filter_sustain, synth.filter_release = 0.1, 0.3
        # The string: it only fades, and stops when damped.
        synth.attack, synth.decay, synth.sustain, synth.release = 0.003, 3.2, 0.0, 0.3
        synth.volume = 0.45
        synth.fx = [kiln.Reverb(size=0.85, decay=3.5, damping=0.5, mix=0.3)]
        self.synth = synth

    def strike(self, note: int, velocity: float) -> None:
        self.synth.note_on(kiln.note_to_freq(note), velocity)

    def damp(self, note: int) -> None:
        self.synth.note_off(kiln.note_to_freq(note))

    def silence(self) -> None:
        self.synth.note_off()
