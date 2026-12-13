"""Test runs keep to themselves: no window takes the focus, no sound device or MIDI port opens."""

import os

os.environ.setdefault("KILN_BACKGROUND", "1")
os.environ.setdefault("KILN_AUDIO", "offline")
os.environ.setdefault("KILN_MIDI_BACKEND", "fake")
