"""Audio sources: live CoreAudio input or a WAV file.

Both expose the same async interface so the pipeline doesn't care which.
"""
from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class AudioChunk:
    samples: np.ndarray  # float32, mono
    timestamp: float


class LiveAudioSource:
    """sounddevice.InputStream → async chunks."""

    def __init__(self, sample_rate: int = 44100, blocksize: int = 1024, device: int | str | None = None) -> None:
        self.sample_rate = sample_rate
        self.blocksize = blocksize
        self.device = device
        self._queue: asyncio.Queue[AudioChunk] | None = None
        self._stream = None
        self._t0: float = 0.0

    @property
    def device_name(self) -> str:
        import sounddevice as sd
        try:
            idx = self.device if self.device is not None else sd.default.device[0]
            info = sd.query_devices(idx)
            return str(info["name"])
        except Exception:
            return "default input"

    def __enter__(self) -> LiveAudioSource:
        import sounddevice as sd

        loop = asyncio.get_event_loop()
        self._queue = asyncio.Queue(maxsize=64)
        self._t0 = loop.time()

        q = self._queue

        def callback(indata: np.ndarray, _frames: int, _time_info: object, _status: object) -> None:
            # Runs on the CoreAudio thread.
            mono = indata[:, 0].astype(np.float32, copy=True)
            chunk = AudioChunk(samples=mono, timestamp=loop.time() - self._t0)
            with contextlib.suppress(asyncio.QueueFull, RuntimeError):
                loop.call_soon_threadsafe(q.put_nowait, chunk)

        stream = sd.InputStream(
            samplerate=self.sample_rate,
            blocksize=self.blocksize,
            channels=1,
            dtype="float32",
            device=self.device,
            callback=callback,
        )
        stream.start()
        self._stream = stream
        return self

    def __exit__(self, *exc: object) -> None:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()

    async def chunks(self) -> AsyncIterator[AudioChunk]:
        assert self._queue is not None, "Use inside a `with` block"
        while True:
            yield await self._queue.get()


class FileAudioSource:
    """Read a WAV, emit it at the same pacing a live stream would."""

    def __init__(self, path: Path, blocksize: int = 1024, realtime: bool = False) -> None:
        self.path = Path(path)
        self.blocksize = blocksize
        self.realtime = realtime
        self.sample_rate: int = 0

    @property
    def device_name(self) -> str:
        return f"file: {self.path.name}"

    def __enter__(self) -> FileAudioSource:
        import soundfile as sf
        self._data, self.sample_rate = sf.read(self.path, dtype="float32", always_2d=True)
        self._mono = self._data.mean(axis=1).astype(np.float32)
        return self

    def __exit__(self, *exc: object) -> None:
        pass

    async def chunks(self) -> AsyncIterator[AudioChunk]:
        n = len(self._mono)
        pos = 0
        t = 0.0
        dt = self.blocksize / self.sample_rate
        while pos < n:
            block = self._mono[pos : pos + self.blocksize]
            yield AudioChunk(samples=block, timestamp=t)
            pos += self.blocksize
            t += dt
            if self.realtime:
                await asyncio.sleep(dt)
