"""Statistics for the B3 redo (spec §3.7): paired task-level differences, a cluster bootstrap
with a one-sided bound for H1, the pilot's minimum detectable effect, and the floor/ceiling rule.

A run row has `task`, `arm` ("spec" | "vibe" | ...), `rep`, `passed` and `score` (the
primary metric since 2026-11-27: share of intent items passed, 0 when the regression gate fails). Repetitions are
averaged inside a task before anything else, so tasks, not runs, are the unit of resampling.
"""

import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd

SEED = 20261126
FLOOR, CEILING = 0.10, 0.90


def _verdicts(g: dict) -> dict[str, str]:
    items = (g.get("judge") or {}).get("items") or {}
    return {i: (v["verdict"] if isinstance(v, dict) else v) for i, v in items.items()}


def _scores(g: dict, intent: list[dict]) -> dict:
    """Metrics of one grade (`grade.k5` or `grade.k10`) against the task's intent items.

    score: share of intent items passed, 0 when a regression test failed (primary metric);
    score_noreg: the same share without the regression rule (sensitivity);
    heldout_score: score on the held-out intent items only ("metric sạch", secondary (2));
    all_pass: every intent item passed and no regression test failed (secondary (1'))."""
    verdict = _verdicts(g)
    ok = not g.get("regression_failing")
    passed = [verdict.get(i["id"]) == "pass" for i in intent]
    heldout = [verdict.get(i["id"]) == "pass" for i in intent if i["visibility"] == "heldout"]

    def share(xs: list[bool], gate: bool = True) -> float:
        if not xs or (gate and not ok):
            return 0.0
        return sum(xs) / len(xs)

    return {
        "score": share(passed),
        "score_noreg": share(passed, gate=False),
        "heldout_score": share(heldout),
        "all_pass": bool(intent) and ok and all(passed),
        "regression_fail": not ok,
    }


def _intent_items(tasks_dir: Path, task: str) -> list[dict] | None:
    f = tasks_dir / task / "checklist.toml"
    if not f.exists():
        return None
    return [i for i in tomllib.loads(f.read_text())["item"] if i["label"] == "intent"]


# composite 0-100 score per run (spec §3.6): the primary metric. Weights 60/10/20/5/5 (owner
# 2026-12-04, after seeing interim results by arm; design §14); the weights fixed before the main
# run (owner 2026-11-27) stay reported as `composite_prereg`
W_INTENT, W_REGRESSION, W_REVIEW, W_GATES, W_VIOLATIONS = 60.0, 10.0, 20.0, 5.0, 5.0
PREREG_WEIGHTS = (55.0, 15.0, 20.0, 5.0, 5.0)
VIOLATION_COST = 0.25  # points per quality-gate violation added over the base, at most W_VIOLATIONS
EQUAL_WEIGHTS = (25.0, 25.0, 25.0, 12.5, 12.5)  # sensitivity: the four parts weigh the same
# robustness weighted toward code quality (design addition 2026-12-01, secondary): intent 35,
# regression 15, review 30, gates 10, new violations 10; same component scaling
QUALITY_WEIGHTS = (35.0, 15.0, 30.0, 10.0, 10.0)


def composite(
    intent_share: float,
    regression_share: float,
    review_score: float,
    *,
    n_gates: int,
    gates_broken: int,
    static_errors: float,
    weights: tuple[float, float, float, float, float] | None = None,
) -> float:
    """The run's score out of 100: intent items passed (60), regression tests still passing
    (10), blinded review mean 1-5 rescaled to 0-1 (20), share of quality gates the run did not
    break (5), and 5 minus VIOLATION_COST per violation added over the base (floored at 0).
    NaN when any part is missing (an ungraded or unreviewed run)."""
    wi, wr, wv, wg, wn = weights or (W_INTENT, W_REGRESSION, W_REVIEW, W_GATES, W_VIOLATIONS)
    parts = (intent_share, regression_share, review_score, static_errors)
    if any(x is None or not np.isfinite(float(x)) for x in parts) or n_gates <= 0:
        return float("nan")
    violations = max(0.0, 1.0 - float(static_errors) * VIOLATION_COST / W_VIOLATIONS)
    return (
        wi * intent_share
        + wr * regression_share
        + wv * (float(review_score) - 1.0) / 4.0
        + wg * (1.0 - gates_broken / n_gates)
        + wn * violations
    )


def _regression_count(tasks_dir: Path, task: str) -> int:
    f = tasks_dir / task / "regression.txt"
    if not f.exists():
        return 0
    return sum(
        1 for line in f.read_text().splitlines() if line.strip() and not line.startswith("#")
    )


def _regression_share(failing: list, n_tests: int) -> float:
    if n_tests <= 0:
        return 0.0 if failing else 1.0
    return max(0.0, 1.0 - len(failing) / n_tests)


def grade_parts(g: dict, intent: list[dict], n_regression_tests: int) -> dict:
    """The primary composite (and its sensitivity variants and parts) of one grade, as
    `unit_rows` computes it for the K=5 grade; also used for exploratory snapshot grades
    (sdlc_analysis.b3_trajectory)."""
    sc = _scores(g, intent)
    quality = g.get("quality") or {}
    reg = _regression_share(g.get("regression_failing") or [], n_regression_tests)
    n_gates = len(quality.get("added_by_gate") or {})
    broken = len(quality.get("gates_broken") or [])
    out = {
        **sc,
        "intent_share": sc["score_noreg"],
        "regression_share": reg,
        "review_score": quality.get("review_score", np.nan),
        "static_errors": quality.get("static_errors", np.nan),
        "gates_broken": broken,
        "n_gates": n_gates,
        "composite_intent_only": 100.0 * sc["score_noreg"],
    }
    for name, w in (
        ("composite", None),
        ("composite_prereg", PREREG_WEIGHTS),
        ("composite_equal_weights", EQUAL_WEIGHTS),
        ("composite_quality_weights", QUALITY_WEIGHTS),
    ):
        out[name] = composite(
            sc["score_noreg"],
            reg,
            quality.get("review_score", np.nan),
            n_gates=n_gates,
            gates_broken=broken,
            static_errors=quality.get("static_errors", np.nan),
            weights=w,
        )
    return out


def run_rows(out_root: Path, tasks_dir: Path, k: str = "k5") -> pd.DataFrame:
    """One row per graded run under `out_root`: cohort, task, arm, rep, passed, score,
    heldout_score (score on the held-out intent items only) and leak (the agent opened an answer
    source; such runs are excluded from the analysis and reported, spec §6)."""
    rows = []
    for res in sorted(out_root.glob("runs/*/*/*/r*/result.json")):
        d = json.loads(res.read_text())
        u, g = d["unit"], d["grade"].get(k)
        if g is None:
            continue
        sc = _scores(g, _intent_items(tasks_dir, u["task_id"]) or [])
        rows.append(
            {
                "leak": _leak(res.parent)["leak"],
                "cohort": u["cohort"],
                "task": u["task_id"],
                "arm": u["arm"],
                "rep": u["rep"],
                "passed": bool(g.get("passed")),
                "score": sc["score"],
                "heldout_score": sc["heldout_score"],
            }
        )
    return pd.DataFrame(rows)


def _leak(d: Path) -> dict:
    f = d / "leak.json"
    if not f.exists():
        return {"leak": False, "web_tool_calls": None}
    j = json.loads(f.read_text())
    return {"leak": bool(j.get("leak")), "web_tool_calls": j.get("web_tool_calls")}


def paired_task_diff(
    rows: pd.DataFrame, a: str = "spec", b: str = "vibe", col: str = "score"
) -> pd.DataFrame:
    """Per task: mean `col` of arm `a`, of arm `b`, and `diff` = a - b. Tasks lacking either arm
    are dropped."""
    rates = rows.groupby(["task", "arm"])[col].mean().unstack("arm")
    paired = rates.dropna(subset=[c for c in (a, b) if c in rates.columns])
    if a not in paired.columns or b not in paired.columns:
        return pd.DataFrame(columns=["task", a, b, "diff"])
    out = paired[[a, b]].copy()
    out["diff"] = out[a] - out[b]
    return out.reset_index()[["task", a, b, "diff"]]


@dataclass(frozen=True)
class BootResult:
    mean: float
    lower_one_sided_95: float
    ci95_low: float
    ci95_high: float
    n_tasks: int


def cluster_bootstrap(diffs, n: int = 10_000, seed: int = SEED) -> BootResult:
    """Resample task-level differences with replacement; percentile bounds (no CLT interval,
    Bowyer et al. 2025). H1 is supported when `lower_one_sided_95` > 0."""
    d = np.asarray(diffs, dtype=float)
    rng = np.random.default_rng(seed)
    means = d[rng.integers(0, len(d), size=(n, len(d)))].mean(axis=1)
    return BootResult(
        mean=float(d.mean()),
        lower_one_sided_95=float(np.quantile(means, 0.05)),
        ci95_low=float(np.quantile(means, 0.025)),
        ci95_high=float(np.quantile(means, 0.975)),
        n_tasks=len(d),
    )


def mde(
    pilot_rows: pd.DataFrame,
    n_tasks: int,
    reps: int,
    power: float = 0.8,
    alpha: float = 0.05,
    sims: int = 1000,
    seed: int = SEED,
    col: str = "passed",
    n_items: int = 1,
) -> float:
    """Smallest spec - vibe difference in `col` detected with `power` by the one-sided test.

    Simulation: draw `n_tasks` task baselines from the pilot's per-task vibe rates (pooled over
    arms when vibe is absent), give spec baseline + delta (clipped to [0, 1]), draw `reps`
    Bernoulli runs per arm, and test the mean task difference one-sided at `alpha` (normal
    approximation over tasks, for speed). Returns the smallest delta on a 0.01 grid, or 1.0.
    For the intent score pass `col="score", n_items=9`: a run is then `n_items` Bernoulli items,
    treated as independent, which makes the MDE optimistic (items of one run are correlated).
    """
    rates = pilot_rows.groupby(["task", "arm"])[col].mean().unstack("arm")
    base = (rates["vibe"] if "vibe" in rates else rates.mean(axis=1)).dropna().to_numpy()
    rng = np.random.default_rng(seed)
    z = _z(1 - alpha)
    for delta in np.arange(0.01, 1.0001, 0.01):
        hits = 0
        for _ in range(sims):
            p_b = rng.choice(base, size=n_tasks, replace=True)
            p_a = np.clip(p_b + delta, 0.0, 1.0)
            m = reps * n_items
            ra = rng.binomial(m, p_a) / m
            rb = rng.binomial(m, p_b) / m
            d = ra - rb
            sd = d.std(ddof=1)
            if sd == 0:
                hits += d.mean() > 0
                continue
            hits += d.mean() - z * sd / np.sqrt(n_tasks) > 0
        if hits / sims >= power:
            return float(round(delta, 2))
    return 1.0


