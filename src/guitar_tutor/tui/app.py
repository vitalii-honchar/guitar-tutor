"""Textual app with two screens: main (chord) and tuner.

The app knows nothing about which features belong on which screen — it reads
`FeatureSpec.screen` from the registry. Feature panels are built once and
shared across both screens' analyzer pipeline (one pipeline + event bus for
the whole app; screens just render a subset of the panels).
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


class _FeatureScreen(Screen[None]):
    """A screen that mounts the panels for one named screen group."""

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        ("c", "switch('main')", "Chord"),
        ("t", "switch('tuner')", "Tuner"),
        ("p", "app.toggle_pause", "Pause"),
        ("q", "app.quit", "Quit"),
    ]

    def __init__(self, screen_name: str, header_label: str) -> None:
        super().__init__()
        self._screen_name = screen_name
        self._header_label = header_label

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Vertical(id="panels"):
            yield Static(self._header_label, id="screen_label")
            app = self.app
            assert isinstance(app, TutorApp)
            yield from app.panels_for_screen(self._screen_name)
        yield Footer()

    def action_switch(self, screen_name: str) -> None:
        app = self.app
        assert isinstance(app, TutorApp)
        app.switch_to_screen(screen_name)


class TutorApp(App[None]):
    CSS = """
    Screen { padding: 1 2; }
    #panels { height: auto; }
    #screen_label { color: $text-muted; padding: 0 1 1 1; text-style: italic; }
    """
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        ("q", "quit", "Quit"),
        ("p", "toggle_pause", "Pause"),
        ("c", "switch_screen_name('main')", "Chord"),
        ("t", "switch_screen_name('tuner')", "Tuner"),
    ]

    def __init__(self, source: Any, sample_rate: int, title: str) -> None:
        super().__init__()
        self._source = source
        self._sample_rate = sample_rate
        self._title = title
        self._bus = EventBus()
        self._paused = False
        self._tasks: list[asyncio.Task[None]] = []

        # Build panels once per feature; screens reference them by screen name.
        self._panels_by_screen: dict[str, list[Widget]] = {}
        self._all_panels: list[Widget] = []
        for spec in FEATURES:
            panel = spec.make_panel()
            assert isinstance(panel, Widget)
            self._panels_by_screen.setdefault(spec.screen, []).append(panel)
            self._all_panels.append(panel)

    def panels_for_screen(self, screen_name: str) -> list[Widget]:
        return self._panels_by_screen.get(screen_name, [])

    async def on_mount(self) -> None:
        self.title = "Guitar Tutor"
        self.sub_title = self._title

        # Build and install screens by name.
        labels = {
            "main": "Chord detection — press [b]t[/b] for tuner",
            "tuner": "Tuner — press [b]c[/b] for chord detection",
        }
        for name in self._panels_by_screen:
            self.install_screen(_FeatureScreen(name, labels.get(name, name)), name=name)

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

    def action_switch_screen_name(self, screen_name: str) -> None:
        self.switch_to_screen(screen_name)

    def switch_to_screen(self, screen_name: str) -> None:
        if screen_name not in self._panels_by_screen:
            return
        if self.screen_stack and self.screen.name == screen_name:
            return
        # switch_screen replaces the current screen without growing the stack.
        self.switch_screen(screen_name)

    async def on_unmount(self) -> None:
        for t in self._tasks:
            t.cancel()
