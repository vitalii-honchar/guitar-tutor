"""Textual app. Knows nothing about specific features — reads the registry."""
from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from typing import Any, ClassVar

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.widget import Widget
from textual.widgets import Footer, Header

from guitar_tutor.core.audio_source import AudioChunk
from guitar_tutor.core.event_bus import EventBus
from guitar_tutor.core.pipeline import AnalysisPipeline
from guitar_tutor.core.registry import FEATURES


class TutorApp(App[None]):
    CSS = """
    Screen { padding: 1 2; }
    #panels { height: auto; }
    """
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        ("q", "quit", "Quit"),
        ("p", "toggle_pause", "Pause"),
    ]

    def __init__(self, source: Any, sample_rate: int, title: str) -> None:
        super().__init__()
        self._source = source
        self._sample_rate = sample_rate
        self._title = title
        self._bus = EventBus()
        self._panels: list[Widget] = []
        self._paused = False
        self._tasks: list[asyncio.Task[None]] = []

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Vertical(id="panels"):
            for spec in FEATURES:
                panel = spec.make_panel()
                assert isinstance(panel, Widget)
                self._panels.append(panel)
                yield panel
        yield Footer()

    async def on_mount(self) -> None:
        self.title = "Guitar Tutor"
        self.sub_title = self._title

        analyzers = [spec.make_analyzer(self._sample_rate) for spec in FEATURES]
        pipeline = AnalysisPipeline(
            analyzers=analyzers,
            bus=self._bus,
            sample_rate=self._sample_rate,
        )

        for panel in self._panels:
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
            # a misbehaving panel shouldn't kill the UI loop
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

    async def on_unmount(self) -> None:
        for t in self._tasks:
            t.cancel()
