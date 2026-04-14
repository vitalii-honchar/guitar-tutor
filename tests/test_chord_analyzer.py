"""Feed synthesized triad audio through ChordAnalyzer; assert correct labels."""
from __future__ import annotations

import numpy as np
import pytest

from guitar_tutor.core.types import AudioWindow, ChordEvent
from guitar_tutor.features.chord.analyzer import ChordAnalyzer
from guitar_tutor.features.chord.templates import PITCH_CLASSES

SR = 22050   # lower rate → faster tests; CQT still fine
DURATION = 1.0


# pitch-class -> one octave frequency (A4 = 440)
# C4 ≈ 261.63
_PC_FREQ = {
    pc: 261.63 * (2 ** (i / 12.0)) for i, pc in enumerate(PITCH_CLASSES)
}


TRIADS: dict[str, tuple[str, str, str]] = {
    "C":  ("C", "E", "G"),
    "G":  ("G", "B", "D"),
    "D":  ("D", "F#", "A"),
    "A":  ("A", "C#", "E"),
    "E":  ("E", "G#", "B"),
    "Am": ("A", "C", "E"),
    "Em": ("E", "G", "B"),
    "Dm": ("D", "F", "A"),
    "F":  ("F", "A", "C"),
}


def synth(chord: tuple[str, str, str], seconds: float = DURATION) -> np.ndarray:
    t = np.arange(int(SR * seconds), dtype=np.float32) / SR
    sig = np.zeros_like(t)
    for pc in chord:
        f = _PC_FREQ[pc]
        # fundamental + 2 harmonics → somewhat guitar-ish spectrum
        sig += np.sin(2 * np.pi * f * t)
        sig += 0.5 * np.sin(2 * np.pi * 2 * f * t)
        sig += 0.3 * np.sin(2 * np.pi * 3 * f * t)
    sig /= np.max(np.abs(sig)) + 1e-9
    sig *= 0.6
    return sig.astype(np.float32)


@pytest.mark.parametrize(("name", "notes"), list(TRIADS.items()))
def test_analyzer_identifies_each_triad(name, notes):
    analyzer = ChordAnalyzer(sample_rate=SR, hold_frames=1, smooth_frames=1)
    samples = synth(notes)
    window = AudioWindow(samples=samples, sample_rate=SR, timestamp=0.0)
    ev = analyzer.analyze(window)
    assert isinstance(ev, ChordEvent)
    assert ev.chord == name, f"expected {name}, got {ev.chord} (conf={ev.confidence:+.2f})"
    assert ev.confidence > 0.0


def test_silence_returns_no_chord():
    analyzer = ChordAnalyzer(sample_rate=SR)
    silence = np.zeros(int(SR * DURATION), dtype=np.float32)
    ev = analyzer.analyze(AudioWindow(samples=silence, sample_rate=SR, timestamp=0.0))
    assert isinstance(ev, ChordEvent)
    assert ev.chord is None
    assert ev.reason == "silent"
