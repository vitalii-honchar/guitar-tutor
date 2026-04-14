"""Textual app with multiple screens driven by the feature registry.

The app has no feature-specific logic. Each `FeatureSpec` declares which
screen hosts its panel (`screen="main" | "tuner" | "picking" | ...`); the
app builds one `_FeatureScreen` per distinct screen name and mounts panels
from the registry. A single event bus feeds all panels regardless of which
screen is currently visible — analyzers never pause when you switch screens.
"""
from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from typing import Any, ClassVar

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import Screen
from textual.widget import Widget
from textual.widgets import Footer, Header, Static

from guitar_tutor.core.audio_source import AudioChunk
from guitar_tutor.core.event_bus import EventBus
from guitar_tutor.core.pipeline import AnalysisPipeline
from guitar_tutor.core.registry import FEATURES

# Screen name → keyboard binding + human label. Add a line here when a new
# feature introduces a new screen.
_SCREEN_BINDINGS: tuple[tuple[str, str, str], ...] = (
    ("main",    "c", "Chord"),
    ("tuner",   "t", "Tuner"),
    ("picking", "f", "Fingerpicking"),
    ("tempo",   "r", "Rhythm"),
    ("melody",  "m", "Melody"),
)


class _FeatureScreen(Screen[None]):
    """Mounts the panels for one named screen group."""

    def __init__(self, screen_key: str, header_label: str) -> None:
        super().__init__()
        self._screen_key = screen_key
        self._header_label = header_label

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Vertical(id="panels"):
            yield Static(self._header_label, id="screen_label")
            app = self.app
            assert isinstance(app, TutorApp)
            yield from app.panels_for_screen(self._screen_key)
        yield Footer()


class TutorApp(App[None]):
    CSS = """
    Screen { padding: 1 2; }
    #panels { height: auto; }
    #screen_label { color: $text-muted; padding: 0 1 1 1; text-style: italic; }
    """
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        ("q", "quit", "Quit"),
        ("p", "toggle_pause", "Pause"),
        *((key, f"goto('{name}')", label) for name, key, label in _SCREEN_BINDINGS),
    ]

    def __init__(self, source: Any, sample_rate: int, title: str) -> None:
        super().__init__()
        self._source = source
        self._sample_rate = sample_rate
        self._title = title
        self._bus = EventBus()
        self._paused = False
        self._tasks: list[asyncio.Task[None]] = []

        # Build each feature's panel once; screens hold references by screen key.
        self._panels_by_screen: dict[str, list[Widget]] = {}
        self._all_panels: list[Widget] = []
        for spec in FEATURES:
            panel = spec.make_panel()
            assert isinstance(panel, Widget)
            self._panels_by_screen.setdefault(spec.screen, []).append(panel)
            self._all_panels.append(panel)

    def panels_for_screen(self, screen_key: str) -> list[Widget]:
        return self._panels_by_screen.get(screen_key, [])

    async def on_mount(self) -> None:
        self.title = "Guitar Tutor"
        self.sub_title = self._title

        labels = {
            name: f"{label} — other screens: "
                  + " · ".join(f"[b]{k}[/b]={lbl}" for n, k, lbl in _SCREEN_BINDINGS if n != name)
            for name, _, label in _SCREEN_BINDINGS
        }
        for name in self._panels_by_screen:
            self.install_screen(
                _FeatureScreen(name, labels.get(name, name)),
                name=name,
            )

        default = "main" if "main" in self._panels_by_screen else next(iter(self._panels_by_screen))
        await self.push_screen(default)

        analyzers = [spec.make_analyzer(self._sample_rate) for spec in FEATURES]
        pipeline = AnalysisPipeline(
            analyzers=analyzers,
            bus=self._bus,
            sample_rate=self._sample_rate,
        )

        for panel in self._all_panels:
            kinds = getattr(panel, "subscribes_to", ())
            if not kinds:
                continue
            self._tasks.append(asyncio.create_task(self._forward(panel, *kinds)))

        self._tasks.append(asyncio.create_task(self._run_pipeline(pipeline)))

    async def _forward(self, panel: Widget, *kinds: str) -> None:
        async for ev in self._bus.stream(*kinds):
            update = getattr(panel, "update_from_event", None)
            if update is None:
                continue
            # A misbehaving panel must not kill the UI loop.
            with contextlib.suppress(Exception):
                update(ev)

    async def _run_pipeline(self, pipeline: AnalysisPipeline) -> None:
        async def gated() -> AsyncIterator[AudioChunk]:
            async for chunk in self._source.chunks():
                if self._paused:
                    continue
                yield chunk
        await pipeline.run(gated())

    def action_toggle_pause(self) -> None:
        self._paused = not self._paused
        self.sub_title = f"{self._title}  [{'paused' if self._paused else 'live'}]"

    def action_goto(self, screen_name: str) -> None:
        if screen_name not in self._panels_by_screen:
            return
        if self.screen_stack and self.screen.name == screen_name:
            return
        self.switch_screen(screen_name)

    async def on_unmount(self) -> None:
        for t in self._tasks:
            t.cancel()
