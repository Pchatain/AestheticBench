always use uv instead of python or pip.

## API Keys / Environment

`OPENROUTER_API_KEY` lives in `.env.local` (gitignored). Nothing in the code calls
`load_dotenv`, so any command that hits OpenRouter must load it via uv's `--env-file` flag:

```
uv run --env-file .env.local aestheticbench judge ...
```

Without `--env-file` the command stops at `Config.from_env()`
(`src/aestheticbench/openrouter.py`) with "OPENROUTER_API_KEY not found".

The tests need no environment: `make test` (`uv run python -m pytest tests -q`).
Tests in `tests/test_real_data.py` and `tests/test_figures.py` also check the
real database when it is present.

## Layout

The README's table maps each blog section to its file. In short: one package,
`src/aestheticbench/`, with one module per step (`ask`, `judge`, `buckets`,
`error_bars`, `agreement`, `db`, `openrouter`, `cli`) and the labelling apps in
`annotate/`. Questions and models are data under `data/`; the judge prompt is
`prompts/judge.md`. Figures are scripts under `figures/`. `paths.py` owns every
filesystem anchor; never compute a path from `__file__` elsewhere (the figure
scripts only use it to find `logos/` and `out/`). Frontend is `web/`, tests are
`tests/`.

## Git Commits

Never add Co-Authored-By lines to commits. Commits should be authored by the user only.

## Server Hot-Reload

The frontend (Vite) and backend (FastAPI with uvicorn --reload) have hot-reload enabled. Never suggest restarting these servers - changes are picked up automatically.

## Debugging Backend Issues

Always check the backend server logs when things aren't working. Use:
```
tmux capture-pane -t <session_name> -p -S -100
```
to see recent logs. The user will provide the tmux session name.
