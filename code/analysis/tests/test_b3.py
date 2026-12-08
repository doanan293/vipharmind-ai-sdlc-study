from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from sdlc_analysis import b3


def _rows(task_rates: dict[str, tuple[float, float]], reps: int = 3, seed: int = 1) -> pd.DataFrame:
    """One row per run: task, arm, rep, passed; per-task pass rates for spec and vibe."""
    rng = np.random.default_rng(seed)
    out = []
    for task, (p_spec, p_vibe) in task_rates.items():
        for arm, p in (("spec", p_spec), ("vibe", p_vibe)):
            for rep in range(reps):
                out.append({"task": task, "arm": arm, "rep": rep, "passed": bool(rng.random() < p)})
    return pd.DataFrame(out)


def test_paired_task_diff_averages_reps_within_task():
    rows = pd.DataFrame(
        [
            {"task": "a", "arm": "spec", "rep": 0, "passed": True},
            {"task": "a", "arm": "spec", "rep": 1, "passed": False},
            {"task": "a", "arm": "vibe", "rep": 0, "passed": False},
            {"task": "a", "arm": "vibe", "rep": 1, "passed": False},
            {"task": "b", "arm": "spec", "rep": 0, "passed": True},
            {"task": "b", "arm": "vibe", "rep": 0, "passed": True},
        ]
    )
    d = b3.paired_task_diff(rows, col="passed").set_index("task")["diff"]
    assert d["a"] == pytest.approx(0.5)
    assert d["b"] == pytest.approx(0.0)


def test_paired_task_diff_drops_tasks_missing_an_arm():
    rows = pd.DataFrame(
        [
            {"task": "a", "arm": "spec", "rep": 0, "passed": True},
            {"task": "b", "arm": "spec", "rep": 0, "passed": True},
            {"task": "b", "arm": "vibe", "rep": 0, "passed": False},
        ]
    )
    assert list(b3.paired_task_diff(rows, col="passed")["task"]) == ["b"]


def test_bootstrap_one_sided_bound_below_mean():
    diffs = np.array([0.33, 0.0, 0.67, 0.33, 1.0, 0.0, 0.33, 0.67, -0.33, 0.33])
    r = b3.cluster_bootstrap(diffs, n=2000, seed=7)
    assert r.mean == pytest.approx(diffs.mean())
    assert r.ci95_low < r.lower_one_sided_95 < r.mean < r.ci95_high


def test_bootstrap_is_seeded():
    diffs = np.array([0.1, 0.5, -0.2, 0.3])
    assert b3.cluster_bootstrap(diffs, n=500, seed=3) == b3.cluster_bootstrap(diffs, n=500, seed=3)


def test_mde_shrinks_with_more_tasks():
    pilot = _rows({f"t{i}": (0.6, 0.4) for i in range(6)})
    small = b3.mde(pilot, n_tasks=10, reps=3, sims=200, seed=1)
    large = b3.mde(pilot, n_tasks=40, reps=3, sims=200, seed=1)
    assert 0 < large < small <= 1


def test_floor_ceiling_switch():
    assert b3.floor_ceiling(0.05) == "partial"
    assert b3.floor_ceiling(0.95) == "partial"
    assert b3.floor_ceiling(0.5) == "pass_rate"
    assert b3.floor_ceiling(0.10) == "pass_rate"
    assert b3.floor_ceiling(0.90) == "pass_rate"