def _z(q: float) -> float:
    from scipy.stats import norm

    return float(norm.ppf(q))


def floor_ceiling(pass_rate_pooled: float) -> Literal["pass_rate", "partial"]:
    """Spec §3.7: below 10% or above 90% pooled pass rate (Sonnet K=5, both arms, before
    unblinding) the partial score replaces the pass rate as the primary metric."""
    if pass_rate_pooled < FLOOR or pass_rate_pooled > CEILING:
        return "partial"
    return "pass_rate"


# --- the preregistered analysis (spec §3.6-3.8) ---------------------------------------------

MAIN_COHORT = "claude-sonnet"
H2_COHORT = "claude-haiku"
PILOT_TASK = "admin-user-conversations"  # the pilot task (spec §3.5); a sensitivity drops it
N_BOOT = 10_000
MIN_TASKS = 2  # fewer paired tasks than this: "insufficient data"
MDE_MIN_TASKS = 5  # per-task SD for the MDE comes from data only with at least this many tasks
MDE_ASSUMED_SD = 0.35
PLANNED_N_TASKS = 20  # spec §3.5 (owner 2026-11-27: 25 -> 20)
# Sensitivity (owner 2026-11-29): units whose agent ended a turn waiting on its own background
# work before the harness fix a708cc6, and that were smoke-tested or answered on that message
# but kept as they are. claude-haiku/admin-console/vibe also resumed after the fix; its pre-resume
# part cannot be split off, so the whole unit is left out here.
WAITING_SMOKE_UNITS = frozenset(
    {
        ("claude-haiku", "admin-console", "vibe", 0),
        ("claude-haiku", "citation-detail", "vibe", 0),
        ("claude-sonnet", "conversation-source-scope", "vibe", 0),
        ("claude-sonnet", "invitations", "vibe", 0),
        ("claude-sonnet", "audit-log", "vibe", 0),
    }
)
K10_EXCLUSIONS_FILE = Path(__file__).with_name("b3_k10_exclusions.toml")


def k10_exclusions(path: Path | None = None) -> dict[str, str]:
    """ "<cohort>/<task>/<arm>/r<rep>" -> reason, for K=10 grades left out (orphan writes)."""
    path = K10_EXCLUSIONS_FILE if path is None else path
    return dict(tomllib.loads(path.read_text()).get("exclude", {})) if path.exists() else {}


PRIMARY = "composite"  # spec §3.6: the 0-100 score (owner 2026-11-27)
POWER_RULE = 0.20  # spec §3.7: MDE above 20 points -> the primary test is "underpowered"
ALPHA = 0.05
INSUFFICIENT = "insufficient data"
# cohort -> (agent CLI, model) as in code/harness/cohorts.toml; costs use prices.PRICES and
# are None for a model the frozen price table lacks
COHORTS = {
    "claude-sonnet": ("claude", "claude-sonnet-5-5"),
    "claude-haiku": ("claude", "claude-haiku-5-5"),
    "claude-opus": ("claude", "claude-opus-5-5"),
    "agy-gemini": ("agy", "gemini-4-hydrogen-medium"),
    "codex-luna": ("codex", "gpt-6-luna"),
}
# The declared Holm family (spec §3.7), Sonnet, spec - vibe unless noted. (5), H2, is
# exploratory and outside the family.
HOLM_FAMILY = ("1'", "1", "2", "3", "4", "6", "7", "8", "9", "10", "11", "12", "13", "14")


def _jsonl(f: Path) -> list[dict]:
    if not f.exists():
        return []
    out = []
    for line in f.read_text().splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def _json(f: Path) -> dict | None:
    if not f.exists():
        return None
    try:
        return json.loads(f.read_text())
    except json.JSONDecodeError:
        return None


def _turn_stats(turns: list[dict]) -> dict:
    """Human effort and agent tokens of one branch's turns.jsonl. `words_typed` counts the
    words of user messages that count as a human turn (answers, approvals, feedback); the brief,
    scripted procedural replies, "tự quyết đi" and the unsent final "ok" are free.

    `tokens` (secondary outcome 8, kept as computed when the analysis was frozen) is the sum
    over the main branch's agent turns of input + output of the *last* result line's `usage`
    as the harness logged it in turns.jsonl: input there is uncached input + cache read +
    cache write; output includes thinking. It leaves out subagents (`usage` is main-thread
    only) and the earlier result lines of a turn woken more than once, so it undercounts; the
    `agent_*` columns (`_agent_tokens`) are the full split counts from the transcripts."""
    human = [t for t in turns if t.get("role") == "user" and t.get("counts_turn")]
    tokens = [t["tokens"] for t in turns if t.get("role") == "agent" and t.get("tokens")]
    return {
        "human_turns_logged": len(human),
        "words_typed": sum(len(str(t.get("text", "")).split()) for t in human),
        "tokens": (
            float(sum((x.get("input") or 0) + (x.get("output") or 0) for x in tokens))
            if tokens
            else np.nan
        ),
    }


def _cost_and_wall(d: Path, cohort: str) -> tuple[float, float]:
    """USD of the main branch from its per-turn transcripts (frozen price table) and the summed
    agent wall time. NaN when unknown (no transcripts, or the model is off the price table)."""
    from sdlc_analysis.prices import cost_usd
    from sdlc_analysis.tokens import parse_tokens

    agent, model = COHORTS.get(cohort, ("claude", None))
    cost, wall, any_cost, any_wall = 0.0, 0.0, False, False
    for turn in sorted((d / "logs").glob("turn-*")):
        meta = _json(turn / "meta.json") or {}
        if meta.get("wall_s") is not None:
            wall += float(meta["wall_s"])
            any_wall = True
        t = turn / "transcript.jsonl"
        if model is None or not t.exists():
            continue
        try:
            c = cost_usd(parse_tokens(agent, t.read_text(errors="replace")), model)
        except (KeyError, ValueError):
            c = None
        if c is not None:
            cost += c
            any_cost = True
    return (cost if any_cost else np.nan), (wall if any_wall else np.nan)


AGENT_TOKEN_COLS = ("input", "cache_read", "cache_write", "output", "thinking")
AGENT_TOKEN_COLUMNS = (*(f"agent_{k}" for k in AGENT_TOKEN_COLS), "agent_tokens")


def _agent_tokens(d: Path) -> dict:
    """Main-branch agent tokens by type from the per-turn transcripts (every model, subagents
    included; see sdlc_analysis.b3_usage): `agent_input` (uncached), `agent_cache_read`,
    `agent_cache_write`, `agent_output` (includes thinking), `agent_thinking`, and
    `agent_tokens` = input + cache read + cache write + output. NaN with no transcript."""
    from sdlc_analysis.b3_usage import file_sessions

    acc = dict.fromkeys(AGENT_TOKEN_COLS, 0)
    seen = False
    for t in sorted((d / "logs").glob("turn-*/transcript.jsonl")):
        for s in file_sessions(t):
            seen = True
            for m in s["models"]:
                for k in AGENT_TOKEN_COLS:
                    acc[k] += m[k]
    out = {f"agent_{k}": (float(v) if seen else np.nan) for k, v in acc.items()}
    out["agent_tokens"] = (
        float(sum(acc[k] for k in ("input", "cache_read", "cache_write", "output")))
        if seen
        else np.nan
    )
    return out


def _task_meta(tasks_dir: Path, task: str) -> dict:
    f = tasks_dir / task / "task.toml"
    if not f.exists():
        return {"rule_heavy": None, "size": None}
    t = tomllib.loads(f.read_text())
    return {"rule_heavy": t.get("rule_heavy"), "size": t.get("size")}


# composite parts unit_rows takes from grade_parts (the others it computes itself)
K5_PART_COLS = (
    "regression_share",
    "intent_share",
    "n_gates",
    "composite",
    "composite_prereg",
    "composite_equal_weights",
    "composite_intent_only",
    "composite_quality_weights",
)
COVERAGE_COLS = (
    "cov_backend",
    "cov_frontend_lines",
    "cov_frontend_statements",
    "cov_pass",
    "diff_cov",
)


def coverage(d: Path, name: str) -> dict:
    """EXPLORATORY coverage by the repo's rule (design addition 2026-12-01) of one graded tree, from
    <unit>/coverage-<name>.json (sdlc_harness.b3.coverage; ~/b3-work/scripts/coverage_trees.py):
    backend % (whole suite), frontend % of lines and of statements, cov_pass (1/0: every side
    meets the 90% rule; NaN when a side could not be measured) and diff_cov (% of the executable
    lines the agent added or changed that the suite ran). NaN and has_coverage False without
    the file."""
    doc = _json(d / f"coverage-{name}.json")
    if not doc:
        return dict.fromkeys(COVERAGE_COLS, np.nan) | {"has_coverage": False}
    b, f = doc.get("backend") or {}, doc.get("frontend") or {}
    diff = ((doc.get("diff") or {}).get("total") or {}).get("percent")
    ok = doc.get("pass")

    def num(x) -> float:
        return np.nan if x is None else float(x)

    return {
        "cov_backend": num(b.get("percent")),
        "cov_frontend_lines": num(f.get("lines_pct")),
        "cov_frontend_statements": num(f.get("statements_pct")),
        "cov_pass": num(ok),
        "diff_cov": num(diff),
        "has_coverage": True,
    }


