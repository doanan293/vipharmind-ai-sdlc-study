"""Exploratory grading at each feedback round (owner 2026-11-28): point selection, effort
accounting, worktree reconstruction and idempotent grading, on fake units (tmp git repos, fake
turns.jsonl and transcripts, a stub grader)."""

import json
import subprocess
from pathlib import Path

import pytest

from sdlc_harness.b3 import snapshots as S
from sdlc_harness.b3.protocol import snapshot

T0 = 1_800_000_000


def _git(d: Path, *a: str, env: dict | None = None) -> str:
    return subprocess.run(
        ["git", "-C", str(d), "-c", "user.email=a@a", "-c", "user.name=a", *a],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    ).stdout.strip()


def _at(monkeypatch, t: int) -> None:
    for k in ("GIT_COMMITTER_DATE", "GIT_AUTHOR_DATE"):
        monkeypatch.setenv(k, f"{t} +0000")


def _transcript(cost: float, out_tokens: int, sid: str = "s") -> str:
    r = {
        "type": "result",
        "session_id": sid,
        "total_cost_usd": cost,
        "modelUsage": {
            "claude-sonnet-5-5": {
                "inputTokens": 10,
                "outputTokens": out_tokens,
                "cacheReadInputTokens": 100,
                "cacheCreationInputTokens": 0,
                "costUSD": cost,
            }
        },
        "usage": {"output_tokens": out_tokens},
    }
    return (
        json.dumps({"type": "system", "subtype": "init", "session_id": sid})
        + "\n"
        + json.dumps(r)
        + "\n"
    )


