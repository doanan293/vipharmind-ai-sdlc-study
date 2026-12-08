from pathlib import Path

import pytest

from sdlc_harness.b3 import wiring
from sdlc_harness.b3.orchestrate import Quota
from sdlc_harness.b3.protocol import B3Unit, BranchResult, RunResult


@pytest.fixture(autouse=True)
def _no_quality(monkeypatch):
    """Quality gates and the code review run real tools; tested in test_quality.py."""
    monkeypatch.setattr(wiring, "_quality", lambda *a, **k: {"static_errors": 0})


def _cfg(tmp_path: Path) -> wiring.Config:
    return wiring.Config(
        vipharmind=tmp_path / "vp",
        tasks_dir=tmp_path / "tasks",
        out_root=tmp_path / "out",
        cohorts={
            "claude-haiku": wiring.CohortCfg("claude", "claude-haiku-5-5", "medium"),
            "codex-luna": wiring.CohortCfg("codex", "gpt-6-luna", "medium"),
        },
    )


@pytest.fixture
def stub(monkeypatch, tmp_path):
    task = type("T", (), {"regression": ("backend::t",), "items": ()})()
    monkeypatch.setattr(wiring, "_task", lambda cfg, tid: task)
    monkeypatch.setattr(wiring.removal, "build_base", lambda vp, t, dest: dest.mkdir(parents=True))
    monkeypatch.setattr(wiring.regression, "prepare_deps", lambda tree, sandbox=None, **kw: None)
    monkeypatch.setattr(wiring.homes, "assert_outside_home", lambda p: None)
    monkeypatch.setattr(wiring.homes, "prepare_home", lambda *a, **k: {})
    monkeypatch.setattr(wiring, "pooled_opus_runner", lambda *a, **k: None)
    monkeypatch.setattr(wiring, "SimUser", lambda *a, **k: object())
    monkeypatch.setattr(wiring, "graded_items", lambda t: ("a", "b"))
    return monkeypatch


def test_quota_death_becomes_quota_error(stub, tmp_path):
    stub.setattr(
        wiring.protocol,
        "run_protocol",
        lambda *a, **k: RunResult(BranchResult("dead", 2, 3, "quota"), None),
    )
    run_one = wiring.make_run_one(_cfg(tmp_path))
    with pytest.raises(Quota):
        run_one(B3Unit("claude-haiku", "t", "vibe", 0, None), tmp_path / "u", 1)


def test_claude_login_rejected_becomes_quota_error_for_the_next_account(stub, tmp_path):
    stub.setattr(
        wiring.protocol,
        "run_protocol",
        lambda *a, **k: RunResult(BranchResult("dead", 2, 3, "auth"), None),
    )
    run_one = wiring.make_run_one(_cfg(tmp_path))
    with pytest.raises(Quota):
        run_one(B3Unit("claude-haiku", "t", "vibe", 0, None), tmp_path / "u", 1)
    # agy/codex unchanged: a rejected login is a dead run
    res = run_one(B3Unit("codex-luna", "t", "vibe", 0, None), tmp_path / "v", 1)
    assert res["main"]["reason"] == "auth"


def test_agent_sessions_are_opened_with_the_units_account(stub, tmp_path):
    seen = {}

    def run_protocol(unit, task, budget, fork_at, d, deps, **k):
        s = deps.open_session(d, None, None)
        seen["account"] = s.account
        return RunResult(BranchResult("accepted", 1, 1, None), None)

    stub.setattr(wiring.protocol, "run_protocol", run_protocol)
    wiring.make_run_one(_cfg(tmp_path))(
        B3Unit("claude-haiku", "t", "vibe", 0, None), tmp_path / "u", 2
    )
    assert seen["account"] == 2


def test_other_death_is_returned(stub, tmp_path):
    stub.setattr(
        wiring.protocol,
        "run_protocol",
        lambda *a, **k: RunResult(BranchResult("dead", 2, 3, "timeout"), None),
    )
    res = wiring.make_run_one(_cfg(tmp_path))(
        B3Unit("claude-haiku", "t", "vibe", 0, None), tmp_path / "u", 1
    )
    assert res["main"]["status"] == "dead" and res["k10"] is None


