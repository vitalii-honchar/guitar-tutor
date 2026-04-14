# Guitar Tutor

Realtime acoustic-guitar chord tutor for macOS. Listens through your MacBook's
default input, tells you which open chord you're playing and how confident it is.

**Status:** multi-screen TUI with chord detection, tuner, fingerpicking
per-pluck identification, tempo/rhythm analysis, and melody contour
tracking. Song-guided practice is the next step.

## What it detects

Five screens in the TUI — switch with the keys shown below.

| Screen | Key | What it does |
|---|---|---|
| Chord | `c` | Recognizes 9 open chords (C G D A E Am Em Dm F) via chromagram + cosine template match |
| Tuner | `t` | Monophonic pitch → nearest standard-tuning string, cents deviation, ±50¢ meter |
| Fingerpicking | `f` | Detects each pluck, identifies the note and which string/fret produced it — intended for songs like *Nothing Else Matters* |
| Rhythm | `r` | Live BPM from inter-onset intervals, steadiness score, rushing/dragging drift indicator |
| Melody | `m` | Continuous pitch contour over the last ~6 s (ASCII sparkline) with current note + cents |

All detection is pure DSP (librosa + numpy). No ML model, no training data.
The chroma meter, the cents meter, the pluck sequence, the inter-onset
intervals, and the pitch contour are all interpretable so future tutoring
features can explain *why* a detection went one way or the other.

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

In the TUI: **c** chord · **t** tuner · **f** fingerpicking · **r** rhythm · **m** melody · **p** pause · **q** quit.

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

- **Next**: song-guided practice — pick a song (chord progression + pick
  pattern + target tempo), app walks you through it and tells you
  per-beat what went right or wrong. All the raw signals it needs —
  chord, pick, tempo, melody — are already flowing on the event bus.

## License

MIT.
