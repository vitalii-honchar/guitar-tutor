"""Chord + chroma TUI panels."""
from __future__ import annotations

from collections.abc import Iterable
from typing import ClassVar

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widget import Widget
from textual.widgets import Static

from guitar_tutor.core.types import AnalysisEvent, ChordEvent

from .templates import LABELS, PITCH_CLASSES


class ChordPanel(Widget):
    subscribes_to: ClassVar[tuple[str, ...]] = ("chord",)
    DEFAULT_CSS = """
    ChordPanel { height: 5; padding: 1 2; border: round $accent; }
    ChordPanel > .chord-big { text-style: bold; color: $success; }
    ChordPanel > .chord-meta { color: $text-muted; }
    """

    def compose(self) -> ComposeResult:
        yield Static("—", classes="chord-big", id="chord_big")
        yield Static("waiting for audio…", classes="chord-meta", id="chord_meta")

    def update_from_event(self, ev: AnalysisEvent) -> None:
        if not isinstance(ev, ChordEvent):
            return
        if ev.chord is None:
            self.query_one("#chord_big", Static).update("—")
            self.query_one("#chord_meta", Static).update(f"[{ev.reason}]")
            return
        label = LABELS.get(ev.chord, ev.chord)
        self.query_one("#chord_big", Static).update(f"[b]{ev.chord}[/b]  {label}")
        self.query_one("#chord_meta", Static).update(
            f"confidence: {ev.confidence:+.2f}   ({ev.reason})"
        )


class ChromaPanel(Widget):
    subscribes_to: ClassVar[tuple[str, ...]] = ("chord",)
    DEFAULT_CSS = """
    ChromaPanel { height: 15; padding: 1 2; border: round $accent; }
    ChromaPanel > #chroma_title { text-style: bold; }
    """

    def compose(self) -> ComposeResult:
        yield Static("Chroma (pitch-class energy)", id="chroma_title")
        with Vertical(id="chroma_rows"):
            for name in PITCH_CLASSES:
                yield Static(f"{name:2}  ", id=f"chroma_{name.replace('#', 's')}")

    def update_from_event(self, ev: AnalysisEvent) -> None:
        if not isinstance(ev, ChordEvent) or not ev.chroma:
            return
        values: Iterable[float] = ev.chroma
        peak = max(values) or 1.0
        for name, v in zip(PITCH_CLASSES, ev.chroma, strict=True):
            bars = int((v / peak) * 24)
            bar = "█" * bars + "·" * (24 - bars)
            sid = f"#chroma_{name.replace('#', 's')}"
            self.query_one(sid, Static).update(f"{name:2}  {bar}  {v:.2f}")
