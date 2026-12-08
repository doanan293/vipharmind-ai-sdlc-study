import json
import threading
import time
from pathlib import Path

import pytest

from sdlc_harness.b3.orchestrate import (
    Quota,
    grading_dir,
    plan_b3_units,
    provider_of,
    run_b3,
    unit_dir,
)
from sdlc_harness.b3.protocol import B3Unit

COHORTS = {
    "claude-sonnet": "claude",
    "claude-haiku": "claude",
    "codex-luna": "codex",
    "agy-gemini": "agy",
}


def _units():
    return plan_b3_units(["t1", "t2"], list(COHORTS), reps=3, seed=5)


def test_units_cover_cohorts_arms_reps_and_ablation_only_on_sonnet():
    units = _units()
    main = [u for u in units if u.arm in ("spec", "vibe")]
    assert len(main) == 2 * 4 * 2 * 3
    abl = [u for u in units if u.arm == "ablation"]
    assert {u.cohort for u in abl} == {"claude-sonnet"}
    assert len(abl) == 2 * 3


def test_fork_only_for_sonnet_spec_and_vibe():
    for u in _units():
        expect = 5 if (u.cohort == "claude-sonnet" and u.arm in ("spec", "vibe")) else None
        assert u.fork_at == expect


def test_order_is_shuffled_and_seeded():
    a = plan_b3_units(["t1", "t2"], list(COHORTS), reps=3, seed=5)
    b = plan_b3_units(["t1", "t2"], list(COHORTS), reps=3, seed=5)
    c = plan_b3_units(["t1", "t2"], list(COHORTS), reps=3, seed=6)
    assert a == b and a != c
    assert a != sorted(a, key=lambda u: (u.cohort, u.task_id, u.arm, u.rep))


def test_grading_dir_does_not_name_the_arm(tmp_path):
    u = B3Unit("claude-sonnet", "t1", "spec", 0, 5)
    g = grading_dir(tmp_path, u)
    assert not any(w in str(g.relative_to(tmp_path)) for w in ("spec", "vibe", "ablation"))
    assert grading_dir(tmp_path, u) == g  # stable across restarts
    assert not g.is_relative_to(unit_dir(tmp_path, u))


def _fakes(calls, quota_once=frozenset()):
    seen_quota = set()
    lock = threading.Lock()

    def run_one(unit, out, account):
        with lock:
            calls.append(("run", unit, account))
            if unit.cohort in quota_once and unit.cohort not in seen_quota:
                seen_quota.add(unit.cohort)
                raise Quota("out of quota")
        return {"status": "accepted"}

    def grade_one(unit, out):
        with lock:
            calls.append(("grade", unit))
        return {"all_pass": True}

    return run_one, grade_one


def test_every_unit_runs_then_is_graded_and_result_written(tmp_path):
    units = _units()[:6]
    calls = []
    run_one, grade_one = _fakes(calls)
    counts = run_b3(units, tmp_path, run_one, grade_one, COHORTS, jobs_per_provider={"claude": 2})
    assert counts["done"] == 6
    for u in units:
        res = json.loads((unit_dir(tmp_path, u) / "result.json").read_text())
        assert res["run"]["status"] == "accepted" and res["grade"]["all_pass"] is True
    runs = [c[1] for c in calls if c[0] == "run"]
    grades = [c[1] for c in calls if c[0] == "grade"]
    assert sorted(map(str, runs)) == sorted(map(str, grades))


def test_done_units_skipped_on_restart(tmp_path):
    units = _units()[:4]
    calls = []
    run_one, grade_one = _fakes(calls)
    run_b3(units, tmp_path, run_one, grade_one, COHORTS)
    calls.clear()
    counts = run_b3(units, tmp_path, run_one, grade_one, COHORTS)
    assert calls == [] and counts["skipped"] == 4


