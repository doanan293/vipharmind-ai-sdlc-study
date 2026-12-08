"""Token, cost and latency of every claude session of a B3 run tree, by unit, role and model.

Reads the stream-json transcripts under `runs/<cohort>/<task>/<arm>/r<rep>/` (agent turns,
simulated user, the judges' logs copied into `grading-records-*` and `smoke-*`) and
`grading/<hash>/` (hash of the unit key, see sdlc_harness.b3.orchestrate.grading_dir). The
agent's own files (`work/`, `config/`) and the repo copies the judges read are never opened.

What a result line counts. One claude process can print several `{"type":"result"}` lines
(a background task wakes the agent again). In those, `modelUsage`, `total_cost_usd` and
`duration_api_ms` are cumulative over the process, while `usage`, `duration_ms` and
`num_turns` are that result's own (main thread only: `usage` leaves out subagents). So a
session here is one process: consecutive result lines of one session id whose cumulative
counters never drop and whose cumulative output grew by at least the new result's own output;
its tokens and cost are the last line's `modelUsage`, its wall time the sum of `duration_ms`,
its API time the last `duration_api_ms`. A transcript without any result line (killed turn)
falls back to its assistant messages, each message id once; it has no CLI cost.

Token types: `input` is uncached input, `cache_read`, `cache_write` (5 min + 1 h), `output`
(includes thinking, as billed); `thinking` is the part of output the CLI reports as thinking.
`cost_usd` is the CLI's own `costUSD`; `cost_usd_table` is recomputed from the frozen price
table (prices.py) when the model is on it. Session counts and durations go to the session's
main model (highest cost) so that summing over models does not double count.

Usage: python -m sdlc_analysis.b3_usage /var/tmp/b3/main --json usage.json --csv usage.csv
"""

import hashlib
import json
import math
import multiprocessing
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from sdlc_analysis.prices import PRICES, table_model

ROLES = ("agent", "simuser", "tester", "checker", "reviewer", "smoke", "other")
TOKENS = ("input", "cache_read", "cache_write", "output", "thinking")
SUMMED = (
    "sessions",
    "results",
    "num_turns",
    *TOKENS,
    "cache_write_5m",
    "cache_write_1h",
    "duration_s",
    "api_duration_s",
)
COSTS = ("cost_usd", "cost_usd_table")
KEY = ("cohort", "task", "arm", "rep", "role")
MISMATCH = 0.02
# dirs that hold the agent's own files, its HOME, or repo copies the judges read
SKIP_DIRS = frozenset(
    {"work", "config", "base", "home", "repo", "review", "review-src", ".git", "node_modules",
     ".venv", "__pycache__"}
)  # fmt: skip
RESULT = b'"type":"result"'
ASSISTANT = b'"type":"assistant"'
INIT = b'"subtype":"init"'
MU_KEYS = ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")


def classify(parts: tuple[str, ...]) -> str:
    """Role of a transcript from its path parts below the unit directory."""
    if "simuser" in parts:
        return "simuser"
    for p in parts[:-1]:
        if p.startswith("_tester"):
            return "tester"
        if p.startswith("_checker"):
            return "checker"
        if p.startswith("_review"):
            return "reviewer"
        if p.startswith("_smoke"):
            return "smoke"
    if (
        parts[-1] == "transcript.jsonl"
        and len(parts) >= 3
        and parts[-3] in ("logs", "agent")
        and parts[-2].startswith("turn-")
        and not any(p.startswith("grading-records") for p in parts)
    ):
        return "agent"
    return "other"


def _i(d: dict, k: str) -> int:
    v = d.get(k)
    return v if isinstance(v, int) else 0


def _table_cost(model: str | None, inp: int, cr: int, w5: int, w1: int, out: int) -> float | None:
    name = table_model(model)
    if name is None:
        return None
    p = PRICES[name]
    return (
        inp * p.input + cr * p.cache_read + w5 * p.cache_write_5m + w1 * p.cache_write_1h
        + out * p.output
    ) / 1e6  # fmt: skip


