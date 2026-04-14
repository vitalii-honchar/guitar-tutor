from __future__ import annotations

from guitar_tutor.core.registry import FeatureSpec, register

from .analyzer import MelodyAnalyzer
from .panel import MelodyPanel

register(
    FeatureSpec(
        name="melody",
        make_analyzer=lambda sr: MelodyAnalyzer(sample_rate=sr),
        make_panel=MelodyPanel,
        order=50,
        screen="melody",
    )
)