def test_quota_hit_pauses_provider_not_others(tmp_path):
    units = [
        B3Unit("codex-luna", "t1", "vibe", 0, None),
        B3Unit("claude-haiku", "t1", "vibe", 0, None),
        B3Unit("claude-haiku", "t2", "vibe", 0, None),
    ]
    calls = []
    run_one, grade_one = _fakes(calls, quota_once={"codex-luna"})
    t0 = time.monotonic()
    counts = run_b3(
        units, tmp_path, run_one, grade_one, COHORTS, backoff_s=0.3, accounts={"codex": [1, 2]}
    )
    assert counts["done"] == 3
    codex_runs = [c for c in calls if c[0] == "run" and c[1].cohort == "codex-luna"]
    assert len(codex_runs) == 2
    assert codex_runs[1][2] == 2  # switched to the next account
    claude_first = next(
        i for i, c in enumerate(calls) if c[0] == "run" and c[1].cohort != "codex-luna"
    )
    assert claude_first < len(calls)  # claude was not held behind codex
    assert time.monotonic() - t0 < 5


def test_failed_run_is_recorded_not_graded(tmp_path):
    u = B3Unit("claude-haiku", "t1", "vibe", 0, None)

    def run_one(unit, out, account):
        raise RuntimeError("boom")

    def grade_one(unit, out):
        raise AssertionError("must not grade")

    counts = run_b3([u], tmp_path, run_one, grade_one, COHORTS)
    assert counts["failed"] == 1
    err = json.loads((unit_dir(tmp_path, u) / "error.json").read_text())
    assert "boom" in err["error"]
    assert not (unit_dir(tmp_path, u) / "result.json").exists()


def test_provider_of():
    assert provider_of("codex-luna", COHORTS) == "codex"
    with pytest.raises(KeyError):
        provider_of("nope", COHORTS)


def test_unit_dir_layout(tmp_path):
    u = B3Unit("claude-sonnet", "t1", "spec", 2, 5)
    assert unit_dir(tmp_path, u) == tmp_path / "runs" / "claude-sonnet" / "t1" / "spec" / "r2"
    assert isinstance(unit_dir(tmp_path, u), Path)


def test_reduced_scope_reps_per_cohort_and_ablation():
    units = plan_b3_units(
        ["t1", "t2"],
        ["claude-sonnet", "claude-haiku", "agy-gemini"],
        reps={"claude-sonnet": 3},
        seed=1,
        default_reps=1,
        ablation_reps=1,
    )
    count = lambda c, a: sum(1 for u in units if u.cohort == c and u.arm == a)
    assert count("claude-sonnet", "spec") == 6 and count("claude-sonnet", "vibe") == 6
    assert count("claude-sonnet", "ablation") == 2
    assert count("claude-haiku", "spec") == 2 and count("agy-gemini", "vibe") == 2
    assert len(units) == 6 + 6 + 2 + 4 + 4


def test_judge_outage_while_grading_waits_and_retries(tmp_path):
    from sdlc_harness.b3.opus import ModelAuthError

    u = B3Unit("claude-haiku", "t1", "vibe", 0, None)
    tries = []

    def run_one(unit, out, account):
        return {"status": "accepted"}

    def grade_one(unit, out):
        tries.append(1)
        if len(tries) < 3:
            raise ModelAuthError("auth: ")
        return {"all_pass": True}

    counts = run_b3([u], tmp_path, run_one, grade_one, COHORTS, judge_wait_s=0.01)
    assert counts["done"] == 1 and len(tries) == 3


def test_finished_run_is_only_graded_after_restart(tmp_path):
    u = B3Unit("claude-haiku", "t1", "vibe", 0, None)
    d = unit_dir(tmp_path, u)

    def run_one(unit, out, account):
        return {"status": "accepted"}

    def grade_down(unit, out):
        raise RuntimeError("machine went down")

    run_b3([u], tmp_path, run_one, grade_down, COHORTS)
    assert (d / "run.json").exists() and not (d / "result.json").exists()

    def must_not_run(unit, out, account):
        raise AssertionError("the agent run must not be repeated")

    counts = run_b3([u], tmp_path, must_not_run, lambda unit, out: {"ok": 1}, COHORTS)
    assert counts["done"] == 1 and not (d / "error.json").exists()


