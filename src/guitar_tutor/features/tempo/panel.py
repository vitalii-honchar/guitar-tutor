"""Tempo / rhythm panel: live BPM, steadiness, last-few intervals, drift hint."""
from __future__ import annotations

from typing import ClassVar

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

from guitar_tutor.core.types import AnalysisEvent, TempoEvent


class TempoPanel(Widget):
    subscribes_to: ClassVar[tuple[str, ...]] = ("tempo",)
    DEFAULT_CSS = """
    TempoPanel { height: 13; padding: 1 2; border: round $accent; }
    TempoPanel > #tempo_bpm      { text-style: bold; color: $success; }
    TempoPanel > #tempo_steady   { color: $warning; }
    TempoPanel > #tempo_drift    { color: $warning; }
    TempoPanel > #tempo_meta     { color: $text-muted; }
    TempoPanel > #tempo_hint     { color: $text-muted; }
    """

    def compose(self) -> ComposeResult:
        yield Static("— BPM", id="tempo_bpm")
        yield Static("steadiness: —", id="tempo_steady")
        yield Static("drift: —", id="tempo_drift")
        yield Static("recent intervals (ms): —", id="tempo_intervals")
        yield Static("onsets in window: 0", id="tempo_meta")
        yield Static(
            "strum or pluck evenly; minimum 5 onsets in the last 8 s before a BPM appears.",
            id="tempo_hint",
        )

    def update_from_event(self, ev: AnalysisEvent) -> None:
        if not isinstance(ev, TempoEvent):
            return

        self.query_one("#tempo_meta", Static).update(
            f"onsets in window: {ev.onset_count}"
        )

        if ev.bpm <= 0:
            self.query_one("#tempo_bpm", Static).update("— BPM")
            self.query_one("#tempo_steady", Static).update("steadiness: —")
            self.query_one("#tempo_drift", Static).update("drift: —")
            self.query_one("#tempo_intervals", Static).update("recent intervals (ms): —")
            return

        self.query_one("#tempo_bpm", Static).update(f"[b]{ev.bpm:5.1f}[/b] BPM")

        bars = round(ev.steadiness * 20)
        meter = "█" * bars + "░" * (20 - bars)
        self.query_one("#tempo_steady", Static).update(
            f"steadiness: {meter}  {ev.steadiness:.2f}"
        )

        drift_color = {
            "steady":   "[green]steady[/]",
            "rushing":  "[yellow]rushing ↑[/]",
            "dragging": "[yellow]dragging ↓[/]",
        }.get(ev.drift, "—")
        self.query_one("#tempo_drift", Static).update(f"drift: {drift_color}")

        intervals = "  ".join(f"{x:5.0f}" for x in ev.recent_intervals_ms)
        self.query_one("#tempo_intervals", Static).update(
            f"recent intervals (ms): {intervals or '—'}"
        )
