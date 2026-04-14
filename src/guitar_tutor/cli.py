"""CLI entry point."""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from guitar_tutor import __version__
from guitar_tutor.core.registry import load_builtin_features


def _cmd_live(args: argparse.Namespace) -> int:
    from guitar_tutor.core.audio_source import LiveAudioSource
    from guitar_tutor.tui.app import TutorApp

    load_builtin_features()
    source = LiveAudioSource(sample_rate=args.sample_rate, blocksize=1024, device=args.device)
    with source:
        app = TutorApp(source=source, sample_rate=args.sample_rate, title=f"device: {source.device_name}")
        app.run()
    return 0


def _cmd_offline(args: argparse.Namespace) -> int:
    from guitar_tutor.core.audio_source import FileAudioSource
    from guitar_tutor.core.event_bus import EventBus
    from guitar_tutor.core.pipeline import AnalysisPipeline
    from guitar_tutor.core.registry import FEATURES
    from guitar_tutor.core.types import ChordEvent, LevelEvent

    load_builtin_features()

    path = Path(args.wav)
    if not path.exists():
        print(f"error: {path} not found", file=sys.stderr)
        return 2

    async def run() -> int:
        with FileAudioSource(path, blocksize=1024, realtime=False) as src:
            sr = src.sample_rate
            bus = EventBus()
            analyzers = [spec.make_analyzer(sr) for spec in FEATURES]
            pipeline = AnalysisPipeline(analyzers=analyzers, bus=bus, sample_rate=sr)

            async def printer() -> None:
                async for ev in bus.stream("chord", "level"):
                    if isinstance(ev, ChordEvent):
                        chord = ev.chord or "—"
                        print(f"t={ev.timestamp:5.2f}s  chord={chord:3}  conf={ev.confidence:+.2f}  [{ev.reason}]")
                    elif isinstance(ev, LevelEvent) and args.verbose:
                        print(f"t={ev.timestamp:5.2f}s  level={ev.dbfs:6.1f} dBFS")

            printer_task = asyncio.create_task(printer())
            await pipeline.run(src.chunks())
            await asyncio.sleep(0.05)
            printer_task.cancel()
        return 0

    return asyncio.run(run())


def _cmd_devices(_: argparse.Namespace) -> int:
    import sounddevice as sd
    print("Input devices:")
    for i, dev in enumerate(sd.query_devices()):
        if dev["max_input_channels"] > 0:
            default = " (default)" if i == sd.default.device[0] else ""
            print(f"  [{i:2}] {dev['name']}  — {int(dev['default_samplerate'])} Hz{default}")
    return 0


def _cmd_version(_: argparse.Namespace) -> int:
    print(f"guitar-tutor {__version__}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="guitar-tutor", description="Realtime acoustic-guitar chord tutor.")
    sub = p.add_subparsers(dest="cmd")

    live = sub.add_parser("live", help="Launch the live TUI (default).")
    live.add_argument("--sample-rate", type=int, default=44100)
    live.add_argument("--device", default=None, help="CoreAudio device index or name (default: system input).")
    live.set_defaults(func=_cmd_live)

    off = sub.add_parser("offline", help="Run analyzers over a WAV file and print detections.")
    off.add_argument("wav", help="Path to a WAV file.")
    off.add_argument("-v", "--verbose", action="store_true", help="Also print level events.")
    off.set_defaults(func=_cmd_offline)

    dev = sub.add_parser("devices", help="List CoreAudio input devices.")
    dev.set_defaults(func=_cmd_devices)

    ver = sub.add_parser("version", help="Print version.")
    ver.set_defaults(func=_cmd_version)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        # default to `live`
        args = parser.parse_args(["live", *(argv or [])]) if argv else parser.parse_args(["live"])
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
