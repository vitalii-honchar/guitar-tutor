"""Core types: protocols and event dataclasses.

These are the *only* interfaces features and the TUI depend on. Keeping them
small and stable is what lets v2 add tempo/tuning/song-coach without touching
the v1 code.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

import numpy as np


@dataclass(frozen=True)
class AudioWindow:
    """A snapshot of the most recent audio for one analysis tick."""

    samples: np.ndarray      # float32, mono, shape (N,)
    sample_rate: int
    timestamp: float         # seconds since stream start


@dataclass(frozen=True)
class AnalysisEvent:
    """Base class for anything a FeatureAnalyzer emits onto the bus."""

    kind: str
    timestamp: float


@dataclass(frozen=True)
class ChordEvent(AnalysisEvent):
    kind: str = field(default="chord", init=False)
    chord: str | None = None          # e.g. "G", "Am", or None when silent/ambiguous
    confidence: float = 0.0            # margin between top1 and top2 cosine sims, [0, 1]
    chroma: tuple[float, ...] = ()     # length-12 pitch-class energies, L2-normalized
    reason: str = ""                   # "silent", "low-confidence", "ok"


@dataclass(frozen=True)
class LevelEvent(AnalysisEvent):
    kind: str = field(default="level", init=False)
    rms: float = 0.0
    dbfs: float = -120.0
    clipping: bool = False


@runtime_checkable
class FeatureAnalyzer(Protocol):
    """A feature's DSP side. Pure: given a window, maybe emit an event."""

    name: str
    hop_seconds: float

    def analyze(self, window: AudioWindow) -> AnalysisEvent | None: ...
