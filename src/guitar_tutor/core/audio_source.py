"""Audio sources: live CoreAudio input or a WAV file.

Both expose the same async `chunks()` iterator so the pipeline doesn't care
which. `LiveAudioSource` is decoupled from the event loop: the CoreAudio
callback pushes into a thread-safe `queue.Queue` and `chunks()` drains it via
`asyncio.to_thread`. This avoids tying queue creation to a specific loop,
which matters because Textual spins up its own loop after the source is opened.
"""
from __future__ import annotations

import asyncio
import queue
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import sounddevice as sd
import soundfile as sf


@dataclass
class AudioChunk:
    samples: np.ndarray  # float32, mono
    timestamp: float


class LiveAudioSource:
    """sounddevice.InputStream → async chunks. macOS CoreAudio."""

    def __init__(
        self,
        sample_rate: int = 44100,
        blocksize: int = 1024,
        device: int | str | None = None,
    ) -> None:
        self.sample_rate = sample_rate
        self.blocksize = blocksize
        self.device = device
        self._queue: queue.Queue[AudioChunk] = queue.Queue(maxsize=64)
        self._stream: sd.InputStream | None = None
        self._t0: float = 0.0

    @property
    def device_name(self) -> str:
        try:
            idx = self.device if self.device is not None else sd.default.device[0]
            info = sd.query_devices(idx)
            return str(info["name"])
        except Exception:
            return "default input"

    def __enter__(self) -> LiveAudioSource:
        import time
        self._t0 = time.monotonic()
        q = self._queue

        def callback(indata: np.ndarray, _frames: int, _time_info: object, _status: object) -> None:
            # Runs on the CoreAudio thread. Keep it allocation-light.
            mono = indata[:, 0].astype(np.float32, copy=True)
            chunk = AudioChunk(samples=mono, timestamp=time.monotonic() - self._t0)
            try:
                q.put_nowait(chunk)
            except queue.Full:
                # realtime > completeness: drop the oldest chunk, then insert
                try:
                    q.get_nowait()
                    q.put_nowait(chunk)
                except (queue.Empty, queue.Full):
                    pass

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
            self._stream = None

    async def chunks(self) -> AsyncIterator[AudioChunk]:
        q = self._queue
        while True:
            # Block in a worker thread so the event loop stays responsive.
            chunk = await asyncio.to_thread(q.get)
            yield chunk


class FileAudioSource:
    """Read a WAV, emit chunks as if it were a live stream."""

    def __init__(self, path: Path, blocksize: int = 1024, realtime: bool = False) -> None:
        self.path = Path(path)
        self.blocksize = blocksize
        self.realtime = realtime
        self.sample_rate: int = 0

    @property
    def device_name(self) -> str:
        return f"file: {self.path.name}"

    def __enter__(self) -> FileAudioSource:
        data, self.sample_rate = sf.read(self.path, dtype="float32", always_2d=True)
        self._mono = data.mean(axis=1).astype(np.float32)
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
