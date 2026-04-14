"""Melody panel: current note + ASCII pitch contour of the last ~6 s."""
from __future__ import annotations

import math
from typing import ClassVar

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

from guitar_tutor.core.types import AnalysisEvent, MelodyEvent

_CONTOUR_HEIGHT = 8
_BLOCKS = "▁▂▃▄▅▆▇█"


def _render_contour(contour: tuple[float, ...], height: int = _CONTOUR_HEIGHT) -> list[str]:
    """Return `height` strings, one per row of a contour plot. 0 Hz = space."""
    if not contour:
        return [""] * height
    pitched = [f for f in contour if f > 0]
    if not pitched:
        return [" " * len(contour) for _ in range(height)]

    # Convert Hz → semitones relative to median voiced pitch for a stable range.
    median = sorted(pitched)[len(pitched) // 2]
    semis = [
        1e9 if f <= 0 else 12.0 * math.log2(f / median)
        for f in contour
    ]
    valid = [s for s in semis if s < 1e8]
    lo = min(valid) - 0.5
    hi = max(valid) + 0.5
    span = max(hi - lo, 1.0)

    # Build a (height, len) grid of characters.
    cols: list[list[str]] = []
    for s in semis:
        col = [" "] * height
        if s >= 1e8:
            cols.append(col)
            continue
        # y = 0 at top; taller pitch = lower y.
        y = round((1.0 - (s - lo) / span) * (height - 1))
        y = max(0, min(height - 1, y))
        col[y] = "●"
        cols.append(col)

    return ["".join(row) for row in zip(*cols, strict=True)]


class MelodyPanel(Widget):
    subscribes_to: ClassVar[tuple[str, ...]] = ("melody",)
    DEFAULT_CSS = """
    MelodyPanel { height: 18; padding: 1 2; border: round $accent; }
    MelodyPanel > #mel_note   { text-style: bold; color: $success; }
    MelodyPanel > #mel_meta   { color: $text-muted; }
    MelodyPanel > .contour    { color: $warning; }
    MelodyPanel > #mel_hint   { color: $text-muted; }
    """

    def compose(self) -> ComposeResult:
        yield Static("—", id="mel_note")
        yield Static("listening for a sustained pitch…", id="mel_meta")
        for i in range(_CONTOUR_HEIGHT):
            yield Static("", id=f"mel_row{i}", classes="contour")
        yield Static(
            "play a single-line melody; the contour above shows the last ~6 seconds "
            "of pitch — rising / falling lines become visible shapes.",
            id="mel_hint",
        )

    def update_from_event(self, ev: AnalysisEvent) -> None:
        if not isinstance(ev, MelodyEvent):
            return

        rows = _render_contour(ev.contour)
        for i in range(_CONTOUR_HEIGHT):
            self.query_one(f"#mel_row{i}", Static).update(rows[i])

        if ev.freq <= 0:
            self.query_one("#mel_note", Static).update("—")
            self.query_one("#mel_meta", Static).update(
                "silent" if ev.direction == "silent" else "searching for pitch…"
            )
            return

        arrow = {
            "ascending":  "[green]↑[/]",
            "descending": "[green]↓[/]",
            "steady":     "—",
        }.get(ev.direction, "")
        self.query_one("#mel_note", Static).update(
            f"[b]{ev.note}[/b]  {ev.cents:+5.1f}¢   {arrow}"
        )
        self.query_one("#mel_meta", Static).update(
            f"freq={ev.freq:6.1f} Hz   clarity={ev.clarity:.2f}   "
            f"contour samples: {len(ev.contour)}"
        )