def test_simuser_outage_during_run_requeues_the_unit(tmp_path):
    from sdlc_harness.b3.opus import ModelQuotaError

    u = B3Unit("claude-haiku", "t1", "vibe", 0, None)
    runs = []

    def run_one(unit, out, account):
        runs.append(1)
        if len(runs) == 1:
            raise ModelQuotaError("quota: ")
        return {"status": "accepted"}

    counts = run_b3([u], tmp_path, run_one, lambda unit, out: {"ok": 1}, COHORTS, judge_wait_s=0.01)
    assert counts["done"] == 1 and len(runs) == 2


def test_an_interrupted_agent_turn_requeues_the_unit_without_burning_the_account(tmp_path):
    """A container killed from outside (docker restart, cleanup) is infrastructure, not the agent."""
    from sdlc_harness.b3.orchestrate import Interrupted

    u = B3Unit("claude-haiku", "t1", "vibe", 0, None)
    runs = []

    def run_one(unit, out, account):
        runs.append(account)
        if len(runs) == 1:
            raise Interrupted("exit:137")
        return {"status": "accepted"}

    counts = run_b3([u], tmp_path, run_one, lambda unit, out: {"ok": 1}, COHORTS, judge_wait_s=0.01)
    assert counts["done"] == 1 and len(runs) == 2
    assert runs[0] == runs[1]  # same account: an interruption is not a quota hit
    assert not (unit_dir(tmp_path, u) / "error.json").exists()


def test_claude_units_prefer_account_1_and_return_to_it_after_the_cooldown(tmp_path, two_tokens):
    from sdlc_harness.claude_accounts import Cooldowns

    clock = {"t": 0.0}
    state = Cooldowns(cooldown_s=1800, clock=lambda: clock["t"], sleep=lambda s: None)
    units = [B3Unit("claude-haiku", f"t{i}", "vibe", 0, None) for i in range(4)]
    calls = []
    lock = threading.Lock()
    hit = set()

    def run_one(unit, out, account):
        with lock:
            calls.append((unit.task_id, account))
            if unit.task_id == "t0" and account == 1 and not hit:
                hit.add(1)
                raise Quota("teams out")
            if unit.task_id == "t2":
                clock["t"] += 1801  # Teams' cooldown is over by the next unit
        return {"status": "accepted"}

    counts = run_b3(
        units,
        tmp_path,
        run_one,
        lambda u, d: {"all_pass": True},
        COHORTS,
        accounts={"claude": [1, 2]},
        claude_state=state,
    )
    assert counts["done"] == 4
    assert calls[0] == ("t0", 1) and calls[1][1] == 2  # requeued on Max at once
    assert calls[-1][1] == 1  # Teams again once it cooled down
    assert state.usage()[1] >= 2 and state.usage()[2] >= 1


def test_claude_units_wait_when_every_account_is_cooling(tmp_path, two_tokens):
    from sdlc_harness.claude_accounts import Cooldowns

    clock = {"t": 0.0}
    slept = []

    def sleep(s):
        slept.append(s)
        clock["t"] += s

    state = Cooldowns(cooldown_s=100, clock=lambda: clock["t"], sleep=sleep)
    u = B3Unit("claude-haiku", "t1", "vibe", 0, None)
    calls = []

    def run_one(unit, out, account):
        calls.append(account)
        if len(calls) <= 2:
            raise Quota("out")
        return {"status": "accepted"}

    counts = run_b3(
        [u],
        tmp_path,
        run_one,
        lambda u, d: {"all_pass": True},
        COHORTS,
        accounts={"claude": [1, 2]},
        claude_state=state,
    )
    assert counts["done"] == 1 and calls == [1, 2, 1]
    assert slept == [pytest.approx(100)]


def test_no_k10_env_drops_the_fork(monkeypatch):
    from sdlc_harness.b3.orchestrate import plan_b3_units as plan_units

    monkeypatch.setenv("B3_NO_K10", "1")
    units = plan_units(["t"], ["claude-sonnet", "claude-haiku"], 1, 0)
    assert units and all(u.fork_at is None for u in units)
    monkeypatch.delenv("B3_NO_K10")
    assert any(u.fork_at == 5 for u in plan_units(["t"], ["claude-sonnet"], 1, 0))
