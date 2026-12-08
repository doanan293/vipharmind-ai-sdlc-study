"""EXPLORATORY, not preregistered (owner 2026-11-28, design section 13): the score of a run's
code after its first implementing reply ("one-shot") and after each feedback round, against the
final tree of the other arm, with the cumulative human effort (ước lượng, sdlc_analysis.b3_effort)
and agent cost at each point.

Inputs: runs/<cohort>/<task>/<arm>/r<rep>/result.json (the final grades) and the snapshot grades
written by ~/b3-work/scripts/grade_snapshots.py (sdlc_harness.b3.snapshots):
snapshots/<point>/grade.json. The score of every point is the primary composite, computed by
b3.grade_parts exactly as for the K=5 grade. Rows of the k10 branch (fork at K=5) are listed; the
summary uses the main (K=5) branch, as the primary analysis does.

Usage: python -m sdlc_analysis.b3_trajectory /var/tmp/b3/main ../tasks-b3 --json traj.json
       [--csv traj.csv] [--effort-only]
"""

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from sdlc_analysis import b3, b3_effort
from sdlc_analysis.b3_usage import file_sessions

LABEL = "EXPLORATORY (not preregistered); human effort = ước lượng (model-based estimate)"
COMPONENTS = (
    "composite",
    "intent_share",
    "regression_share",
    "review_score",
    "gates_broken",
    "static_errors",
    "score",
    "composite_prereg",
    "composite_equal_weights",
)


def _turn_dirs(bd: Path) -> list[Path]:
    dirs = [p for sub in ("agent", "logs") for p in (bd / sub).glob("turn-*") if p.is_dir()]
    return sorted(dirs, key=lambda p: (p.parent.name != "agent", p.name))


def _reply_transcripts(bd: Path) -> list[list[Path]]:
    """Transcripts per successful reply (a failed turn goes with the next reply), as
    sdlc_harness.b3.snapshots does."""
    out, pending = [], []
    for t in _turn_dirs(bd):
        pending.append(t / "transcript.jsonl")
        meta = b3._json(t / "meta.json")
        if meta is not None and meta.get("failed") is None:
            out.append(pending)
            pending = []
    return out


def branch_transcripts(b: b3_effort.Branch) -> list[list[Path]]:
    main = _reply_transcripts(b.d)
    if b.name == "main":
        return main
    r0 = sum(1 for x in b.lines[: b.prefix] if x.get("role") == "agent")
    return main[:r0] + _reply_transcripts(b.dir)


def agent_cost(groups: list[list[Path]], upto_reply: int) -> dict:
    """Agent tokens and cost (CLI cost and frozen price table) of the replies up to upto_reply."""
    tok, cost, table = 0, 0.0, 0.0
    for p in (p for g in groups[:upto_reply] for p in g):
        if not p.exists():
            continue
        for s in file_sessions(p):
            for m in s["models"]:
                tok += sum(m[k] for k in ("input", "cache_read", "cache_write", "output"))
                cost += m["cost_usd"] or 0.0
                table += m["cost_usd_table"] or 0.0
    return {"agent_tokens": tok, "agent_cost_usd": cost, "agent_cost_usd_table": table}


def _n_replies(b: b3_effort.Branch) -> int:
    return sum(1 for x in b.lines if x.get("role") == "agent")


def _point_row(key: dict, b, g: dict, intent, n_reg: int, evs, groups, reply: int) -> dict:
    parts = b3.grade_parts(g, intent, n_reg)
    upto = _line_of(b, reply)
    human = [x for x in b.lines[: upto + 1] if x.get("role") == "user" and x.get("counts_turn")]
    return {
        **key,
        "reply": reply,
        **{k: parts[k] for k in COMPONENTS},
        **b3_effort.total(evs, reply),
        "human_turns": len(human),
        **agent_cost(groups, reply),
    }


def _line_of(b: b3_effort.Branch, reply: int) -> int:
    n = 0
    for i, x in enumerate(b.lines):
        if x.get("role") == "agent":
            n += 1
            if n == reply:
                return i
    return len(b.lines) - 1