def test_running_judge_for_claude_read_judge_for_others(stub, tmp_path):
    calls = []
    stub.setattr(wiring.regression, "check_regression", lambda w, b, ids: [])
    stub.setattr(
        wiring.checker,
        "grade_run",
        lambda *a, **k: (
            calls.append("run") or {"items": {"a": {"verdict": "pass"}, "b": {"verdict": "pass"}}}
        ),
    )
    stub.setattr(
        wiring.checker,
        "read_judge",
        lambda *a, **k: calls.append("read") or {"a": "pass", "b": "fail"},
    )
    stub.setattr(wiring, "blind_copy", lambda w, b, dest: dest)
    grade = wiring.make_grade_one(_cfg(tmp_path))
    r1 = grade(B3Unit("claude-haiku", "t", "vibe", 0, None), tmp_path / "u1")
    r2 = grade(B3Unit("codex-luna", "t", "vibe", 0, None), tmp_path / "u2")
    assert calls == ["run", "read"]
    assert r1["k5"]["passed"] is True and r2["k5"]["passed"] is False


def test_arms_of_one_cell_get_their_own_app_stack(stub, tmp_path):
    """The arms of a cell are graded at the same time; one compose project for both made the
    second stack fail on a container name conflict (main run, content-quotas, 2026-11-28)."""
    seen = []
    stub.setattr(wiring.regression, "check_regression", lambda w, b, ids: [])
    stub.setattr(
        wiring.checker,
        "grade_run",
        lambda *a, run_id, **k: seen.append(run_id) or {"items": {"a": {"verdict": "pass"}}},
    )
    grade = wiring.make_grade_one(_cfg(tmp_path))
    for arm in ("spec", "vibe", "ablation"):
        grade(B3Unit("claude-haiku", "t", arm, 0, None), tmp_path / arm)
    assert len(set(seen)) == 3
    assert not any(arm in rid for rid in seen for arm in ("spec", "vibe", "ablation"))


def test_regression_failure_fails_the_run(stub, tmp_path):
    stub.setattr(wiring.regression, "check_regression", lambda w, b, ids: ["backend::t"])
    stub.setattr(
        wiring.checker,
        "grade_run",
        lambda *a, **k: {"items": {"a": {"verdict": "pass"}, "b": {"verdict": "pass"}}},
    )
    r = wiring.make_grade_one(_cfg(tmp_path))(
        B3Unit("claude-haiku", "t", "vibe", 0, None), tmp_path / "u"
    )
    assert r["k5"]["passed"] is False and r["k5"]["regression_failing"] == ["backend::t"]


def test_cli_dispatches_b3(tmp_path, capsys):
    from sdlc_harness.cli import main

    assert main(["b3", "status", "--out", str(tmp_path)]) == 0


def test_agent_env_keeps_path(stub, tmp_path):
    seen = {}

    def fake_run_protocol(unit, task, budget, fork_at, out, *, deps, **k):
        seen["session"] = deps.open_session(out, None, None)
        return RunResult(BranchResult("accepted", 1, 1), None)

    stub.setattr(wiring.homes, "prepare_home", lambda *a, **k: {"HOME": str(tmp_path / "h")})
    stub.setattr(wiring.protocol, "run_protocol", fake_run_protocol)
    stub.setattr(wiring.session, "open_session", lambda *a, **k: a[4])
    wiring.make_run_one(_cfg(tmp_path))(
        B3Unit("claude-haiku", "t", "vibe", 0, None), tmp_path / "u", 1
    )
    env = seen["session"]
    assert env["HOME"] == str(tmp_path / "h") and "PATH" in env
    # a headless turn waits for its own background work (2026-11-29)
    assert env["CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"] == str(wiring.homes.BG_WAIT_CEILING_MS)


