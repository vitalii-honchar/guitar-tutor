from __future__ import annotations

from guitar_tutor.core.registry import FeatureSpec, register

from .analyzer import TempoAnalyzer
from .panel import TempoPanel

register(
    FeatureSpec(
        name="tempo",
        make_analyzer=lambda sr: TempoAnalyzer(sample_rate=sr),
        make_panel=TempoPanel,
        order=40,
        screen="tempo",
    )
)