def unit_rows(out_root: Path, tasks_dir: Path) -> tuple[pd.DataFrame, list[dict]]:
    """One row per run directory `runs/<cohort>/<task>/<arm>/r<rep>/`, graded or not, and the
    item-level rows (intent items of the K=5 grade, regression rule applied) for the mixed model.

    Status: the main branch's status from result.json or run.json; "error" for a run with only
    error.json, "incomplete" otherwise. K=10 metrics (`*_k10`) come from `grade.k10`; a run that
    never forked (k10 "not_forked", or no k10 branch because the main branch ended or died
    before turn 5) takes its K=5 grade as its K=10 result; a run that forked but has no K=10
    grade gets NaN (`k10_source` = "missing"), and so does a K=10 grade listed in
    b3_k10_exclusions.toml (`k10_source` = "excluded")."""
    k10_out = k10_exclusions()
    rows, items = [], []
    for d in sorted(p for p in out_root.glob("runs/*/*/*/r*") if p.is_dir()):
        cohort, task, arm = d.parts[-4], d.parts[-3], d.parts[-2]
        res = _json(d / "result.json")
        run = (res or {}).get("run") or _json(d / "run.json")
        unit = (res or {}).get("unit") or {}
        rep = unit.get("rep", int(d.name[1:]) if d.name[1:].isdigit() else d.name)
        main = (run or {}).get("main") or {}
        k10run = (run or {}).get("k10")
        if run:
            status = main.get("status", "unknown")
        else:
            status = "error" if (d / "error.json").exists() else "incomplete"
        intent = _intent_items(tasks_dir, task)
        turns = _turn_stats(_jsonl(d / "turns.jsonl"))
        cost, wall = _cost_and_wall(d, cohort)
        proc = _json(d / "process.json")
        # RQ3 from the K=5 grade: repo quality gates vs base, and the blinded code review
        quality = (((res or {}).get("grade") or {}).get("k5") or {}).get("quality") or {}
        row = {
            "cohort": cohort,
            "task": task,
            "arm": arm,
            "rep": rep,
            "dir": str(d),
            "status": status,
            "k10_status": (k10run or {}).get("status"),
            "graded": bool(res and (res.get("grade") or {}).get("k5")),
            "turns_used": main.get("turns_used", turns["human_turns_logged"] if run else np.nan),
            **turns,
            **_agent_tokens(d),
            "cost_usd": cost,
            "wall_s": wall,
            **_leak(d),
            **_task_meta(tasks_dir, task),
            "has_process": proc is not None,
            "skill_calls": (proc or {}).get("skill_calls", np.nan),
            "any_skill": bool((proc or {}).get("skills")) if proc else np.nan,
            "spec_written": (proc or {}).get("spec_written", np.nan),
            "plan_written": (proc or {}).get("plan_written", np.nan),
            "wrote_tests": (
                float((proc or {}).get("test_files_changed", 0) > 0) if proc else np.nan
            ),
            # (11) violations of the repo's quality gates added over the base; (12) the blinded
            # code review score, mean of six 1-5 dimensions (replaces the maintainability index)
            "static_errors": quality.get("static_errors", np.nan),
            "review_score": quality.get("review_score", np.nan),
            "gates_broken": len(quality.get("gates_broken", [])) if quality else np.nan,
            "arm_guess": None,
            "app_down": np.nan,
            **coverage(d, "k5"),
        }
        metrics = ("score", "score_noreg", "heldout_score", "all_pass", "regression_fail")
        grade = (res or {}).get("grade") or {}
        k5 = grade.get("k5")
        for m in metrics:
            row[m] = row[m + "_k10"] = np.nan
        for m in K5_PART_COLS:
            row[m] = np.nan
        row["k10_source"] = None
        row["verdicts"] = None
        if k5 is not None and intent is not None:
            row["verdicts"] = _verdicts(k5)
            sc5 = _scores(k5, intent)
            row.update({m: float(sc5[m]) for m in metrics})
            judge = k5.get("judge") if isinstance(k5.get("judge"), dict) else {}
            row["arm_guess"] = judge.get("arm_guess")
            row["app_down"] = float(bool(judge.get("app_down")))
            if f"{cohort}/{task}/{arm}/r{rep}" in k10_out:  # also once a resumed run has no k10
                sc10, row["k10_source"] = None, "excluded"
            elif grade.get("k10") is not None:
                sc10, row["k10_source"] = _scores(grade["k10"], intent), "graded"
            elif k10run is None or k10run.get("status") == "not_forked":
                sc10, row["k10_source"] = sc5, "k5"
            else:
                sc10, row["k10_source"] = None, "missing"
            if sc10 is not None:
                row.update({m + "_k10": float(sc10[m]) for m in metrics})
            parts = grade_parts(k5, intent, _regression_count(tasks_dir, task))
            for m in K5_PART_COLS:
                row[m] = parts[m]
            # design §13 (2026-12-04): the grade before the agent-worker regrade, for its check
            old_k5 = (res.get("grade_before_regrade") or {}).get("k5")
            row["composite_before_worker_fix"] = (
                grade_parts(old_k5, intent, _regression_count(tasks_dir, task))["composite"]
                if WORKER_FIX in str(res.get("regraded_reason", "")) and isinstance(old_k5, dict)
                else parts["composite"]
            )
            verdict = _verdicts(k5)
            ok = not k5.get("regression_failing")
            for i in intent:
                items.append(
                    {
                        "cohort": cohort,
                        "task": task,
                        "arm": arm,
                        "rep": rep,
                        "leak": row["leak"],
                        "item": i["id"],
                        "y": float(ok and verdict.get(i["id"]) == "pass"),
                    }
                )
        rows.append(row)
    return pd.DataFrame(rows), items


# --- the post-prereg primary: spec finished vs vibe one-shot (design §14) ----------------------

ONE_SHOT_ARMS = ("vibe", "ablation")
NO_SMOKE_SOURCE = "result.json:k5 (no smoke or feedback)"
# columns of a one-shot row that replace the K=5 values of a vibe/ablation unit
ONE_SHOT_COLS = (
    "score",
    "score_noreg",
    "heldout_score",
    "all_pass",
    "regression_fail",
    "review_score",
    "static_errors",
    "gates_broken",
    *K5_PART_COLS,
    *COVERAGE_COLS,
    "has_coverage",
)


def one_shot_limit(lines: list[dict]) -> tuple[int, bool]:
    """(agent replies before the first smoke test or feedback message of the branch, whether
    there was one). The one-shot tree is the code as it stood after that many replies: questions
    asked before coding count, the smoke test and the feedback do not (design §14)."""
    n = 0
    for x in lines:
        if x.get("role") == "smoke" or (x.get("role") == "user" and x.get("kind") == "feedback"):
            return n, True
        if x.get("role") == "agent":
            n += 1
    return n, False


def _snapshot_docs(d: Path, branch: str = "main") -> list[tuple[int, str, dict]]:
    """(reply, point dir name, grade.json) of a branch's graded snapshot points, by reply."""
    out = []
    for f in sorted((d / "snapshots").glob("*/grade.json")):
        doc = _json(f)
        meta = (doc or {}).get("meta") or {}
        if doc and isinstance(doc.get("grade"), dict) and meta.get("branch", "main") == branch:
            out.append((int(meta["reply"]), f.parent.name, doc))
    return sorted(out, key=lambda x: x[0])


def _rep(d: Path, res: dict | None):
    unit = (res or {}).get("unit") or {}
    return unit.get("rep", int(d.name[1:]) if d.name[1:].isdigit() else d.name)


def one_shot_rows(
    out_root: Path, tasks_dir: Path, arms: tuple[str, ...] = ONE_SHOT_ARMS
) -> pd.DataFrame:
    """One row per K=5-graded unit of `arms`: the grade of its one-shot tree (design §14), the
    code just before the main branch's first smoke test or feedback, scored by grade_parts as the
    K=5 grade is, and that tree's coverage file.

    The one-shot grade is the snapshot point (snapshots/<point>/grade.json, written by
    ~/b3-work/scripts/grade_snapshots.py) with the highest reply at or before
    `one_shot_limit` (a snapshot point is a reply whose code differs from the previous point,
    sdlc_harness.b3.snapshots, so the latest point at or before the limit is the code at the
    limit). A unit never smoke-tested nor given feedback has its K=5 tree as its one-shot tree
    (`NO_SMOKE_SOURCE`). Otherwise, with no such point, the unit is `missing` (the reason is
    given; nothing is dropped silently)."""
    rows = []
    for res_f in sorted(out_root.glob("runs/*/*/*/r*/result.json")):
        d = res_f.parent
        cohort, task, arm = d.parts[-4], d.parts[-3], d.parts[-2]
        if arm not in arms:
            continue
        res = _json(res_f) or {}
        k5 = (res.get("grade") or {}).get("k5")
        intent = _intent_items(tasks_dir, task)
        if not isinstance(k5, dict) or intent is None:
            continue
        lines = _jsonl(d / "turns.jsonl")
        limit, seen = one_shot_limit(lines)
        row = {"cohort": cohort, "task": task, "arm": arm, "rep": _rep(d, res),
               "first_smoke_after_reply": limit if seen else None, "one_shot_reply": None,
               "one_shot_point": None, "one_shot_source": None, "missing": None,
               "verdicts": None}  # fmt: skip
        grade = None
        before = [x for x in _snapshot_docs(d) if x[0] <= limit]
        if not lines or limit == 0:
            row["missing"] = "no agent reply in turns.jsonl"
        elif before:
            reply, name, doc = before[-1]
            grade, src = doc["grade"], str(doc.get("source", ""))
            if src.startswith("result.json:"):  # a reused grade: the current one (re-checked)
                grade = (res.get("grade") or {}).get(src.split(":", 1)[1]) or grade
            row |= {
                "one_shot_reply": reply,
                "one_shot_point": "k5" if src.startswith("result.json") else name,
                "one_shot_source": f"snapshot:{src or 'graded'}",
            }
        elif not seen:
            grade = k5
            row |= {"one_shot_reply": limit, "one_shot_point": "k5",
                    "one_shot_source": NO_SMOKE_SOURCE}  # fmt: skip
        else:
            row["missing"] = (
                f"no snapshot grade at or before reply {limit} (run grade_snapshots.py)"
            )
        if grade is not None:
            parts = grade_parts(grade, intent, _regression_count(tasks_dir, task))
            row |= {k: float(parts[k]) for k in ONE_SHOT_COLS if k in parts}
            row["verdicts"] = _verdicts(grade)
            row |= coverage(d, row["one_shot_point"])
            if not np.isfinite(float(parts["composite"])):
                row["missing"] = (
                    f"one-shot grade {row['one_shot_point']} has no composite (incomplete)"
                )
        rows.append(row)
    cols = ["cohort", "task", "arm", "rep", "first_smoke_after_reply", "one_shot_reply",
            "one_shot_point", "one_shot_source", "missing", "verdicts", *ONE_SHOT_COLS]  # fmt: skip
    return pd.DataFrame(rows).reindex(columns=cols)


