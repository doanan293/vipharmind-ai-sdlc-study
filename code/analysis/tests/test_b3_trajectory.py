"""Exploratory trajectory analysis (owner 2026-11-28): composite per snapshot point, the estimated
human effort (ước lượng) and the one-shot / final / rounds-to-spec summary, on fake units."""

import json
import subprocess
from pathlib import Path

import pytest

from sdlc_analysis import b3, b3_effort, b3_trajectory

INTENT = [
    {"id": "a", "label": "intent", "visibility": "smoke"},
    {"id": "b", "label": "intent", "visibility": "heldout"},
]


def _tasks(tmp: Path) -> Path:
    t = tmp / "tasks" / "t1"
    t.mkdir(parents=True)
    t.joinpath("checklist.toml").write_text(
        "".join(
            f'[[item]]\nid = "{i["id"]}"\nlabel = "intent"\nvisibility = "{i["visibility"]}"\n'
            for i in INTENT
        )
    )
    t.joinpath("regression.txt").write_text("backend::a\nbackend::b\n")
    t.joinpath("smoke.md").write_text("# Dùng thử\n\n1. Mở trang.\n2. Bấm nút.\n3. Xem.\n")
    return tmp / "tasks"


def _grade(passed: list[str], review: float = 4.0, failing=()) -> dict:
    return {
        "judge": {"items": {i: {"verdict": "pass" if i in passed else "fail"} for i in "ab"}},
        "regression_failing": list(failing),
        "quality": {
            "static_errors": 0,
            "added_by_gate": {"ruff": 0, "tsc": 0},
            "gates_broken": [],
            "review_score": review,
        },
    }


