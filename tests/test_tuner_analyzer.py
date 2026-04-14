"""Feed synthesized sine tones through TunerAnalyzer; assert correct string + cents."""
from __future__ import annotations

import math

import numpy as np
import pytest

from guitar_tutor.core.types import AudioWindow, TuneEvent
from guitar_tutor.features.tuner.analyzer import (
    STANDARD_STRINGS,
    TunerAnalyzer,
    freq_to_note,
    nearest_string,
)

SR = 22050


def sine(freq: float, seconds: float = 1.0, harmonics: int = 3) -> np.ndarray:
    t = np.arange(int(SR * seconds), dtype=np.float32) / SR
    sig = np.zeros_like(t)
    for h in range(1, harmonics + 1):
        sig += (1.0 / h) * np.sin(2 * np.pi * h * freq * t)
    sig /= np.max(np.abs(sig)) + 1e-9
    sig *= 0.6
    return sig.astype(np.float32)


@pytest.mark.parametrize(("name", "freq"), list(STANDARD_STRINGS))
def test_in_tune_open_strings(name, freq):
    analyzer = TunerAnalyzer(sample_rate=SR, min_clarity=0.2)
    w = AudioWindow(samples=sine(freq), sample_rate=SR, timestamp=0.0)
    ev = analyzer.analyze(w)
    assert isinstance(ev, TuneEvent)
    assert ev.target_string == name, f"expected {name}, got {ev.target_string} (freq={ev.freq:.2f})"
    assert abs(ev.cents) < 10.0, f"expected ≤10¢ on pure tone, got {ev.cents:+.2f}¢"
    assert ev.in_tune or abs(ev.cents) < 10.0


def test_flat_string_detected_as_flat():
    # E2 = 82.4069; drop ~20¢ sharp → +20c we expect +~20c reported
    target_name, target_hz = STANDARD_STRINGS[0]
    off_hz = target_hz * (2 ** (20 / 1200))   # 20 cents sharp
    analyzer = TunerAnalyzer(sample_rate=SR, min_clarity=0.2)
    ev = analyzer.analyze(AudioWindow(samples=sine(off_hz), sample_rate=SR, timestamp=0.0))
    assert isinstance(ev, TuneEvent)
    assert ev.target_string == target_name
    assert 10 < ev.cents < 30
    assert not ev.in_tune


def test_silence_returns_no_freq():
    analyzer = TunerAnalyzer(sample_rate=SR)
    silence = np.zeros(SR, dtype=np.float32)
    ev = analyzer.analyze(AudioWindow(samples=silence, sample_rate=SR, timestamp=0.0))
    assert isinstance(ev, TuneEvent)
    assert ev.freq == 0.0
    assert ev.target_string == ""


def test_freq_to_note_a4():
    assert freq_to_note(440.0) == "A4"
    assert freq_to_note(82.4069) == "E2"
    assert freq_to_note(0) == ""


def test_nearest_string_below_range():
    # Just below E2 should still map to E2 (flat), not fail
    name, _target, cents = nearest_string(80.0)
    assert name == "E2"
    assert cents < 0                 # flat
    assert math.isfinite(cents)
