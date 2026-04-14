"""Input level meter panel."""
from __future__ import annotations

from typing import ClassVar

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

from guitar_tutor.core.types import AnalysisEvent, LevelEvent


class LevelPanel(Widget):
    subscribes_to: ClassVar[tuple[str, ...]] = ("level",)
    DEFAULT_CSS = """
    LevelPanel { height: 3; padding: 0 2; border: round $accent; }
    """

    def compose(self) -> ComposeResult:
        yield Static("Input: —", id="level_line")

    def update_from_event(self, ev: AnalysisEvent) -> None:
        if not isinstance(ev, LevelEvent):
            return
        # map -60..0 dBFS → 0..20 bars
        db = max(ev.dbfs, -60.0)
        bars = int(((db + 60.0) / 60.0) * 20)
        bar = "█" * bars + "░" * (20 - bars)
        clip = "  [bold red]CLIP[/]" if ev.clipping else ""
        self.query_one("#level_line", Static).update(
            f"Input  {bar}  {ev.dbfs:6.1f} dBFS{clip}"
        )