def _git(d: Path, *a: str) -> str:
    return subprocess.run(
        ["git", "-C", str(d), "-c", "user.email=a@a", "-c", "user.name=a", *a],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def _transcript(cost: float) -> str:
    r = {
        "type": "result",
        "session_id": "s",
        "total_cost_usd": cost,
        "duration_ms": 1000,
        "duration_api_ms": 500,
        "num_turns": 1,
        "usage": {"output_tokens": 10},
        "modelUsage": {
            "claude-sonnet-5-5": {
                "inputTokens": 1,
                "outputTokens": 10,
                "cacheReadInputTokens": 100,
                "cacheCreationInputTokens": 0,
                "costUSD": cost,
            }
        },
    }
    return json.dumps(r, separators=(",", ":")) + "\n"  # compact, as the CLI writes


def _unit(root: Path, arm: str, lines: list[dict], final: dict, docs: dict | None = None) -> Path:
    d = root / "runs" / "claude-sonnet" / "t1" / arm / "r0"
    w = d / "work"
    w.mkdir(parents=True)
    _git(w, "init", "-q", "-b", "main")
    (w / "a.txt").write_text("0")
    _git(w, "add", "-A")
    _git(w, "commit", "-qm", "baseline")
    n = 0
    for x in lines:
        if x["role"] == "agent":
            n += 1
            for f, c in (docs or {}).get(n, {}).items():
                p = w / f
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(c)
            _git(w, "add", "-A")
            _git(w, "commit", "-q", "--allow-empty", "-m", f"b3 snapshot: agent reply {n}")
            t = d / "logs" / f"turn-{n:02d}"
            t.mkdir(parents=True)
            (t / "transcript.jsonl").write_text(_transcript(1.0))
            (t / "meta.json").write_text(json.dumps({"failed": None}))
    (d / "turns.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines))
    unit = {"cohort": "claude-sonnet", "task_id": "t1", "arm": arm, "rep": 0, "fork_at": 5}
    (d / "result.json").write_text(json.dumps({"unit": unit, "run": {}, "grade": {"k5": final}}))
    return d


def _snap(d: Path, reply: int, grade: dict, *, first=False, source="graded") -> None:
    p = d / "snapshots" / f"reply-{reply}"
    p.mkdir(parents=True)
    meta = {"branch": "main", "reply": reply, "first_code": first, "next_kind": "feedback"}
    (p / "grade.json").write_text(
        json.dumps({"sha": "x", "tips": [], "source": source, "grade": grade, "meta": meta})
    )


A = lambda text: {"role": "agent", "text": text, "counts_turn": False}
U = lambda kind, text, counts=True: {
    "role": "user", "kind": kind, "text": text, "counts_turn": counts, "sent": kind != "ok"}  # fmt: skip
SMOKE = {"role": "smoke", "text": "obs", "counts_turn": False}

VIBE = [
    U("brief", "làm đi", False),
    A("xong rồi"),  # 1: one-shot
    SMOKE,
    U("feedback", "Có hai lỗi:\n- nút sai\n- thiếu dòng"),
    A("đã sửa"),  # 2
    SMOKE,
    U("feedback", "còn lỗi"),
    A("đã sửa lần nữa"),  # 3: final
    SMOKE,
    U("ok", "ok", False),
]
SPEC = [
    U("brief", "làm đi", False),
    A("Đây là bản thiết kế, bạn duyệt không?"),  # 1: writes the spec
    U("answer", "duyệt"),
    A("xong"),  # 2
]


@pytest.fixture
def world(tmp_path):
    tasks = _tasks(tmp_path)
    root = tmp_path / "out"
    v = _unit(root, "vibe", VIBE, _grade(["a", "b"], review=5.0))
    for i in (1, 2, 3):
        s = v / f"smoke-{i}" / "smoke"
        s.mkdir(parents=True)
        (s / "run.py").write_text(
            "page.goto(url)\npage.click('#a')\npage.fill('#b', 'x')\npage.click('#a')\n"
            "page.screenshot(path='a.png')\nrequests.post(api)\n"
        )
        (s / "retry.py").write_text("page.goto(url)\npage.click('#c')\n")  # goto repeated
    _snap(v, 1, _grade(["a"]), first=True)
    _snap(v, 2, _grade(["a", "b"], failing=["backend::a"]))
    s = _unit(root, "spec", SPEC, _grade(["a", "b"], review=4.0),
              docs={1: {"docs/superpowers/specs/x.md": "một hai ba bốn năm"}})  # fmt: skip
    return root, tasks, v, s


def test_point_composite_is_the_primary_composite(world):
    root, tasks, v, _ = world
    traj = b3_trajectory.trajectory_rows(root, tasks)
    vibe = traj[traj.arm == "vibe"].set_index("reply")
    assert list(vibe.index) == [1, 2, 3]
    exp = b3.composite(0.5, 1.0, 4.0, n_gates=2, gates_broken=0, static_errors=0)
    assert vibe.loc[1, "composite"] == pytest.approx(exp)
    assert vibe.loc[2, "regression_share"] == pytest.approx(0.5)
    assert vibe.loc[2, "score"] == 0.0  # the regression rule of the primary pass share
    assert bool(vibe.loc[1, "first_code"]) and bool(vibe.loc[3, "is_final"])
    # the final row is the result.json grade
    k5 = json.loads((v / "result.json").read_text())["grade"]["k5"]
    assert vibe.loc[3, "composite"] == pytest.approx(b3.grade_parts(k5, INTENT, 2)["composite"])


def test_effort_is_cumulative_per_point(world):
    root, tasks, _, _ = world
    traj = b3_trajectory.trajectory_rows(root, tasks)
    vibe = traj[traj.arm == "vibe"].set_index("reply")
    assert vibe.loc[1, "feedback_rounds"] == 0 and vibe.loc[3, "feedback_rounds"] == 2
    assert vibe.loc[1, "smoke_rounds"] == 0 and vibe.loc[2, "smoke_rounds"] == 1
    assert vibe.loc[2, "typed_words"] == 9  # "Có hai lỗi: - nút sai - thiếu dòng"
    assert vibe.loc[2, "issues"] == 2
    assert vibe.loc[3, "agent_cost_usd"] == pytest.approx(3.0)
    assert vibe.loc[2, "human_turns"] == 1
    # distinct statements: goto, click #a, fill, click #c (the repeated click/goto count once)
    assert vibe.loc[2, "ui_actions"] == 4 and vibe.loc[2, "pages"] == 1
    assert vibe.loc[2, "api_calls"] == 1 and vibe.loc[2, "smoke_steps"] == 3


def test_reading_counts_approved_docs_and_questions(world):
    _, tasks, _, s = world
    evs = b3_effort.events(b3_effort.branch(s), tasks)
    tot = b3_effort.total(evs)
    assert tot["read_doc_words"] == 5  # the spec the user approved
    assert tot["read_question_words"] == 8  # words of the question
    assert tot["reading_words"] == tot["read_msg_words"] + 5
    lo, hi = b3_effort.CONSTANTS["low"], b3_effort.CONSTANTS["high"]
    assert tot["minutes_low"] == pytest.approx(b3_effort.minutes(tot, lo))
    assert tot["minutes_low"] < tot["minutes_high"]
    # default reading: the approved doc skimmed, the short replies read carefully
    assert tot["minutes_high"] == pytest.approx(
        1 / hi["type_wpm"] + 5 / hi["skim_wpm"] + tot["read_msg_words"] / hi["careful_wpm"]
    )


def test_summary_one_shot_final_and_rounds_to_spec(world):
    root, tasks, _, _ = world
    rep = b3_trajectory.build(root, tasks)
    assert rep["label"].startswith("EXPLORATORY")
    (row,) = rep["summary"]
    spec_final = b3.composite(1.0, 1.0, 4.0, n_gates=2, gates_broken=0, static_errors=0)
    assert row["spec_final"] == pytest.approx(spec_final)
    assert row["vibe_one_shot"] < row["spec_final"] <= row["vibe_final"]
    assert row["reaches_ref"] and row["rounds_to_ref"] == 2  # reply 2 fails a regression test
    eff = {r["arm"]: r for r in rep["effort_by_cohort_arm"]}
    assert eff["vibe"]["smoke_rounds"] == 3 and eff["spec"]["smoke_rounds"] == 0
    assert eff["spec"]["read_doc_words"] == 5
    for k in ("typing", "reading", "app_wait", "testing", "issues"):
        assert f"{k}_min_low" in eff["vibe"] and f"{k}_min_high" in eff["vibe"]
    for v in ("skim_all", "careful_all", "default"):
        assert f"reading_min_{v}_high" in eff["vibe"]
    assert eff["vibe"]["logins"] == 0 and eff["vibe"]["setup_steps"] == 3  # requests.post x3
    assert eff["vibe"]["context_switches"] == 3 + 0 + 2
    (sens,) = rep["sensitivity"]
    assert sens["n_pairs"] == 1 and sens["sign"] in ("+", "-", "mixed")
    txt = b3_trajectory.text(rep)
    assert "One-shot" in txt and "Sensitivity" in txt and "app wait" in txt


def test_effort_only_needs_no_snapshots(world, tmp_path):
    root, tasks, v, _ = world
    import shutil

    shutil.rmtree(v / "snapshots")
    rep = b3_trajectory.build(root, tasks, effort_only=True)
    assert "trajectory" not in rep and len(rep["effort_units"]) == 2


def test_continue_nudges_are_counted_and_cost_nothing(tmp_path):
    d = tmp_path / "runs" / "c" / "t" / "spec" / "r0"
    d.mkdir(parents=True)
    rows = [
        {"role": "user", "kind": "brief", "text": "b", "counts_turn": False},
        {"role": "agent", "text": "Bộ test đang chạy nền."},
        {"role": "user", "kind": "continue", "text": "Tiếp tục đi.", "counts_turn": False},
        {"role": "agent", "text": "Xong."},
    ]
    (d / "turns.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    tot = b3_effort.total(b3_effort.events(b3_effort.branch(d, "main"), tmp_path / "tasks"))
    assert tot["continue_nudges"] == 1 and tot["typed_words"] == 0
    assert tot["minutes_low"] == pytest.approx(tot["reading_words"] / 250)  # short: careful


def test_one_shot_point_is_the_last_before_the_first_smoke(world):
    root, tasks, v, _ = world
    traj = b3_trajectory.trajectory_rows(root, tasks)
    vibe = traj[traj.arm == "vibe"].set_index("reply")
    assert list(vibe.index[vibe.one_shot]) == [1]
    spec = traj[traj.arm == "spec"]
    assert spec.one_shot.sum() == 1 and bool(spec.iloc[-1].one_shot)  # never smoke-tested
    # code changed in reply 2 too, before the first smoke: reply 2 is then the one-shot tree
    lines = [json.loads(x) for x in (v / "turns.jsonl").read_text().splitlines()]
    lines.insert(2, U("answer", "tiếp"))
    lines.insert(3, A("thêm"))
    (v / "turns.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    traj = b3_trajectory.trajectory_rows(root, tasks)
    vibe = traj[traj.arm == "vibe"].set_index("reply")
    assert list(vibe.index[vibe.one_shot]) == [2]


def test_report_has_owner_scenario_waits_and_both_sensitivities(world):
    root, tasks, _, _ = world
    rep = b3_trajectory.build(root, tasks, effort_only=True)
    assert rep["owner_label"] == b3_effort.OWNER_LABEL
    assert rep["constants_owner"] == b3_effort.CONSTANTS_OWNER
    eff = {r["arm"]: r for r in rep["effort_by_cohort_arm"]}
    for k in (
        "active_min_low",
        "active_owner_min_high",
        "app_wait_cached_min_low",
        "app_wait_min_low",
        "agent_wait_min",
        "context_switches",
        "minutes_owner_low",
    ):
        assert k in eff["vibe"], k  # fmt: skip
    (std,), (own,) = rep["sensitivity"], rep["sensitivity_owner"]
    assert std["scenario"] == "standard" and own["scenario"] == "owner"
    txt = b3_trajectory.text(rep)
    assert "Giả định theo thực tế" in txt and "agent wait" in txt
    assert "Sensitivity (owner scenario)" in txt


def test_low_high_pairs_get_a_midpoint_headline():
    from sdlc_analysis.b3_trajectory import _mid_range, _with_mid

    r = _with_mid({"minutes_low": 24.0, "minutes_high": 61.0, "n_units": 3})
    assert r["minutes_mid"] == 42.5 and r["n_units"] == 3
    assert _mid_range(r, "minutes").startswith("42") and "(24-61)" in _mid_range(r, "minutes")


def test_report_has_free_time_per_cohort_arm_main_and_k10(world):
    root, tasks, v, _ = world
    for n, w in enumerate([25, 4, 2], 1):
        t = v / "agent" / f"turn-{n:02d}"
        t.mkdir(parents=True)
        (t / "meta.json").write_text(json.dumps({"wall_s": w * 60, "failed": None}))
    (v / "k10").mkdir()
    (v / "k10" / "turns.jsonl").write_text("".join(json.dumps(x) + "\n" for x in VIBE[:2]))
    rep = b3_trajectory.build(root, tasks, effort_only=True)
    eff = {r["arm"]: r for r in rep["effort_by_cohort_arm"]}
    assert eff["vibe"]["free_min_ge10"] == pytest.approx(25)
    assert eff["vibe"]["waits_short_lt15"] == 2
    lo, hi = eff["vibe"]["engaged_min_t10_low"], eff["vibe"]["engaged_min_t10_high"]
    assert eff["vibe"]["engaged_min_t10_mid"] == pytest.approx((lo + hi) / 2)
    (k10,) = rep["free_time_by_cohort_arm_k10"]
    assert k10["arm"] == "vibe" and k10["n_units"] == 1 and k10["wait_longest_min"] == 25
    txt = b3_trajectory.text(rep)
    assert "Free time and engagement" in txt and "k10" in txt
