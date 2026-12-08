"""Exploratory robustness checks of the post-prereg primary (design §13, 2026-12-05):
leave-one-out, the exact sign-flip test, and pass rates by item kind."""

import itertools

import numpy as np
import pytest
from test_b3 import _analyze, _grade, _task, _unit
from test_b3_post_prereg import VIBE_LINES, _lines, _snap, post  # noqa: F401  (fixture)

from sdlc_analysis import b3


def _brute_p(d):
    obs = sum(d)
    sums = [sum(s * x for s, x in zip(signs, d, strict=True))
            for signs in itertools.product((1, -1), repeat=len(d))]  # fmt: skip
    return np.mean([x >= obs - 1e-9 for x in sums])


def test_sign_flip_exact_counts_every_pattern():
    assert b3.sign_flip_exact([1.0, 2.0, 3.0])["p"] == pytest.approx(1 / 8)
    assert b3.sign_flip_exact([1.0, -1.0])["p"] == pytest.approx(3 / 4)
    d = [4.4, 19.0, -38.0, 60.1, 3.2, -1.5, 0.0, 7.7, 12.0, -2.2, 5.5]
    r = b3.sign_flip_exact(d)
    assert r["p"] == pytest.approx(_brute_p(d))
    assert r["n_tasks"] == len(d) and r["n_patterns"] == 2 ** len(d)
    assert r["estimate"] == pytest.approx(np.mean(d)) and r["sided"] == "greater"


def test_sign_flip_exact_insufficient_below_min_tasks():
    assert b3.sign_flip_exact([1.0])["status"] == b3.INSUFFICIENT


def _study(tmp_path, spec_pass: dict[str, int], vibe_pass: dict[str, int], cohort="claude-sonnet"):
    tasks, out = tmp_path / "tasks", tmp_path / "out"
    for t, n_spec in spec_pass.items():
        if not (tasks / t).exists():
            _task(tasks, t, True)
        _unit(out, t, "spec", n_spec, cohort=cohort)
        _unit(out, t, "vibe", vibe_pass[t], cohort=cohort)  # no smoke: one-shot = K=5
    return out, tasks


SPEC_PASS = {"t0": 4, "t1": 3, "t2": 3, "t3": 3, "t4": 3}
VIBE_PASS = {"t0": 0, "t1": 2, "t2": 1, "t3": 3, "t4": 2}  # diffs 60, 15, 30, 0, 15


def test_leave_one_out_and_top_two(tmp_path):
    pp = _analyze(*_study(tmp_path, SPEC_PASS, VIBE_PASS))["primary_post_prereg"]
    loo = pp["sensitivity"]["leave_one_out"]
    assert set(loo["by_task"]) == set(SPEC_PASS)
    assert loo["by_task"]["t0"]["estimate"] == pytest.approx(15.0)
    assert loo["by_task"]["t0"]["n_tasks"] == 4
    lowers = {t: r["lower_one_sided_95"] for t, r in loo["by_task"].items()}
    assert loo["min_task"] == min(lowers, key=lowers.get)
    assert loo["min_lower"] == pytest.approx(min(lowers.values()))
    assert loo["min_task"] == "t0"
    top = loo["top_two"]
    assert top["tasks"] == ["t0", "t2"] and top["n_tasks"] == 3
    assert top["estimate"] == pytest.approx(10.0) and "lower_one_sided_95" in top


def test_sign_flip_rows_for_composite_and_intent(tmp_path):
    pp = _analyze(*_study(tmp_path, SPEC_PASS, VIBE_PASS))["primary_post_prereg"]
    sf = pp["sensitivity"]["sign_flip_exact"]
    assert sf["composite"]["p"] == pytest.approx(_brute_p([60, 15, 30, 0, 15]))
    assert sf["intent"]["p"] == pytest.approx(_brute_p([100, 25, 50, 0, 25]))
    assert sf["composite"]["estimate"] == pytest.approx(pp["estimate"])
    assert set(pp["haiku_sensitivity"]) == set(pp["sensitivity"])


KINDS = {"i0": "denied", "i1": "text_present", "i2": "persists", "i3": "text_absent"}


def _kinds(tasks):
    for f in tasks.glob("*/checklist.toml"):
        text = f.read_text()
        for i, kind in KINDS.items():
            text = text.replace(f'id = "{i}"\naction = "a"\nexpect = "e"\nkind = "allowed"',
                                f'id = "{i}"\naction = "a"\nexpect = "e"\nkind = "{kind}"')  # fmt: skip
        f.write_text(text)


def test_item_kinds_pool_the_main_comparison_trees(post):  # noqa: F811
    out, tasks = post
    _kinds(tasks)
    ik = _analyze(out, tasks)["primary_post_prereg"]["item_kinds"]
    spec, vibe = ik["claude-sonnet"]["spec"], ik["claude-sonnet"]["vibe"]
    # spec K=5 passes i0-i2 on 8 tasks; vibe one-shot (reply-2) passes i0 on the 7 usable tasks
    assert spec["n_units"] == 8 and vibe["n_units"] == 7
    assert spec["kind"]["denied"] == {"n": 8, "passed": 8, "rate": 1.0}
    assert spec["kind"]["other"] == {"n": 8, "passed": 0, "rate": 0.0}
    assert spec["kind"]["allowed"] == {"n": 0, "passed": 0, "rate": None}
    assert vibe["kind"]["text_present"]["rate"] == 0.0 and vibe["kind"]["denied"]["rate"] == 1.0
    assert spec["visibility"]["smoke"]["rate"] == 1.0
    assert spec["visibility"]["heldout"]["rate"] == pytest.approx(0.5)
    assert vibe["visibility"]["smoke"] == {"n": 14, "passed": 7, "rate": 0.5}
    # ablation never smoke-tested: its one-shot tree is the K=5 tree, 2 of 4 passed
    assert ik["claude-sonnet"]["ablation"]["kind"]["text_present"]["rate"] == 1.0
    assert ik["claude-haiku"]["vibe"]["kind"]["denied"]["rate"] == 0.0
    assert set(ik["claude-sonnet"]["spec"]["kind"]) == {
        "denied", "allowed", "text_present", "persists", "other"}  # fmt: skip


def test_item_kinds_skip_leak_units(tmp_path):
    out, tasks = _study(tmp_path, {"t0": 4, "t1": 4}, {"t0": 0, "t1": 0})
    _unit(out, "t2", "spec", 0, leak=True)
    _task(tasks, "t2", True)
    _unit(out, "t2", "vibe", 0)
    ik = _analyze(out, tasks)["primary_post_prereg"]["item_kinds"]
    assert ik["claude-sonnet"]["spec"]["n_units"] == 2
    assert ik["claude-sonnet"]["spec"]["kind"]["allowed"]["rate"] == 1.0


def test_snapshot_one_shot_verdicts_are_used(tmp_path):
    tasks, out = tmp_path / "tasks", tmp_path / "out"
    for t in ("t0", "t1"):
        _task(tasks, t, True)
        _unit(out, t, "spec", 4)
        v = _unit(out, t, "vibe", 4)
        _lines(v, VIBE_LINES)
        _snap(v, 2, _grade(1))
    ik = _analyze(out, tasks)["primary_post_prereg"]["item_kinds"]
    assert ik["claude-sonnet"]["vibe"]["kind"]["allowed"] == {"n": 8, "passed": 2, "rate": 0.25}