def _model_row(model: str | None, inp, cr, w5, w1, out, thinking, cost) -> dict:
    return {
        "model": model or "unknown",
        "input": inp,
        "cache_read": cr,
        "cache_write": w5 + w1,
        "cache_write_5m": w5,
        "cache_write_1h": w1,
        "output": out,
        "thinking": thinking,
        "cost_usd": cost,
        "cost_usd_table": _table_cost(model, inp, cr, w5, w1, out),
    }


def _write_split(total: int, five, hour) -> tuple[int, int]:
    """(5m, 1h) cache writes; without a split all are 1 h (what Claude Code writes)."""
    if not isinstance(five, int) and not isinstance(hour, int):
        return 0, total
    return (five if isinstance(five, int) else 0), (hour if isinstance(hour, int) else 0)


def _from_model_usage(mu: dict) -> list[dict]:
    out = []
    for model, u in mu.items():
        if not isinstance(u, dict):
            continue
        w5, w1 = _write_split(
            _i(u, "cacheCreationInputTokens"),
            u.get("cacheCreationEphemeral5mInputTokens"),
            u.get("cacheCreationEphemeral1hInputTokens"),
        )
        cost = u.get("costUSD")
        out.append(
            _model_row(
                model,
                _i(u, "inputTokens"),
                _i(u, "cacheReadInputTokens"),
                w5,
                w1,
                _i(u, "outputTokens"),
                _i(u, "thinkingTokens"),
                float(cost) if isinstance(cost, (int, float)) else None,
            )
        )
    return out


def _from_usage(model: str | None, u: dict, cost) -> dict:
    cc = u.get("cache_creation") or {}
    w5, w1 = _write_split(
        _i(u, "cache_creation_input_tokens"),
        cc.get("ephemeral_5m_input_tokens"),
        cc.get("ephemeral_1h_input_tokens"),
    )
    thinking = (u.get("output_tokens_details") or {}).get("thinking_tokens")
    return _model_row(
        model,
        _i(u, "input_tokens"),
        _i(u, "cache_read_input_tokens"),
        w5,
        w1,
        _i(u, "output_tokens"),
        thinking if isinstance(thinking, int) else 0,
        cost,
    )


def _continues(prev: dict | None, r: dict) -> bool:
    """r is a later result of the same process as prev (cumulative counters)."""
    if prev is None or r.get("session_id") != prev.get("session_id"):
        return False
    pm, rm = prev.get("modelUsage"), r.get("modelUsage")
    if not isinstance(pm, dict) or not isinstance(rm, dict) or not pm or not rm:
        return False
    for model, pu in pm.items():
        ru = rm.get(model)
        if not isinstance(ru, dict) or not isinstance(pu, dict):
            return False
        if any(_i(ru, k) < _i(pu, k) for k in MU_KEYS):
            return False
        if (ru.get("costUSD") or 0) < (pu.get("costUSD") or 0):
            return False
    if _i(r, "duration_api_ms") < _i(prev, "duration_api_ms"):
        return False
    grew = sum(_i(u, "outputTokens") for u in rm.values() if isinstance(u, dict)) - sum(
        _i(u, "outputTokens") for u in pm.values() if isinstance(u, dict)
    )
    return grew >= _i(r.get("usage") or {}, "output_tokens")


def _parse(line: bytes) -> dict | None:
    try:
        e = json.loads(line)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return e if isinstance(e, dict) else None


def _session(results: list[dict], init_model: str | None) -> dict:
    last = results[-1]
    mu = last.get("modelUsage")
    if isinstance(mu, dict) and mu:
        models = _from_model_usage(mu)
    else:
        cost = last.get("total_cost_usd")
        models = [
            _from_usage(
                init_model,
                last.get("usage") or {},
                float(cost) if isinstance(cost, (int, float)) else None,
            )
        ]
    return {
        "source": "result",
        "session_id": last.get("session_id"),
        "results": len(results),
        "num_turns": sum(_i(r, "num_turns") for r in results),
        "duration_s": sum(_i(r, "duration_ms") for r in results) / 1000,
        "api_duration_s": _i(last, "duration_api_ms") / 1000,
        "models": models,
    }


