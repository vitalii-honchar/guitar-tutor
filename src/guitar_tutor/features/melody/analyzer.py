"""Monophonic melody tracker: continuous fundamental pitch over time.

Uses probabilistic YIN (`librosa.pyin`) which, unlike plain YIN, also
returns a per-frame voicing probability — we mask out unvoiced frames
cleanly rather than guessing from pitch stability.

Each tick we:

1. Run pyin over the rolling window (~0.75 s).
2. Take the most recent ~0.2 s of estimates; pick the median of voiced
   frames as the current frequency and the mean voiced-probability as
   the clarity.
3. Append to a long contour history (~6 s @ 10 Hz ≈ 60 samples).
4. Label short-term direction (ascending / descending / steady) from the
   last ~0.5 s.

Why this matters: tuner = "is this *string* in tune right now", melody =
"here is the **line** you are playing, frame by frame". The second one is
what you want when practicing a solo or a sung line and asking whether
your pitch is stable, where you're landing between notes, etc.
"""
from __future__ import annotations

import math
from collections import deque

import librosa
import numpy as np

from guitar_tutor.core.types import AnalysisEvent, AudioWindow, MelodyEvent

_NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def freq_to_note(freq: float) -> tuple[str, float]:
    """Return (note, cents_off) for the nearest equal-tempered note. 0 → ('', 0)."""
    if freq <= 0 or not math.isfinite(freq):
        return ("", 0.0)
    midi = 69 + 12 * math.log2(freq / 440.0)
    midi_round = round(midi)
    cents = 100.0 * (midi - midi_round)
    name = _NOTE_NAMES[midi_round % 12]
    octave = midi_round // 12 - 1
    return (f"{name}{octave}", cents)


class MelodyAnalyzer:
    name = "melody"
    hop_seconds = 0.1

    # Pitch search range: low E (~82 Hz) through ~1.5 kHz to cover lead lines
    # well above the 22nd fret of the high E string (~1244 Hz).
    FMIN = 75.0
    FMAX = 1500.0

    # Length of the contour history shown in the UI.
    CONTOUR_LEN = 60

    # Gate quiet frames entirely — avoids spurious pitch on room noise.
    SILENCE_DBFS = -50.0

    # Minimum pyin voicing probability to call a frame "pitched".
    MIN_CLARITY = 0.5

    FRAME_LENGTH = 2048
    HOP_LENGTH = 256

    def __init__(self, sample_rate: int) -> None:
        self.sample_rate = sample_rate
        self._contour: deque[float] = deque(maxlen=self.CONTOUR_LEN)

    def analyze(self, window: AudioWindow) -> AnalysisEvent | None:
        samples = window.samples
        rms = float(np.sqrt(np.mean(samples ** 2) + 1e-12))
        dbfs = 20.0 * np.log10(rms + 1e-9)

        if dbfs < self.SILENCE_DBFS or len(samples) < self.FRAME_LENGTH:
            self._contour.append(0.0)
            return MelodyEvent(
                timestamp=window.timestamp,
                contour=tuple(self._contour),
                direction="silent",
            )

        f0, _voiced_flag, voiced_prob = librosa.pyin(
            y=samples,
            fmin=self.FMIN,
            fmax=self.FMAX,
            sr=window.sample_rate,
            frame_length=self.FRAME_LENGTH,
            hop_length=self.HOP_LENGTH,
        )
        if f0.size == 0:
            self._contour.append(0.0)
            return MelodyEvent(
                timestamp=window.timestamp,
                contour=tuple(self._contour),
                direction="silent",
            )

        # Look at the last ~0.2 s of pyin frames.
        tail_frames = max(1, int(0.2 * window.sample_rate / self.HOP_LENGTH))
        f0_tail = f0[-tail_frames:]
        prob_tail = voiced_prob[-tail_frames:]

        mask = (~np.isnan(f0_tail)) & (prob_tail >= self.MIN_CLARITY)
        if not np.any(mask):
            self._contour.append(0.0)
            return MelodyEvent(
                timestamp=window.timestamp,
                contour=tuple(self._contour),
                direction="silent",
                clarity=float(np.nanmax(prob_tail)) if prob_tail.size else 0.0,
            )

        freq = float(np.median(f0_tail[mask]))
        clarity = float(np.mean(prob_tail[mask]))
        note, cents = freq_to_note(freq)
        self._contour.append(freq)

        return MelodyEvent(
            timestamp=window.timestamp,
            freq=freq,
            note=note,
            cents=cents,
            clarity=clarity,
            contour=tuple(self._contour),
            direction=_direction(self._contour),
        )


def _direction(contour: deque[float]) -> str:
    """Label the last ~0.5 s of pitch motion (5 most recent samples at 10 Hz)."""
    recent = [x for x in list(contour)[-5:] if x > 0]
    if len(recent) < 3:
        return "steady"
    first = recent[0]
    last = recent[-1]
    if first <= 0 or last <= 0:
        return "steady"
    cents_diff = 1200.0 * math.log2(last / first)
    if cents_diff > 40.0:
        return "ascending"
    if cents_diff < -40.0:
        return "descending"
    return "steady"