def test_regrade_replaces_results_of_finished_runs(tmp_path, monkeypatch):
    import json

    from sdlc_harness.b3 import cli

    d = tmp_path / "runs" / "claude-haiku" / "t" / "vibe" / "r0"
    d.mkdir(parents=True)
    (d / "result.json").write_text(
        json.dumps(
            {
                "unit": {
                    "cohort": "claude-haiku",
                    "task_id": "t",
                    "arm": "vibe",
                    "rep": 0,
                    "fork_at": None,
                },
                "run": {"main": {}},
                "grade": {"old": 1},
            }
        )
    )
    monkeypatch.setattr(
        cli.wiring, "make_grade_one", lambda cfg: lambda unit, d: {"new": unit.task_id}
    )
    monkeypatch.setattr(
        cli, "load_cohorts", lambda: {"claude-haiku": wiring.CohortCfg("claude", "m", "medium")}
    )
    assert cli.main(["regrade", "--out", str(tmp_path)]) == 0
    assert json.loads((d / "result.json").read_text())["grade"] == {"new": "t"}


def test_grading_twice_starts_from_clean_dirs(stub, tmp_path):
    seen = []
    stub.setattr(wiring.regression, "check_regression", lambda w, b, ids: [])

    def fake_grade_run(
        work, base, items, out, *, records, run_id, tester_sessions=None, start=None
    ):
        assert not out.exists() or not any(out.iterdir())
        out.mkdir(parents=True, exist_ok=True)
        (out / "repo").mkdir()
        records.mkdir(parents=True, exist_ok=True)
        (records / "x").write_text("")
        seen.append(out)
        return {"items": {"a": {"verdict": "pass"}, "b": {"verdict": "pass"}}}

    stub.setattr(wiring.checker, "grade_run", fake_grade_run)
    grade = wiring.make_grade_one(_cfg(tmp_path))
    u = B3Unit("claude-haiku", "t", "vibe", 0, None)
    grade(u, tmp_path / "u")
    grade(u, tmp_path / "u")
    assert len(seen) == 2


def _gate_task(tmp_path, patch="p1"):
    tdir = tmp_path / "taskdir"
    tdir.mkdir(exist_ok=True)
    (tdir / "remove.patch").write_text(patch)
    return type("T", (), {"clean_sha": "abc123", "dir": tdir})()


def test_base_gates_run_once_per_task_on_a_prepared_copy(tmp_path, monkeypatch):
    base = tmp_path / "base"
    (base / "frontend" / "node_modules").mkdir(parents=True)
    (base / "frontend" / "a.ts").write_text("x")
    prepared, gated = [], []

    def prepare(tree, sandbox=None, npm_cache=None, **k):
        assert tree != base and npm_cache == wiring.regression.NPM_CACHE
        assert not (tree / "frontend" / "node_modules").exists()  # a fresh install, not base's
        prepared.append(tree)

    def gates(tree):
        gated.append(tree)
        assert tree in prepared and (tree / "frontend" / "a.ts").exists()
        return {"ruff": {"ok": True, "count": 0}}

    monkeypatch.setattr(wiring.regression, "prepare_deps", prepare)
    monkeypatch.setattr(wiring.quality, "gates", gates)
    cache = tmp_path / "cache"
    task = _gate_task(tmp_path)
    g1 = wiring.base_gates(task, base, cache=cache)
    g2 = wiring.base_gates(task, base, cache=cache)
    assert g1 == g2 == {"ruff": {"ok": True, "count": 0}} and len(gated) == 1
    assert len(list(cache.glob("*.json"))) == 1
    wiring.base_gates(_gate_task(tmp_path, patch="p2"), base, cache=cache)  # new patch: new key
    assert len(gated) == 2


def test_base_gates_tooling_failure_is_not_cached(tmp_path, monkeypatch):
    base = tmp_path / "base"
    base.mkdir()

    def gates(tree):
        raise wiring.quality.GateToolingError("biome-lint: not found")

    monkeypatch.setattr(wiring.regression, "prepare_deps", lambda *a, **k: None)
    monkeypatch.setattr(wiring.quality, "gates", gates)
    cache = tmp_path / "cache"
    with pytest.raises(wiring.quality.GateToolingError):
        wiring.base_gates(_gate_task(tmp_path), base, cache=cache)
    assert not list(cache.glob("*.json"))