def make_unit(tmp_path: Path, monkeypatch, replies: list[dict], *, failed_before=()) -> Path:
    """A finished unit: replies[i] = {"files": {...}, "next": user kind or None (end)}.
    failed_before: reply numbers preceded by a failed (quota) turn dir."""
    d = tmp_path / "runs" / "claude-sonnet" / "t1" / "vibe" / "r0"
    w = d / "work"
    (w / "backend").mkdir(parents=True)
    (w / "backend" / "app.py").write_text("x = 0\n")
    (w / ".gitignore").write_text(".worktrees/\nnode_modules/\n.venv/\n")
    _at(monkeypatch, T0)
    _git(w, "init", "-q", "-b", "main")
    _git(w, "add", "-A")
    _git(w, "commit", "-qm", "baseline")
    (d / "base").mkdir()
    lines = [{"role": "user", "kind": "brief", "text": "làm tính năng", "counts_turn": False}]
    n_turn = 0
    for i, r in enumerate(replies, 1):
        if i in failed_before:
            n_turn += 1
            t = d / "logs" / f"turn-{n_turn:02d}"
            t.mkdir(parents=True)
            (t / "transcript.jsonl").write_text(_transcript(0.5, 7))
            (t / "meta.json").write_text(json.dumps({"failed": "quota"}))
        n_turn += 1
        t = d / "logs" / f"turn-{n_turn:02d}"
        t.mkdir(parents=True)
        (t / "transcript.jsonl").write_text(_transcript(1.0 * i, 100 * i))
        (t / "meta.json").write_text(json.dumps({"failed": None}))
        for f, c in r.get("files", {}).items():
            p = w / f
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(c)
        _at(monkeypatch, T0 + 100 * i)
        for hook in r.get("before_snapshot", ()):
            hook(w, T0 + 100 * i)
        snapshot(w, f"agent reply {i}")
        lines.append({"role": "agent", "text": f"xong {i}?", "counts_turn": False,
                      "tokens": {"input": 1, "output": 1}})  # fmt: skip
        kind = r.get("next")
        if kind in ("feedback", "ok"):
            lines.append({"role": "smoke", "text": "obs", "counts_turn": False})
        if kind is not None:
            lines.append({"role": "user", "kind": kind, "text": f"ý kiến số {i}",
                          "counts_turn": kind in ("answer", "feedback"),
                          "sent": kind != "ok"})  # fmt: skip
    (d / "turns.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines))
    unit = {"cohort": "claude-sonnet", "task_id": "t1", "arm": "vibe", "rep": 0, "fork_at": 5}
    grade = {"k5": {"judge": {"items": {}}, "regression_failing": [], "final": True}}
    (d / "result.json").write_text(json.dumps({"unit": unit, "run": {}, "grade": grade}))
    return d


SCRIPT = [
    {"files": {"docs/notes.md": "plan\n"}, "next": "answer"},  # 1: docs only
    {"files": {"backend/app.py": "x = 1\n"}, "next": "answer"},  # 2: first code
    {"files": {"backend/app.py": "x = 2\n"}, "next": "answer"},  # 3: code, not feedback
    {"files": {"backend/app.py": "x = 3\n"}, "next": "feedback"},  # 4: code + feedback
    {"files": {"README.md": "r\n"}, "next": "feedback"},  # 5: no code change
    {"files": {"backend/app.py": "x = 5\n"}, "next": "ok"},  # 6: end
]


def test_points_are_first_code_feedback_rounds_and_the_end(tmp_path, monkeypatch):
    d = make_unit(tmp_path, monkeypatch, SCRIPT)
    pts = S.points(d, "main")
    assert [p.reply for p in pts] == [2, 4, 6]
    assert pts[0].first_code and not pts[1].first_code
    assert [p.next_kind for p in pts] == ["answer", "feedback", "ok"]
    assert pts[-1].final and not pts[0].final
    shas = {int(m.split()[-1]): s for s, m in (ln.split(" ", 1) for ln in _git(
        d / "work", "log", "--format=%H %s").splitlines()) if m.startswith("b3 snapshot")}  # fmt: skip
    assert [p.sha for p in pts] == [shas[2], shas[4], shas[6]]


def test_a_feedback_reply_without_code_change_is_no_point(tmp_path, monkeypatch):
    script = [
        {"files": {"backend/app.py": "x = 1\n"}, "next": "feedback"},
        {"files": {"README.md": "r\n"}, "next": "feedback"},
        {"files": {"README.md": "r2\n"}, "next": "ok"},
    ]
    pts = S.points(make_unit(tmp_path, monkeypatch, script), "main")
    assert [p.reply for p in pts] == [1]  # replies 2, 3 left the code as at reply 1


def test_the_final_point_reuses_the_result_grade_when_the_tree_is_the_graded_one(
    tmp_path, monkeypatch
):
    d = make_unit(tmp_path, monkeypatch, SCRIPT)
    pts = S.points(d, "main")
    assert pts[-1].reuse_tag == "k5"
    assert all(p.reuse_tag is None for p in pts[:-1])
    # the graded tree differs (an uncommitted change after the last reply): grade it again
    (d / "work" / "backend" / "app.py").write_text("x = 99\n")
    assert S.points(d, "main")[-1].reuse_tag is None


def test_effort_is_cumulative_up_to_the_reply(tmp_path, monkeypatch):
    d = make_unit(tmp_path, monkeypatch, SCRIPT, failed_before=(4,))
    p2, p4, p6 = S.points(d, "main")
    # human turns: answers after replies 1..3, feedback after 4, 5 (the ok is free)
    assert p2.effort["human_turns"] == 1 and p2.effort["feedback_rounds"] == 0
    assert p4.effort["human_turns"] == 3 and p4.effort["feedback_rounds"] == 0
    assert p6.effort["human_turns"] == 5 and p6.effort["feedback_rounds"] == 2
    assert p2.effort["words_typed"] == 4  # "ý kiến số 1"
    assert p2.effort["agent_replies"] == 2
    # cost: replies 1+2; reply 4 also carries the failed turn before it
    assert p2.effort["agent_cost_usd"] == pytest.approx(3.0)
    assert p4.effort["agent_cost_usd"] == pytest.approx(1 + 2 + 3 + 0.5 + 4)
    assert p2.effort["agent_tokens"] == 2 * 110 + 100 + 200
    assert p4.effort["transcripts"][-2:] == [
        "logs/turn-04/transcript.jsonl",
        "logs/turn-05/transcript.jsonl",
    ]


def _worktree_hook(w: Path, t: int) -> None:
    env = {"GIT_COMMITTER_DATE": f"{t - 50} +0000", "GIT_AUTHOR_DATE": f"{t - 50} +0000",
           "PATH": "/usr/bin:/bin", "HOME": str(w)}  # fmt: skip
    wt = w / ".worktrees" / "feat"
    _git(w, "worktree", "add", "-q", "-b", "feat", str(wt), env=env)
    (wt / "backend" / "feature.py").write_text("y = 1\n")
    _git(wt, "add", "-A", env=env)
    _git(wt, "commit", "-qm", "feature", env=env)


def _later_worktree_commit(w: Path, t: int) -> None:
    env = {"GIT_COMMITTER_DATE": f"{t - 50} +0000", "GIT_AUTHOR_DATE": f"{t - 50} +0000",
           "PATH": "/usr/bin:/bin", "HOME": str(w)}  # fmt: skip
    wt = w / ".worktrees" / "feat"
    (wt / "backend" / "feature.py").write_text("y = 2\n")
    _git(wt, "commit", "-qam", "more", env=env)


def test_worktree_branches_are_taken_as_of_the_snapshot(tmp_path, monkeypatch):
    script = [
        {"files": {"docs/spec.md": "s\n"}, "next": "answer", "before_snapshot": [_worktree_hook]},
        {
            "files": {"docs/spec.md": "s2\n"},
            "next": "feedback",
            "before_snapshot": [_later_worktree_commit],
        },
        {"files": {"docs/spec.md": "s3\n"}, "next": "ok"},
    ]
    d = make_unit(tmp_path, monkeypatch, script)
    pts = S.points(d, "main")
    # the root has no code; the code is in the worktree branch: reply 1 (first), 2 (feedback)
    assert [p.reply for p in pts] == [1, 2]
    assert pts[0].tips[0][0] == "feat" and pts[0].tips[0][1] != pts[1].tips[0][1]
    assert any("uncommitted" in n for n in pts[0].notes)
    out = S.export(d, pts[0], tmp_path / "exp")
    assert (out / "backend" / "feature.py").read_text() == "y = 1\n"
    out2 = S.export(d, pts[1], tmp_path / "exp2")
    assert (out2 / "backend" / "feature.py").read_text() == "y = 2\n"
    # the source repo is untouched: no new worktree, no new ref
    assert "exp" not in _git(d / "work", "worktree", "list")


def test_grading_is_idempotent_and_deletes_deps(tmp_path, monkeypatch):
    d = make_unit(tmp_path, monkeypatch, SCRIPT)
    calls = []

    def prepare(tree: Path) -> None:
        (tree / "frontend" / "node_modules").mkdir(parents=True)
        (tree / ".venv").mkdir()

    def grade(unit, work: Path, tag: str, g_out: Path) -> dict:
        calls.append(tag)
        assert (work / "backend" / "app.py").exists()
        return {"judge": {"items": {}}, "regression_failing": [], "tag": tag}

    pts = S.points(d, "main")
    for p in pts:
        S.grade_point(d, p, grade=grade, prepare=prepare, g_root=tmp_path / "g")
    assert calls == ["snap-r2", "snap-r4"]  # the final one reuses result.json
    for p in pts:
        g = json.loads((S.point_dir(d, p) / "grade.json").read_text())
        assert g["sha"] == p.sha and g["meta"]["effort"]["agent_replies"] == p.reply
    final = json.loads((S.point_dir(d, pts[-1]) / "grade.json").read_text())
    assert final["source"] == "result.json:k5" and final["grade"]["final"] is True
    w = S.point_dir(d, pts[0]) / "work"
    assert not (w / "frontend" / "node_modules").exists() and not (w / ".venv").exists()
    for p in pts:
        assert (
            S.grade_point(d, p, grade=grade, prepare=prepare, g_root=tmp_path / "g")["status"]
            == "done"
        )
    assert calls == ["snap-r2", "snap-r4"]


def test_plan_skips_unfinished_units_and_filters_arms(tmp_path, monkeypatch):
    d = make_unit(tmp_path, monkeypatch, SCRIPT)
    root = tmp_path
    assert [u.parent for u, _ in S.plan(root, arms=("vibe",))] == [d.parent]
    assert S.plan(root, arms=("spec",)) == []
    (d / "result.json").unlink()
    assert S.plan(root, arms=("vibe",)) == []


def test_k10_points_are_the_replies_after_the_fork(tmp_path, monkeypatch):
    d = make_unit(tmp_path, monkeypatch, SCRIPT[:4])
    k = d / "k10"
    k.mkdir()
    subprocess.run(["cp", "-a", str(d / "work"), str(k / "work")], check=True)
    prefix = (d / "turns.jsonl").read_text()
    w = k / "work"
    (w / "backend" / "app.py").write_text("x = 7\n")
    _at(monkeypatch, T0 + 10_000)
    snapshot(w, "agent reply 5")
    extra = [{"role": "agent", "text": "k10", "counts_turn": False}]
    (k / "turns.jsonl").write_text(prefix + "".join(json.dumps(x) + "\n" for x in extra))
    t = k / "logs" / "turn-01"
    t.mkdir(parents=True)
    (t / "transcript.jsonl").write_text(_transcript(9.0, 1))
    (t / "meta.json").write_text(json.dumps({"failed": None}))
    assert S.branches(d) == ["main", "k10"]
    pts = S.points(d, "k10")
    assert [p.reply for p in pts] == [5]
    assert pts[0].effort["agent_cost_usd"] == pytest.approx(1 + 2 + 3 + 4 + 9)
    assert S.point_dir(d, pts[0]).name == "k10-reply-5"


def test_the_last_code_change_reuses_the_grade_when_later_replies_left_the_code(
    tmp_path, monkeypatch
):
    script = [
        {"files": {"backend/app.py": "x = 1\n"}, "next": "answer"},
        {"files": {"README.md": "r\n"}, "next": "answer"},
        {"files": {"README.md": "r2\n"}, "next": None},
    ]
    pts = S.points(make_unit(tmp_path, monkeypatch, script), "main")
    assert [(p.reply, p.final, p.reuse_tag) for p in pts] == [(1, False, "k5")]
