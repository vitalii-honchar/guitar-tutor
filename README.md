# Guitar Tutor

Realtime acoustic-guitar chord tutor for macOS. Listens through your MacBook's
default input, tells you which open chord you're playing and how confident it is.

**Status:** v1 — chord detection, tuner, and fingerpicking per-pluck
identification in a multi-screen TUI. Tempo and song-guided practice are
on the roadmap.

## What it detects (v1)

Three screens in the TUI — switch with the keys shown below.

| Screen | Key | What it does |
|---|---|---|
| Chord | `c` | Recognizes 9 open chords (C G D A E Am Em Dm F) via chromagram + cosine template match |
| Tuner | `t` | Monophonic pitch → nearest standard-tuning string, cents deviation, ±50¢ meter |
| Fingerpicking | `f` | Detects each pluck, identifies the note and which string/fret produced it — intended for songs like *Nothing Else Matters* |

All detection is pure DSP (librosa + numpy). No ML model, no training data.
The chroma meter, the cents meter, and the pluck sequence are all
interpretable so future tutoring features can explain *why* a detection
went one way or the other.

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

In the TUI: **c** chord · **t** tuner · **f** fingerpicking · **p** pause · **q** quit.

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

- **Next**: tempo / rhythm — detect strum onsets, compare against a target
  BPM, show a metronome panel.
- **After**: song-guided practice — pick a song (chord progression + pick
  pattern), app walks you through it and tells you per-beat what went right
  or wrong. The chord + picking + tuning events already flowing on the bus
  are the raw material for this.

## License

MIT.
