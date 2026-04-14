"""Monophonic pitch tracker for guitar tuning.

Uses librosa.yin on the rolling window, maps the fundamental to the nearest
standard-tuning open string (E2 A2 D3 G3 B3 E4), and reports cents off.
"""
from __future__ import annotations

import math

import numpy as np

from guitar_tutor.core.types import AnalysisEvent, AudioWindow, TuneEvent

# Standard tuning (Hz). A4 = 440.
STANDARD_STRINGS: tuple[tuple[str, float], ...] = (
    ("E2",  82.4069),
    ("A2", 110.0000),
    ("D3", 146.8324),
    ("G3", 195.9977),
    ("B3", 246.9417),
    ("E4", 329.6276),
)

_NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def freq_to_note(freq: float) -> str:
    """Return e.g. 'A4' for 440 Hz."""
    if freq <= 0:
        return ""
    midi = 69 + 12 * math.log2(freq / 440.0)
    midi_round = round(midi)
    name = _NOTE_NAMES[midi_round % 12]
    octave = midi_round // 12 - 1
    return f"{name}{octave}"


def nearest_string(freq: float) -> tuple[str, float, float]:
    """Return (name, target_hz, cents_off) for the closest open string."""
    if freq <= 0:
        return ("", 0.0, 0.0)
    best_name = STANDARD_STRINGS[0][0]
    best_hz = STANDARD_STRINGS[0][1]
    best_cents = 1e9
    for name, target in STANDARD_STRINGS:
        cents = 1200.0 * math.log2(freq / target)
        if abs(cents) < abs(best_cents):
            best_name, best_hz, best_cents = name, target, cents
    return (best_name, best_hz, best_cents)


class TunerAnalyzer:
    name = "tuner"
    hop_seconds = 0.08

    # Pitch search range covers E2 (82.4 Hz) down a bit to catch slightly flat low E,
    # up through E4 + a margin for overtone-dominated picks.
    FMIN = 70.0
    FMAX = 500.0

    # in-tune tolerance (cents); ±5¢ is roughly the audible limit for a trained ear.
    TOLERANCE = 5.0

    def __init__(
        self,
        sample_rate: int,
        *,
        silence_dbfs: float = -45.0,
        min_clarity: float = 0.6,
    ) -> None:
        self.sample_rate = sample_rate
        self.silence_dbfs = silence_dbfs
        self.min_clarity = min_clarity

    def _pitch(self, samples: np.ndarray) -> tuple[float, float]:
        """Return (freq_hz, clarity_0_1). 0.0 freq means no confident pitch."""
        import librosa
        # YIN returns per-frame estimates; we take the median over the window
        # for stability on sustained notes.
        f0 = librosa.yin(
            y=samples,
            fmin=self.FMIN,
            fmax=self.FMAX,
            sr=self.sample_rate,
            frame_length=2048,
            hop_length=512,
        )
        if f0.size == 0:
            return (0.0, 0.0)

        # YIN doesn't return voicedness directly; approximate clarity as the
        # fraction of frames whose estimate is within 50¢ of the median — i.e.,
        # how stable the pitch is across the window.
        median = float(np.median(f0))
        if median <= 0 or not math.isfinite(median):
            return (0.0, 0.0)

        cents = 1200.0 * np.log2(np.maximum(f0, 1e-6) / median)
        stable = float(np.mean(np.abs(cents) < 50.0))
        return (median, stable)

    def analyze(self, window: AudioWindow) -> AnalysisEvent | None:
        samples = window.samples
        rms = float(np.sqrt(np.mean(samples ** 2) + 1e-12))
        dbfs = 20.0 * np.log10(rms + 1e-9)

        if dbfs < self.silence_dbfs:
            return TuneEvent(timestamp=window.timestamp, freq=0.0, clarity=0.0)

        freq, clarity = self._pitch(samples)
        if freq <= 0 or clarity < self.min_clarity:
            return TuneEvent(
                timestamp=window.timestamp,
                freq=freq,
                clarity=clarity,
            )

        target_name, target_hz, cents = nearest_string(freq)
        return TuneEvent(
            timestamp=window.timestamp,
            freq=freq,
            note=freq_to_note(freq),
            cents=cents,
            target_string=target_name,
            target_freq=target_hz,
            in_tune=abs(cents) < self.TOLERANCE,
            clarity=clarity,
        )