def post_prereg_rows(units: pd.DataFrame, one_shot: pd.DataFrame) -> pd.DataFrame:
    """`units` with every ONE_SHOT_ARMS unit's metrics replaced by its one-shot grade (NaN and
    `missing` set when it has none); spec units keep their K=5 grade."""
    key = ["cohort", "task", "arm", "rep"]
    keep = units[~units["arm"].isin(ONE_SHOT_ARMS)]
    swap = units[units["arm"].isin(ONE_SHOT_ARMS)].drop(
        columns=[*ONE_SHOT_COLS, *(["verdicts"] if "verdicts" in units else [])]
    )
    extra = ["one_shot_point", "one_shot_source", "one_shot_reply", "missing", "verdicts"]
    swap = swap.merge(one_shot[key + extra + list(ONE_SHOT_COLS)], on=key, how="left")
    swap["missing"] = swap["missing"].where(
        swap["missing"].notna() | swap["one_shot_source"].notna(), "no one-shot row (ungraded?)"
    )
    if "composite_before_worker_fix" in swap:  # the worker fix regraded K=5 grades only
        swap["composite_before_worker_fix"] = swap["composite"]
    return pd.concat([keep, swap], ignore_index=True)


COMPONENTS = (
    "intent_share",
    "regression_share",
    "review_score",
    "gates_broken",
    "static_errors",
    "composite",
    "composite_prereg",
    "composite_quality_weights",
    "cov_backend",
    "cov_frontend_lines",
    "cov_frontend_statements",
    "diff_cov",
)


def component_table(rows: pd.DataFrame) -> list[dict]:
    """Code quality per component (design addition 2026-12-01), mean per cohort x arm: intent
    share, regression share, review score (1-5), gates broken (count), new violations, the
    composite and its quality-weighted variant, and coverage by the repo's rule (backend %,
    frontend lines % and statements %, share of trees meeting the rule, diff coverage %) over
    the `n_cov` trees that have a coverage file."""
    out = []
    for (cohort, arm), g in rows.groupby(["cohort", "arm"]):
        rec = {"cohort": cohort, "arm": arm, "n": len(g)}
        rec |= {c: _num(pd.to_numeric(g[c], errors="coerce").mean()) for c in COMPONENTS}
        rec["cov_pass_rate"] = _num(pd.to_numeric(g["cov_pass"], errors="coerce").mean())
        rec["n_cov"] = int(g["has_coverage"].fillna(False).astype(bool).sum())
        out.append(rec)
    return out


# --- bootstrap tests --------------------------------------------------------------------------


def _resample_idx(rng, n: int, B: int, strata: np.ndarray | None) -> np.ndarray:
    """Task indices of B resamples; with `strata`, tasks are resampled inside each stratum so
    every resample keeps each stratum's size."""
    if strata is None:
        return rng.integers(0, n, size=(B, n))
    parts = []
    for s in pd.unique(strata):
        where = np.flatnonzero(strata == s)
        parts.append(where[rng.integers(0, len(where), size=(B, len(where)))])
    return np.concatenate(parts, axis=1)


def _summary(point: float, stats: np.ndarray, sided: str, n_tasks: int, B: int) -> dict:
    """Percentile summary of bootstrap `stats` around `point`.

    sided: "two" (H: effect != 0), "greater" (H: effect > 0) or "less". p-values invert the
    percentile interval: one-sided p = share of resamples at or beyond 0 on the null side;
    two-sided p = 2 x the smaller tail share (capped at 1). Resamples where the statistic is
    undefined (NaN) are left out and counted."""
    ok = stats[np.isfinite(stats)]
    out = {
        "estimate": _num(point),
        "n_tasks": int(n_tasks),
        "sided": sided,
        "B": B,
        "n_undefined": int(len(stats) - len(ok)),
    }
    if not len(ok) or not np.isfinite(point):
        return out | {"status": "not estimable", "p": None}
    lo, hi = np.quantile(ok, [0.025, 0.975])
    le0, ge0 = float(np.mean(ok <= 0)), float(np.mean(ok >= 0))
    p = {"two": min(1.0, 2 * min(le0, ge0)), "greater": le0, "less": ge0}[sided]
    out |= {
        "status": "ok",
        "ci95_low": float(lo),
        "ci95_high": float(hi),
        "lower_one_sided_95": float(np.quantile(ok, 0.05)),
        "upper_one_sided_95": float(np.quantile(ok, 0.95)),
        "p": p,
    }
    return out


def _num(x) -> float | None:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if np.isfinite(x) else None


def _insufficient(n: int, **extra) -> dict:
    return {"status": INSUFFICIENT, "n_tasks": int(n), "p": None} | extra


def paired_test(
    rows: pd.DataFrame,
    a: str = "spec",
    b: str = "vibe",
    col: str = "score",
    *,
    sided: str = "two",
    n_boot: int = N_BOOT,
    seed: int = SEED,
) -> dict:
    """Mean over tasks of (mean `col` of arm a - of arm b), reps averaged inside a task, with a
    task-level percentile bootstrap (see `_summary` for `sided` and p). Fewer than MIN_TASKS
    paired tasks: "insufficient data" (the point estimate is still given)."""
    sub = rows.dropna(subset=[col])
    pt = paired_task_diff(sub, a, b, col)
    n = len(pt)
    if n < MIN_TASKS:
        est = _num(pt["diff"].mean()) if n else None
        return _insufficient(n, estimate=est, sided=sided)
    d = pt["diff"].to_numpy(float)
    rng = np.random.default_rng(seed)
    stats = d[_resample_idx(rng, n, n_boot, None)].mean(axis=1)
    out = _summary(d.mean(), stats, sided, n, n_boot)
    out["mean_a"], out["mean_b"] = float(pt[a].mean()), float(pt[b].mean())
    return out


SIGN_FLIP_MAX_TASKS = 26  # 2^26 patterns: the exact test stays cheap below this


def _sign_sums(x: np.ndarray) -> np.ndarray:
    """Sum of x under every sign pattern (2^len(x) values)."""
    bits = (np.arange(2 ** len(x))[:, None] >> np.arange(len(x))) & 1
    return (1 - 2 * bits) @ x