def test_run_rows_score_is_share_of_intent_items_and_zero_on_regression(tmp_path):
    import json

    tasks = tmp_path / "tasks" / "t1"
    tasks.mkdir(parents=True)
    item = '[[item]]\nid = "{i}"\naction = "a"\nexpect = "e"\nkind = "allowed"\nvalue = "v"\n'
    item += 'label = "{label}"\nvisibility = "{vis}"\nsurface = "ui"\n'
    (tasks / "checklist.toml").write_text(
        item.format(i="a", label="intent", vis="smoke")
        + item.format(i="b", label="intent", vis="heldout")
        + item.format(i="c", label="impl", vis="smoke")
    )

    def unit(arm, verdicts, regression):
        d = tmp_path / "out" / "runs" / "c" / "t1" / arm / "r0"
        d.mkdir(parents=True)
        items = {k: {"verdict": v} for k, v in verdicts.items()}
        g = {"passed": False, "regression_failing": regression, "judge": {"items": items}}
        (d / "result.json").write_text(
            json.dumps(
                {"unit": {"cohort": "c", "task_id": "t1", "arm": arm, "rep": 0}, "grade": {"k5": g}}
            )
        )

    unit("spec", {"a": "pass", "b": "fail", "c": "pass"}, [])
    unit("vibe", {"a": "pass", "b": "pass", "c": "pass"}, ["test_old"])
    rows = b3.run_rows(tmp_path / "out", tmp_path / "tasks").set_index("arm")
    assert rows.loc["spec", "score"] == pytest.approx(0.5)  # impl item c not counted
    assert rows.loc["spec", "heldout_score"] == 0.0
    assert rows.loc["vibe", "score"] == 0.0  # regression failure
    assert b3.paired_task_diff(rows.reset_index())["diff"].iloc[0] == pytest.approx(0.5)


# --- analyze_b3 on synthetic run directories -------------------------------------------------

import json

ITEM = (
    '[[item]]\nid = "{i}"\naction = "a"\nexpect = "e"\nkind = "allowed"\nvalue = "v"\n'
    'label = "{label}"\nvisibility = "{vis}"\nsurface = "ui"\n'
)
INTENT = [f"i{n}" for n in range(4)]  # i0, i1 smoke; i2, i3 held out


def _task(tasks: Path, name: str, rule_heavy: bool) -> None:
    d = tasks / name
    d.mkdir(parents=True)
    body = "".join(
        ITEM.format(i=i, label="intent", vis="smoke" if n < 2 else "heldout")
        for n, i in enumerate(INTENT)
    )
    (d / "checklist.toml").write_text(body + ITEM.format(i="x", label="impl", vis="smoke"))
    (d / "task.toml").write_text(
        f'id = "{name}"\nsize = "M"\nrule_heavy = {str(rule_heavy).lower()}\n'
    )


def _grade(n_pass: int, regression: bool = False) -> dict:
    items = {i: {"verdict": "pass" if k < n_pass else "fail"} for k, i in enumerate(INTENT)}
    return {
        "regression_failing": ["t::old"] if regression else [],
        "judge": {"items": items, "app_down": False, "arm_guess": None},
        "passed": n_pass == len(INTENT) and not regression,
        # review 3/5 and no gate damage: the composite is 60 x intent share + 10 x regression + 20
        "quality": {
            "static_errors": 0,
            "review_score": 3.0,
            "gates_broken": [],
            "added_by_gate": {f"g{n}": 0 for n in range(8)},
        },
    }


