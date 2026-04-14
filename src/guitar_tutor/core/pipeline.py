"""Owns the ring buffer and schedules analyzers at their hop rate."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

import numpy as np

from .audio_source import AudioChunk
from .event_bus import EventBus
from .types import AudioWindow, FeatureAnalyzer


class AnalysisPipeline:
    def __init__(
        self,
        analyzers: list[FeatureAnalyzer],
        bus: EventBus,
        *,
        sample_rate: int = 44100,
        window_seconds: float = 0.75,
    ) -> None:
        self.analyzers = list(analyzers)
        self.bus = bus
        self.sample_rate = sample_rate
        self.window_size = int(sample_rate * window_seconds)
        self._buffer = np.zeros(self.window_size, dtype=np.float32)
        self._filled = 0
        self._last_run: dict[str, float] = {a.name: -1e9 for a in self.analyzers}

    def _push(self, chunk: np.ndarray) -> None:
        n = len(chunk)
        if n >= self.window_size:
            self._buffer[:] = chunk[-self.window_size :]
            self._filled = self.window_size
            return
        self._buffer = np.roll(self._buffer, -n)
        self._buffer[-n:] = chunk
        self._filled = min(self._filled + n, self.window_size)

    def _window(self, timestamp: float) -> AudioWindow:
        return AudioWindow(
            samples=self._buffer.copy(),
            sample_rate=self.sample_rate,
            timestamp=timestamp,
        )

    async def run(self, chunks: AsyncIterator[AudioChunk]) -> None:
        async for chunk in chunks:
            self._push(chunk.samples)
            if self._filled < self.window_size:
                continue
            window = self._window(chunk.timestamp)
            for analyzer in self.analyzers:
                if chunk.timestamp - self._last_run[analyzer.name] < analyzer.hop_seconds:
                    continue
                self._last_run[analyzer.name] = chunk.timestamp
                event = analyzer.analyze(window)
                if event is not None:
                    await self.bus.publish(event)
            # yield control to the event loop so UI/queue consumers can run
            await asyncio.sleep(0)