def trajectory_rows(out_root: Path, tasks_dir: Path) -> pd.DataFrame:
    """One row per (unit, branch, point): graded snapshots plus the final grade. `one_shot` marks
    the main-branch point that is the unit's one-shot tree (b3.one_shot_rows: the last point at
    or before the first smoke test or feedback; the final grade when there was none)."""
    rows, limits = [], {}
    for res_f in sorted(out_root.glob("runs/*/*/*/r*/result.json")):
        d = res_f.parent
        res = b3._json(res_f) or {}
        cohort, task, arm = d.parts[-4], d.parts[-3], d.parts[-2]
        intent = b3._intent_items(tasks_dir, task)
        if intent is None:
            continue
        n_reg = b3._regression_count(tasks_dir, task)
        snaps = {}
        for g_f in sorted((d / "snapshots").glob("*/grade.json")):
            doc = b3._json(g_f)
            if doc and isinstance(doc.get("grade"), dict):
                snaps.setdefault(doc["meta"]["branch"], []).append(doc)
        names = ["main", "k10"] if (d / "k10" / "turns.jsonl").exists() else ["main"]
        for name in names:
            b = b3_effort.branch(d, name)
            if name == "main":
                limits[(cohort, task, arm, d.name)] = b3.one_shot_limit(b.lines)
            evs = b3_effort.events(b, tasks_dir)
            groups = branch_transcripts(b)
            key = {"cohort": cohort, "task": task, "arm": arm, "rep": d.name, "branch": name}
            have_final = False
            for doc in sorted(snaps.get(name, []), key=lambda x: x["meta"]["reply"]):
                m = doc["meta"]
                reused = str(doc.get("source", "")).startswith("result.json")
                have_final |= reused
                meta = {"source": doc.get("source"), "first_code": bool(m.get("first_code")),
                        "is_final": reused, "next_kind": m.get("next_kind"), "sha": doc.get("sha")}  # fmt: skip
                rows.append(_point_row({**key, **meta}, b, doc["grade"], intent, n_reg, evs,
                                       groups, int(m["reply"])))  # fmt: skip
            tag = "k5" if name == "main" else "k10"
            g = ((res.get("grade") or {}).get(tag)) if not have_final else None
            if isinstance(g, dict):
                meta = {"source": f"result.json:{tag}", "first_code": False, "is_final": True,
                        "next_kind": None, "sha": None}  # fmt: skip
                rows.append(_point_row({**key, **meta}, b, g, intent, n_reg, evs, groups,
                                       _n_replies(b)))  # fmt: skip
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values(["cohort", "task", "arm", "rep", "branch", "reply"]).reset_index(
            drop=True
        )
        df["one_shot"] = False
        for key, g in df[df.branch == "main"].groupby(["cohort", "task", "arm", "rep"]):
            limit, seen = limits.get(key, (0, True))
            pick = g[g.reply <= limit] if seen else g
            if not pick.empty:
                df.loc[pick.index[-1], "one_shot"] = True
    return df


def _first(df: pd.DataFrame, mask) -> pd.Series | None:
    sub = df[mask]
    return None if sub.empty else sub.iloc[0]


def summary(traj: pd.DataFrame, a: str = "vibe", ref: str = "spec") -> pd.DataFrame:
    """Per (cohort, task, rep): one-shot `a` (the `one_shot` point), `a` final, `ref` final (main branch), and the
    first point of `a` that reaches `ref`'s final composite: its feedback rounds, estimated
    minutes and agent cost."""
    if traj.empty:
        return pd.DataFrame()
    main = traj[traj.branch == "main"]
    out = []
    for (cohort, task, rep), g in main.groupby(["cohort", "task", "rep"]):
        va = g[g.arm == a].sort_values("reply")
        rf = _first(g, (g.arm == ref) & g.is_final)
        if va.empty:
            continue
        one = _first(va, va.one_shot)
        fin = _first(va, va.is_final)
        target = rf["composite"] if rf is not None else np.nan
        reach = (
            _first(va, va.composite >= target - 1e-9)
            if rf is not None and np.isfinite(target)
            else None
        )
        out.append(
            {
                "cohort": cohort,
                "task": task,
                "rep": rep,
                f"{a}_one_shot": one["composite"] if one is not None else np.nan,
                f"{a}_final": fin["composite"] if fin is not None else np.nan,
                f"{ref}_final": target,
                f"{a}_points": len(va),
                "reaches_ref": reach is not None,
                "rounds_to_ref": reach["feedback_rounds"] if reach is not None else np.nan,
                "minutes_low_to_ref": reach["minutes_low"] if reach is not None else np.nan,
                "minutes_high_to_ref": reach["minutes_high"] if reach is not None else np.nan,
                "cost_to_ref": reach["agent_cost_usd"] if reach is not None else np.nan,
                f"{ref}_minutes_low": rf["minutes_low"] if rf is not None else np.nan,
                f"{ref}_minutes_high": rf["minutes_high"] if rf is not None else np.nan,
                f"{ref}_cost": rf["agent_cost_usd"] if rf is not None else np.nan,
            }
        )
    return pd.DataFrame(out)


