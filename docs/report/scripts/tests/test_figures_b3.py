import copy
from pathlib import Path

import pytest

from report_data import b3, figures_b3, fmt

FIX = Path(__file__).parent / "fixtures" / "b3"
TASKS = FIX / "tasks"
NAMES = ["main_effects", "per_task_diff", "trajectory", "effort", "quality"]


def _with_trajectory(data):
    """Bản fixture bổ sung per_task, summary và trajectory (fixture gốc không có)."""
    d = copy.deepcopy(data)
    d["analysis"]["primary_post_prereg"]["per_task"] = [
        {"task": f"t{i}", "spec": 90.0, "vibe": 80.0 - i, "diff": 10.0 + i} for i in range(4)
    ]
    summary, traj = [], []
    for cid in ("claude-sonnet", "claude-haiku"):
        for i in range(4):
            summary.append(
                {"cohort": cid, "task": f"t{i}", "rep": "r0", "vibe_one_shot": 70.0 + i,
                 "vibe_final": 92.0, "spec_final": 88.0 + i}
            )  # fmt: skip
            for k, score in enumerate((70.0 + i, 85.0, 92.0)):
                traj.append(
                    {"cohort": cid, "task": f"t{i}", "rep": "r0", "arm": "vibe", "branch": "main",
                     "reply": 2 + 3 * k, "composite": score, "is_final": k == 2}
                )  # fmt: skip
    d["trajectory"]["summary"], d["trajectory"]["trajectory"] = summary, traj
    return d


def test_figures_written(tmp_path):
    paths = figures_b3.draw(b3.load(FIX, TASKS), tmp_path)
    assert len(paths) == 10
    assert {p.suffix for p in paths} == {".pdf", ".png"}
    assert {p.stem for p in paths} == set(NAMES)
    assert all(p.exists() and p.stat().st_size > 0 for p in paths)


def test_figures_with_trajectory(tmp_path):
    paths = figures_b3.draw(_with_trajectory(b3.load(FIX, TASKS)), tmp_path)
    assert len(paths) == 10 and all(p.stat().st_size > 0 for p in paths)


def test_main_effects_equal_table_values():
    data = b3.load(FIX, TASKS)
    n = b3.numbers(data)
    rows = figures_b3.main_effect_rows(data)
    assert len(rows) == 4
    for cohort, measure, est, lo, hi in rows:
        k = f"Main{cohort}{measure}"
        assert (fmt.signed(est), fmt.signed(lo), fmt.signed(hi)) == (n[k], n[k + "Lo"], n[k + "Hi"])


def test_effort_equals_table_values():
    data = b3.load(FIX, TASKS)
    n = b3.numbers(data)
    got = figures_b3.effort_values(data, "Effort")
    assert len(got) == 5
    for (c, a), (mid, lo, hi) in got.items():
        assert fmt.number(mid) == n[f"Effort{c}{a}Mid"]
        assert fmt.number(lo) == n[f"Effort{c}{a}Lo"]
        assert fmt.number(hi) == n[f"Effort{c}{a}Hi"]


def test_per_task_haiku_from_summary():
    data = _with_trajectory(b3.load(FIX, TASKS))
    rows = figures_b3.per_task_rows(data)
    assert [r[0] for r in rows] == ["t3", "t2", "t1", "t0"]  # sắp theo hiệu số Sonnet, giảm dần
    assert rows[0][1] == pytest.approx(13.0)
    assert rows[0][2] == pytest.approx(88.0 + 3 - 73.0)


def test_per_task_haiku_from_analysis():
    data = _with_trajectory(b3.load(FIX, TASKS))
    data["analysis"]["primary_post_prereg"]["haiku"]["per_task"] = [
        {"task": f"t{i}", "spec": 0, "vibe": 0, "diff": 100.0 + i} for i in range(4)
    ]
    rows = figures_b3.per_task_rows(data)
    assert [r[2] for r in rows] == [103.0, 102.0, 101.0, 100.0]


def test_trajectory_carries_final_score():
    series = figures_b3.trajectory_series(_with_trajectory(b3.load(FIX, TASKS)))
    units = series["claude-sonnet"]
    assert len(units) == 4 and all(u == [pytest.approx(u[0]), 85.0, 92.0] for u in units)


def test_missing_data_gives_placeholder(tmp_path):
    paths = figures_b3.draw({"analysis": None, "trajectory": None}, tmp_path)
    assert len(paths) == 10


def test_per_task_zero_and_missing_drawn(tmp_path):
    data = _with_trajectory(b3.load(FIX, TASKS))
    data["analysis"]["primary_post_prereg"]["per_task"][0]["diff"] = 0.0
    data["trajectory"]["summary"] = [r for r in data["trajectory"]["summary"] if r["task"] != "t1"]
    paths = figures_b3.draw(data, tmp_path)
    assert all(p.stat().st_size > 0 for p in paths)
    assert any(r[2] is None for r in figures_b3.per_task_rows(data))


def test_quality_labels_say_runs_not_turns():
    labels = [label for _, label, _ in figures_b3.QUALITY]
    assert "Cổng hỏng (trung bình mỗi lần chạy)" in labels
    assert not any("lượt" in label for label in labels)