def sign_flip_exact(diffs) -> dict:
    """Exact paired sign-flip permutation test of the mean task difference, one-sided (H: > 0):
    p = share of the 2^n sign patterns whose sum is at least the observed sum (the observed
    pattern included). Meet in the middle: the sums of the two halves are combined by sorting."""
    d = np.asarray(diffs, dtype=float)
    n = len(d)
    if n < MIN_TASKS:
        return _insufficient(n, estimate=_num(d.mean()) if n else None, sided="greater")
    if n > SIGN_FLIP_MAX_TASKS:
        raise ValueError(f"exact sign-flip over {n} tasks is too large")
    left, right = _sign_sums(d[: n // 2]), np.sort(_sign_sums(d[n // 2 :]))
    obs, tol = d.sum(), 1e-9 * max(1.0, float(np.abs(d).sum()))
    count = int((len(right) - np.searchsorted(right, obs - left - tol, side="left")).sum())
    return {
        "estimate": float(d.mean()),
        "n_tasks": n,
        "sided": "greater",
        "status": "ok",
        "method": "exact paired sign-flip permutation",
        "n_patterns": 2**n,
        "p": count / 2**n,
    }


def _brief(t: dict) -> dict:
    return {k: t.get(k) for k in ("estimate", "lower_one_sided_95", "n_tasks", "p", "status")}


def leave_one_out(rows: pd.DataFrame, col: str = PRIMARY, a="spec", b="vibe", **kw) -> dict:
    """The paired test with each task dropped once (smallest one-sided lower bound and its task),
    and with the two tasks of largest positive difference dropped together."""
    pt = paired_task_diff(rows.dropna(subset=[col]), a, b, col)
    by_task = {
        str(t): _brief(paired_test(rows[rows["task"] != t], a, b, col, **kw)) for t in pt["task"]
    }
    lowers = {t: r["lower_one_sided_95"] for t, r in by_task.items()
              if r.get("lower_one_sided_95") is not None}  # fmt: skip
    min_task = min(lowers, key=lambda t: lowers[t]) if lowers else None
    top = pt[pt["diff"] > 0].sort_values("diff", ascending=False).head(2)
    top_tasks = [str(t) for t in top["task"]]
    return {
        "min_task": min_task,
        "min_lower": lowers.get(min_task) if min_task else None,
        "min_estimate": by_task[min_task]["estimate"] if min_task else None,
        "by_task": by_task,
        "top_two": paired_test(rows[~rows["task"].isin(top_tasks)], a, b, col, **kw)
        | {"tasks": top_tasks},
    }


def ratio_diff_test(
    rows: pd.DataFrame,
    num: str,
    den: str,
    a: str = "spec",
    b: str = "vibe",
    *,
    n_boot: int = N_BOOT,
    seed: int = SEED,
) -> dict:
    """sum(num)/sum(den) of arm a minus that of arm b over the tasks both arms ran (e.g. USD
    per passing run = total cost / number of passing runs), two-sided task bootstrap. A
    resample where an arm has no passing run is undefined and left out."""
    sub = rows.dropna(subset=[num, den])
    g = sub.groupby(["task", "arm"])[[num, den]].sum().unstack("arm")
    if g.empty or a not in g[num].columns or b not in g[num].columns:
        return _insufficient(0)
    g = g.dropna()
    n = len(g)
    if n < MIN_TASKS:
        return _insufficient(n)
    x = np.stack([g[(num, a)], g[(den, a)], g[(num, b)], g[(den, b)]], axis=1).astype(float)

    def stat(s):
        t = s.sum(axis=-2)
        with np.errstate(divide="ignore", invalid="ignore"):
            ra = np.where(t[..., 1] > 0, t[..., 0] / t[..., 1], np.nan)
            rb = np.where(t[..., 3] > 0, t[..., 2] / t[..., 3], np.nan)
        return ra - rb, ra, rb

    rng = np.random.default_rng(seed)
    point, pa, pb = (float(v[0]) for v in stat(x[None]))
    out = _summary(point, stat(x[_resample_idx(rng, n, n_boot, None)])[0], "two", n, n_boot)
    out["ratio_a"], out["ratio_b"] = _num(pa), _num(pb)
    return out


def interaction_test(
    rows_x: pd.DataFrame,
    rows_y: pd.DataFrame,
    col: str = "score",
    *,
    sided: str = "greater",
    n_boot: int = N_BOOT,
    seed: int = SEED,
) -> dict:
    """(spec - vibe in rows_x) - (spec - vibe in rows_y) over tasks present in both, task-level
    bootstrap (each drawn task keeps both its differences). H2 uses x = Haiku, y = Sonnet,
    one-sided "greater" (the effect is larger for the weaker model)."""
    dx = paired_task_diff(rows_x.dropna(subset=[col]), col=col).set_index("task")["diff"]
    dy = paired_task_diff(rows_y.dropna(subset=[col]), col=col).set_index("task")["diff"]
    both = dx.index.intersection(dy.index)
    n = len(both)
    if n < MIN_TASKS:
        return _insufficient(n, sided=sided)
    d = (dx[both] - dy[both]).to_numpy(float)
    rng = np.random.default_rng(seed)
    out = _summary(d.mean(), d[_resample_idx(rng, n, n_boot, None)].mean(1), sided, n, n_boot)
    out["effect_x"], out["effect_y"] = float(dx[both].mean()), float(dy[both].mean())
    return out


def strata_tests(
    rows: pd.DataFrame, col: str = "score", *, n_boot: int = N_BOOT, seed: int = SEED
) -> dict:
    """Equal-weight estimate (mean of the rule-heavy and the non-rule-heavy stratum effects) and
    the arm x rule_heavy interaction (rule-heavy effect - non-rule-heavy effect), both
    two-sided, tasks resampled inside their stratum so each resample keeps both strata."""
    pt = paired_task_diff(rows.dropna(subset=[col]), col=col)
    rh = rows.drop_duplicates("task").set_index("task")["rule_heavy"]
    pt = pt.assign(rule_heavy=pt["task"].map(rh)).dropna(subset=["rule_heavy"])
    strata = pt["rule_heavy"].astype(bool).to_numpy()
    n_rh, n_other = int(strata.sum()), int((~strata).sum())
    counts = {"n_rule_heavy": n_rh, "n_other": n_other}
    if n_rh < MIN_TASKS or n_other < MIN_TASKS:
        return {
            "equal_weight": _insufficient(len(pt), **counts),
            "interaction_rule_heavy": _insufficient(len(pt), **counts),
        }
    d = pt["diff"].to_numpy(float)
    rng = np.random.default_rng(seed)
    idx = _resample_idx(rng, len(d), n_boot, strata)
    # stratified resampling keeps the columns' strata fixed: first stratum block, then second
    order = np.concatenate([np.flatnonzero(strata == s) for s in pd.unique(strata)])
    lab = strata[order]
    samp = d[idx]
    m_rh, m_ot = samp[:, lab].mean(1), samp[:, ~lab].mean(1)
    p_rh, p_ot = d[strata].mean(), d[~strata].mean()
    n = len(d)
    return {
        "equal_weight": _summary((p_rh + p_ot) / 2, (m_rh + m_ot) / 2, "two", n, n_boot) | counts,
        "interaction_rule_heavy": _summary(p_rh - p_ot, m_rh - m_ot, "two", n, n_boot) | counts,
    }


def holm(pvals: dict[str, float | None]) -> dict[str, float]:
    """Holm step-down adjusted p-values. A family member without a p-value (no data) enters as
    p = 1: it still counts toward the family size, as declared before the data."""
    keys = list(pvals)
    p = np.array([1.0 if pvals[k] is None else float(pvals[k]) for k in keys])
    m = len(p)
    order = np.argsort(p, kind="stable")
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p[i]))
        adj[i] = running
    return {k: float(a) for k, a in zip(keys, adj, strict=True)}


def mde_score(
    diffs=None,
    n_tasks: int | None = None,
    *,
    assumed_sd: float = MDE_ASSUMED_SD,
    alpha: float = ALPHA,
    power: float = 0.8,
) -> dict:
    """MDE of the primary test from the SD of per-task paired differences:
    (z_{1-alpha} + z_power) * SD / sqrt(N), one-sided. SD comes from `diffs` when there are at
    least MDE_MIN_TASKS of them, else `assumed_sd`. Unlike `mde(..., n_items=9)` it does not
    treat a run's items as independent, so it is not optimistic about within-run correlation."""
    d = np.asarray([] if diffs is None else diffs, float)
    n = int(n_tasks if n_tasks is not None else len(d))
    from_data = len(d) >= MDE_MIN_TASKS
    sd = float(d.std(ddof=1)) if from_data else float(assumed_sd)
    value = (_z(1 - alpha) + _z(power)) * sd / np.sqrt(n) if n > 0 else None
    return {
        "mde": _num(value),
        "sd": sd,
        "sd_source": "data" if from_data else "assumed",
        "n_tasks": n,
        "alpha_one_sided": alpha,
        "power": power,
    }


# --- descriptives and the mixed model -------------------------------------------------------


def descriptives(units: pd.DataFrame) -> dict:
    """Per cohort/arm: run status counts (all run directories; "error" = error.json only,
    "incomplete" = no run summary yet), and over finished runs: leak exclusions, human turns, words typed, regression
    failure rate, app-down rate, tokens, USD, wall time, process fidelity (runs with a
    process.json), and how often the blind judge guessed the arm right."""
    out = {}
    for (cohort, arm), every in units.groupby(["cohort", "arm"]):
        g = every[~every["status"].isin(["error", "incomplete"])]  # means: finished runs only
        graded = g[g["graded"]]
        proc = g[g["has_process"]]
        guesses = graded["arm_guess"].dropna()
        out[f"{cohort}/{arm}"] = {
            "n_runs": len(every),
            "n_finished": len(g),
            "n_graded": len(graded),
            "status": {str(k): int(v) for k, v in every["status"].value_counts().items()},
            "k10_status": {str(k): int(v) for k, v in g["k10_status"].value_counts().items()},
            "leak_excluded": int(graded["leak"].sum()),
            "web_tool_calls": _num(g["web_tool_calls"].sum(min_count=1)),
            "human_turns_mean": _num(g["turns_used"].mean()),
            "words_typed_mean": _num(g["words_typed"].mean()),
            "words_typed_total": int(g["words_typed"].sum()),
            "regression_failure_rate": _num(graded["regression_fail"].mean()),
            "app_down_rate": _num(graded["app_down"].mean()),
            "score_mean": _num(graded["score"].mean()),
            "all_pass_rate": _num(graded["all_pass"].mean()),
            "tokens_mean": _num(g["agent_tokens"].mean()),  # full transcript count (outcome 8)
            "tokens_turns_mean": _num(g["tokens"].mean()),  # old turns.jsonl count, for comparison
            **{f"{c}_mean": _num(g[c].mean()) for c in AGENT_TOKEN_COLUMNS},
            "cost_usd_mean": _num(g["cost_usd"].mean()),
            "wall_s_mean": _num(g["wall_s"].mean()),
            "process": {
                "n_with_process_json": len(proc),
                "any_skill_rate": _num(proc["any_skill"].astype(float).mean()),
                "skill_calls_mean": _num(proc["skill_calls"].mean()),
                "spec_written_rate": _num(proc["spec_written"].astype(float).mean()),
                "plan_written_rate": _num(proc["plan_written"].astype(float).mean()),
                "wrote_tests_rate": _num(proc["wrote_tests"].mean()),
            },
            "judge_arm_guess": {
                "n_guessed": len(guesses),
                "correct_rate": _num((guesses == arm).mean()) if len(guesses) else None,
            },
        }
    return out


