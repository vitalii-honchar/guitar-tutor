from guitar_tutor.core.registry import FeatureSpec, register

from .analyzer import LevelAnalyzer
from .panel import LevelPanel

register(
    FeatureSpec(
        name="level",
        make_analyzer=lambda sr: LevelAnalyzer(sample_rate=sr),
        make_panel=lambda: LevelPanel(),
        order=90,
    )
)
