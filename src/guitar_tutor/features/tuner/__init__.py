from __future__ import annotations

from guitar_tutor.core.registry import FeatureSpec, register

from .analyzer import TunerAnalyzer
from .panel import TunerPanel

register(
    FeatureSpec(
        name="tuner",
        make_analyzer=lambda sr: TunerAnalyzer(sample_rate=sr),
        make_panel=TunerPanel,
        order=20,
        screen="tuner",
    )
)
