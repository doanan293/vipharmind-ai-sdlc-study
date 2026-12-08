"""Exploratory coverage by the repo's own rule (design addition 2026-12-01): report parsing, the
lines the agent added, diff coverage, the per-tree runner (stubbed suites and deps) and the trees
of a unit, on tiny fake repos."""

import json
import subprocess
from pathlib import Path

import pytest

from sdlc_harness.b3 import coverage as C


def _git(d: Path, *a: str) -> str:
    return subprocess.run(
        ["git", "-C", str(d), "-c", "user.email=a@a", "-c", "user.name=a", *a],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _repo(root: Path) -> Path:
    """A baseline commit with one backend and one frontend file, then agent changes: one
    committed edit and one untracked new file."""
    root.mkdir(parents=True)
    _git(root, "init", "-q", "-b", "main")
    (root / "backend/src/pkg").mkdir(parents=True)
    (root / "backend/src/pkg/a.py").write_text("x = 1\ny = 2\nz = 3\n")
    (root / "frontend/app").mkdir(parents=True)
    (root / "frontend/app/b.ts").write_text("export const b = 1\n")
    (root / ".gitignore").write_text("node_modules/\n.venv/\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "baseline")
    (root / "backend/src/pkg/a.py").write_text("x = 1\ny = 20\nz = 3\nw = 4\n")
    _git(root, "commit", "-qam", "b3 snapshot: agent reply 1")
    (root / "frontend/app/c.ts").write_text("export const c = 1\nexport const d = 2\n")  # untracked
    return root


def test_added_lines_are_the_changes_since_the_root_commit_untracked_included(tmp_path):
    repo = _repo(tmp_path / "work")
    before = _git(repo, "status", "--porcelain")
    added = C.added_lines(repo)
    assert added == {"backend/src/pkg/a.py": [2, 4], "frontend/app/c.ts": [1, 2]}
    assert _git(repo, "status", "--porcelain") == before  # the run's index is not touched


def test_tree_state_changes_with_the_working_tree(tmp_path):
    repo = _repo(tmp_path / "work")
    s1 = C.tree_state(repo)
    assert s1 == C.tree_state(repo)
    (repo / "frontend/app/c.ts").write_text("changed\n")
    assert C.tree_state(repo) != s1


def test_parse_backend_report_uses_the_report_precision_for_the_threshold():
    rep = {
        "totals": {"percent_covered": 89.6, "percent_covered_display": "90"},
        "files": {
            "src/pkg/a.py": {"executed_lines": [1, 2], "missing_lines": [4]},
        },
    }
    r = C.parse_backend(rep, Path("/x/tree"))
    assert r["percent"] == pytest.approx(89.6) and r["pass"] is True
    assert r["lines"]["backend/src/pkg/a.py"] == {"executed": [1, 2], "missing": [4]}
    rep["totals"]["percent_covered_display"] = "89"
    assert C.parse_backend(rep, Path("/x/tree"))["pass"] is False


def test_parse_frontend_needs_lines_and_statements_at_90(tmp_path):
    tree = tmp_path / "tree"
    summary = {"total": {"lines": {"pct": 92.0}, "statements": {"pct": 89.99}}}
    lcov = (
        f"TN:\nSF:{tree}/frontend/app/c.ts\nDA:1,3\nDA:2,0\nLF:2\nLH:1\nend_of_record\n"
        "SF:app/b.ts\nDA:1,1\nend_of_record\n"
    )
    r = C.parse_frontend(summary, lcov, tree)
    assert r["lines_pct"] == 92.0 and r["statements_pct"] == 89.99 and r["pass"] is False
    assert r["lines"]["frontend/app/c.ts"] == {"executed": [1], "missing": [2]}
    assert r["lines"]["frontend/app/b.ts"] == {"executed": [1], "missing": []}
    summary["total"]["statements"]["pct"] = 90.0
    assert C.parse_frontend(summary, lcov, tree)["pass"] is True


def test_diff_coverage_counts_only_executable_added_lines():
    added = {"backend/src/pkg/a.py": [2, 4], "frontend/app/c.ts": [1, 2], "docs/x.md": [1]}
    lines = {
        "backend/src/pkg/a.py": {"executed": [1, 2, 3], "missing": [4]},
        "frontend/app/c.ts": {"executed": [1], "missing": [2]},
    }
    d = C.diff_coverage(added, lines)
    assert d["backend"] == {"lines": 2, "covered": 1, "percent": 50.0, "files": 1}
    assert d["frontend"] == {"lines": 2, "covered": 1, "percent": 50.0, "files": 1}
    assert d["total"] == {"lines": 4, "covered": 2, "percent": 50.0, "files": 2}
    assert C.diff_coverage({}, lines)["total"]["percent"] is None


def _stub_run(calls: list):
    """Writes the reports the real tools would: coverage.py JSON and vitest summary + lcov."""

    def run(cmd, cwd, timeout_s):
        calls.append((list(cmd), Path(cwd)))
        assert not (Path(cwd) / ".git").exists()  # suites run in a copy
        if cmd[0] == "uv":
            out = next(c.split(":", 1)[1] for c in cmd if c.startswith("--cov-report=json:"))
            Path(out).write_text(
                json.dumps(
                    {
                        "totals": {"percent_covered": 95.0, "percent_covered_display": "95"},
                        "files": {"src/pkg/a.py": {"executed_lines": [1, 2], "missing_lines": [4]}},
                    }
                )
            )
            return 1, "1 failed"
        rd = Path(
            next(c.split("=", 1)[1] for c in cmd if c.startswith("--coverage.reportsDirectory="))
        )
        rd.mkdir(parents=True, exist_ok=True)
        (rd / "coverage-summary.json").write_text(
            json.dumps({"total": {"lines": {"pct": 80.0}, "statements": {"pct": 81.0}}})
        )
        (rd / "lcov.info").write_text("SF:app/c.ts\nDA:1,1\nDA:2,1\nend_of_record\n")
        return 0, ""

    return run


def test_measure_writes_the_report_in_a_copy_and_is_idempotent(tmp_path):
    repo = _repo(tmp_path / "work")
    (repo / "frontend/node_modules").mkdir()
    (repo / "frontend/package.json").write_text("{}")
    calls, prepared = [], []
    dest = tmp_path / "coverage-k5.json"

    def prepare(copy: Path) -> None:
        assert not (copy / "frontend/node_modules").exists()  # deps are not carried over
        prepared.append(copy)

    kw = {"run": _stub_run(calls), "prepare": prepare, "tmp_root": tmp_path / "tmp"}
    r = C.measure(repo, dest, name="k5", **kw)
    assert r["status"] == "measured"
    doc = json.loads(dest.read_text())
    assert doc["backend"]["percent"] == 95.0 and doc["backend"]["pass"] is True
    assert doc["backend"]["exit_code"] == 1
    assert doc["frontend"]["pass"] is False and doc["pass"] is False
    assert doc["diff"]["backend"]["percent"] == 50.0  # line 2 covered, line 4 missing
    assert doc["diff"]["frontend"]["percent"] == 100.0
    assert doc["threshold"] == 90.0 and doc["name"] == "k5"
    assert {c[1].name for c in calls} == {"backend", "frontend"}
    assert not prepared[0].exists()  # the copy and its deps are gone
    assert (repo / "frontend/node_modules").is_dir()  # the tree itself is left as it was
    assert C.measure(repo, dest, name="k5", **kw)["status"] == "done"
    assert len(calls) == 2
    (repo / "backend/src/pkg/a.py").write_text("changed = 1\n")
    assert C.measure(repo, dest, name="k5", **kw)["status"] == "measured"


def test_a_side_without_a_report_is_an_error_not_zero(tmp_path):
    repo = _repo(tmp_path / "work")
    (repo / "frontend/package.json").write_text("{}")

    def run(cmd, cwd, timeout_s):
        return 2, "collection error"

    doc = C.measure(repo, tmp_path / "c.json", name="k5", run=run, prepare=lambda p: None,
                    tmp_root=tmp_path / "tmp")["doc"]  # fmt: skip
    assert doc["backend"]["status"] == "error" and doc["backend"]["percent"] is None
    assert doc["frontend"]["status"] == "error" and doc["pass"] is None


def test_timeout_is_recorded(tmp_path):
    repo = _repo(tmp_path / "work")

    def run(cmd, cwd, timeout_s):
        raise C.SuiteTimeout("too slow")

    doc = C.measure(repo, tmp_path / "c.json", name="k5", run=run, prepare=lambda p: None,
                    tmp_root=tmp_path / "tmp")["doc"]  # fmt: skip
    assert doc["backend"]["status"] == "timeout"
    assert doc["frontend"]["status"] == "absent"  # no frontend/package.json in this tree


def test_unit_trees_k5_graded_worktree_and_snapshot_points(tmp_path):
    d = tmp_path / "runs/claude-sonnet/t1/vibe/r0"
    (d / "work/.worktrees/feat").mkdir(parents=True)
    grade = {"k5": {"graded_tree": ".worktrees/feat"}}
    (d / "result.json").write_text(json.dumps({"grade": grade}))
    for name, source, has_work in (
        ("reply-1", "graded", True),
        ("reply-3", "result.json:k5", False),
        ("reply-2", "graded", False),  # its export is gone: nothing to measure
        ("k10-reply-7", "graded", True),
    ):
        p = d / "snapshots" / name
        p.mkdir(parents=True)
        (p / "grade.json").write_text(json.dumps({"source": source, "grade": {}}))
        if has_work:
            (p / "work").mkdir()
    trees = C.unit_trees(d)
    assert trees == [
        ("k5", d / "work/.worktrees/feat"),
        ("k10-reply-7", d / "snapshots/k10-reply-7/work"),
        ("reply-1", d / "snapshots/reply-1/work"),
    ]
    assert C.unit_trees(d, points=False) == [("k5", d / "work/.worktrees/feat")]
    (d / "result.json").write_text(json.dumps({"grade": {}}))
    assert C.unit_trees(d) == []  # ungraded unit


def test_run_all_goes_one_tree_at_a_time_and_keeps_going_after_a_failure(tmp_path):
    out = tmp_path / "out"
    seen = []
    for task in ("t1", "t2"):
        d = out / "runs/claude-sonnet" / task / "vibe/r0"
        (d / "work").mkdir(parents=True)
        (d / "result.json").write_text(json.dumps({"grade": {"k5": {}}}))

    def measure(tree, dest, *, name):
        seen.append((tree, dest.name))
        if "t1" in str(tree):
            raise RuntimeError("uv sync failed")
        return {"status": "measured"}

    lines = C.run_all(out, measure=measure)
    assert [s[1] for s in seen] == ["coverage-k5.json", "coverage-k5.json"]
    assert "error" in lines[0] and "measured" in lines[1]
