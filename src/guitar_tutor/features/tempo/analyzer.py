"""Tempo/BPM estimation from onset timing.

We deliberately avoid librosa.beat.tempo's assumption of a fixed long buffer —
realtime practice has a short, always-growing history. Instead we:

1. Run onset detection on a rolling ~2 s buffer every tick.
2. Append any *new* onset timestamps (outside the MIN_INTERVAL of the last
   one we recorded) to a long-lived onset history (~12 s deep).
3. If we have at least `min_onsets` inside a trailing analysis window,
   compute BPM from the **median inter-onset interval** — robust to the
   occasional missed/extra onset.
4. Report steadiness as `1 - CV` (coefficient of variation) of the intervals,
   clamped to [0, 1]. A metronome reads ~0.95+; loose strumming ~0.5.
5. Report drift: comparing the most recent half of intervals to the earlier
   half, are you rushing or dragging?

The same primitive (onset detection) powers the picking feature, but the
concerns are different enough — picking cares "what note *was* that single
pluck", tempo cares "how evenly are you doing this over time" — that each
feature owns its own analyzer.
"""
from __future__ import annotations

from collections import deque

import librosa
import numpy as np

from guitar_tutor.core.types import AnalysisEvent, AudioWindow, TempoEvent


class TempoAnalyzer:
    name = "tempo"
    hop_seconds = 0.2

    # How much history to keep. ~12 s is enough to see 2 bars at 60 BPM.
    HISTORY_SECONDS = 12.0
    ANALYSIS_SECONDS = 8.0

    # Minimum onsets needed before we emit a tempo.
    MIN_ONSETS = 5

    # Two onsets closer than this are considered the same pluck.
    MIN_INTERVAL = 0.08

    # Look at the last ~2 s of audio each tick for new onsets.
    ONSET_WINDOW_SECONDS = 2.0
    ONSET_HOP = 256

    # How many intervals to echo back to the UI.
    RECENT_INTERVALS = 8

    def __init__(self, sample_rate: int) -> None:
        self.sample_rate = sample_rate
        self._onsets: deque[float] = deque()

    def _prune(self, now: float) -> None:
        cutoff = now - self.HISTORY_SECONDS
        while self._onsets and self._onsets[0] < cutoff:
            self._onsets.popleft()

    def _detect_new_onsets(self, window: AudioWindow) -> list[float]:
        sr = window.sample_rate
        look = int(sr * self.ONSET_WINDOW_SECONDS)
        if len(window.samples) < look:
            return []
        segment = window.samples[-look:]
        segment_t0 = window.timestamp - self.ONSET_WINDOW_SECONDS

        onset_samples = librosa.onset.onset_detect(
            y=segment,
            sr=sr,
            hop_length=self.ONSET_HOP,
            units="samples",
            backtrack=True,
        )
        if len(onset_samples) == 0:
            return []

        last_known = self._onsets[-1] if self._onsets else -1e9
        new_onsets: list[float] = []
        for s in onset_samples:
            t = segment_t0 + float(s) / sr
            if t - last_known < self.MIN_INTERVAL:
                continue
            new_onsets.append(t)
            last_known = t
        return new_onsets

    def analyze(self, window: AudioWindow) -> AnalysisEvent | None:
        for t in self._detect_new_onsets(window):
            self._onsets.append(t)
        self._prune(window.timestamp)

        analysis_cutoff = window.timestamp - self.ANALYSIS_SECONDS
        recent = [t for t in self._onsets if t >= analysis_cutoff]
        if len(recent) < self.MIN_ONSETS:
            return TempoEvent(
                timestamp=window.timestamp,
                onset_count=len(recent),
            )

        intervals = np.diff(np.asarray(recent, dtype=np.float64))
        if intervals.size == 0:
            return TempoEvent(
                timestamp=window.timestamp,
                onset_count=len(recent),
            )

        median = float(np.median(intervals))
        bpm = 60.0 / median if median > 0 else 0.0
        mean = float(np.mean(intervals))
        std = float(np.std(intervals))
        cv = std / mean if mean > 0 else 1.0
        steadiness = max(0.0, min(1.0, 1.0 - cv))

        drift = self._drift_label(intervals)
        tail = [float(x) * 1000.0 for x in intervals[-self.RECENT_INTERVALS :]]
        last_interval_ms = tail[-1] if tail else 0.0

        return TempoEvent(
            timestamp=window.timestamp,
            bpm=bpm,
            steadiness=steadiness,
            onset_count=len(recent),
            last_interval_ms=last_interval_ms,
            recent_intervals_ms=tuple(tail),
            drift=drift,
        )

    @staticmethod
    def _drift_label(intervals: np.ndarray) -> str:
        if intervals.size < 4:
            return ""
        half = intervals.size // 2
        early = float(np.median(intervals[:half]))
        late = float(np.median(intervals[half:]))
        if early <= 0 or late <= 0:
            return ""
        ratio = late / early
        if ratio < 0.94:
            return "rushing"
        if ratio > 1.06:
            return "dragging"
        return "steady"
