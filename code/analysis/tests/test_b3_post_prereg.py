"""Post-prereg primary (design §14, owner 2026-11-30): spec finished (K=5) vs vibe one-shot (the
tree just before the first smoke/feedback), code quality per component and the 35/15/30/10/10
robustness check, and coverage by the repo's rule (design additions 2026-12-01), on fake units."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_b3 import _analyze, _grade, _task, _unit

from sdlc_analysis import b3

A = lambda: {"role": "agent", "text": "xong"}
SMOKE = {"role": "smoke", "text": "obs", "counts_turn": False}
U = lambda kind, counts=True: {"role": "user", "kind": kind, "text": "a b", "counts_turn": counts}

# the agent asks once, codes in replies 1 and 2, is smoke-tested, fixes in reply 3
VIBE_LINES = [U("brief", False), A(), U("answer"), A(), SMOKE, U("feedback"), A(), SMOKE,
              U("ok", False)]  # fmt: skip


def _lines(d: Path, lines: list[dict]) -> None:
    (d / "turns.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))


def _snap(d: Path, reply: int, grade: dict | None, *, source="graded", branch="main") -> None:
    name = f"reply-{reply}" if branch == "main" else f"{branch}-reply-{reply}"
    p = d / "snapshots" / name
    p.mkdir(parents=True)
    meta = {"branch": branch, "reply": reply, "first_code": reply == 1, "next_kind": "feedback"}
    (p / "grade.json").write_text(
        json.dumps({"sha": "x", "tips": [], "source": source, "grade": grade, "meta": meta})
    )


def _cov(d: Path, name: str, back: float, lines: float, stmts: float, diff: float | None):
    doc = {
        "name": name,
        "backend": {"status": "ok", "percent": back, "pass": back >= 90},
        "frontend": {
            "status": "ok",
            "lines_pct": lines,
            "statements_pct": stmts,
            "pass": lines >= 90 and stmts >= 90,
        },
        "pass": back >= 90 and lines >= 90 and stmts >= 90,
        "diff": {"total": {"lines": 10, "covered": 5, "percent": diff}},
    }
    (d / f"coverage-{name}.json").write_text(json.dumps(doc))


def test_one_shot_limit_is_the_replies_before_the_first_smoke_or_feedback():
    assert b3.one_shot_limit(VIBE_LINES) == (2, True)
    no_smoke = [U("brief", False), A(), U("feedback"), A()]
    assert b3.one_shot_limit(no_smoke) == (1, True)
    assert b3.one_shot_limit([U("brief", False), A(), U("answer"), A(), U("ok", False)]) == (
        2,
        False,
    )


def test_one_shot_grade_is_the_last_point_before_the_first_smoke(tmp_path):
    tasks, out = tmp_path / "tasks", tmp_path / "out"
    _task(tasks, "t1", True)
    d = _unit(out, "t1", "vibe", 4)
    _lines(d, VIBE_LINES)
    _snap(d, 1, _grade(0))
    _snap(d, 2, _grade(1))
    _snap(d, 3, _grade(4), source="result.json:k5")
    _snap(d, 7, _grade(4), branch="k10")
    (row,) = b3.one_shot_rows(out, tasks).to_dict("records")
    assert row["one_shot_point"] == "reply-2" and row["one_shot_reply"] == 2
    assert row["first_smoke_after_reply"] == 2 and pd.isna(row["missing"])
    assert row["intent_share"] == pytest.approx(0.25)
    assert row["composite"] == pytest.approx(
        b3.grade_parts(_grade(1), _intent(tasks), 0)["composite"]
    )


def _intent(tasks: Path) -> list[dict]:
    return b3._intent_items(tasks, "t1")


def test_one_shot_falls_back_to_k5_without_smoke_and_reports_missing_points(tmp_path):
    tasks, out = tmp_path / "tasks", tmp_path / "out"
    _task(tasks, "t1", True)
    _task(tasks, "t2", True)
    a = _unit(out, "t1", "ablation", 2)  # default turns: no smoke, no feedback
    v = _unit(out, "t2", "vibe", 4)
    _lines(v, VIBE_LINES)  # smoke-tested, but grade_snapshots.py has not run
    rows = b3.one_shot_rows(out, tasks).set_index("task")
    assert rows.loc["t1", "one_shot_source"].startswith("result.json:k5")
    assert rows.loc["t1", "one_shot_point"] == "k5" and pd.isna(rows.loc["t1", "missing"])
    assert rows.loc["t1", "intent_share"] == pytest.approx(0.5)
    assert "no snapshot grade" in rows.loc["t2", "missing"]
    assert np.isnan(rows.loc["t2", "composite"])
    _snap(v, 3, _grade(4), source="result.json:k5")  # only a point after the smoke
    assert (
        "no snapshot grade" in b3.one_shot_rows(out, tasks).set_index("task").loc["t2", "missing"]
    )
    assert a.exists()


SPEC, VIBE_FINAL, VIBE_ONE_SHOT = 3, 4, 1


@pytest.fixture
def post(tmp_path):
    tasks, out = tmp_path / "tasks", tmp_path / "out"
    for n in range(8):
        name = f"t{n}"
        _task(tasks, name, n % 2 == 0)
        s = _unit(out, name, "spec", SPEC)
        _cov(s, "k5", 95.0, 92.0, 91.0, 80.0)
        v = _unit(out, name, "vibe", VIBE_FINAL)
        _lines(v, VIBE_LINES)
        _cov(v, "k5", 85.0, 92.0, 91.0, 60.0)
        if n != 7:  # t7: smoke-tested vibe whose one-shot point was never graded
            _snap(v, 2, _grade(VIBE_ONE_SHOT))
            _snap(v, 3, _grade(VIBE_FINAL), source="result.json:k5")
            _cov(v, "reply-2", 70.0, 50.0, 50.0, 10.0)
        _unit(out, name, "ablation", 2)  # never smoke-tested: its one-shot tree is the K=5 tree
        if n < 4:
            _unit(out, name, "spec", SPEC, cohort="claude-haiku")
            h = _unit(out, name, "vibe", VIBE_FINAL, cohort="claude-haiku")
            _lines(h, VIBE_LINES)
            _snap(h, 2, _grade(0))
    return out, tasks


def test_post_prereg_primary_comes_first_and_uses_the_one_shot(post):
    r = _analyze(*post)
    assert list(r)[:3] == ["meta", "primary_post_prereg", "primary_prereg"]
    assert "primary" not in r
    pp, pr = r["primary_post_prereg"], r["primary_prereg"]
    assert pr["estimate"] == pytest.approx(60 * (SPEC - VIBE_FINAL) / 4)
    assert pp["n_tasks"] == 7 and pp["estimate"] == pytest.approx(60 * (SPEC - VIBE_ONE_SHOT) / 4)
    assert pp["sided"] == "greater" and pp["supports_h1"] is True
    assert pp["missing_one_shot"] == {
        "claude-sonnet/t7/vibe/r0": "no snapshot grade at or before reply 2 (run grade_snapshots.py)"
    }
    assert pp["n_missing_one_shot_by_arm"] == {"vibe": 1}
    assert pp["one_shot_source_by_arm"]["ablation"] == {"result.json:k5 (no smoke or feedback)": 8}
    abl = pp["spec_vs_ablation_one_shot"]
    assert abl["estimate"] == pytest.approx(60 * (SPEC - 2) / 4) and abl["sided"] == "greater"
    assert pp["h2"]["status"] == "ok" and pp["h2"]["estimate"] > 0
    assert pp["haiku"]["estimate"] == pytest.approx(60 * SPEC / 4)
    assert len(pp["haiku"]["per_task"]) == 4
    assert np.mean([r["diff"] for r in pp["haiku"]["per_task"]]) == pytest.approx(60 * SPEC / 4)
    sens = pp["sensitivity"]
    assert sens["without_waiting_smoke_units"]["excluded_units"]
    assert {"without_pilot_task", "keep_leak_runs", "without_dead_runs",
            "composite_equal_weights", "composite_intent_only"} <= set(sens)  # fmt: skip
    text = b3.summary_text(r)
    assert text.index("POST-PREREG") < text.index("PREREG-V2 PRIMARY")
    assert "missing one-shot" in text and "CODE QUALITY" in text


def test_quality_weights_composite():
    parts = b3.grade_parts(_grade(3), [{"id": f"i{n}", "visibility": "smoke"} for n in range(4)], 0)
    assert parts["composite_quality_weights"] == pytest.approx(35 * 0.75 + 15 + 30 * 0.5 + 10 + 10)
    assert b3.QUALITY_WEIGHTS == (35.0, 15.0, 30.0, 10.0, 10.0)


def test_code_quality_table_and_robustness(post):
    r = _analyze(*post)
    cq = r["code_quality"]
    pre = {(x["cohort"], x["arm"]): x for x in cq["components_prereg"]}
    post_ = {(x["cohort"], x["arm"]): x for x in cq["components_post_prereg"]}
    v_pre, v_post = pre[("claude-sonnet", "vibe")], post_[("claude-sonnet", "vibe")]
    assert v_pre["intent_share"] == pytest.approx(1.0) and v_post["intent_share"] == pytest.approx(
        0.25
    )
    assert v_pre["n"] == 8 and v_post["n"] == 7  # the missing one-shot is not in the table
    assert v_pre["cov_backend"] == pytest.approx(85.0) and v_post["cov_backend"] == pytest.approx(
        70.0
    )
    assert v_post["cov_pass_rate"] == 0.0 and v_post["diff_cov"] == pytest.approx(10.0)
    assert v_post["n_cov"] == 7
    s_pre = pre[("claude-sonnet", "spec")]
    assert s_pre["cov_pass_rate"] == 1.0 and s_pre["review_score"] == pytest.approx(3.0)
    assert s_pre["gates_broken"] == 0 and s_pre["static_errors"] == 0
    rob = cq["robustness_quality_weights"]
    assert rob["post_prereg"]["estimate"] == pytest.approx(35 * (SPEC - VIBE_ONE_SHOT) / 4)
    assert rob["post_prereg"]["same_conclusion"] is True
    assert rob["prereg"]["estimate"] == pytest.approx(35 * (SPEC - VIBE_FINAL) / 4)
    assert rob["prereg"]["same_conclusion"] is True
    assert cq["coverage_missing_by_arm"]["post_prereg"] == {"ablation": 8}
    assert "35/15/30/10/10" in b3.summary_text(r)


def test_unit_rows_read_k5_coverage(post):
    units, _ = b3.unit_rows(*post)
    row = units[(units.cohort == "claude-sonnet") & (units.arm == "spec")].iloc[0]
    assert row["cov_backend"] == 95.0 and row["cov_frontend_lines"] == 92.0
    assert row["cov_frontend_statements"] == 91.0 and row["cov_pass"] == 1.0
    assert row["diff_cov"] == 80.0
    abl = units[units.arm == "ablation"].iloc[0]
    assert np.isnan(abl["cov_backend"]) and np.isnan(abl["cov_pass"])


def test_cli_writes_both_primaries(post, tmp_path, capsys):
    out, tasks = post
    dest = tmp_path / "r.json"
    assert b3.main([str(out), str(tasks), "--n-boot", "200", "--json", str(dest)]) == 0
    doc = json.loads(dest.read_text())
    assert doc["primary_post_prereg"]["n_tasks"] == 7 and doc["primary_prereg"]["n_tasks"] == 8
    assert "POST-PREREG" in capsys.readouterr().out


def test_a_reused_one_shot_point_reads_the_current_result_grade(tmp_path):
    # the copy in snapshots/ is stale (taken before the K=5 regression re-check): result.json wins
    tasks, out = tmp_path / "tasks", tmp_path / "out"
    _task(tasks, "t1", True)
    d = _unit(out, "t1", "vibe", 3)
    _lines(d, VIBE_LINES)
    _snap(d, 2, _grade(0), source="result.json:k5")
    (row,) = b3.one_shot_rows(out, tasks).to_dict("records")
    assert row["one_shot_point"] == "k5" and row["intent_share"] == pytest.approx(0.75)


def test_haiku_gets_the_same_sensitivity_block_and_the_worker_fix_checks(post):
    out, tasks = post
    s = next((out / "runs" / "claude-sonnet" / "t0" / "spec").glob("r*"))
    res = json.loads((s / "result.json").read_text())
    res["grade_before_regrade"] = {"k5": _grade(0)}
    res["regraded_reason"] = "agent-worker started by grading app (design §13, 2026-12-04)"
    (s / "result.json").write_text(json.dumps(res))
    pp = _analyze(out, tasks)["primary_post_prereg"]
    assert set(pp["sensitivity"]) == set(pp["haiku_sensitivity"])
    assert {"before_worker_fix", "without_worker_fix_task", "composite_intent_only"} <= set(
        pp["haiku_sensitivity"]
    )
    # t0's spec fell to 0/4 intent before the fix: 60 * 3/4 less on one of 7 tasks
    before = pp["sensitivity"]["before_worker_fix"]["estimate"]
    assert before == pytest.approx(pp["estimate"] - 60 * (SPEC / 4) / 7)