def _from_messages(path: Path) -> list[dict]:
    """A transcript without a result line: its assistant messages, each id once."""
    per_msg: dict[str, tuple[str | None, dict]] = {}
    sid = None
    with path.open("rb") as f:
        for line in f:
            if ASSISTANT not in line:
                continue
            e = _parse(line)
            msg = (e or {}).get("message")
            if e and e.get("type") == "assistant" and isinstance(msg, dict):
                if isinstance(msg.get("usage"), dict):
                    per_msg[str(msg.get("id"))] = (msg.get("model"), msg["usage"])
                sid = sid or e.get("session_id")
    if not per_msg:
        return []
    by_model: dict[str | None, list[int]] = {}
    for model, u in per_msg.values():
        r = _from_usage(model, u, None)
        acc = by_model.setdefault(model, [0] * 6)
        for k, c in enumerate(
            ("input", "cache_read", "cache_write_5m", "cache_write_1h", "output", "thinking")
        ):
            acc[k] += r[c]
    models = [_model_row(model, *acc, None) for model, acc in by_model.items()]
    return [
        {
            "source": "messages",
            "session_id": sid,
            "results": 0,
            "num_turns": 0,
            "duration_s": 0.0,
            "api_duration_s": 0.0,
            "models": models,
        }
    ]


def file_sessions(path: Path) -> list[dict]:
    """The claude sessions (processes) of one transcript; [] for a missing or unreadable one."""
    path = Path(path)
    results: list[dict] = []
    init_model = None
    try:
        with path.open("rb") as f:
            for line in f:
                if RESULT in line:
                    e = _parse(line)
                    if e and e.get("type") == "result":
                        results.append(e)
                elif init_model is None and INIT in line:
                    e = _parse(line)
                    if e and e.get("type") == "system" and isinstance(e.get("model"), str):
                        init_model = e["model"]
        if not results:
            return _from_messages(path)
    except OSError:
        return []
    groups: list[list[dict]] = []
    for r in results:
        if groups and _continues(groups[-1][-1], r):
            groups[-1].append(r)
        else:
            groups.append([r])
    return [_session(g, init_model) for g in groups]


def _unit_of(root: Path, d: Path) -> dict:
    p = d.relative_to(root).parts  # runs/<cohort>/<task>/<arm>/r<rep>
    rep = p[4][1:]
    return {"cohort": p[1], "task": p[2], "arm": p[3], "rep": int(rep) if rep.isdigit() else p[4]}


def _grading_key(u: dict) -> str:
    key = f"{u['cohort']}|{u['task']}|{u['arm']}|{u['rep']}".encode()
    return hashlib.sha256(key).hexdigest()[:16]


def _walk(base: Path) -> list[Path]:
    out = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith("stack-logs")]
        out.extend(
            Path(dirpath) / f for f in filenames if f.endswith(".jsonl") and f != "turns.jsonl"
        )
    return out


def find_transcripts(root: Path) -> list[tuple[Path, dict, str]]:
    """(transcript, unit, role) for every candidate transcript of the tree."""
    root = Path(root)
    units = [d for d in sorted(root.glob("runs/*/*/*/r*")) if d.is_dir()]
    out = []
    by_hash = {}
    for d in units:
        u = _unit_of(root, d)
        by_hash[_grading_key(u)] = u
        for f in _walk(d):
            out.append((f, u, classify(f.relative_to(d).parts)))
    grading = root / "grading"
    for g in sorted(p for p in grading.glob("*") if p.is_dir()) if grading.is_dir() else []:
        u = by_hash.get(g.name, {"cohort": "?", "task": g.name, "arm": "?", "rep": None})
        for f in _walk(g):
            out.append((f, u, classify(f.relative_to(g).parts)))
    return out


def _session_rows(f: Path, unit: dict, role: str, sessions: list[dict]) -> list[dict]:
    rows = []
    for s in sessions:
        main = max(
            range(len(s["models"])),
            key=lambda k: (s["models"][k]["cost_usd"] or 0, s["models"][k]["output"]),
        )
        for k, m in enumerate(s["models"]):
            own = k == main
            rows.append(
                {
                    **unit,
                    "role": role,
                    **m,
                    "file": str(f),
                    "source": s["source"],
                    "sessions": int(own),
                    "results": s["results"] if own else 0,
                    "num_turns": s["num_turns"] if own else 0,
                    "duration_s": s["duration_s"] if own else 0.0,
                    "api_duration_s": s["api_duration_s"] if own else 0.0,
                    "no_cli_cost": int(m["cost_usd"] is None),
                }
            )
    return rows


