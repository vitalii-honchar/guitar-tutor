"""Chord analyzer: chromagram + cosine template match + hysteresis."""
from __future__ import annotations

from collections import deque

import numpy as np

from guitar_tutor.core.types import AnalysisEvent, AudioWindow, ChordEvent

from .templates import templates_matrix


class ChordAnalyzer:
    name = "chord"
    hop_seconds = 0.1

    def __init__(
        self,
        sample_rate: int,
        *,
        silence_dbfs: float = -45.0,
        min_margin: float = 0.03,
        hold_frames: int = 3,
        smooth_frames: int = 3,
    ) -> None:
        self.sample_rate = sample_rate
        self.silence_dbfs = silence_dbfs
        self.min_margin = min_margin
        self.hold_frames = hold_frames
        self.smooth_frames = smooth_frames

        self._names, self._tmpl = templates_matrix()
        self._chroma_history: deque[np.ndarray] = deque(maxlen=smooth_frames)
        self._last_candidate: str | None = None
        self._candidate_streak: int = 0
        self._committed: str | None = None

    def _chroma(self, samples: np.ndarray) -> np.ndarray:
        import librosa
        c = librosa.feature.chroma_cqt(
            y=samples,
            sr=self.sample_rate,
            hop_length=1024,
            n_chroma=12,
        )
        # mean over time → single 12-vec
        result: np.ndarray = c.mean(axis=1).astype(np.float32)
        return result

    def analyze(self, window: AudioWindow) -> AnalysisEvent | None:
        samples = window.samples
        rms = float(np.sqrt(np.mean(samples ** 2) + 1e-12))
        dbfs = 20.0 * np.log10(rms + 1e-9)

        if dbfs < self.silence_dbfs:
            self._chroma_history.clear()
            self._last_candidate = None
            self._candidate_streak = 0
            return ChordEvent(
                timestamp=window.timestamp,
                chord=None,
                confidence=0.0,
                chroma=tuple([0.0] * 12),
                reason="silent",
            )

        raw = self._chroma(samples)
        self._chroma_history.append(raw)
        chroma = np.median(np.stack(self._chroma_history), axis=0)

        norm = chroma / (np.linalg.norm(chroma) + 1e-9)
        sims = self._tmpl @ norm            # cosine (both L2-normalized)
        order = np.argsort(sims)[::-1]
        top1, top2 = int(order[0]), int(order[1])
        margin = float(sims[top1] - sims[top2])
        candidate = self._names[top1]

        if candidate == self._last_candidate:
            self._candidate_streak += 1
        else:
            self._last_candidate = candidate
            self._candidate_streak = 1

        strong = margin >= self.min_margin
        held = self._candidate_streak >= self.hold_frames
        if strong or held:
            self._committed = candidate

        reason = "ok" if self._committed else "low-confidence"

        return ChordEvent(
            timestamp=window.timestamp,
            chord=self._committed,
            confidence=margin,
            chroma=tuple(float(x) for x in norm),
            reason=reason,
        )