def test_regrade_quality_only_keeps_the_review_and_verdicts(tmp_path, monkeypatch):
    import json

    from sdlc_harness.b3 import cli

    d = tmp_path / "runs" / "claude-haiku" / "t" / "vibe" / "r0"
    (d / "work").mkdir(parents=True)
    (d / "k10" / "work").mkdir(parents=True)
    old_q = {"static_errors": 9, "added_by_gate": {"ruff": 9}, "gates_broken": [], "scores": 4}
    grade = {
        "k5": {"passed": True, "quality": dict(old_q)},
        "k10": {"passed": False, "quality": dict(old_q)},
    }
    unit = {"cohort": "claude-haiku", "task_id": "t", "arm": "vibe", "rep": 0, "fork_at": 5}
    (d / "result.json").write_text(json.dumps({"unit": unit, "run": {}, "grade": grade}))
    monkeypatch.setattr(cli.wiring, "_task", lambda cfg, tid: object())
    monkeypatch.setattr(
        cli.wiring, "base_gates", lambda task, base, **k: {"ruff": {"ok": True, "count": 1}}
    )
    monkeypatch.setattr(
        cli.wiring.quality,
        "gates",
        lambda tree: {"ruff": {"ok": False, "count": 3 if tree.parent.name == "k10" else 2}},
    )
    monkeypatch.setattr(
        cli.wiring, "make_grade_one", lambda cfg: pytest.fail("quality-only must not grade")
    )
    monkeypatch.setattr(
        cli, "load_cohorts", lambda: {"claude-haiku": wiring.CohortCfg("claude", "m", "medium")}
    )
    assert cli.main(["regrade", "--quality-only", "--out", str(tmp_path)]) == 0
    g = json.loads((d / "result.json").read_text())["grade"]
    assert g["k5"]["quality"] == {
        "static_errors": 1,
        "added_by_gate": {"ruff": 1},
        "gates_broken": ["ruff"],
        "scores": 4,
    }
    assert g["k10"]["quality"]["static_errors"] == 2 and g["k10"]["passed"] is False