def mixed_item_model(items: pd.DataFrame, a: str = "spec", b: str = "vibe") -> dict:
    """Descriptive robustness check (spec §3.7): item passed ~ arm + (1 | task), variational
    Bayes mixed logistic model (statsmodels); the arm coefficient is the log
    odds of arm `a` against `b`. Descriptive only with one repetition per cell."""
    df = items[items["arm"].isin([a, b])]
    if df["task"].nunique() < MIN_TASKS or df["y"].nunique() < 2 or df["arm"].nunique() < 2:
        return {"status": INSUFFICIENT, "n_items": len(df), "n_tasks": int(df["task"].nunique())}
    import warnings

    from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM

    FE_PRIOR_SD = 10.0  # weak prior on fixed effects, close to glmer's maximum likelihood
    VC_PRIOR_SD = 1.0  # statsmodels default prior SD of each log random-effect SD

    df = df.assign(is_a=(df["arm"] == a).astype(float))
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = BinomialBayesMixedGLM.from_formula(
                "y ~ is_a", {"task": "0 + C(task)"}, df, vcp_p=VC_PRIOR_SD, fe_p=FE_PRIOR_SD
            )
            res = model.fit_vb()
    except Exception as e:  # noqa: BLE001 - reported, not fatal
        return {"status": f"fit failed: {e!r}"}
    names = list(model.exog_names)
    j = names.index("is_a")
    return {
        "status": "ok",
        "log_odds_arm": float(res.fe_mean[j]),
        "posterior_sd": float(res.fe_sd[j]),
        "task_sd": float(np.exp(res.vcp_mean[0])),
        "n_items": len(df),
        "n_tasks": int(df["task"].nunique()),
    }


# --- the entry point --------------------------------------------------------------------------


def analyze_b3(
    out_root: Path,
    tasks_dir: Path,
    *,
    cohort: str = MAIN_COHORT,
    seed: int = SEED,
    n_boot: int = N_BOOT,
    mde_assumed_sd: float = MDE_ASSUMED_SD,
) -> dict:
    """Every B3 number, JSON-serialisable, in the order of design §14: `primary_post_prereg`
    (spec finished K=5 - vibe one-shot, `_post_prereg`; missing one-shot grades listed), then
    `primary_prereg` (the preregistered K=5 test below), the rest, and `code_quality` (components
    per cohort x arm, coverage, and the QUALITY_WEIGHTS robustness test; addition 2026-12-01).
    The preregistered numbers (spec §3.6-3.8):

    Analysis set: graded runs of `cohort` without a leak (leak runs are excluded and counted by
    arm). Reps are averaged inside a task; tasks are the resampling unit.

    - primary_prereg: composite, K=5, spec - vibe; H1 is supported when the one-sided lower 95%
      bound > 0 (one-sided, "greater"); the two-sided 95% CI is reported too. Labelled
      "underpowered, descriptive" when the MDE exceeds 20 points.
    - secondary (Holm family, two-sided unless noted): (1') all-pass rate K=5 (left out of the
      family and reported descriptively when the pooled pass rate is below 10% or above 90%);
      (1) score K=10; (2) held-out-only score; (3) spec - ablation, one-sided "greater";
      (4) ablation - vibe; (6) rule-heavy stratum; (7) other stratum; (8) tokens per run;
      (9) USD per passing run; (10) human turns used; (11) static analysis errors;
      (12) blinded code review score; (13) share of runs that wrote tests.
    - h2 (secondary (5), exploratory, NOT in the Holm family): (spec - vibe in claude-haiku) -
      (spec - vibe in `cohort`), one-sided "greater".
    - sensitivity (two-sided CI, one-sided bound as for the primary): without the regression
      zero rule; without the pilot task; keeping leak runs; without runs whose session died;
      without WAITING_SMOKE_UNITS (primary metric; the task's pair drops out);
      equal-weight strata estimate and arm x rule_heavy interaction.
    - other_cohorts: spec - vibe score within each remaining cohort, descriptive.
    """
    out_root, tasks_dir = Path(out_root), Path(tasks_dir)
    units, items = unit_rows(out_root, tasks_dir)
    items = pd.DataFrame(items, columns=["cohort", "task", "arm", "rep", "leak", "item", "y"])
    kw = {"n_boot": n_boot, "seed": seed}
    result: dict = {
        "meta": {
            "out_root": str(out_root),
            "tasks_dir": str(tasks_dir),
            "cohort": cohort,
            "seed": seed,
            "n_boot": n_boot,
            "n_run_dirs": len(units),
            "cohorts_seen": sorted(units["cohort"].unique()) if len(units) else [],
        }
    }
    if units.empty:
        result["status"] = INSUFFICIENT + ": no run directories"
        return _clean(result)
    graded = units[units["graded"]]
    clean = graded[~graded["leak"].astype(bool)]
    main = clean[clean["cohort"] == cohort]
    main_with_leaks = graded[graded["cohort"] == cohort]
    result["exclusions"] = {
        "leak_by_arm": _by_arm(graded[graded["leak"].astype(bool)]),
        "ungraded_by_arm": _by_arm(units[~units["graded"]]),
        "k10_missing_by_arm": _by_arm(main[main["k10_source"] == "missing"]),
        "k10_from_k5_by_arm": _by_arm(main[main["k10_source"] == "k5"]),
        "k10_excluded_by_arm": _by_arm(main[main["k10_source"] == "excluded"]),
        "k10_excluded": k10_exclusions(),
    }
    result["n"] = {
        "graded_runs_by_arm": _by_arm(main),
        "tasks": sorted(main["task"].unique()),
    }

    # floor/ceiling of the pooled all-pass rate (Sonnet K=5, spec + vibe)
    pooled = main[main["arm"].isin(["spec", "vibe"])]["all_pass"]
    pooled_rate = _num(pooled.mean())
    pass_rule = floor_ceiling(pooled_rate) if pooled_rate is not None else None
    result["floor_ceiling"] = {
        "pooled_all_pass_rate": pooled_rate,
        "all_pass_test": (
            None if pass_rule is None else "descriptive" if pass_rule == "partial" else "tested"
        ),
    }

    # primary
    primary = paired_test(main, col=PRIMARY, sided="greater", **kw)
    primary["metric"] = PRIMARY
    pt = paired_task_diff(main.dropna(subset=[PRIMARY]), col=PRIMARY)
    # the power rule is on the 0-1 scale (20 points of 100)
    power = mde_score(pt["diff"] / 100.0, n_tasks=len(pt), assumed_sd=mde_assumed_sd)
    if primary["status"] == "ok":
        primary["supports_h1"] = primary["lower_one_sided_95"] > 0
        primary["label"] = (
            "underpowered, descriptive"
            if power["mde"] is None or power["mde"] > POWER_RULE
            else "confirmatory"
        )
    primary["per_task"] = pt.to_dict("records")
    primary["label_order"] = "preregistered (prereg-v2) primary; reported second (design §14)"
    result["primary_prereg"] = primary
    result["power"] = power
    result["power_planned_n"] = mde_score(
        pt["diff"] / 100.0, n_tasks=PLANNED_N_TASKS, assumed_sd=mde_assumed_sd
    )

    # secondary family
    ab = main[main["arm"].isin(["spec", "vibe"])]
    sec = {
        "1'": paired_test(main, col="all_pass", **kw),
        "1": paired_test(ab, col="score_k10", **kw),
        "2": paired_test(main, col="heldout_score", **kw),
        "3": paired_test(main, "spec", "ablation", "score", sided="greater", **kw),
        "4": paired_test(main, "ablation", "vibe", "score", **kw),
        "6": paired_test(main[main["rule_heavy"].eq(True)], col="score", **kw),
        "7": paired_test(main[main["rule_heavy"].eq(False)], col="score", **kw),
        # full transcript count, as the design defines it ("lượng token thật", deviation 2026-11-28);
        # the old turns.jsonl count missed subagents and earlier result lines
        "8": paired_test(main, col="agent_tokens", **kw),
        "9": ratio_diff_test(main, "cost_usd", "all_pass", **kw),
        "10": paired_test(main, col="turns_used", **kw),
        "11": paired_test(main, col="static_errors", **kw),
        "12": paired_test(main, col="review_score", **kw),
        "13": paired_test(main, col="wrote_tests", **kw),
        "14": paired_test(main, col="score", **kw),
    }
    labels = {
        "1'": "all-pass rate, K=5",
        "1": "intent score, K=10",
        "2": "held-out-only intent score",
        "3": "spec - ablation intent score (one-sided)",
        "4": "ablation - vibe intent score",
        "6": "intent score, rule-heavy tasks",
        "7": "intent score, non-rule-heavy tasks",
        "8": "agent tokens per run",
        "9": "USD per passing run",
        "10": "human turns used",
        "11": "quality-gate violations added over the base (ruff, pyrefly, lint-imports, oxlint, tsc...)",
        "12": "blinded code review score (1-5, six dimensions)",
        "13": "share of runs that wrote tests (process.json)",
        "14": "intent score (share of intent items, 0 on a regression failure; primary until 2026-11-27)",
    }
    family = [k for k in HOLM_FAMILY if not (k == "1'" and pass_rule == "partial")]
    adj = holm({k: sec[k].get("p") for k in family})
    for k, v in sec.items():
        v["label"] = labels[k]
        v["in_holm_family"] = k in adj
        v["p_holm"] = adj.get(k)
        v["significant_holm"] = adj[k] < ALPHA if k in adj and v.get("p") is not None else None
    result["secondary"] = sec
    result["holm_family_size"] = len(family)

    # H2 (5): exploratory, outside the Holm family
    result["h2"] = interaction_test(clean[clean["cohort"] == H2_COHORT], main, **kw) | {
        "label": f"(spec - vibe in {H2_COHORT}) - (spec - vibe in {cohort}), one-sided",
        "in_holm_family": False,
    }

    # sensitivity
    sens = {
        "composite_prereg": paired_test(main, col="composite_prereg", sided="greater", **kw),
        "composite_intent_only": paired_test(
            main, col="composite_intent_only", sided="greater", **kw
        ),
        "composite_equal_weights": paired_test(
            main, col="composite_equal_weights", sided="greater", **kw
        ),
        "no_regression_zero": paired_test(main, col="score_noreg", sided="greater", **kw),
        "without_pilot_task": paired_test(
            main[main["task"] != PILOT_TASK], col="score", sided="greater", **kw
        ),
        "keep_leak_runs": paired_test(main_with_leaks, col="score", sided="greater", **kw),
        "without_dead_runs": paired_test(
            main[main["status"] != "dead"], col="score", sided="greater", **kw
        ),
        "without_waiting_smoke_units": paired_test(
            main[~main.apply(_is_waiting_smoke_unit, axis=1)] if len(main) else main,
            col=PRIMARY,
            sided="greater",
            **kw,
        )
        | {"excluded_units": sorted("/".join(map(str, u)) for u in WAITING_SMOKE_UNITS)},
        **strata_tests(ab, **kw),
    }
    result["sensitivity"] = sens

    result["robustness_mixed_model"] = mixed_item_model(
        items[(items["cohort"] == cohort) & ~items["leak"].astype(bool)]
    )
    result["other_cohorts"] = {
        c: paired_test(clean[clean["cohort"] == c], col="score", **kw) | {"descriptive": True}
        for c in sorted(clean["cohort"].unique())
        if c != cohort
    }
    result["descriptives"] = descriptives(units)

    # post-prereg primary (design §14) and code quality per component (addition 2026-12-01)
    one_shot = one_shot_rows(out_root, tasks_dir)
    pp_units = post_prereg_rows(units, one_shot)
    result["primary_post_prereg"] = _post_prereg(pp_units, cohort, mde_assumed_sd, kw, tasks_dir)
    result["code_quality"] = _code_quality(units, pp_units, result, cohort, kw)
    first = ("meta", "primary_post_prereg", "primary_prereg")
    result = {k: result[k] for k in first} | {k: v for k, v in result.items() if k not in first}
    return _clean(result)


