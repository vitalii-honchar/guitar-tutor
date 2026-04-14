# CLAUDE.md

Guidance for Claude Code and other LLM agents working on this repo.

## What this project is

**Guitar Tutor** — a macOS terminal app that listens to acoustic-guitar audio through
the default input device and gives realtime feedback. v1 does **free-play chord
recognition** (detects whichever of 9 open chords you're playing). The long-term
goal is song-guided practice with chord + rhythm + tuning feedback.

## Non-negotiables

- **macOS only.** CoreAudio via `sounddevice`. No cross-platform shims.
- **Public repo.** Never commit secrets (`.env`, keys, credentials). `.gitignore`
  already blocks the usual suspects — don't relax it.
- **Linters must stay green.** `uv run ruff check .` and `uv run mypy src` both
  clean. `uv run pytest` all green. Don't land changes that break any of these.

## Architecture (one screen)

The app is a pipeline of **features** fed by a single **audio source**, publishing
to a single **event bus** that the TUI subscribes to.

```
AudioSource ─► AnalysisPipeline ─► [FeatureAnalyzer…] ─► EventBus ─► TUI Panels
```

Adding a v2 capability (tempo, tuning, song coach) = one new folder in
`src/guitar_tutor/features/<name>/` with an analyzer + panel + a `register()` call
in its `__init__.py`. Nothing in `core/` or existing features should need to change.

**Discipline: features never import each other.** They communicate only through
events on the bus. If you find yourself wanting a cross-feature import, that's
a signal to add a new event kind on the bus instead.

### Where things live

```
src/guitar_tutor/
  core/            framework; no feature knowledge
    types.py         AudioWindow, AnalysisEvent, ChordEvent, LevelEvent, FeatureAnalyzer protocol
    audio_source.py  LiveAudioSource (CoreAudio), FileAudioSource (WAV)
    pipeline.py      AnalysisPipeline — owns ring buffer, schedules analyzers
    event_bus.py     EventBus — typed async pub/sub, drops oldest when full
    registry.py      FEATURES list, register(), load_builtin_features()
  features/
    chord/           chroma_cqt + cosine template match + hysteresis
    level/           RMS/dBFS meter
    tempo/           (v2 home — .gitkeep)
    tuning/          (v2+ home)
    song/            (v2+ home — SongCoach)
  tui/app.py         TutorApp — builds layout by iterating FEATURES
  cli.py             subcommands: live | offline | devices | version
  main.py            → cli.main()
tests/               pytest; synthesized-audio tests for analyzers
```

File size target: <200 LOC each. If a file is growing, that's a signal to
split it along a clear seam.

## Dev workflow

```bash
uv sync --all-extras              # install runtime + dev deps
uv run pytest -q                  # run all tests
uv run ruff check . --fix         # lint + autofix
uv run mypy src                   # strict type check
uv run guitar-tutor live          # launch the TUI
uv run guitar-tutor offline tests/fixtures/synthetic_GCDEm.wav   # CLI over a WAV
uv run guitar-tutor devices       # list CoreAudio inputs
```

Run the full gate (`pytest && ruff check . && mypy src`) before committing.

## Adding a new feature (v2 playbook)

Suppose you're adding **tempo**. Steps:

1. `src/guitar_tutor/core/types.py` — add `TempoEvent(AnalysisEvent)` with a
   `bpm: float` field. (This is the only `core/` change allowed.)
2. `src/guitar_tutor/features/tempo/analyzer.py` — `class TempoAnalyzer` with
   `name = "tempo"`, `hop_seconds`, and `analyze(window) -> TempoEvent | None`.
3. `src/guitar_tutor/features/tempo/panel.py` — a `TempoPanel(Widget)` with
   `subscribes_to = ("tempo",)` and `update_from_event(ev)`.
4. `src/guitar_tutor/features/tempo/__init__.py` — `register(FeatureSpec(...))`.
5. `src/guitar_tutor/core/registry.py::load_builtin_features` — add the import.
6. Tests: `tests/test_tempo_analyzer.py` with synthesized metronome audio.

Do **not** touch `tui/app.py` or any other feature's code.

## Testing conventions

- Analyzers are tested with **synthesized audio** (sine-sum triads / click tracks),
  not real recordings. Keeps tests fast and deterministic, and exercises the DSP
  logic directly. Real recordings go under `tests/fixtures/` for smoke-testing
  via the `offline` CLI.
- No UI/snapshot tests for now.
- Pytest config: `testpaths=["tests"]`, `pythonpath=["src"]` (set in `pyproject.toml`).

## Code style

- Type hints everywhere; mypy is strict. For third-party libs without stubs
  (`sounddevice`, `librosa`, `soundfile`) we allow `ignore_missing_imports`.
- `from __future__ import annotations` at the top of every module.
- Dataclasses for event/data types; Protocols for structural interfaces.
- No comments that restate what the code already says. Comments explain the
  *why* — the non-obvious, the workaround, the invariant.
- Don't add retries/fallbacks/feature flags without a real reason.

## Secrets & public-repo hygiene

This repo is public. Before committing, verify:

- No files matching `.env*`, `*.pem`, `*.key`, `credentials*.json`, `secrets.*`
  (all already in `.gitignore`).
- No hardcoded API keys, tokens, or device IDs in source.
- No personal audio recordings in `recordings/` or anywhere outside
  `tests/fixtures/` (and only short, non-identifying clips there).

If you're ever unsure whether a file should be committed, ask.
