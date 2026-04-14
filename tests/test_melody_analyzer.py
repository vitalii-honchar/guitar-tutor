"""Melody analyzer tests."""
from __future__ import annotations

import numpy as np

from guitar_tutor.core.types import AudioWindow, MelodyEvent
from guitar_tutor.features.melody.analyzer import MelodyAnalyzer, freq_to_note

SR = 22050


def sine(freq: float, seconds: float = 0.75, harmonics: int = 3) -> np.ndarray:
    t = np.arange(int(SR * seconds), dtype=np.float32) / SR
    sig = np.zeros_like(t)
    for h in range(1, harmonics + 1):
        sig += (1.0 / h) * np.sin(2 * np.pi * h * freq * t)
    sig /= np.max(np.abs(sig)) + 1e-9
    return (sig * 0.6).astype(np.float32)


def test_freq_to_note_standard_pitches():
    assert freq_to_note(440.0) == ("A4", 0.0)
    name, cents = freq_to_note(262.0)    # near C4 (261.63)
    assert name == "C4"
    assert -10 < cents < 10


def test_melody_tracks_a_sustained_tone():
    analyzer = MelodyAnalyzer(sample_rate=SR)
    ev = analyzer.analyze(AudioWindow(samples=sine(330.0), sample_rate=SR, timestamp=0.75))
    assert isinstance(ev, MelodyEvent)
    assert ev.freq > 0
    assert 320.0 < ev.freq < 340.0
    assert ev.note == "E4"
    assert ev.clarity > 0.3


def test_silence_yields_no_pitch():
    analyzer = MelodyAnalyzer(sample_rate=SR)
    silence = np.zeros(int(SR * 0.75), dtype=np.float32)
    ev = analyzer.analyze(AudioWindow(samples=silence, sample_rate=SR, timestamp=0.0))
    assert isinstance(ev, MelodyEvent)
    assert ev.freq == 0.0
    assert ev.direction == "silent"


def test_direction_detects_ascent():
    analyzer = MelodyAnalyzer(sample_rate=SR)
    freqs = [196.0, 220.0, 247.0, 294.0, 330.0]   # G3 → E4 ascending
    last: MelodyEvent | None = None
    for i, f in enumerate(freqs):
        ev = analyzer.analyze(AudioWindow(samples=sine(f), sample_rate=SR, timestamp=0.75 + i * 0.1))
        assert isinstance(ev, MelodyEvent)
        last = ev
    assert last is not None
    assert last.direction == "ascending"
