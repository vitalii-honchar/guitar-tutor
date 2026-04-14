"""Tiny typed async pub/sub. Panels subscribe by event kind."""
from __future__ import annotations

import asyncio
import contextlib
from collections import defaultdict
from collections.abc import AsyncIterator

from .types import AnalysisEvent


class EventBus:
    def __init__(self, *, queue_maxsize: int = 64) -> None:
        self._subscribers: dict[str, list[asyncio.Queue[AnalysisEvent]]] = defaultdict(list)
        self._queue_maxsize = queue_maxsize

    def subscribe(self, *kinds: str) -> asyncio.Queue[AnalysisEvent]:
        q: asyncio.Queue[AnalysisEvent] = asyncio.Queue(maxsize=self._queue_maxsize)
        for k in kinds:
            self._subscribers[k].append(q)
        return q

    async def publish(self, event: AnalysisEvent) -> None:
        for q in self._subscribers.get(event.kind, ()):
            if q.full():
                # drop oldest to keep UI fresh; realtime > completeness
                with contextlib.suppress(asyncio.QueueEmpty):
                    q.get_nowait()
            await q.put(event)

    async def stream(self, *kinds: str) -> AsyncIterator[AnalysisEvent]:
        q = self.subscribe(*kinds)
        while True:
            yield await q.get()
