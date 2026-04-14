"""Input level / clipping analyzer."""
from __future__ import annotations

import numpy as np

from guitar_tutor.core.types import AnalysisEvent, AudioWindow, LevelEvent


class LevelAnalyzer:
    name = "level"
    hop_seconds = 0.05   # 20 Hz — snappy level meter

    def __init__(self, sample_rate: int) -> None:
        self.sample_rate = sample_rate

    def analyze(self, window: AudioWindow) -> AnalysisEvent | None:
        s = window.samples
        rms = float(np.sqrt(np.mean(s ** 2) + 1e-12))
        dbfs = 20.0 * np.log10(rms + 1e-9)
        peak = float(np.max(np.abs(s)))
        return LevelEvent(
            timestamp=window.timestamp,
            rms=rms,
            dbfs=dbfs,
            clipping=peak >= 0.99,
        )
