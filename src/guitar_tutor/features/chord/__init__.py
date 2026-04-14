from __future__ import annotations

from typing import ClassVar

from textual.app import ComposeResult
from textual.containers import Vertical

from guitar_tutor.core.registry import FeatureSpec, register
from guitar_tutor.core.types import AnalysisEvent

from .analyzer import ChordAnalyzer
from .panel import ChordPanel, ChromaPanel


class ChordFeaturePanel(Vertical):
    subscribes_to: ClassVar[tuple[str, ...]] = ("chord",)

    def compose(self) -> ComposeResult:
        yield ChordPanel()
        yield ChromaPanel()

    def update_from_event(self, ev: AnalysisEvent) -> None:
        for child in self.children:
            update = getattr(child, "update_from_event", None)
            if update is not None:
                update(ev)


register(
    FeatureSpec(
        name="chord",
        make_analyzer=lambda sr: ChordAnalyzer(sample_rate=sr),
        make_panel=ChordFeaturePanel,
        order=10,
    )
)