def _scan(files: list[tuple[Path, dict, str]], workers: int) -> pd.DataFrame:
    paths = [f for f, _, _ in files]
    if workers > 1 and len(paths) > 1:
        ctx = multiprocessing.get_context("forkserver")
        with ProcessPoolExecutor(max_workers=workers, mp_context=ctx) as ex:
            found = list(
                ex.map(file_sessions, paths, chunksize=max(1, len(paths) // (8 * workers)))
            )
    else:
        found = [file_sessions(p) for p in paths]
    rows = []
    for (f, u, role), sessions in zip(files, found, strict=True):
        rows.extend(_session_rows(f, u, role, sessions))
    cols = [*KEY, "model", *SUMMED, *COSTS, "no_cli_cost", "file", "source"]
    return pd.DataFrame(rows, columns=cols)


def _sum_group(df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=[*by, *SUMMED, *COSTS, "no_cli_cost"])
    g = df.groupby(by, dropna=False, sort=True)
    out = g[[*SUMMED, "no_cli_cost"]].sum()
    for c in COSTS:
        out[c] = g[c].sum(min_count=1)
    return out.reset_index()


def model_rows(sess: pd.DataFrame) -> pd.DataFrame:
    m = _sum_group(sess, [*KEY, "model"])
    a, t = m["cost_usd"], m["cost_usd_table"]
    m["cost_mismatch"] = (
        a.notna() & t.notna() & (m["no_cli_cost"] == 0)
        & ((a - t).abs() > MISMATCH * np.maximum(a.abs(), 1e-12))
    )  # fmt: skip
    return m


def unit_rows(sess: pd.DataFrame) -> pd.DataFrame:
    per_role = _sum_group(sess, list(KEY))
    allr = _sum_group(sess.assign(role="all"), list(KEY))
    return pd.concat([per_role, allr], ignore_index=True)


SUMMARY_METRICS = (
    "sessions",
    *TOKENS,
    "cost_usd",
    "cost_usd_table",
    "duration_s",
    "api_duration_s",
)


def summarize(units: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Per group: number of units, then sum, mean per unit and median per unit of each metric
    over the units that have sessions of that role."""
    rows = []
    for key, g in units.groupby(by, dropna=False, sort=True):
        row = dict(zip(by, key if isinstance(key, tuple) else (key,), strict=True))
        row["units"] = len(g)
        for m in SUMMARY_METRICS:
            v = g[m].astype(float)
            known = v.dropna()
            row[f"{m}_sum"] = float(known.sum()) if len(known) else None
            row[f"{m}_mean"] = float(known.mean()) if len(known) else None
            row[f"{m}_median"] = float(known.median()) if len(known) else None
        rows.append(row)
    return pd.DataFrame(rows)


PRICE_COLS = ("input", "cache_read", "cache_write_5m", "cache_write_1h", "output")


def implied_prices(sess: pd.DataFrame) -> dict:
    """USD per 1M tokens of each token type that fit the CLI's costUSD: prices for models off
    the frozen table, and a check of the table. The CLI bills requests with a long context at
    a higher tier, which session totals cannot show, so the fit (least squares) uses the
    smallest sessions of the model by total input (a quarter, at least twice the number of
    prices) and is the base tier; `max_rel_error` is over those sessions and `cost_over_fit` is
    all sessions' costUSD over what the base tier gives them."""
    out = {}
    have = sess[sess["cost_usd"].notna()]
    for model, g in have.groupby("model"):
        x = g[list(PRICE_COLS)].to_numpy(float)
        y = g["cost_usd"].to_numpy(float) * 1e6
        used = [k for k in range(x.shape[1]) if x[:, k].any()]
        if not used or len(g) < len(used):
            continue
        xu = x[:, used]
        small = np.argsort(x[:, :4].sum(axis=1), kind="stable")  # by total input
        n_fit = min(len(g), max(2 * len(used), len(g) // 4))
        fit_idx = small[:n_fit]
        coef, *_ = np.linalg.lstsq(xu[fit_idx], y[fit_idx], rcond=None)
        prices = dict.fromkeys(PRICE_COLS)
        for k, c in zip(used, coef, strict=True):
            prices[PRICE_COLS[k]] = float(c)
        fit = xu @ coef
        rel = np.abs(fit[fit_idx] - y[fit_idx]) / np.maximum(np.abs(y[fit_idx]), 1e-9)
        name = table_model(model)
        out[model] = {
            **prices,
            "sessions": len(g),
            "fit_sessions": int(n_fit),
            "max_rel_error": float(rel.max()),
            "cost_over_fit": float(y.sum() / fit.sum()) if fit.sum() > 0 else None,
            "table": name and {k: getattr(PRICES[name], k) for k in PRICE_COLS},
        }
    return out


def cost_shares(sess: pd.DataFrame, implied: dict, by: list[str]) -> pd.DataFrame:
    """Share of cost from input, cache read, cache write and output, with the frozen table's
    prices, or for a model off the table the prices implied by the CLI's costUSD."""
    rows = []
    for key, g in sess.groupby(by, dropna=False, sort=True):
        parts = dict.fromkeys(("input", "cache_read", "cache_write", "output"), 0.0)
        sources = set()
        for model, gm in g.groupby("model"):
            name = table_model(model)
            if name is not None:
                p = {k: getattr(PRICES[name], k) for k in PRICE_COLS}
                sources.add("table")
            elif model in implied:
                p = {k: implied[model][k] or 0.0 for k in PRICE_COLS}
                sources.add("implied")
            else:
                sources.add("none")
                continue
            tot = gm[list(PRICE_COLS)].sum()
            parts["input"] += tot["input"] * p["input"]
            parts["cache_read"] += tot["cache_read"] * p["cache_read"]
            parts["cache_write"] += (
                tot["cache_write_5m"] * p["cache_write_5m"]
                + tot["cache_write_1h"] * p["cache_write_1h"]
            )
            parts["output"] += tot["output"] * p["output"]
        total = sum(parts.values())
        row = dict(zip(by, key if isinstance(key, tuple) else (key,), strict=True))
        row.update({k: (v / total if total else None) for k, v in parts.items()})
        row["price_source"] = sources.pop() if len(sources) == 1 else "mixed"
        rows.append(row)
    return pd.DataFrame(rows)


def _records(df: pd.DataFrame) -> list[dict]:
    def clean(v):
        if isinstance(v, (np.integer,)):
            return int(v)
        if isinstance(v, (np.floating, float)):
            return None if math.isnan(v) else float(v)
        if isinstance(v, np.bool_):
            return bool(v)
        return v

    return [{k: clean(v) for k, v in r.items()} for r in df.to_dict("records")]


def build(root: Path, workers: int | None = None) -> dict:
    t0 = time.monotonic()
    workers = workers or min(8, os.cpu_count() or 1)
    files = find_transcripts(Path(root))
    sess = _scan(files, workers)
    models = model_rows(sess)
    units = unit_rows(sess)
    implied = implied_prices(sess)
    return {
        "meta": {
            "root": str(root),
            "files": len(files),
            "files_with_sessions": int(sess["file"].nunique()) if len(sess) else 0,
            "sessions": int(sess["sessions"].sum()) if len(sess) else 0,
            "results": int(sess["results"].sum()) if len(sess) else 0,
            "sessions_without_result": int(sess.loc[sess["source"] == "messages", "sessions"].sum())
            if len(sess)
            else 0,
            "sessions_without_cli_cost": int(sess["no_cli_cost"].sum()) if len(sess) else 0,
            "table_usd_of_sessions_without_cli_cost": float(
                sess.loc[sess["no_cli_cost"] == 1, "cost_usd_table"].sum()
            )
            if len(sess)
            else 0.0,
            "cost_mismatch_rows": int(models["cost_mismatch"].sum()) if len(models) else 0,
            "workers": workers,
            "elapsed_s": round(time.monotonic() - t0, 2),
            "notes": __doc__.split("Usage:")[0].strip(),
        },
        "implied_prices": implied,
        "model_rows": _records(models),
        "unit_rows": _records(units),
        "summary_cohort_arm_role": _records(summarize(units, ["cohort", "arm", "role"])),
        "summary_cohort_role": _records(summarize(units, ["cohort", "role"])),
        "cost_share": _records(cost_shares(sess, implied, ["cohort", "role"])),
        "cost_share_cohort_arm_role": _records(
            cost_shares(sess, implied, ["cohort", "arm", "role"])
        ),
    }


def _m(v) -> str:
    return "-" if v is None else f"{v / 1e6:.1f}"


def _usd(v) -> str:
    return "-" if v is None else f"{v:.2f}"


def _pct(v) -> str:
    return "-" if v is None else f"{100 * v:.0f}"


def table_text(rep: dict) -> str:
    """Compact cohort x role table (arms are only in the files)."""
    share = {(r["cohort"], r["role"]): r for r in rep["cost_share"]}
    head = (
        f"{'cohort':<14}{'role':<9}{'units':>6}{'sess':>7}{'in M':>8}{'c.rd M':>9}{'c.wr M':>8}"
        f"{'out M':>7}{'thk M':>7}{'USD':>9}{'$/unit':>8}{'$med':>7}{'api h':>7}{'wall h':>7}"
        f"  {'%in/rd/wr/out':<14}"
    )
    lines = [head]
    for r in rep["summary_cohort_role"]:
        sh = share.get((r["cohort"], r["role"]), {})
        pct = "/".join(_pct(sh.get(k)) for k in ("input", "cache_read", "cache_write", "output"))
        if sh.get("price_source") == "implied":
            pct += "*"
        api = r["api_duration_s_sum"]
        wall = r["duration_s_sum"]
        lines.append(
            f"{r['cohort']:<14}{r['role']:<9}{r['units']:>6}{int(r['sessions_sum'] or 0):>7}"
            f"{_m(r['input_sum']):>8}{_m(r['cache_read_sum']):>9}{_m(r['cache_write_sum']):>8}"
            f"{_m(r['output_sum']):>7}{_m(r['thinking_sum']):>7}{_usd(r['cost_usd_sum']):>9}"
            f"{_usd(r['cost_usd_mean']):>8}{_usd(r['cost_usd_median']):>7}"
            f"{(api or 0) / 3600:>7.1f}{(wall or 0) / 3600:>7.1f}  {pct:<14}"
        )
    m = rep["meta"]
    lines.append(
        f"files {m['files']} ({m['files_with_sessions']} with usage), sessions {m['sessions']}"
        f" ({m['sessions_without_result']} without a result line), result lines {m['results']},"
        f" cost mismatches >2% vs table: {m['cost_mismatch_rows']}, {m['elapsed_s']} s"
    )
    lines.append(
        f"killed sessions without a CLI cost: {m['sessions_without_cli_cost']} (not in USD;"
        f" priced models' table cost ${m['table_usd_of_sessions_without_cli_cost']:.2f})"
    )
    lines.append(
        "USD = CLI costUSD; $/unit mean and median over units with that role; wall = sum of"
        " duration_ms; * = shares from prices implied by costUSD (model off the price table)"
    )
    for model, p in rep["implied_prices"].items():
        if p.get("table") is None:
            vals = ", ".join(f"{k} {v:.3g}" for k, v in p.items() if k in PRICE_COLS and v)
            over = p["cost_over_fit"]
            lines.append(
                f"implied base-tier $/M {model}: {vals} (fit on {p['fit_sessions']} smallest"
                f" sessions, max rel err {p['max_rel_error']:.1%}; all sessions cost"
                f" {over:.2f}x the base tier)"
            )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="B3 token, cost and latency by unit, role, model")
    ap.add_argument("out_root", type=Path)
    ap.add_argument("--json", type=Path, help="write the full report here")
    ap.add_argument("--csv", type=Path, help="write the per unit x role x model rows here")
    ap.add_argument("--workers", type=int, default=None)
    a = ap.parse_args(argv)
    rep = build(a.out_root, a.workers)
    if a.json:
        a.json.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
    if a.csv:
        pd.DataFrame(rep["model_rows"]).to_csv(a.csv, index=False)
    print(table_text(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
