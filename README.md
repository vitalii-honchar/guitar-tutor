# Guitar Tutor

Realtime acoustic-guitar chord tutor for macOS. Listens through your MacBook's
default input, tells you which open chord you're playing and how confident it is.

**Status:** v1 — free-play chord detection in a TUI. Tempo, tuning, and
song-guided practice are on the roadmap.

## What it detects (v1)

9 open chords: **C, G, D, A, E, Am, Em, Dm, F**.

Algorithm is pure DSP — chromagram (`librosa.chroma_cqt`) + cosine similarity
against hand-built pitch-class templates, with hysteresis to kill flicker.
No ML model, no training data. Fully interpretable: the chroma meter shows
exactly which pitch classes the analyzer is hearing.

## Requirements

- macOS
- Python 3.11+
- [uv](https://docs.astral.sh/uv/) (recommended)

## Install & run

```bash
uv sync                                     # install deps
uv run guitar-tutor live                    # launch the TUI
```

On first launch macOS will prompt for microphone access for your terminal —
allow it.

### CLI

```bash
guitar-tutor live                           # realtime TUI (default)
guitar-tutor offline path/to/recording.wav  # analyze a WAV, print detections
guitar-tutor devices                        # list CoreAudio input devices
guitar-tutor version
```

In the TUI: **q** to quit, **p** to pause listening.

## Architecture

```
AudioSource ─► AnalysisPipeline ─► [FeatureAnalyzer…] ─► EventBus ─► TUI Panels
```

Each capability is a self-contained feature under `src/guitar_tutor/features/`.
Adding tempo detection or a song coach in v2 is: a new folder, a new analyzer,
a new panel, one `register()` call. See [CLAUDE.md](./CLAUDE.md) for the playbook.

## Development

```bash
uv sync --all-extras
uv run pytest -q          # 15 tests, synthesized-audio chord tests included
uv run ruff check .       # lint
uv run mypy src           # strict type check
```

## Roadmap

- **v2**: tempo / onset detection + metronome panel.
- **v2+**: tuning (cents-from-target) side panel.
- **v3**: song-guided practice — pick a song, app walks you through the
  progression and tells you per-strum what went right/wrong.

## License

MIT.
