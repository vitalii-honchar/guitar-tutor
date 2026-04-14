"""Runtime registries.

Features register their analyzer factory and panel factory here. The CLI/TUI
reads from these lists — there is no hard-coded knowledge of specific features
anywhere outside `features/*`.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .types import FeatureAnalyzer


@dataclass
class FeatureSpec:
    name: str
    make_analyzer: Callable[[int], FeatureAnalyzer]   # takes sample_rate
    make_panel: Callable[[], object]                # textual widget factory
    order: int = 100                                   # lower = rendered first
    screen: str = "main"                               # which TUI screen hosts this panel


FEATURES: list[FeatureSpec] = []


def register(spec: FeatureSpec) -> None:
    FEATURES.append(spec)
    FEATURES.sort(key=lambda s: s.order)


def load_builtin_features() -> None:
    """Import side-effect: each feature module calls register() at import."""
    from guitar_tutor.features import chord as _chord  # noqa: F401
    from guitar_tutor.features import level as _level  # noqa: F401
    from guitar_tutor.features import melody as _melody  # noqa: F401
    from guitar_tutor.features import picking as _picking  # noqa: F401
    from guitar_tutor.features import tempo as _tempo  # noqa: F401
    from guitar_tutor.features import tuner as _tuner  # noqa: F401
