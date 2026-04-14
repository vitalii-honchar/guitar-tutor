"""Open-chord pitch-class templates for v1.

Each template is a length-12 binary vector over pitch classes:
    index 0 = C, 1 = C#, 2 = D, ..., 11 = B
"""
from __future__ import annotations

import numpy as np

PITCH_CLASSES: tuple[str, ...] = (
    "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B",
)
PC_INDEX: dict[str, int] = {name: i for i, name in enumerate(PITCH_CLASSES)}


def _vec(notes: str) -> np.ndarray:
    v = np.zeros(12, dtype=np.float32)
    for n in notes.split():
        v[PC_INDEX[n]] = 1.0
    return v


# chord name -> (triad notes, human label)
_RAW: dict[str, tuple[str, str]] = {
    "C":  ("C E G",    "C major"),
    "G":  ("G B D",    "G major"),
    "D":  ("D F# A",   "D major"),
    "A":  ("A C# E",   "A major"),
    "E":  ("E G# B",   "E major"),
    "Am": ("A C E",    "A minor"),
    "Em": ("E G B",    "E minor"),
    "Dm": ("D F A",    "D minor"),
    "F":  ("F A C",    "F major"),
}


TEMPLATES: dict[str, np.ndarray] = {name: _vec(spec[0]) for name, spec in _RAW.items()}
LABELS: dict[str, str] = {name: spec[1] for name, spec in _RAW.items()}
CHORD_NAMES: tuple[str, ...] = tuple(_RAW.keys())


def templates_matrix() -> tuple[tuple[str, ...], np.ndarray]:
    """Return (names, matrix) where matrix[i] is the L2-normalized template i."""
    names = CHORD_NAMES
    mat = np.stack([TEMPLATES[n] for n in names]).astype(np.float32)
    mat /= np.linalg.norm(mat, axis=1, keepdims=True) + 1e-9
    return names, mat
