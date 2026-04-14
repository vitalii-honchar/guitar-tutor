"""Fingerpicking / single-note detection.

Emits a `PickEvent` each time an onset (pluck attack) is detected with a
confident fundamental pitch. For each pluck we report:

- `freq`: detected fundamental (Hz)
- `note`: musical note name with octave (e.g. "E2", "G3")
- `string_name` + `fret`: which string-and-fret in standard tuning best
  explains the note (lowest fret number wins). This is a convenience
  mapping — it assumes standard tuning and a reachable fret range.

Detection flow per analyzer tick:
1. Append the latest audio into a rolling "search" buffer (~0.3 s).
2. Run `librosa.onset.onset_detect` on the search buffer.
3. If an onset lies inside a small leading slice *and* we haven't already
   fired for that onset position, estimate pitch in a short window right
   after the onset via YIN, map to note + string/fret, emit a PickEvent.

Why this shape: a pluck is a transient event — we want one event per pluck,
not a continuous stream. So the analyzer keeps a tiny history of onsets
it has already fired for and dedups.
"""
from __future__ import annotations

import math

import librosa
import numpy as np

from guitar_tutor.core.types import AnalysisEvent, AudioWindow, PickEvent

# Standard tuning open-string pitches.
_OPEN_STRINGS: tuple[tuple[str, str, float], ...] = (
    ("E",  "E2",  82.4069),   # low  E (6th)
    ("A",  "A2", 110.0000),
    ("D",  "D3", 146.8324),
    ("G",  "G3", 195.9977),
    ("B",  "B3", 246.9417),
    ("e",  "E4", 329.6276),   # high E (1st), lowercase to distinguish from low E
)

_NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
_MAX_FRET = 15


def freq_to_note(freq: float) -> str:
    if freq <= 0:
        return ""
    midi = 69 + 12 * math.log2(freq / 440.0)
    midi_round = round(midi)
    name = _NOTE_NAMES[midi_round % 12]
    octave = midi_round // 12 - 1
    return f"{name}{octave}"


def freq_to_string_fret(freq: float) -> tuple[str, int]:
    """Return (string_name, fret) for the most likely note position.

    For fingerpicking (the target use case), prefer the **lowest fret** that
    can produce the note — that's almost always what the player is using.
    Ties on fret (cross-string unison, e.g. 110 Hz = open A = low-E fret 5)
    are broken by whichever string maps *closest in cents*.
    """
    if freq <= 0:
        return ("", 0)
    best: tuple[int, float, str] | None = None  # (fret, cents_off, string)
    for sname, _, open_hz in _OPEN_STRINGS:
        semitones = 12.0 * math.log2(freq / open_hz)
        fret = round(semitones)
        if fret < 0 or fret > _MAX_FRET:
            continue
        cents = abs(100.0 * (semitones - fret))
        if best is None or (fret, cents) < (best[0], best[1]):
            best = (fret, cents, sname)
    if best is None:
        return ("", 0)
    return (best[2], best[0])


class PickingAnalyzer:
    name = "picking"
    hop_seconds = 0.05        # check frequently; real onset gating is below

    # Search buffer ~0.35s — long enough for onset detection to stabilize,
    # short enough that we respond within ~50ms of a pluck.
    SEARCH_SECONDS = 0.35

    # Don't fire twice for onsets closer than this (ms). Fastest fingerpicks
    # rarely exceed 10 Hz (~100 ms apart).
    MIN_INTERVAL = 0.08

    # Onset detection sensitivity.
    ONSET_HOP = 256

    # Pitch-analysis window after an onset, in seconds.
    PITCH_WIN = 0.10

    # Gate weak signals.
    SILENCE_DBFS = -50.0

    # YIN search range: low E (~82 Hz) down to 70 to allow a flat string,
    # up through 20th fret high E (~880 Hz).
    FMIN = 70.0
    FMAX = 1200.0

    def __init__(self, sample_rate: int, *, min_confidence: float = 0.5) -> None:
        self.sample_rate = sample_rate
        self.min_confidence = min_confidence
        self._last_onset_time: float = -1.0

    def analyze(self, window: AudioWindow) -> AnalysisEvent | None:
        sr = window.sample_rate
        search_len = int(sr * self.SEARCH_SECONDS)
        if len(window.samples) < search_len:
            return None
        buf = window.samples[-search_len:]

        rms = float(np.sqrt(np.mean(buf ** 2) + 1e-12))
        dbfs = 20.0 * np.log10(rms + 1e-9)
        if dbfs < self.SILENCE_DBFS:
            return None

        onsets = librosa.onset.onset_detect(
            y=buf,
            sr=sr,
            hop_length=self.ONSET_HOP,
            units="samples",
            backtrack=True,
        )
        if len(onsets) == 0:
            return None

        # Only consider the most recent onset, and only if it landed in the
        # last ~150 ms of the buffer (fresh pluck).
        latest_sample = int(onsets[-1])
        latest_age_s = (search_len - latest_sample) / sr
        if latest_age_s > 0.15:
            return None

        # Absolute timestamp of that onset (window.timestamp is the end of buf).
        onset_time = window.timestamp - latest_age_s
        if onset_time - self._last_onset_time < self.MIN_INTERVAL:
            return None

        # Estimate pitch in a short window immediately following the onset.
        win = int(sr * self.PITCH_WIN)
        segment = buf[latest_sample : latest_sample + win]
        if len(segment) < int(0.5 * win):
            # Not enough signal yet — wait for the next tick.
            return None

        freq, clarity = self._pitch(segment, sr)
        if freq <= 0 or clarity < self.min_confidence:
            return None

        self._last_onset_time = onset_time
        note = freq_to_note(freq)
        string_name, fret = freq_to_string_fret(freq)
        return PickEvent(
            timestamp=onset_time,
            freq=freq,
            note=note,
            string_name=string_name,
            fret=fret,
            confidence=clarity,
        )

    def _pitch(self, samples: np.ndarray, sr: int) -> tuple[float, float]:
        if len(samples) < 512:
            return (0.0, 0.0)
        f0 = librosa.yin(
            y=samples,
            fmin=self.FMIN,
            fmax=self.FMAX,
            sr=sr,
            frame_length=min(2048, len(samples)),
            hop_length=256,
        )
        if f0.size == 0:
            return (0.0, 0.0)
        median = float(np.median(f0))
        if median <= 0 or not math.isfinite(median):
            return (0.0, 0.0)
        cents = 1200.0 * np.log2(np.maximum(f0, 1e-6) / median)
        clarity = float(np.mean(np.abs(cents) < 50.0))
        return (median, clarity)
