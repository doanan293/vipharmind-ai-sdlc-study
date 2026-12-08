# sdlc-analysis

Analysis of the B3 spec-vs-vibe experiment. It reads a B3 run tree (default `/var/tmp/b3/main`)
and the task definitions in `code/tasks-b3`, and writes the JSON files the report scripts
(`docs/report/scripts`) read. The report scripts only format these numbers.

```
cd code/analysis
uv sync
uv run pytest -q
uv run python -m sdlc_analysis.b3 /var/tmp/b3/main ../tasks-b3 --json /var/tmp/b3/main/analysis.json
uv run python -m sdlc_analysis.b3_trajectory /var/tmp/b3/main ../tasks-b3 --json /var/tmp/b3/main/trajectory.json
uv run python -m sdlc_analysis.b3_usage /var/tmp/b3/main --json /var/tmp/b3/main/usage.json
```

## Modules

| Module | Content |
| --- | --- |
| `b3.py` | Scores per run and branch, paired task-level differences, cluster bootstrap, sensitivity analyses, code quality, regressions (`analysis.json`) |
| `b3_effort.py` | Model-based estimate of human effort per branch (typing, reading, waiting for the app) |
| `b3_trajectory.py` | Score over the session against cumulative human effort (`trajectory.json`) |
| `b3_usage.py` | Tokens, cost and latency per unit, role and model from the session transcripts (`usage.json`) |
| `prices.py`, `tokens.py` | Price table (USD per 1M tokens) and token counts by billing type |
| `b3_k10_exclusions.toml` | Runs left out of the K=10 analysis |
| `b3_restart_bench.json` | Measured app restart times used by `b3_effort` |

## Restart bench

`scripts/b3_restart_bench.py` times a cold restart of the app (install, migrate, serve) on copies
of finished vibe units and writes `src/sdlc_analysis/b3_restart_bench.json`. Usage is in the
script's docstring. It needs Docker and the ViPharmind toolchain; it is not part of the tests.
