"""End-to-end: a fake analyzer's events reach a bus subscriber."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

import numpy as np

from guitar_tutor.core.audio_source import AudioChunk
from guitar_tutor.core.event_bus import EventBus
from guitar_tutor.core.pipeline import AnalysisPipeline
from guitar_tutor.core.types import AnalysisEvent, AudioWindow


@dataclass(frozen=True)
class PingEvent(AnalysisEvent):
    kind: str = field(default="ping", init=False)
    rms: float = 0.0


class PingAnalyzer:
    name = "ping"
    hop_seconds = 0.0   # fire every tick

    def analyze(self, window: AudioWindow) -> AnalysisEvent | None:
        return PingEvent(
            timestamp=window.timestamp,
            rms=float(np.sqrt(np.mean(window.samples ** 2) + 1e-12)),
        )


async def _fake_stream(n_blocks: int, sr: int, block: int):
    # enough blocks to fill 0.75s window at sr
    rng = np.random.default_rng(0)
    t = 0.0
    dt = block / sr
    for _ in range(n_blocks):
        yield AudioChunk(samples=rng.standard_normal(block).astype(np.float32) * 0.1, timestamp=t)
        t += dt


def test_pipeline_publishes_events_to_bus():
    async def body():
        sr, block = 22050, 1024
        bus = EventBus()
        pipeline = AnalysisPipeline(analyzers=[PingAnalyzer()], bus=bus, sample_rate=sr, window_seconds=0.25)

        received: list[AnalysisEvent] = []

        async def consume():
            async for ev in bus.stream("ping"):
                received.append(ev)
                if len(received) >= 3:
                    return

        consumer = asyncio.create_task(consume())
        producer = asyncio.create_task(pipeline.run(_fake_stream(40, sr, block)))
        try:
            await asyncio.wait_for(consumer, timeout=2.0)
        finally:
            producer.cancel()
        assert len(received) >= 3
        assert all(isinstance(ev, PingEvent) for ev in received)

    asyncio.run(body())
