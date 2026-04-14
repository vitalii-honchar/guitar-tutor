"""Fingerpicking analyzer tests.

Uses synthesized pluck transients (attack envelope + decaying harmonics) so
onset detection has a real transient to latch onto.
"""
from __future__ import annotations

import numpy as np
import pytest

from guitar_tutor.core.types import AudioWindow, PickEvent
from guitar_tutor.features.picking.analyzer import (
    PickingAnalyzer,
    freq_to_note,
    freq_to_string_fret,
)

SR = 22050


def pluck(freq: float, seconds: float = 0.35, onset_offset_from_end: float = 0.13) -> np.ndarray:
    """Single decaying-harmonic pluck ending near the buffer tail.

    `onset_offset_from_end` places the attack so the pluck starts
    that many seconds before the end of the buffer — mimicking how a live
    rolling buffer looks just after a real pluck (onset in the fresh tail).
    """
    n = int(SR * seconds)
    t = np.arange(n, dtype=np.float32) / SR
    onset_sample = max(0, n - int(SR * onset_offset_from_end))
    attack_samples = int(SR * 0.005)
    env = np.zeros(n, dtype=np.float32)
    ramp_end = min(n, onset_sample + attack_samples)
    if ramp_end > onset_sample:
        env[onset_sample:ramp_end] = np.linspace(
            0.0, 1.0, ramp_end - onset_sample, dtype=np.float32
        )
    tail_len = n - ramp_end
    if tail_len > 0:
        env[ramp_end:] = np.exp(-4.0 * t[:tail_len]).astype(np.float32)
    sig = np.zeros(n, dtype=np.float32)
    for h, amp in [(1, 1.0), (2, 0.6), (3, 0.35), (4, 0.2)]:
        sig += amp * np.sin(2 * np.pi * h * freq * t)
    sig *= env
    sig /= np.max(np.abs(sig)) + 1e-9
    return (sig * 0.8).astype(np.float32)


@pytest.mark.parametrize(
    ("freq", "expected_string", "expected_fret"),
    [
        (82.4069,  "E", 0),   # open low E
        (110.0,    "A", 0),   # open A
        (146.8324, "D", 0),
        (195.9977, "G", 0),
        (246.9417, "B", 0),
        (329.6276, "e", 0),   # open high E
    ],
)
def test_open_strings_are_identified(freq, expected_string, expected_fret):
    analyzer = PickingAnalyzer(sample_rate=SR, min_confidence=0.2)
    samples = pluck(freq)
    ev = analyzer.analyze(AudioWindow(samples=samples, sample_rate=SR, timestamp=1.0))
    assert isinstance(ev, PickEvent), f"no pluck detected for {freq} Hz"
    assert ev.string_name == expected_string
    assert ev.fret == expected_fret
    assert ev.freq > 0
    assert ev.confidence >= 0.2


def test_freq_to_string_fret_fretted_note():
    # G3 (196 Hz) is open G. 3rd fret low E is also G2, but G3 sits on high-E fret 3 or B fret 8
    # We expect the lowest-fret match: open G.
    name, fret = freq_to_string_fret(195.9977)
    assert (name, fret) == ("G", 0)

    # Fretted A at 4th fret F# string? Let's use a clear one: 5th-fret low E = A2.
    name, fret = freq_to_string_fret(110.0)
    assert (name, fret) == ("A", 0)   # open A is lower-fret than E-string fret 5


def test_freq_to_note_matches_standard():
    assert freq_to_note(440.0) == "A4"
    assert freq_to_note(82.4069) == "E2"


def test_silence_yields_no_event():
    analyzer = PickingAnalyzer(sample_rate=SR)
    silence = np.zeros(int(SR * PickingAnalyzer.SEARCH_SECONDS), dtype=np.float32)
    ev = analyzer.analyze(AudioWindow(samples=silence, sample_rate=SR, timestamp=0.0))
    assert ev is None


def test_min_interval_dedups_repeated_plucks():
    analyzer = PickingAnalyzer(sample_rate=SR, min_confidence=0.2)
    samples = pluck(196.0)
    first = analyzer.analyze(AudioWindow(samples=samples, sample_rate=SR, timestamp=1.0))
    # Same buffer replayed at a near-identical timestamp → should dedup.
    again = analyzer.analyze(
        AudioWindow(samples=samples, sample_rate=SR, timestamp=1.0 + 0.01)
    )
    assert first is not None
    assert again is None
