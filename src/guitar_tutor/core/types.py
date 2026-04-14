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


@dataclass(frozen=True)
class TempoEvent(AnalysisEvent):
    """Current estimated tempo inferred from a rolling window of onsets."""

    kind: str = field(default="tempo", init=False)
    bpm: float = 0.0                          # 0 = no confident tempo
    steadiness: float = 0.0                   # 0..1; higher = more metronome-like
    onset_count: int = 0                      # onsets inside the analysis window
    last_interval_ms: float = 0.0             # most recent inter-onset interval
    recent_intervals_ms: tuple[float, ...] = ()  # last N inter-onset intervals (newest last)
    drift: str = ""                           # "steady" | "rushing" | "dragging" | ""


@dataclass(frozen=True)
class MelodyEvent(AnalysisEvent):
    """One frame of continuous monophonic pitch tracking."""

    kind: str = field(default="melody", init=False)
    freq: float = 0.0                         # 0 = no pitch this frame
    note: str = ""                            # e.g. "G3"
    cents: float = 0.0                        # cents off the nearest equal-tempered note
    clarity: float = 0.0                      # 0..1 pyin voiced probability
    contour: tuple[float, ...] = ()           # scrolling history of recent freqs (Hz), newest last
    direction: str = ""                       # "ascending" | "descending" | "steady" | "silent"


@dataclass(frozen=True)
class PickEvent(AnalysisEvent):
    """A single plucked note detected at an onset."""

    kind: str = field(default="pick", init=False)
    freq: float = 0.0              # detected fundamental, Hz
    note: str = ""                 # musical note, e.g. "E4"
    string_name: str = ""          # nearest guitar string, e.g. "e" (high E) in standard tuning
    fret: int = 0                  # estimated fret number on that string (0 = open)
    confidence: float = 0.0        # 0..1, rough reliability indicator


@dataclass(frozen=True)
class TuneEvent(AnalysisEvent):
    kind: str = field(default="tune", init=False)
    freq: float = 0.0              # detected fundamental, Hz; 0 = no pitch
    note: str = ""                 # nearest musical note, e.g. "E2"
    cents: float = 0.0             # cents off target_string (-50..+50)
    target_string: str = ""        # nearest of 6 standard-tuning strings
    target_freq: float = 0.0       # Hz of the target string
    in_tune: bool = False          # True when |cents| < tolerance
    clarity: float = 0.0           # pitch-detection confidence, [0, 1]


@runtime_checkable
class FeatureAnalyzer(Protocol):
    """A feature's DSP side. Pure: given a window, maybe emit an event."""

    name: str
    hop_seconds: float

    def analyze(self, window: AudioWindow) -> AnalysisEvent | None: ...
