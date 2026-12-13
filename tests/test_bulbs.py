"""The bulbs' levels from the keys and the pedal, where they stand, and the piece that plays them."""

import numpy as np
import pytest

from filament.bulbs import CAMERA_BACK, COUNT, HIGH, LOW, PREHEAT, RESONANCE, Bulbs, scatter, strike
from filament.demo import Player

MIDDLE_C = 60


def test_a_key_lights_its_own_bulb_as_bright_as_it_is_hit():
    soft, hard = Bulbs(PREHEAT), Bulbs(PREHEAT)
    soft.note_on(MIDDLE_C, 0.2)
    hard.note_on(MIDDLE_C, 0.9)
    assert soft.level[MIDDLE_C - LOW] == pytest.approx(strike(0.2))
    assert hard.level[MIDDLE_C - LOW] == pytest.approx(strike(0.9))
    assert hard.level[MIDDLE_C - LOW] > soft.level[MIDDLE_C - LOW]
    others = np.delete(hard.level, MIDDLE_C - LOW)
    assert np.all(others == PREHEAT)
    hard.note_on(LOW - 1, 1.0)  # a note off the piano lights nothing
    assert np.all(np.delete(hard.level, MIDDLE_C - LOW) == PREHEAT)


def test_a_held_note_fades_slowly_and_a_released_one_quickly_back_to_its_rest():
    held, released = Bulbs(PREHEAT), Bulbs(PREHEAT)
    for bulbs in (held, released):
        bulbs.note_on(MIDDLE_C, 0.8)
    released.note_off(MIDDLE_C)
    for _ in range(120):  # two seconds
        held.step(1 / 60)
        released.step(1 / 60)
    i = MIDDLE_C - LOW
    assert 0.6 * strike(0.8) < held.level[i] < strike(0.8)
    assert released.level[i] == PREHEAT
    assert released.heat[i] == pytest.approx(PREHEAT, abs=0.03)  # the filament has cooled with it


def test_the_pedal_holds_a_released_note_until_it_comes_up():
    bulbs = Bulbs(PREHEAT)
    bulbs.pedal_to(0.4)  # not far enough down to hold
    assert not bulbs.pedal
    bulbs.pedal_to(0.9)
    bulbs.note_on(MIDDLE_C, 0.8)
    bulbs.note_off(MIDDLE_C)
    for _ in range(30):
        bulbs.step(1 / 60)
    i = MIDDLE_C - LOW
    assert bulbs.ringing[i] and bulbs.level[i] > 0.8 * strike(0.8)
    bulbs.pedal_to(0.4)  # a half pedal still holds once it is down
    assert bulbs.pedal and bulbs.ringing[i]
    bulbs.pedal_to(0.1)
    for _ in range(60):
        bulbs.step(1 / 60)
    assert not bulbs.ringing[i] and bulbs.level[i] == PREHEAT


def test_the_filament_follows_its_dimmer_a_moment_late():
    bulbs = Bulbs(PREHEAT)
    bulbs.note_on(MIDDLE_C, 1.0)
    i = MIDDLE_C - LOW
    bulbs.step(1 / 60)
    assert PREHEAT < bulbs.heat[i] < 0.6 * bulbs.level[i]
    for _ in range(12):  # a fifth of a second
        bulbs.step(1 / 60)
    assert bulbs.heat[i] == pytest.approx(bulbs.level[i], abs=0.02)


def test_the_bulbs_stand_apart_low_keys_to_the_left():
    layout = scatter()
    assert len(layout.x) == len(layout.y) == len(layout.z) == COUNT == HIGH - LOW + 1
    spots = np.column_stack([layout.x, layout.z])
    apart = np.linalg.norm(spots[:, None] - spots[None], axis=2) + 1e9 * np.eye(COUNT)
    assert apart.min() > 0.6
    assert np.all(layout.y > 0.1)
    across = layout.x / (layout.z + CAMERA_BACK)
    assert np.corrcoef(across, np.arange(COUNT))[0, 1] > 0.95