PARTS = ("typing", "reading", "app_wait", "testing", "issues")
OWNER_PARTS = (*PARTS, "thinking", "retests")
EFFORT_COLS = (
    "typed_words",
    "reading_words",
    "read_doc_words",
    "read_short_msg_words",
    "read_long_msg_words",
    "smoke_rounds",
    "smoke_steps",
    "ui_actions",
    "pages",
    "api_calls",
    "api_reads",
    "logins",
    "setup_steps",
    "issues",
    "feedback_rounds",
    "context_switches",
    "app_wait_s",
    "app_wait_cold_s",
    "uv_lock_rounds",
    "npm_lock_rounds",
    "retests",
    "agent_wait_s",
    "agent_wait_brief_s",
    "agent_wait_other_s",
    "agent_wait_min",
    "agent_wait_all_min",
    "app_wait_birth",
    "app_wait_fallback",
    "app_wait_none",
    "smoke_session_s",
    "minutes_low",
    "minutes_high",
    *(
        f"{k}_{b}"
        for k in (
            "active_min",
            "minutes_cached",
            "app_wait_cached_min",
            "active_owner_min",
            "minutes_owner",
        )
        for b in ("low", "high")
    ),
    *(f"owner_{k}_min_{b}" for k in OWNER_PARTS for b in ("low", "high")),
    *(f"{k}_min_{b}" for k in PARTS for b in ("low", "high")),
    *(f"reading_min_{v}_{b}" for v in b3_effort.READING for b in ("low", "high")),
    *(f"minutes_{v}_{b}" for v in b3_effort.READING for b in ("low", "high")),
    *b3_effort.FREE_FIELDS,
)


def effort_summary(
    units: pd.DataFrame, branch: str = "main", cols: tuple = EFFORT_COLS
) -> pd.DataFrame:
    """Mean per cohort x arm of one branch's whole-run effort (ước lượng)."""
    if units.empty:
        return units
    m = units[units.branch == branch]
    if m.empty:
        return pd.DataFrame()
    agg = m.groupby(["cohort", "arm"])[list(cols)].mean()
    agg.insert(0, "n_units", m.groupby(["cohort", "arm"]).size())
    return agg.reset_index()