POST_PREREG_LABEL = (
    "PRIMARY (post-prereg, design §14): spec finished (K=5) - vibe one-shot (the code just before"
    " the first smoke test or feedback), composite 0-100, one-sided; decided by the owner on"
    " 2026-11-30 after interim results by arm (about 20 and 60 units) had been seen"
)


def _analysis_set(rows: pd.DataFrame, cohort: str | None = None, leaks: bool = False):
    g = rows[rows["graded"]]
    g = g if leaks else g[~g["leak"].astype(bool)]
    return g if cohort is None else g[g["cohort"] == cohort]


def _usable(rows: pd.DataFrame) -> pd.DataFrame:
    """Rows with a one-shot grade (spec rows always)."""
    return rows[rows["missing"].isna()] if "missing" in rows else rows


def _post_prereg(
    pp: pd.DataFrame, cohort: str, mde_sd: float, kw: dict, tasks_dir: Path | None = None
) -> dict:
    clean = _analysis_set(pp)
    main = _usable(clean[clean["cohort"] == cohort])
    out = paired_test(main, col=PRIMARY, sided="greater", **kw)
    out |= {"metric": PRIMARY, "label": POST_PREREG_LABEL, "cohort": cohort}
    pt = paired_task_diff(main.dropna(subset=[PRIMARY]), col=PRIMARY)
    power = mde_score(pt["diff"] / 100.0, n_tasks=len(pt), assumed_sd=mde_sd)
    if out["status"] == "ok":
        out["supports_h1"] = out["lower_one_sided_95"] > 0
        out["power_label"] = (
            "underpowered, descriptive"
            if power["mde"] is None or power["mde"] > POWER_RULE
            else "powered (MDE <= 20 points)"
        )
    out["power"] = power
    out["per_task"] = pt.to_dict("records")
    miss = clean[clean["arm"].isin(ONE_SHOT_ARMS) & clean["missing"].notna()]
    out["missing_one_shot"] = {
        f"{r.cohort}/{r.task}/{r.arm}/r{r.rep}": r.missing for r in miss.itertuples()
    }
    m_main = miss[miss["cohort"] == cohort]
    out["n_missing_one_shot_by_arm"] = _by_arm(m_main)
    shot = clean[(clean["cohort"] == cohort) & clean["arm"].isin(ONE_SHOT_ARMS)]
    out["one_shot_source_by_arm"] = {
        str(a): {
            str(k): int(v) for k, v in g["one_shot_source"].fillna("missing").value_counts().items()
        }
        for a, g in shot.groupby("arm")
    }
    # informational: the one-shot point is an earlier reply than the last one before the smoke
    # test (the replies in between left the code as it was, or were not snapshot points)
    lim = pd.to_numeric(shot.get("first_smoke_after_reply"), errors="coerce")
    out["one_shot_point_before_limit"] = int(
        (pd.to_numeric(shot.get("one_shot_reply"), errors="coerce") < lim).sum()
    )
    out["spec_vs_ablation_one_shot"] = paired_test(
        main, "spec", "ablation", PRIMARY, sided="greater", **kw
    ) | {"label": "spec finished - ablation one-shot, one-sided"}
    haiku = _usable(clean[clean["cohort"] == H2_COHORT])
    out["haiku"] = paired_test(haiku, col=PRIMARY, sided="greater", **kw) | {
        "label": f"spec finished - vibe one-shot in {H2_COHORT}"
    }
    out["haiku"]["per_task"] = paired_task_diff(
        haiku.dropna(subset=[PRIMARY]), col=PRIMARY
    ).to_dict("records")
    out["h2"] = interaction_test(haiku, main, col=PRIMARY, **kw) | {
        "label": f"(spec - vibe one-shot in {H2_COHORT}) - (same in {cohort}), one-sided",
        "in_holm_family": False,
    }
    g = {"sided": "greater", **kw}
    out["sensitivity"] = _sensitivity(main, _usable(_analysis_set(pp, cohort, leaks=True)), g)
    out["haiku_sensitivity"] = _sensitivity(
        haiku, _usable(_analysis_set(pp, H2_COHORT, leaks=True)), g
    )
    if tasks_dir is not None:
        out["item_kinds"] = item_kinds(_usable(clean), tasks_dir)
    return out


ITEM_KINDS = ("denied", "allowed", "text_present", "persists")  # other kinds pool as "other"
VISIBILITIES = ("smoke", "heldout")


def _rate(passed: int, n: int) -> dict:
    return {"n": n, "passed": passed, "rate": passed / n if n else None}


def item_kinds(rows: pd.DataFrame, tasks_dir: Path) -> dict:
    """Exploratory (design §13, 2026-12-05): checklist items passed on the main-comparison trees
    (spec K=5, vibe and ablation one-shot; the rows given), pooled over items, by cohort x arm,
    by checklist `kind` (ITEM_KINDS, the rest as "other") and by `visibility`. A pass is the
    grader's verdict, as in the intent share (no regression rule)."""
    out: dict = {}
    for (cohort, arm), g in rows.groupby(["cohort", "arm"]):
        kind = {k: [0, 0] for k in (*ITEM_KINDS, "other")}
        vis = {v: [0, 0] for v in VISIBILITIES}
        n_units = 0
        for r in g.itertuples():
            items = _intent_items(tasks_dir, r.task)
            if not isinstance(r.verdicts, dict) or items is None:
                continue
            n_units += 1
            for i in items:
                ok = int(r.verdicts.get(i["id"]) == "pass")
                k = i.get("kind") if i.get("kind") in ITEM_KINDS else "other"
                kind[k][0] += ok
                kind[k][1] += 1
                if i.get("visibility") in vis:
                    vis[i["visibility"]][0] += ok
                    vis[i["visibility"]][1] += 1
        out.setdefault(str(cohort), {})[str(arm)] = {
            "n_units": n_units,
            "kind": {k: _rate(*v) for k, v in kind.items()},
            "visibility": {k: _rate(*v) for k, v in vis.items()},
        }
    return out


def _code_quality(units: pd.DataFrame, pp: pd.DataFrame, result: dict, cohort: str, kw) -> dict:
    """Secondary, design addition 2026-12-01: components per cohort x arm for the prereg (K=5)
    and the post-prereg (one-shot) comparison, and the composite with QUALITY_WEIGHTS."""
    pre = _analysis_set(units)
    post = _usable(_analysis_set(pp))
    rob = {}
    for name, rows, primary in (
        ("prereg", pre, result.get("primary_prereg") or {}),
        ("post_prereg", post, result.get("primary_post_prereg") or {}),
    ):
        t = paired_test(rows[rows["cohort"] == cohort], col="composite_quality_weights",
                        sided="greater", **kw)  # fmt: skip
        if t["status"] == "ok":
            t["supports_h1"] = t["lower_one_sided_95"] > 0
            p = primary.get("supports_h1")
            t["same_conclusion"] = None if p is None else bool(p) == bool(t["supports_h1"])
        rob[name] = t
    no_cov = lambda r: r[(r["cohort"] == cohort) & ~r["has_coverage"].fillna(False).astype(bool)]
    return {
        "label": "secondary, exploratory (design addition 2026-12-01); primary weights unchanged",
        "quality_weights": list(QUALITY_WEIGHTS),
        "components_prereg": component_table(pre),
        "components_post_prereg": component_table(post),
        "robustness_quality_weights": rob,
        "coverage_missing_by_arm": {
            "prereg": _by_arm(no_cov(pre)),
            "post_prereg": _by_arm(no_cov(post)),
        },
    }


WORKER_FIX = "agent-worker"  # regraded_reason of the units regraded by the worker fix (§13)
WORKER_FIX_TASKS = ("publish-and-releases",)  # the task pair of the regraded unit


def _sensitivity(main: pd.DataFrame, with_leaks: pd.DataFrame, g: dict) -> dict:
    """The post-prereg sensitivity block for one cohort (Sonnet and Haiku alike)."""
    return {
        "composite_prereg": paired_test(main, col="composite_prereg", **g),
        "composite_intent_only": paired_test(main, col="composite_intent_only", **g),
        "composite_equal_weights": paired_test(main, col="composite_equal_weights", **g),
        "without_pilot_task": paired_test(main[main["task"] != PILOT_TASK], col=PRIMARY, **g),
        "keep_leak_runs": paired_test(with_leaks, col=PRIMARY, **g),
        "without_dead_runs": paired_test(main[main["status"] != "dead"], col=PRIMARY, **g),
        "without_waiting_smoke_units": paired_test(
            main[~main.apply(_is_waiting_smoke_unit, axis=1)] if len(main) else main,
            col=PRIMARY,
            **g,
        )
        | {"excluded_units": sorted("/".join(map(str, u)) for u in WAITING_SMOKE_UNITS)},
        # design §13 (2026-12-04), the agent-worker fix: the old grade, and without the task pair
        "before_worker_fix": paired_test(
            main.assign(**{PRIMARY: main["composite_before_worker_fix"]})
            if "composite_before_worker_fix" in main and len(main)
            else main,
            col=PRIMARY,
            **g,
        ),
        "without_worker_fix_task": paired_test(
            main[~main["task"].isin(WORKER_FIX_TASKS)], col=PRIMARY, **g
        ),
        # design §13 (2026-12-05), exploratory: leave-one-out, exact sign flip
        "leave_one_out": leave_one_out(main, PRIMARY, **g),
        "sign_flip_exact": {
            name: sign_flip_exact(
                paired_task_diff(main.dropna(subset=[col]), col=col)["diff"].to_numpy(float)
            )
            for name, col in (("composite", PRIMARY), ("intent", "composite_intent_only"))
        },
    }


