"""The room on screen: a struck key lights the picture, from the app and from a MIDI input."""

import kiln.testing
import numpy as np
import pytest

from filament.__main__ import Filament
from filament.bulbs import LOW

SIZE = (320, 180)


@pytest.mark.gpu
def test_a_struck_key_lights_the_room():
    dark, lit = Filament(mute=True, step=1 / 60), Filament(mute=True, step=1 / 60)
    for note in (40, 60, 80):
        lit.play("on", note, 1.0)
    frames = [
        kiln.testing.render_frames(app, frames=12, size=SIZE, background=0)[..., :3].astype(float)
        for app in (dark, lit)
    ]
    assert frames[0].mean() < 12  # a dark room at rest
    assert frames[1].mean() > 2 * frames[0].mean()
    assert frames[1].max() > 240  # a filament is white-hot


@pytest.mark.gpu
def test_a_midi_keyboard_lights_its_bulb_and_the_pedal_holds_it():
    from kiln._midi_fake import install

    fake = install(["Piano"], [])

    class Played(Filament):
        def update(self):
            frame = kiln.clock.frame
            if frame == 1:
                fake.inject([0xB0, 64, 127])  # pedal down
                fake.inject([0x90, 72, 100])  # C5, forte
            elif frame == 3:
                fake.inject([0x80, 72, 0])
            elif frame == 12:
                self.pedalled = float(self.bulbs.level[72 - LOW])
                fake.inject([0xB0, 64, 0])  # pedal up
            super().update()

    app = Played(("Piano",), mute=True, step=1 / 60)
    kiln.testing.render_frames(app, frames=80, size=SIZE, background=0)
    assert app.pedalled > 0.8
    assert len(app.drops) == 1  # the struck key's ripple on the water
    assert 0.0 < app.bulbs.level[72 - LOW] < 0.05  # damped: fading out
    assert np.all(np.delete(app.bulbs.level, 72 - LOW) == 0.0)  # an unplayed bulb is out


def test_space_plays_the_piece_only_when_the_room_was_asked_for_one():
    listening, playing = Filament(mute=True), Filament(demo=True, mute=True)
    listening.key_pressed(ord(" "))
    assert listening.player is None  # nothing joins what a keyboard or Ableton Live plays
    playing.key_pressed(ord(" "))
    assert playing.player is None
    playing.key_pressed(ord(" "))
    assert playing.player is not None