def _git_tree(path: Path, files: dict[str, str]) -> Path:
    import subprocess

    path.mkdir(parents=True)
    g = ["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*g, "init", "-q"], check=True)
    for k, v in files.items():
        (path / k).write_text(v)
    subprocess.run([*g, "add", "-A"], check=True)
    subprocess.run([*g, "commit", "-qm", "x"], check=True)
    return path


def _k10_grader(stub, seen):
    stub.setattr(wiring.regression, "check_regression", lambda w, b, ids: [])

    def fake_grade_run(work, base, items, out, **k):
        seen.append(work)
        return {"items": {"a": {"verdict": "pass"}, "b": {"verdict": "fail"}}}

    stub.setattr(wiring.checker, "grade_run", fake_grade_run)


def test_k10_with_the_same_tree_as_k5_reuses_the_k5_grade(stub, tmp_path):
    seen = []
    _k10_grader(stub, seen)
    d = tmp_path / "u"
    _git_tree(d / "work", {"a.py": "x = 1\n"})
    _git_tree(d / "k10" / "work", {"a.py": "x = 1\n"})
    (d / "work" / "new.py").write_text("y = 2\n")  # uncommitted, in both trees
    (d / "k10" / "work" / "new.py").write_text("y = 2\n")
    r = wiring.make_grade_one(_cfg(tmp_path))(B3Unit("claude-haiku", "t", "spec", 0, 5), d)
    assert seen == [d / "work"]
    assert r["k10"] == {**r["k5"], "same_tree_as_k5": True}
    assert "same_tree_as_k5" not in r["k5"]


def test_k10_with_uncommitted_changes_of_its_own_is_graded(stub, tmp_path):
    seen = []
    _k10_grader(stub, seen)
    d = tmp_path / "u"
    _git_tree(d / "work", {"a.py": "x = 1\n"})
    _git_tree(d / "k10" / "work", {"a.py": "x = 1\n"})
    (d / "k10" / "work" / "a.py").write_text("x = 2\n")  # same HEAD, different work tree
    r = wiring.make_grade_one(_cfg(tmp_path))(B3Unit("claude-haiku", "t", "spec", 0, 5), d)
    assert seen == [d / "work", d / "k10" / "work"]
    assert "same_tree_as_k5" not in r["k10"]


def test_regression_runs_alongside_the_app_grading(stub, tmp_path):
    import threading

    both = threading.Barrier(2, timeout=5)  # breaks if the two run one after the other

    def regression(w, b, ids):
        both.wait()
        return ["backend::t"]

    def grade_run(*a, **k):
        both.wait()
        return {"items": {"a": {"verdict": "pass"}, "b": {"verdict": "pass"}}}

    stub.setattr(wiring.regression, "check_regression", regression)
    stub.setattr(wiring.checker, "grade_run", grade_run)
    r = wiring.make_grade_one(_cfg(tmp_path))(
        B3Unit("claude-haiku", "t", "vibe", 0, None), tmp_path / "u"
    )
    assert r["k5"]["regression_failing"] == ["backend::t"] and r["k5"]["n_pass"] == 2


def test_simulated_user_out_of_quota_requeues_instead_of_ending_dead(stub, tmp_path):
    """Every account out of quota while the simulated user answers: wait and resume (the branch
    resumes by asking the simulated user again), never a dead unit (2026-11-28)."""
    from sdlc_harness.b3.opus import ModelQuotaError

    for kind in ("simuser:quota", "simuser:auth"):
        stub.setattr(
            wiring.protocol,
            "run_protocol",
            lambda *a, k=kind, **kw: RunResult(BranchResult("dead", 2, 3, k), None),
        )
        run_one = wiring.make_run_one(_cfg(tmp_path))
        with pytest.raises(ModelQuotaError):
            run_one(
                B3Unit("claude-haiku", "t", "spec", 0, None), tmp_path / kind.replace(":", "-"), 1
            )


def test_delivered_root_with_cut_deps_install_gets_its_deps_again(tmp_path, monkeypatch):
    """A grade cut while copying node_modules leaves an empty dir; the next grade reinstalls."""
    root = tmp_path / "work"
    (root / "frontend" / "node_modules").mkdir(parents=True)  # empty: the copy was cut
    (root / "frontend" / "package-lock.json").write_text("{}")
    prepared = []

    def prepare(tree, npm_cache=None, **kw):
        prepared.append(tree)
        (tree / "frontend" / "node_modules" / ".bin").mkdir(parents=True)
        (tree / "frontend" / "node_modules" / ".b3-lock").write_text(_lock_hash(tree) + "\n")

    monkeypatch.setattr(wiring.regression, "prepare_deps", prepare)
    assert wiring._delivered(root) == root and prepared == [root]
    assert wiring._delivered(root) == root and prepared == [root]  # installed: left alone


def _lock_hash(tree):
    import hashlib

    return hashlib.sha256((tree / "frontend" / "package-lock.json").read_bytes()).hexdigest()


def test_delivered_root_with_agent_installed_deps_gets_stamped_install(tmp_path, monkeypatch):
    """The agent ran `npm ci` itself (node_modules complete, no .b3-lock stamp): grading installs
    the stamped deps first, else the app start runs `npm ci` in the graded tree, and a stop during
    it leaves node_modules half-installed for the quality gates (2026-12-04, two units)."""
    root = tmp_path / "work"
    (root / "frontend" / "node_modules" / ".bin").mkdir(parents=True)  # agent install, no stamp
    (root / "frontend" / "package-lock.json").write_text("{}")
    prepared = []

    def prepare(tree, npm_cache=None, **kw):
        prepared.append(tree)
        (tree / "frontend" / "node_modules").mkdir(parents=True, exist_ok=True)
        (tree / "frontend" / "node_modules" / ".bin").mkdir(exist_ok=True)
        (tree / "frontend" / "node_modules" / ".b3-lock").write_text(_lock_hash(tree) + "\n")

    monkeypatch.setattr(wiring.regression, "prepare_deps", prepare)
    assert wiring._delivered(root) == root and prepared == [root]
    assert wiring._delivered(root) == root and prepared == [root]  # stamped: left alone