def _unit(
    out: Path,
    task: str,
    arm: str,
    n_pass: int,
    *,
    cohort: str = "claude-sonnet",
    rep: int = 0,
    regression: bool = False,
    leak: bool | None = None,
    k10: int | None = None,
    k10_status: str = "not_forked",
    status: str = "accepted",
    turns_used: int = 2,
    process: dict | None = None,
) -> Path:
    d = out / "runs" / cohort / task / arm / f"r{rep}"
    d.mkdir(parents=True)
    grade = {"k5": _grade(n_pass, regression)}
    if k10 is not None:
        grade["k10"] = _grade(k10)
    run = {
        "main": {"status": status, "turns_used": turns_used, "replies": 3, "reason": None},
        "k10": {"status": k10_status, "turns_used": 0, "replies": 0, "reason": None},
    }
    unit = {"cohort": cohort, "task_id": task, "arm": arm, "rep": rep, "fork_at": 5}
    (d / "result.json").write_text(json.dumps({"unit": unit, "run": run, "grade": grade}))
    if leak is not None:
        (d / "leak.json").write_text(json.dumps({"leak": leak, "hits": [], "web_tool_calls": 0}))
    if process is not None:
        (d / "process.json").write_text(json.dumps(process))
    lines = [
        {"role": "user", "kind": "brief", "text": "Làm giúp tôi.", "counts_turn": False},
        {"role": "agent", "text": "?", "tokens": {"input": 100, "output": 10}},
        {"role": "user", "kind": "answer", "text": "một hai ba", "counts_turn": True},
        {"role": "agent", "text": "xong", "tokens": {"input": 200, "output": 20}},
        {"role": "user", "kind": "ok", "text": "ok", "counts_turn": False, "sent": False},
    ]
    (d / "turns.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    return d


# spec passes 3 of 4 intent items on every task, vibe 1 of 4 on rule-heavy and 2 of 4 elsewhere
SPEC, VIBE_RH, VIBE_OTHER = 3, 1, 2


@pytest.fixture
def study(tmp_path):
    tasks, out = tmp_path / "tasks", tmp_path / "out"
    for n in range(8):
        name = b3.PILOT_TASK if n == 0 else f"t{n}"
        rh = n % 2 == 0
        _task(tasks, name, rh)
        _unit(out, name, "spec", SPEC)
        _unit(out, name, "vibe", VIBE_RH if rh else VIBE_OTHER)
        _unit(out, name, "ablation", 2)
    return out, tasks


def _analyze(out, tasks, **kw):
    r = b3.analyze_b3(out, tasks, n_boot=400, seed=5, **kw)
    json.dumps(r)  # JSON-serialisable
    return r


def test_analyze_empty_out_root_does_not_crash(tmp_path):
    r = _analyze(tmp_path / "out", tmp_path / "tasks")
    assert r["status"].startswith(b3.INSUFFICIENT)
    assert "insufficient" in b3.summary_text(r)


def test_analyze_one_task_missing_arm_reports_insufficient(tmp_path):
    tasks, out = tmp_path / "tasks", tmp_path / "out"
    _task(tasks, "t1", True)
    _unit(out, "t1", "spec", 2)
    (out / "runs/claude-sonnet/t1/vibe/r0").mkdir(parents=True)  # started, never finished
    r = _analyze(out, tasks)
    assert r["primary_prereg"]["status"] == b3.INSUFFICIENT
    assert r["primary_prereg"]["n_tasks"] == 0
    assert all(v["status"] == b3.INSUFFICIENT for v in r["secondary"].values())
    assert r["sensitivity"]["equal_weight"]["status"] == b3.INSUFFICIENT
    assert r["descriptives"]["claude-sonnet/vibe"]["status"] == {"incomplete": 1}
    assert r["power"]["sd_source"] == "assumed"
    b3.summary_text(r)


def test_primary_is_mean_paired_task_difference(study):
    r = _analyze(*study)
    p = r["primary_prereg"]
    expected = np.mean([(SPEC - (VIBE_RH if n % 2 == 0 else VIBE_OTHER)) / 4 for n in range(8)])
    assert p["metric"] == "composite"
    assert p["estimate"] == pytest.approx(60 * expected)
    assert p["n_tasks"] == 8 and p["sided"] == "greater"
    assert p["ci95_low"] <= p["lower_one_sided_95"] <= p["estimate"] <= p["ci95_high"]
    assert p["supports_h1"] is True and p["p"] == 0.0
    assert len(p["per_task"]) == 8
    assert r["power"]["sd_source"] == "data" and r["power"]["n_tasks"] == 8
    assert r["power_planned_n"]["n_tasks"] == b3.PLANNED_N_TASKS


def test_reps_are_averaged_within_task(study):
    out, tasks = study
    _unit(out, "t1", "spec", 1, rep=1)  # t1 spec: (3 + 1) / 2 items -> 0.5
    r = _analyze(out, tasks)
    row = {d["task"]: d for d in r["primary_prereg"]["per_task"]}["t1"]
    assert row["spec"] == pytest.approx(60 * 0.5 + 10 + 10 + 10)
    assert r["primary_prereg"]["n_tasks"] == 8


def test_leak_runs_are_excluded_counted_and_kept_in_sensitivity(study):
    out, tasks = study
    d = out / "runs/claude-sonnet/t1/vibe/r0"
    (d / "leak.json").write_text(json.dumps({"leak": True, "hits": ["x"], "web_tool_calls": 1}))
    r = _analyze(out, tasks)
    assert r["exclusions"]["leak_by_arm"] == {"vibe": 1}
    assert r["primary_prereg"]["n_tasks"] == 7
    assert r["sensitivity"]["keep_leak_runs"]["n_tasks"] == 8
    assert r["descriptives"]["claude-sonnet/vibe"]["leak_excluded"] == 1


def test_regression_zero_rule_and_its_sensitivity(tmp_path):
    tasks, out = tmp_path / "tasks", tmp_path / "out"
    for n in range(3):
        _task(tasks, f"t{n}", True)
        _unit(out, f"t{n}", "spec", 4, regression=True)  # 0 under the rule, 1.0 without it
        _unit(out, f"t{n}", "vibe", 2)
    r = _analyze(out, tasks)
    # composite: spec 60 + 0 + 20 = 80, vibe 30 + 10 + 20 = 60 (no regression.txt: all or nothing)
    assert r["primary_prereg"]["estimate"] == pytest.approx(20.0)
    assert r["secondary"]["14"]["estimate"] == pytest.approx(-0.5)  # old intent score, zero rule
    assert r["sensitivity"]["no_regression_zero"]["estimate"] == pytest.approx(0.5)
    assert r["secondary"]["1'"]["estimate"] == pytest.approx(0.0)  # regression -> not all-pass
    assert r["descriptives"]["claude-sonnet/spec"]["regression_failure_rate"] == 1.0


def test_k10_uses_k5_grade_when_never_forked(tmp_path):
    tasks, out = tmp_path / "tasks", tmp_path / "out"
    for n in range(3):
        _task(tasks, f"t{n}", True)
        _unit(out, f"t{n}", "spec", 2, k10=4, k10_status="accepted")  # forked: K=10 grade 1.0
        _unit(out, f"t{n}", "vibe", 1)  # accepted before turn 5: K=10 = K=5 = 0.25
    r = _analyze(out, tasks)
    assert r["secondary"]["1"]["estimate"] == pytest.approx(0.75)
    assert r["exclusions"]["k10_from_k5_by_arm"] == {"vibe": 3}
    units, _ = b3.unit_rows(out, tasks)
    assert set(units["k10_source"]) == {"graded", "k5"}


def test_forked_run_without_k10_grade_is_missing_not_k5(tmp_path):
    tasks, out = tmp_path / "tasks", tmp_path / "out"
    _task(tasks, "t0", True)
    _unit(out, "t0", "spec", 2, k10_status="budget_spent")
    units, _ = b3.unit_rows(out, tasks)
    assert units.loc[0, "k10_source"] == "missing"
    assert np.isnan(units.loc[0, "score_k10"])


def test_without_pilot_task_drops_it(study):
    r = _analyze(*study)
    assert r["sensitivity"]["without_pilot_task"]["n_tasks"] == 7


def test_ablation_comparisons(study):
    r = _analyze(*study)
    s3, s4 = r["secondary"]["3"], r["secondary"]["4"]
    assert s3["sided"] == "greater" and s3["estimate"] == pytest.approx(0.25)
    assert s4["sided"] == "two"
    assert s4["estimate"] == pytest.approx(np.mean([0.25, 0.0] * 4))


def test_strata_equal_weight_and_interaction(study):
    r = _analyze(*study)
    rh, other = (SPEC - VIBE_RH) / 4, (SPEC - VIBE_OTHER) / 4
    s = r["sensitivity"]
    assert s["equal_weight"]["estimate"] == pytest.approx((rh + other) / 2)
    assert s["interaction_rule_heavy"]["estimate"] == pytest.approx(rh - other)
    # every task in a stratum has the same difference, so resampling cannot move them
    assert s["interaction_rule_heavy"]["ci95_low"] == pytest.approx(rh - other)
    assert r["secondary"]["6"]["estimate"] == pytest.approx(rh)
    assert r["secondary"]["7"]["estimate"] == pytest.approx(other)


def test_holm_family_and_h2_outside_it(study):
    out, tasks = study
    for n in range(1, 4):
        _unit(out, f"t{n}", "spec", 4, cohort="claude-haiku")
        _unit(out, f"t{n}", "vibe", 0, cohort="claude-haiku")
    r = _analyze(out, tasks)
    sec = r["secondary"]
    # pooled all-pass rate is 0 -> (1') is descriptive and leaves the family
    assert r["floor_ceiling"]["all_pass_test"] == "descriptive"
    assert sec["1'"]["in_holm_family"] is False and r["holm_family_size"] == 13
    assert sec["3"]["in_holm_family"] and sec["3"]["p_holm"] >= sec["3"]["p"]
    assert sec["11"]["p_holm"] == 1.0  # no quality in the grade: p = 1 inside the family
    h2 = r["h2"]
    assert h2["in_holm_family"] is False and h2["sided"] == "greater" and h2["n_tasks"] == 3
    sonnet = {n: (SPEC - (VIBE_RH if n % 2 == 0 else VIBE_OTHER)) / 4 for n in range(1, 4)}
    assert h2["estimate"] == pytest.approx(np.mean([1.0 - sonnet[n] for n in range(1, 4)]))
    assert r["other_cohorts"]["claude-haiku"]["estimate"] == pytest.approx(1.0)


def test_holm_adjustment():
    adj = b3.holm({"a": 0.01, "b": 0.04, "c": 0.03, "d": None})
    assert adj == pytest.approx({"a": 0.04, "b": 0.09, "c": 0.09, "d": 1.0})


def test_paired_test_p_values_by_side():
    rows = pd.DataFrame(
        [
            {"task": f"t{i}", "arm": arm, "rep": 0, "score": v}
            for i in range(6)
            for arm, v in (("spec", 0.5 + 0.1 * i), ("vibe", 0.2))
        ]
    )
    assert b3.paired_test(rows, sided="greater", n_boot=300)["p"] == 0.0
    assert b3.paired_test(rows, sided="less", n_boot=300)["p"] == 1.0
    assert b3.paired_test(rows, sided="two", n_boot=300)["p"] == 0.0


def test_mde_score_formula_and_sd_source():
    from scipy.stats import norm

    z = norm.ppf(0.95) + norm.ppf(0.8)
    assumed = b3.mde_score([0.1, 0.2], n_tasks=25)
    assert assumed["sd_source"] == "assumed"
    assert assumed["mde"] == pytest.approx(z * 0.35 / 5)
    d = [0.0, 0.5, -0.25, 0.25, 0.75, 0.0]
    data = b3.mde_score(d)
    assert data["sd_source"] == "data" and data["n_tasks"] == 6
    assert data["mde"] == pytest.approx(z * np.std(d, ddof=1) / np.sqrt(6))
    assert b3.mde_score(d, n_tasks=60)["mde"] < data["mde"]


def test_ratio_diff_cost_per_passing_run():
    rows = pd.DataFrame(
        [
            {"task": "a", "arm": "spec", "cost_usd": 4.0, "all_pass": 1.0},
            {"task": "a", "arm": "vibe", "cost_usd": 1.0, "all_pass": 0.0},
            {"task": "b", "arm": "spec", "cost_usd": 2.0, "all_pass": 1.0},
            {"task": "b", "arm": "vibe", "cost_usd": 3.0, "all_pass": 1.0},
        ]
    )
    r = b3.ratio_diff_test(rows, "cost_usd", "all_pass", n_boot=300)
    assert r["ratio_a"] == pytest.approx(3.0) and r["ratio_b"] == pytest.approx(4.0)
    assert r["estimate"] == pytest.approx(-1.0)
    assert r["n_undefined"] > 0  # resamples drawing only task a give vibe no passing run


def test_descriptives_turns_words_tokens_process_and_status(study):
    out, tasks = study
    proc = {
        "skills": ["superpowers:brainstorming"],
        "skill_calls": 2,
        "spec_written": True,
        "plan_written": False,
        "test_files_changed": 1,
        "files_changed": 5,
    }
    _unit(out, "t1", "spec", 3, rep=1, process=proc, status="budget_spent", turns_used=5)
    err = out / "runs/claude-sonnet/t2/spec/r1"
    err.mkdir()
    (err / "error.json").write_text("{}")
    r = _analyze(out, tasks)
    s = r["descriptives"]["claude-sonnet/spec"]
    assert s["status"] == {"accepted": 8, "budget_spent": 1, "error": 1}
    assert s["n_finished"] == 9 and s["n_graded"] == 9
    assert s["words_typed_mean"] == 3.0  # only the counted answer "một hai ba"
    assert s["tokens_turns_mean"] == 330.0  # old turns.jsonl count
    assert s["tokens_mean"] is None or s["tokens_mean"] != s["tokens_mean"]  # no transcripts here
    assert s["human_turns_mean"] == pytest.approx((8 * 2 + 5) / 9)
    assert s["process"]["n_with_process_json"] == 1
    assert s["process"]["spec_written_rate"] == 1.0 and s["process"]["wrote_tests_rate"] == 1.0
    assert r["descriptives"]["claude-sonnet/vibe"]["process"]["any_skill_rate"] is None
    assert r["exclusions"]["ungraded_by_arm"] == {"spec": 1}


def test_mixed_model_runs_descriptively(study):
    r = _analyze(*study)
    mm = r["robustness_mixed_model"]
    assert mm["status"] == "ok" and mm["log_odds_arm"] > 0 and mm["n_tasks"] == 8


def test_cli_prints_summary_and_writes_json(study, tmp_path, capsys):
    out, tasks = study
    dest = tmp_path / "r.json"
    assert b3.main([str(out), str(tasks), "--n-boot", "200", "--json", str(dest)]) == 0
    assert "PRIMARY" in capsys.readouterr().out
    assert json.loads(dest.read_text())["primary_prereg"]["n_tasks"] == 8


# --- composite 0-100 score (spec §3.6, owner 2026-11-27) --------------------------------------


def test_composite_weights_and_parts():
    full = b3.composite(1.0, 1.0, 5.0, n_gates=8, gates_broken=0, static_errors=0)
    assert full == pytest.approx(100.0)
    zero = b3.composite(0.0, 0.0, 1.0, n_gates=8, gates_broken=8, static_errors=1000)
    assert zero == pytest.approx(0.0)
    # 6/10 intent, all regression, review 3/5, 1 of 8 gates broken, 4 new violations
    s = b3.composite(0.6, 1.0, 3.0, n_gates=8, gates_broken=1, static_errors=4)
    assert s == pytest.approx(36 + 10 + 10 + 5 * 7 / 8 + (5 - 4 * b3.VIOLATION_COST))
    # the weights fixed before the main run (55/15/20/5/5) stay available as composite_prereg
    pre = b3.composite(
        0.6, 1.0, 3.0, n_gates=8, gates_broken=1, static_errors=4, weights=b3.PREREG_WEIGHTS
    )
    assert pre == pytest.approx(33 + 15 + 10 + 5 * 7 / 8 + (5 - 4 * b3.VIOLATION_COST))


def test_composite_is_nan_without_a_review():
    assert np.isnan(b3.composite(1.0, 1.0, np.nan, n_gates=8, gates_broken=0, static_errors=0))


def test_unit_rows_composite_uses_regression_share(tmp_path):
    tasks, out = tmp_path / "tasks", tmp_path / "out"
    _task(tasks, "t1", True)
    (tasks / "t1" / "regression.txt").write_text("t::a\nt::b\nt::c\nt::old\n")
    d = _unit(out, "t1", "spec", 2, regression=True)  # 2/4 intent, 1/4 regression tests failing
    res = json.loads((d / "result.json").read_text())
    res["grade"]["k5"]["quality"] = {
        "static_errors": 0,
        "review_score": 5.0,
        "gates_broken": [],
        "added_by_gate": {f"g{n}": 0 for n in range(8)},
    }
    (d / "result.json").write_text(json.dumps(res))
    units, _ = b3.unit_rows(out, tasks)
    row = units.iloc[0]
    assert row["score"] == 0.0  # old intent score keeps its regression zero rule
    assert row["regression_share"] == pytest.approx(0.75)
    assert row["composite"] == pytest.approx(60 * 0.5 + 10 * 0.75 + 20 + 5 + 5)
    assert row["composite_prereg"] == pytest.approx(55 * 0.5 + 15 * 0.75 + 20 + 5 + 5)


def test_primary_is_the_composite(study):
    out, tasks = study
    for d in out.glob("runs/*/*/*/r*"):
        res = json.loads((d / "result.json").read_text())
        res["grade"]["k5"]["quality"] = {
            "static_errors": 0,
            "review_score": 3.0,
            "gates_broken": [],
            "added_by_gate": {f"g{n}": 0 for n in range(8)},
        }
        (d / "result.json").write_text(json.dumps(res))
    r = _analyze(out, tasks)
    assert r["primary_prereg"]["metric"] == "composite"
    # spec 3/4 vs vibe 1/4 (rule-heavy) or 2/4: 60 * mean(0.5, 0.25) on 8 tasks
    assert r["primary_prereg"]["estimate"] == pytest.approx(60 * (0.5 * 4 + 0.25 * 4) / 8)
    assert "composite_prereg" in r["sensitivity"]
    assert r["secondary"]["14"]["label"].startswith("intent score")
    assert "composite_intent_only" in r["sensitivity"]
    assert "composite_equal_weights" in r["sensitivity"]


def test_sensitivity_without_units_smoke_tested_while_waiting(study, monkeypatch):
    r = _analyze(*study)
    full = r["sensitivity"]["without_waiting_smoke_units"]
    assert full["n_tasks"] == 8 and len(full["excluded_units"]) == 5
    monkeypatch.setattr(b3, "WAITING_SMOKE_UNITS", frozenset({("claude-sonnet", "t1", "vibe", 0)}))
    r = _analyze(*study)
    s = r["sensitivity"]["without_waiting_smoke_units"]
    assert s["n_tasks"] == 7 and s["excluded_units"] == ["claude-sonnet/t1/vibe/0"]
    assert r["primary_prereg"]["n_tasks"] == 8  # the primary itself keeps every unit


def test_k10_grade_listed_in_the_exclusion_file_is_left_out(tmp_path, monkeypatch):
    tasks, out = tmp_path / "tasks", tmp_path / "out"
    _task(tasks, "t0", True)
    _unit(out, "t0", "spec", 2, k10=4, k10_status="accepted")
    _unit(out, "t0", "vibe", 2, k10=4, k10_status="accepted")
    f = tmp_path / "ex.toml"
    f.write_text('[exclude]\n"claude-sonnet/t0/spec/r0" = "forked while an orphan wrote"\n')
    monkeypatch.setattr(b3, "K10_EXCLUSIONS_FILE", f)
    units, _ = b3.unit_rows(out, tasks)
    by_arm = units.set_index("arm")
    assert by_arm.loc["spec", "k10_source"] == "excluded"
    assert np.isnan(by_arm.loc["spec", "score_k10"])
    assert by_arm.loc["vibe", "k10_source"] == "graded" and by_arm.loc["vibe", "score_k10"] == 1.0
    assert not np.isnan(by_arm.loc["spec", "score"])  # the K=5 grade stays


def test_shipped_k10_exclusions_name_the_orphan_branches():
    ex = b3.k10_exclusions()
    assert set(ex) == {
        "claude-sonnet/audit-log/spec/r0",
        "claude-sonnet/colloquial-names/spec/r0",
        "claude-sonnet/contact-change/spec/r0",
    }
    assert all(ex.values())
