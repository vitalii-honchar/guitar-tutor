"""Fingerpicking panel: scrolling history of detected plucks.

Displays the last N plucks as a horizontal sequence (oldest → newest), plus
a table beneath with note / string / fret / freq / confidence for the
most-recent pluck. Works for single-line arpeggios like the Nothing Else
Matters intro, which is roughly low-E → high-E → B → G → B → high-E at the
5th/7th positions — the TUI shows you the sequence you actually played
and can be compared (mentally, for now) against the target.
"""
from __future__ import annotations

from collections import deque
from typing import ClassVar

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

from guitar_tutor.core.types import AnalysisEvent, PickEvent

_HISTORY_LEN = 14


class PickingPanel(Widget):
    subscribes_to: ClassVar[tuple[str, ...]] = ("pick",)
    DEFAULT_CSS = """
    PickingPanel { height: 13; padding: 1 2; border: round $accent; }
    PickingPanel > #pick_sequence { text-style: bold; color: $success; }
    PickingPanel > #pick_last     { color: $warning; }
    PickingPanel > #pick_meta     { color: $text-muted; }
    PickingPanel > #pick_hint     { color: $text-muted; }
    """

    def __init__(self) -> None:
        super().__init__()
        self._history: deque[PickEvent] = deque(maxlen=_HISTORY_LEN)

    def compose(self) -> ComposeResult:
        yield Static("(no plucks yet)", id="pick_sequence")
        yield Static("", id="pick_last")
        yield Static(
            "string  fret  note  freq(Hz)  confidence",
            id="pick_header",
        )
        yield Static("—", id="pick_row")
        yield Static("", id="pick_meta")
        yield Static(
            "pluck one string at a time; try the intro of Nothing Else Matters "
            "(Em → D → C → G arpeggios)",
            id="pick_hint",
        )

    def update_from_event(self, ev: AnalysisEvent) -> None:
        if not isinstance(ev, PickEvent) or ev.freq <= 0:
            return

        self._history.append(ev)

        seq = " → ".join(
            _format_pluck(e) for e in self._history
        )
        self.query_one("#pick_sequence", Static).update(seq or "(no plucks yet)")

        fret_label = f"fret {ev.fret}" if ev.fret > 0 else "open"
        self.query_one("#pick_last", Static).update(
            f"latest: [b]{ev.note}[/b] on string [b]{ev.string_name or '?'}[/b] ({fret_label})"
        )
        self.query_one("#pick_row", Static).update(
            f"  {ev.string_name or '?':<5}  {ev.fret:>3}   "
            f"{ev.note:<5} {ev.freq:8.1f}    {ev.confidence:.2f}"
        )
        self.query_one("#pick_meta", Static).update(
            f"plucks captured: {len(self._history)} / {_HISTORY_LEN}"
        )


def _format_pluck(ev: PickEvent) -> str:
    if not ev.string_name:
        return ev.note or "?"
    if ev.fret == 0:
        return f"{ev.string_name}0"        # open string
    return f"{ev.string_name}{ev.fret}"