def test_the_piece_plays_piano_keys_and_lets_every_one_go():
    def performance():
        player, events = Player(seed=3), []
        for _ in range(140 * 60):  # one time through the piece, and a little more
            events += player.step(1 / 60)
        return events

    events = performance()
    assert events == performance()  # the same seed plays the same notes
    down = [e for e in events if e[0] == "on"]
    assert len(down) > 300
    assert all(LOW <= note <= HIGH and 0.0 < velocity <= 1.0 for _, note, velocity in down)
    assert max(v for _, _, v in down) > 0.85 and min(v for _, _, v in down) < 0.3  # loud and soft both
    held = set()
    for kind, note, _ in events:
        if kind == "on":
            held.add(note)
        elif kind == "off":
            held.discard(note)
    assert len(held) <= 12  # only the notes still sounding at the cut
    assert {value for kind, _, value in events if kind == "pedal"} == {0.0, 1.0}


def test_a_midi_file_plays_its_notes_and_pedal_at_its_tempo_then_starts_again(tmp_path):
    import mido

    from filament.midifile import LEAD, TAIL, FilePlayer

    track = mido.MidiTrack()
    track.append(mido.MetaMessage("set_tempo", tempo=1_000_000, time=0))  # a second a beat
    track.append(mido.Message("note_on", note=60, velocity=127, time=960))  # two beats of silence, skipped
    track.append(mido.Message("control_change", control=64, value=127, time=240))
    track.append(
        mido.Message("note_on", note=60, velocity=0, time=240)
    )  # a note-on at velocity 0 is a note-off
    track.append(mido.MetaMessage("set_tempo", tempo=500_000, time=0))  # twice as fast from here
    track.append(mido.Message("note_on", note=72, velocity=64, time=480))
    track.append(mido.Message("note_off", note=72, velocity=0, time=480))
    song = mido.MidiFile(ticks_per_beat=480)
    song.tracks.append(track)
    song.save(tmp_path / "song.mid")

    player = FilePlayer(tmp_path / "song.mid")
    assert [(round(when, 3), kind, note, round(value, 2)) for when, kind, note, value in player.events] == [
        (LEAD, "on", 60, 1.0),
        (LEAD + 0.5, "pedal", 0, 1.0),
        (LEAD + 1.0, "off", 60, 0.0),
        (LEAD + 1.5, "on", 72, 0.5),
        (LEAD + 2.0, "off", 72, 0.0),
    ]
    played = player.step(LEAD + 1.2)
    assert [kind for kind, _, _ in played] == ["on", "pedal", "off"]
    again = player.step(1.0 + TAIL)
    assert [kind for kind, _, _ in again] == ["on", "off", "clear"] and player.time == 0.0
    assert player.step(LEAD)[0] == ("on", 60, 1.0)


def test_a_bulb_is_out_at_rest_and_a_damped_note_goes_fully_out():
    bulbs = Bulbs()
    assert np.all(bulbs.level == 0.0)
    bulbs.note_on(MIDDLE_C, 0.8)
    bulbs.note_off(MIDDLE_C)
    for _ in range(300):
        bulbs.step(1 / 60)
    assert np.all(bulbs.level == 0.0) and bulbs.heat[MIDDLE_C - LOW] < 0.01


def test_with_resonance_a_struck_note_sets_off_its_free_octaves_until_the_pedal_lifts():
    bulbs = Bulbs()
    bulbs.resonance = RESONANCE
    bulbs.note_on(MIDDLE_C, 1.0)
    i = MIDDLE_C - LOW
    assert bulbs.level[i + 12] == 0.0  # no pedal, no held key: its dampers are down
    bulbs.sustain(True)
    bulbs.note_on(MIDDLE_C, 1.0)
    assert bulbs.level[i] == 1.0
    assert bulbs.level[i + 12] == bulbs.level[i - 12] == pytest.approx(RESONANCE)
    assert 0.0 < bulbs.level[i + 7] < bulbs.level[i + 19] < RESONANCE
    assert bulbs.level[i + 1] == 0.0
    bulbs.sustain(False)
    for _ in range(300):
        bulbs.step(1 / 60)
    assert bulbs.level[i + 12] == 0.0 and bulbs.level[i] > 0.3  # the held key rings on alone
