"""Tuner TUI panel: big note label + ±50¢ cents meter."""
from __future__ import annotations

from typing import ClassVar

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

from guitar_tutor.core.types import AnalysisEvent, TuneEvent

_METER_WIDTH = 41  # odd → exact center cell


def _cents_bar(cents: float, in_tune: bool) -> str:
    half = _METER_WIDTH // 2
    # clamp to ±50¢ visible range
    clamped = max(-50.0, min(50.0, cents))
    pos = half + round((clamped / 50.0) * half)
    cells = ["·"] * _METER_WIDTH
    cells[half] = "│"             # target
    marker = "●" if in_tune else ("◀" if cents < 0 else "▶")
    cells[pos] = marker
    return "".join(cells)


class TunerPanel(Widget):
    subscribes_to: ClassVar[tuple[str, ...]] = ("tune",)
    DEFAULT_CSS = """
    TunerPanel { height: 11; padding: 1 2; border: round $accent; }
    TunerPanel > #tune_note { text-style: bold; color: $success; }
    TunerPanel > #tune_meta { color: $text-muted; }
    TunerPanel > #tune_meter { color: $warning; }
    TunerPanel > #tune_scale { color: $text-muted; }
    """

    def compose(self) -> ComposeResult:
        yield Static("— —", id="tune_note")
        yield Static("play a single string…", id="tune_meta")
        yield Static(" " * _METER_WIDTH, id="tune_meter")
        half = _METER_WIDTH // 2
        yield Static("-50" + " " * (half - 3) + "0" + " " * (half - 1) + "+50", id="tune_scale")
        yield Static(
            "strings: E2  A2  D3  G3  B3  E4    tolerance: ±5¢",
            id="tune_strings",
        )

    def update_from_event(self, ev: AnalysisEvent) -> None:
        if not isinstance(ev, TuneEvent):
            return

        note_w = self.query_one("#tune_note", Static)
        meta_w = self.query_one("#tune_meta", Static)
        meter_w = self.query_one("#tune_meter", Static)

        if ev.freq <= 0.0:
            note_w.update("—")
            meta_w.update("listening… (play one string and let it ring)")
            meter_w.update("·" * _METER_WIDTH)
            return

        if not ev.target_string:
            # got a pitch but it's outside guitar range or unstable
            note_w.update(f"{ev.note or '?'}")
            meta_w.update(f"freq={ev.freq:6.1f} Hz  clarity={ev.clarity:.2f}")
            meter_w.update("·" * _METER_WIDTH)
            return

        direction = "[b green]IN TUNE[/]" if ev.in_tune else (
            "[yellow]flat ↑ tighten[/]" if ev.cents < 0 else "[yellow]sharp ↓ loosen[/]"
        )
        note_w.update(f"[b]{ev.target_string}[/b]   {ev.cents:+6.1f} ¢")
        meta_w.update(
            f"{direction}   heard {ev.freq:6.1f} Hz  (target {ev.target_freq:.2f} Hz)  "
            f"clarity={ev.clarity:.2f}"
        )
        meter_w.update(_cents_bar(ev.cents, ev.in_tune))
