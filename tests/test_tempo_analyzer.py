"""Tempo analyzer tests: feed a stream of evenly-spaced plucks, check BPM."""
from __future__ import annotations

import numpy as np
import pytest

from guitar_tutor.core.types import AudioWindow, TempoEvent
from guitar_tutor.features.tempo.analyzer import TempoAnalyzer

SR = 22050


def click_train(bpm: float, seconds: float, phase_s: float = 0.0) -> np.ndarray:
    """Rendered click track: each beat is a short attack + decay."""
    n = int(SR * seconds)
    sig = np.zeros(n, dtype=np.float32)
    period = 60.0 / bpm
    t = phase_s
    click_len = int(SR * 0.02)
    decay = np.exp(-np.linspace(0, 5, click_len, dtype=np.float32))
    tone = np.sin(2 * np.pi * 1000 * np.arange(click_len, dtype=np.float32) / SR) * decay
    while t < seconds:
        i = int(t * SR)
        j = min(i + click_len, n)
        sig[i:j] += tone[: j - i] * 0.8
        t += period
    return sig


def drive(analyzer: TempoAnalyzer, signal: np.ndarray, *, seconds: float, tick_s: float = 0.2) -> list[TempoEvent]:
    """Feed `signal` to `analyzer` in tick-sized windows and collect events."""
    events: list[TempoEvent] = []
    tick_samples = int(SR * tick_s)
    hist_samples = int(SR * max(analyzer.ONSET_WINDOW_SECONDS, 2.0))
    for end in range(tick_samples, int(SR * seconds) + 1, tick_samples):
        start = max(0, end - hist_samples)
        buf = signal[start:end]
        if len(buf) < hist_samples:
            pad = np.zeros(hist_samples - len(buf), dtype=np.float32)
            buf = np.concatenate([pad, buf])
        window = AudioWindow(samples=buf, sample_rate=SR, timestamp=end / SR)
        ev = analyzer.analyze(window)
        if isinstance(ev, TempoEvent):
            events.append(ev)
    return events


@pytest.mark.parametrize("bpm", [60.0, 90.0, 120.0])
def test_steady_click_track_gives_correct_bpm(bpm):
    analyzer = TempoAnalyzer(sample_rate=SR)
    sig = click_train(bpm, seconds=10.0)
    events = drive(analyzer, sig, seconds=10.0)
    with_tempo = [e for e in events if e.bpm > 0]
    assert with_tempo, "expected a tempo estimate after ~10 s of clicks"
    final = with_tempo[-1]
    assert abs(final.bpm - bpm) < 4.0, f"expected ~{bpm} BPM, got {final.bpm:.1f}"
    assert final.steadiness > 0.6, f"steady track should read steady, got {final.steadiness:.2f}"
    assert final.drift in ("steady", "")   # steady clicks shouldn't drift


def test_silent_input_emits_low_count():
    analyzer = TempoAnalyzer(sample_rate=SR)
    sig = np.zeros(int(SR * 5), dtype=np.float32)
    events = drive(analyzer, sig, seconds=5.0)
    for ev in events:
        assert ev.bpm == 0.0
        assert ev.onset_count < analyzer.MIN_ONSETS