def _is_waiting_smoke_unit(row: pd.Series) -> bool:
    return (row["cohort"], row["task"], row["arm"], int(row["rep"])) in WAITING_SMOKE_UNITS


def _by_arm(df: pd.DataFrame) -> dict[str, int]:
    return {str(k): int(v) for k, v in df.groupby("arm").size().items()}


def _clean(x):
    """NaN -> None, numpy scalars -> Python, recursively (JSON-serialisable)."""
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [_clean(v) for v in x]
    if isinstance(x, np.bool_ | bool):
        return bool(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, float | np.floating):
        return _num(x)
    return x


# --- CLI --------------------------------------------------------------------------------------


def _fmt_test(r: dict) -> str:
    if r.get("status") != "ok":
        est = r.get("estimate")
        tail = f", point {est:+.3f}" if est is not None else ""
        return f"{r.get('status')} (n_tasks={r.get('n_tasks')}{tail})"
    s = (
        f"{r['estimate']:+.3f}  95% CI [{r['ci95_low']:+.3f}, {r['ci95_high']:+.3f}]"
        f"  p({r['sided']})={r['p']:.4f}  n_tasks={r['n_tasks']}"
    )
    if r.get("sided") == "greater":
        s += f"  lower1s95={r['lower_one_sided_95']:+.3f}"
    if r.get("p_holm") is not None:
        s += f"  p_holm={r['p_holm']:.4f}"
    return s


def summary_text(r: dict) -> str:
    m = r["meta"]
    lines = [
        f"B3 analysis: {m['out_root']}  cohort={m['cohort']}  seed={m['seed']}  B={m['n_boot']}",
        f"run dirs: {m['n_run_dirs']}  cohorts: {', '.join(m['cohorts_seen']) or '-'}",
    ]
    if "primary_prereg" not in r:
        return "\n".join(lines + [r.get("status", INSUFFICIENT)])
    ex, p = r["exclusions"], r["primary_prereg"]
    lines += [
        f"graded runs by arm: {r['n']['graded_runs_by_arm']}  tasks: {len(r['n']['tasks'])}",
        f"excluded (leak) by arm: {ex['leak_by_arm']}  ungraded by arm: {ex['ungraded_by_arm']}",
        "",
        *_post_prereg_text(r["primary_post_prereg"]),
        "",
        "PREREG-V2 PRIMARY  composite K=5 (with feedback), spec - vibe (one-sided, H1: > 0)",
        "  " + _fmt_test(p),
    ]
    if p.get("status") == "ok":
        lines.append(f"  supports H1: {p['supports_h1']}  ({p['label']})")
    pw = r["power"]
    pp = r["power_planned_n"]
    observed = f"{pw['mde']:.3f}" if pw["mde"] is not None else INSUFFICIENT
    lines.append(
        f"  MDE at observed N={pw['n_tasks']}: {observed}; at planned N={pp['n_tasks']}:"
        f" {pp['mde']:.3f} (SD {pp['sd']:.3f} {pp['sd_source']}; >{POWER_RULE:.2f} = underpowered)"
    )
    fc = r["floor_ceiling"]
    lines += [
        f"  pooled all-pass rate {fc['pooled_all_pass_rate']}: (1') {fc['all_pass_test']}",
        "",
        f"SECONDARY (Holm family of {r['holm_family_size']})",
    ]
    for k, v in r["secondary"].items():
        lines.append(f"  ({k}) {v['label']}: {_fmt_test(v)}")
    lines += ["", "H2 (5), exploratory, not in Holm: " + _fmt_test(r["h2"]), "", "SENSITIVITY"]
    for k, v in r["sensitivity"].items():
        lines.append(f"  {k}: {_fmt_test(v)}")
    mm = r["robustness_mixed_model"]
    lines += ["", f"mixed model (descriptive): {mm}"]
    for c, v in r["other_cohorts"].items():
        lines.append(f"other cohort {c} (descriptive): {_fmt_test(v)}")
    lines += ["", "DESCRIPTIVES"]
    for k, v in r["descriptives"].items():
        lines.append(
            f"  {k}: runs={v['n_runs']} finished={v['n_finished']} graded={v['n_graded']} status={v['status']}"
            f" k10={v['k10_status']} leak={v['leak_excluded']}"
            f" turns={v['human_turns_mean']} words={v['words_typed_mean']}"
            f" reg_fail={v['regression_failure_rate']} score={v['score_mean']}"
            f" tokens={v['tokens_mean']} usd={v['cost_usd_mean']}"
            f" process={v['process']} arm_guess={v['judge_arm_guess']}"
        )
    lines += ["", *_code_quality_text(r["code_quality"])]
    return "\n".join(lines)


def _post_prereg_text(pp: dict) -> list[str]:
    out = ["POST-PREREG " + pp["label"], "  " + _fmt_test(pp)]
    if pp.get("status") == "ok":
        out.append(f"  supports H1: {pp['supports_h1']}  ({pp['power_label']})")
    miss = pp["missing_one_shot"]
    out.append(f"  missing one-shot grades: {len(miss)} (by arm, {pp['cohort']}:"
               f" {pp['n_missing_one_shot_by_arm']})")  # fmt: skip
    out += [f"    {k}: {v}" for k, v in miss.items()]
    out.append(f"  one-shot source by arm: {pp['one_shot_source_by_arm']}")
    out.append("  spec - ablation one-shot: " + _fmt_test(pp["spec_vs_ablation_one_shot"]))
    out.append(f"  {pp['haiku']['label']}: " + _fmt_test(pp["haiku"]))
    out.append("  H2 (exploratory): " + _fmt_test(pp["h2"]))
    for name, block in (
        ("", pp["sensitivity"]),
        (f"{H2_COHORT} ", pp.get("haiku_sensitivity", {})),
    ):
        out += _sensitivity_text(name, block)
    return out


def _sensitivity_text(name: str, block: dict) -> list[str]:
    out = []
    for k, v in block.items():
        if k == "leave_one_out":
            top = v["top_two"]
            out.append(f"  {name}sensitivity leave_one_out: min lower {v['min_lower']} without"
                       f" {v['min_task']}; without {top['tasks']}: {_fmt_test(top)}")  # fmt: skip
        elif k == "sign_flip_exact":
            out += [f"  {name}sensitivity sign_flip_exact {m}: estimate {t.get('estimate')}"
                    f" p={t.get('p')} n={t.get('n_tasks')}" for m, t in v.items()]  # fmt: skip
        else:
            out.append(f"  {name}sensitivity {k}: {_fmt_test(v)}")
    return out


def _code_quality_text(cq: dict) -> list[str]:
    def f(v, nd=2):
        return "-" if v is None else f"{v:.{nd}f}"

    head = (f"  {'cohort':14} {'arm':9} {'n':>3} {'intent':>6} {'regr':>5} {'review':>6} "
            f"{'gates':>5} {'viol':>5} {'comp':>5} {'cov_be':>6} {'cov_fl':>6} {'cov_fs':>6} "
            f"{'pass90':>6} {'diff':>5} {'n_cov':>5}")  # fmt: skip
    out = [f"CODE QUALITY per component ({cq['label']})"]
    for name in ("prereg", "post_prereg"):
        out += [f" {name} (K=5 for every arm)" if name == "prereg"
                else f" {name} (spec K=5, vibe/ablation one-shot)", head]  # fmt: skip
        for x in cq[f"components_{name}"]:
            out.append(
                f"  {x['cohort']:14} {x['arm']:9} {x['n']:3} {f(x['intent_share']):>6} "
                f"{f(x['regression_share']):>5} {f(x['review_score']):>6} "
                f"{f(x['gates_broken']):>5} {f(x['static_errors'], 1):>5} "
                f"{f(x['composite'], 1):>5} {f(x['cov_backend'], 1):>6} "
                f"{f(x['cov_frontend_lines'], 1):>6} {f(x['cov_frontend_statements'], 1):>6} "
                f"{f(x['cov_pass_rate']):>6} {f(x['diff_cov'], 1):>5} {x['n_cov']:5}"
            )
    w = "/".join(f"{x:g}" for x in cq["quality_weights"])
    for name, t in cq["robustness_quality_weights"].items():
        tail = f"  same conclusion: {t.get('same_conclusion')}" if t.get("status") == "ok" else ""
        out.append(f" robustness, weights {w}, {name}: {_fmt_test(t)}{tail}")
    out.append(f" trees without a coverage file, by arm: {cq['coverage_missing_by_arm']}")
    return out


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="B3 preregistered analysis (spec §3.6-3.8)")
    ap.add_argument("out_root", type=Path)
    ap.add_argument("tasks_dir", type=Path)
    ap.add_argument("--cohort", default=MAIN_COHORT)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--n-boot", type=int, default=N_BOOT)
    ap.add_argument("--json", type=Path, help="also write every number to this file")
    a = ap.parse_args(argv)
    r = analyze_b3(a.out_root, a.tasks_dir, cohort=a.cohort, seed=a.seed, n_boot=a.n_boot)
    print(summary_text(r))
    if a.json:
        a.json.write_text(json.dumps(r, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