def _clean(x):
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not math.isfinite(float(x)) else float(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def build(out_root: Path, tasks_dir: Path, effort_only: bool = False) -> dict:
    units = pd.DataFrame(b3_effort.unit_effort(out_root, tasks_dir))
    rep = {
        "label": LABEL,
        "constants": b3_effort.CONSTANTS,
        "owner_label": b3_effort.OWNER_LABEL,
        "constants_owner": b3_effort.CONSTANTS_OWNER,
        "restart_bench": b3_effort.RESTART,
        "effort_units": units.to_dict("records"),
        "effort_by_cohort_arm": [_with_mid(r) for r in effort_summary(units).to_dict("records")],
        "free_time_by_cohort_arm_k10": [
            _with_mid(r)
            for r in effort_summary(units, "k10", b3_effort.FREE_FIELDS).to_dict("records")
        ],
        "sensitivity": b3_effort.sensitivity(units.to_dict("records")) if not units.empty else [],
        "sensitivity_owner": (
            b3_effort.sensitivity(units.to_dict("records"), scenario="owner")
            if not units.empty
            else []
        ),
    }
    if not effort_only:
        traj = trajectory_rows(out_root, tasks_dir)
        rep["trajectory"] = traj.to_dict("records")
        rep["summary"] = summary(traj).to_dict("records")
    return _clean(rep)


def _with_mid(r: dict) -> dict:
    """Owner 2026-12-03: every low/high pair also gets its midpoint (`<k>_mid`), the headline number;
    the range stays beside it."""
    out = dict(r)
    for k, lo in r.items():
        if k.endswith("_low") and k[:-4] + "_high" in r:
            hi = r[k[:-4] + "_high"]
            out[k[:-4] + "_mid"] = (lo + hi) / 2 if lo is not None and hi is not None else None
    return out


def _mid_range(r: dict, k: str) -> str:
    """'mid (low-high)' for a low/high pair, the owner's reporting format."""
    lo, hi = r[f"{k}_low"], r[f"{k}_high"]
    mid = (lo + hi) / 2 if lo is not None and hi is not None else float("nan")
    return f"{_f(mid, 0)} ({_f(lo, 0)}-{_f(hi, 0)})"


def _f(v, nd: int = 1) -> str:
    return "-" if v is None else f"{v:.{nd}f}" if isinstance(v, float) else str(v)


def text(rep: dict) -> str:
    out = [
        LABEL,
        "",
        "Human effort by cohort x arm (main branch, mean per unit; minutes low-high):",
    ]
    out.append(f"{'cohort':14} {'arm':8} {'n':>2} {'typed':>6} {'read':>6} {'docs':>5} "
               f"{'smokes':>6} {'actions':>7} {'pages':>5} {'fb':>4} {'min low-high':>14}")  # fmt: skip
    for r in rep["effort_by_cohort_arm"]:
        out.append(
            f"{r['cohort']:14} {r['arm']:8} {r['n_units']:2} {_f(r['typed_words'], 0):>6} "
            f"{_f(r['reading_words'], 0):>6} {_f(r['read_doc_words'], 0):>5} "
            f"{_f(r['smoke_rounds']):>6} {_f(r['ui_actions'] + r['api_calls'], 0):>7} "
            f"{_f(r['pages'], 0):>5} {_f(r['feedback_rounds']):>4} "
            f"{_f(r['minutes_low'], 0):>6}-{_f(r['minutes_high'], 0)}"
        )
    out += ["", ("Minutes per component by cohort x arm (main branch, mean per unit; low-high; "
                 "reading default = skim docs/long, careful short):")]  # fmt: skip
    out.append(f"{'cohort':14} {'arm':8} " + " ".join(f"{k.replace('_', ' '):>11}" for k in PARTS)
               + f" {'total':>11} {'skim_all':>11} {'careful_all':>11} {'ctx sw':>6}")  # fmt: skip
    for r in rep["effort_by_cohort_arm"]:

        def rng(k: str, r=r) -> str:
            return _mid_range(r, k)

        out.append(
            f"{r['cohort']:14} {r['arm']:8} "
            + " ".join(f"{rng(f'{k}_min'):>11}" for k in PARTS)
            + f" {rng('minutes'):>11} {rng('minutes_skim_all'):>11} "
            f"{rng('minutes_careful_all'):>11} {_f(r['context_switches']):>6}"
        )
    out += ["", ("Per cohort x arm (main branch, mean per unit, minutes low-high): active = typing "
                 "+ reading + testing + issues; app wait cached (smoke trace, full Docker stack) / cold "
                 "(measured restart + install); agent wait = chờ agent after feedback/answers "
                 "(all incl. brief); ctx sw = context switches.")]  # fmt: skip
    out.append(f"  owner = {rep.get('owner_label', b3_effort.OWNER_LABEL)}")
    out.append(f"{'cohort':14} {'arm':8} {'active std':>11} {'active owner':>12} "
               f"{'app wait cached/cold':>21} {'agent wait (all)':>17} {'ctx sw':>6} "
               f"{'total std':>11} {'total owner':>11}")  # fmt: skip
    for r in rep["effort_by_cohort_arm"]:

        def rng2(k: str, r=r) -> str:
            return _mid_range(r, k)

        aw = f"{_f(r['app_wait_cached_min_low'])}/{_f(r['app_wait_min_low'])}"
        ag = f"{_f(r['agent_wait_min'])} ({_f(r['agent_wait_all_min'])})"
        out.append(
            f"{r['cohort']:14} {r['arm']:8} {rng2('active_min'):>11} "
            f"{rng2('active_owner_min'):>12} {aw:>21} {ag:>17} {_f(r['context_switches']):>6} "
            f"{rng2('minutes'):>11} {rng2('minutes_owner'):>11}"
        )
    out += _free_text(rep["effort_by_cohort_arm"], "main")
    out += _free_text(rep.get("free_time_by_cohort_arm_k10", []), "k10")
    for title, key in (("standard", "sensitivity"), ("owner scenario", "sensitivity_owner")):
        out += _sens_text(rep.get(key, []), title)
    if "summary" in rep:
        out += ["", "One-shot vibe vs vibe final vs spec final (composite 0-100, main branch):"]
        for r in rep["summary"]:
            out.append(
                f"{r['cohort']:14} {r['task']:26} one-shot {_f(r['vibe_one_shot'])} "
                f"final {_f(r['vibe_final'])} spec {_f(r['spec_final'])} "
                f"rounds to spec {_f(r['rounds_to_ref'], 0) if r['reaches_ref'] else 'never'}"
            )
    return "\n".join(out)


def _free_text(rows: list[dict], branch: str) -> list[str]:
    """Free time and engagement table (b3_effort.free_time), mean per unit of one branch."""
    if not rows:
        return []
    ts = b3_effort.FREE_THRESHOLDS_MIN
    out = ["", (f"Free time and engagement by cohort x arm ({branch} branch, mean per unit; waits = "
                "agent wall after each sent user message, auto = after a harness reply; engaged and "
                "span = mid (low-high) of the active-time bounds; 1st half = share of person-like "
                "actions in the first half of the timeline):")]  # fmt: skip
    out.append(f"{'cohort':14} {'arm':8} {'n':>2} {'waits':>5} {'auto':>4} {'longest':>7} "
               + " ".join(f"{'free>=' + str(t):>8} {'short<' + str(t):>8}" for t in ts)
               + " " + " ".join(f"{'engaged t' + str(t):>13}" for t in ts)
               + f" {'span':>13} {'1st half':>8}")  # fmt: skip
    for r in rows:
        out.append(
            f"{r['cohort']:14} {r['arm']:8} {r['n_units']:2} {_f(r['waits_n']):>5} "
            f"{_f(r['waits_auto_n']):>4} {_f(r['wait_longest_min']):>7} "
            + " ".join(f"{_f(r[f'free_min_ge{t}']):>8} {_f(r[f'waits_short_lt{t}']):>8}" for t in ts)
            + " " + " ".join(f"{_mid_range(r, f'engaged_min_t{t}'):>13}" for t in ts)
            + f" {_mid_range(r, 'span_min'):>13} {_f(r.get('attention_first_half_mid'), 2):>8}"
        )  # fmt: skip
    return out


def _sens_text(rows: list[dict], title: str) -> list[str]:
    out = ["", (f"Sensitivity ({title}): vibe - spec mean total minutes (active + cold app wait) "
                "over every low/high constant combination and reading variant (pairs with both "
                "arms):")]  # fmt: skip
    for r in rows:
        out.append(
            f"{r['cohort']:14} pairs {r['n_pairs']:2} combos {r['n_combinations']} "
            f"low {_f(r['diff_low'])} high {_f(r['diff_high'])} "
            f"range [{_f(r['diff_min'])}, {_f(r['diff_max'])}] sign {r['sign']}"
            f"{' (holds)' if r['sign_holds'] else ' (does not hold)'}; same bound for all "
            f"constants: {'holds' if r['sign_holds_uniform'] else 'does not hold'}"
        )
        out.append(
            " " * 15
            + "; ".join(f"{v} [{_f(r[f'range_{v}'][0])}, {_f(r[f'range_{v}'][1])}]"
                        for v in b3_effort.READING if f"range_{v}" in r)
        )  # fmt: skip
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=LABEL)
    ap.add_argument("out_root", type=Path)
    ap.add_argument("tasks_dir", type=Path)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--csv", type=Path, help="trajectory rows (or effort rows with --effort-only)")
    ap.add_argument("--effort-only", action="store_true")
    a = ap.parse_args(argv)
    rep = build(a.out_root, a.tasks_dir, a.effort_only)
    if a.json:
        a.json.write_text(json.dumps(rep, ensure_ascii=False, indent=2))
    if a.csv:
        key = "effort_units" if a.effort_only else "trajectory"
        pd.DataFrame(rep[key]).to_csv(a.csv, index=False)
    print(text(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
