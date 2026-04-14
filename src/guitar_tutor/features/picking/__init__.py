from __future__ import annotations

from guitar_tutor.core.registry import FeatureSpec, register

from .analyzer import PickingAnalyzer
from .panel import PickingPanel

register(
    FeatureSpec(
        name="picking",
        make_analyzer=lambda sr: PickingAnalyzer(sample_rate=sr),
        make_panel=PickingPanel,
        order=30,
        screen="picking",
    )
)
