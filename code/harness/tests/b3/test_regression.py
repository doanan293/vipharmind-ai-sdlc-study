import json
import shutil
import sys
from pathlib import Path

import pytest

from sdlc_harness.b3 import regression
from sdlc_harness.b3.regression import (
    SuiteTimeout,
    check_regression,
    parse_pytest,
    parse_vitest,
    run_suites,
    select_regression,
)

DATA = Path(__file__).parent / "data"


def test_parses_pytest_and_vitest_ids():
    py = parse_pytest((DATA / "pytest_rA.txt").read_text())
    assert py == {
        "backend::tests/test_api.py::test_ok": True,
        "backend::tests/test_api.py::test_param[a - b]": True,
        "backend::tests/test_api.py::test_param[c]": True,
        "backend::tests/test_api.py::TestCart::test_total": True,
        "backend::tests/test_api.py::test_bad": False,
    }
    err = parse_pytest((DATA / "pytest_collection_error.txt").read_text())
    assert err == {"backend::tests/test_broken.py": False}
    root = Path("/home/andv/personal/vipharmind-clean/frontend")
    fe = parse_vitest((DATA / "vitest.json").read_text(), root)
    assert fe == {
        "frontend::app/lib/phone.test.ts > phoneSchema > 0912345678 becomes E.164": True,
        "frontend::app/lib/phone.test.ts > phoneSchema > 0912 345 678 becomes E.164": True,
        "frontend::app/lib/phone.test.ts > phoneSchema > 091.234.5678 becomes E.164": False,
    }


A = "backend::tests/a.py::t1"
B = "backend::tests/a.py::t2"
C = "backend::tests/b.py::t3"


def test_select_keeps_only_tests_stable_in_both():
    base = [{A: True, B: True, C: True}, {A: True, B: False, C: True}]
    ref = [{A: True, B: True, C: True}, {A: True, C: False}]
    assert select_regression(base, ref, set()) == [A]


def test_select_drops_touched_files():
    run = [{A: True, C: True, "frontend::app/x.test.tsx > s > t": True}]
    out = select_regression(run, run, {"backend/tests/b.py", "frontend/app/x.test.tsx"})
    assert out == [A]
    # a bare suite-relative path is not a root-relative path: nothing dropped
    assert len(select_regression(run, run, {"tests/b.py"})) == 3


def _fake_exec(cmd, cwd, timeout_s):
    if cmd[0] == "uv":
        assert not (cwd / ".venv").exists()  # copy must not carry the work venv
        cmd = [sys.executable, "-m", "pytest", *cmd[3:]]
        return regression.subprocess.run(
            cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout_s
        ).stdout
    raise AssertionError(cmd)


def test_check_uses_base_tests_not_agent_edits(tmp_path, monkeypatch):
    base = tmp_path / "base"
    (base / "backend/tests").mkdir(parents=True)
    (base / "backend/tests/test_a.py").write_text("def test_a():\n    assert 1 + 1 == 2\n")
    (base / "backend/tests/test_b.py").write_text("def test_b():\n    assert True\n")
    work = tmp_path / "work"
    shutil.copytree(base, work)
    (work / "backend/tests/test_a.py").write_text("def test_a():\n    assert True\n")
    (work / "backend/tests/test_b.py").write_text("def test_b():\n    assert True\n")
    (work / "backend/tests/test_new.py").write_text("def test_new():\n    assert False\n")
    (work / "backend/app.py").write_text("x = 1\n")
    (work / "backend/.venv").mkdir()
    (work / "backend/.venv/pyvenv.cfg").write_text("home = /nowhere\n")
    monkeypatch.setattr(regression, "_exec", _fake_exec)
    ids = [
        "backend::tests/test_a.py::test_a",
        "backend::tests/test_b.py::test_b",
        "backend::tests/test_gone.py::test_gone",
    ]
    assert check_regression(work, base, ids) == [
        "backend::tests/test_gone.py::test_gone",
    ]
    # work itself untouched
    assert "assert True" in (work / "backend/tests/test_a.py").read_text()
    assert (work / "backend/tests/test_new.py").exists()

    # a base test that really fails is reported
    (base / "backend/tests/test_a.py").write_text("def test_a():\n    assert 1 == 2\n")
    assert "backend::tests/test_a.py::test_a" in check_regression(work, base, ids)


def _vitest_exec(seen):
    """Fake exec for vitest: records the test files it sees, writes --outputFile."""

    def fake(cmd, cwd, timeout_s):
        assert cmd[0] == "npx"
        out = next(c.split("=", 1)[1] for c in cmd if c.startswith("--outputFile="))
        files = sorted(p.relative_to(cwd).as_posix() for p in cwd.rglob("*.test.*"))
        seen.update({f: (cwd / f).read_text() for f in files})
        results = [
            {
                "name": str(cwd / f),
                "status": "passed",
                "assertionResults": [{"ancestorTitles": ["S"], "title": "t", "status": "passed"}],
            }
            for f in files
        ]
        Path(out).write_text(json.dumps({"testResults": results}))
        return f"JSON report written to {out}\n"  # nothing parseable on stdout

    return fake


def test_check_replaces_frontend_tests_from_base(tmp_path, monkeypatch):
    base, work = tmp_path / "base", tmp_path / "work"
    for root in (base, work):
        (root / "frontend/app/components").mkdir(parents=True)
        (root / "frontend/tests").mkdir()
    (base / "frontend/app/components/a.test.tsx").write_text("base-a")
    (base / "frontend/tests/u.test.ts").write_text("base-u")
    (base / "frontend/app/b.test.ts").write_text("base-b")
    (work / "frontend/app/components/a.test.tsx").write_text("agent-a")
    (work / "frontend/app/components/new.test.tsx").write_text("agent-new")
    (work / "frontend/app/b.ts").write_text("src")
    (work / "frontend/node_modules").mkdir()
    seen: dict[str, str] = {}
    monkeypatch.setattr(regression, "_exec", _vitest_exec(seen))
    ids = [
        "frontend::app/components/a.test.tsx > S > t",
        "frontend::tests/u.test.ts > S > t",
        "frontend::app/b.test.ts > S > t",
        "frontend::app/components/new.test.tsx > S > t",
    ]
    assert check_regression(work, base, ids) == [ids[3]]
    assert seen == {
        "app/b.test.ts": "base-b",
        "app/components/a.test.tsx": "base-a",
        "tests/u.test.ts": "base-u",
    }
    assert (work / "frontend/app/components/a.test.tsx").read_text() == "agent-a"


def test_run_suites_reads_vitest_output_file(tmp_path, monkeypatch):
    (tmp_path / "frontend/app").mkdir(parents=True)
    (tmp_path / "frontend/app/x.test.ts").write_text("")
    monkeypatch.setattr(regression, "_exec", _vitest_exec({}))
    assert run_suites(tmp_path) == {"frontend::app/x.test.ts > S > t": True}


def test_timeout_is_surfaced(tmp_path, monkeypatch):
    (tmp_path / "backend").mkdir()

    def boom(cmd, cwd, timeout_s):
        raise SuiteTimeout(cmd)

    monkeypatch.setattr(regression, "_exec", boom)
    with pytest.raises(SuiteTimeout):
        run_suites(tmp_path)
    with pytest.raises(SuiteTimeout):
        check_regression(tmp_path, tmp_path, ["backend::x"])


def test_select_refuses_an_empty_run():
    import pytest

    from sdlc_harness.b3.regression import select_regression

    with pytest.raises(ValueError):
        select_regression(
            [{"backend::tests/a.py::t": True}, {}], [{"backend::tests/a.py::t": True}], set()
        )


def test_prepare_deps_runs_uv_sync_and_npm_ci(tmp_path, monkeypatch):
    from sdlc_harness.b3 import regression

    (tmp_path / "uv.lock").write_text("")
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "package-lock.json").write_text("{}")
    calls = []
    monkeypatch.setattr(regression, "_run_checked", lambda cmd, cwd: calls.append((cmd[0], cwd)))
    regression.prepare_deps(tmp_path)
    assert ("uv", tmp_path) in calls and ("npm", tmp_path / "frontend") in calls


def test_prepare_deps_without_python_installs_only_node_modules(tmp_path, monkeypatch):
    from sdlc_harness.b3 import regression

    (tmp_path / "uv.lock").write_text("")
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "package-lock.json").write_text("{}")
    calls = []
    monkeypatch.setattr(regression, "_run_checked", lambda cmd, cwd: calls.append((cmd[0], cwd)))
    regression.prepare_deps(tmp_path, python=False)
    assert calls == [("npm", tmp_path / "frontend")]


def test_check_regression_syncs_python_deps_in_the_copy(tmp_path, monkeypatch):
    from sdlc_harness.b3 import regression

    work = tmp_path / "work"
    (work / "backend").mkdir(parents=True)
    (work / "uv.lock").write_text("")
    base = tmp_path / "base"
    (base / "backend" / "tests").mkdir(parents=True)
    synced = []
    monkeypatch.setattr(regression, "_run_checked", lambda cmd, cwd: synced.append((cmd[:2], cwd)))
    monkeypatch.setattr(regression, "run_suites", lambda tree, timeout_s=1800: {"backend::t": True})
    assert regression.check_regression(work, base, ["backend::t"]) == []
    assert synced and synced[0][0] == ["uv", "sync"] and synced[0][1].name == "tree"


def test_exec_keeps_stderr(tmp_path):
    from sdlc_harness.b3 import regression

    out = regression._exec(["sh", "-c", "echo out; echo err 1>&2"], tmp_path, 30)
    assert "out" in out and "err" in out


def test_vitest_names_with_newlines_stay_on_one_line(tmp_path):
    import json

    from sdlc_harness.b3.regression import parse_vitest

    data = {
        "testResults": [
            {
                "name": str(tmp_path / "app/x.test.ts"),
                "assertionResults": [
                    {
                        "ancestorTitles": ["safeNextPath"],
                        "title": "/\n/evil.example -> /chat",
                        "status": "passed",
                    }
                ],
            }
        ]
    }
    ids = list(parse_vitest(json.dumps(data), tmp_path))
    assert ids == ["frontend::app/x.test.ts > safeNextPath > /\\n/evil.example -> /chat"]


def test_run_suites_runs_backend_and_frontend_at_the_same_time(tmp_path, monkeypatch):
    import threading
    import time

    from sdlc_harness.b3 import regression

    (tmp_path / "backend").mkdir()
    (tmp_path / "frontend").mkdir()
    running, peak, lock = [0], [0], threading.Lock()

    def slow_exec(cmd, cwd, timeout_s):
        with lock:
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        time.sleep(0.3)
        with lock:
            running[0] -= 1
        return ""

    monkeypatch.setattr(regression, "_exec", slow_exec)
    regression.run_suites(tmp_path)
    assert peak[0] == 2


def test_failing_regression_tests_are_rerun_alone(tmp_path, monkeypatch):
    from sdlc_harness.b3 import regression

    work, base = tmp_path / "w", tmp_path / "b"
    for t in (work, base):
        (t / "backend" / "tests").mkdir(parents=True)
    calls = []
    first = {
        "backend::tests/a.py::t1": False,
        "backend::tests/a.py::t2": False,
        "backend::tests/b.py::t3": True,
    }

    def fake_run_suites(tree, timeout_s=1800):
        return dict(first)

    def fake_exec(cmd, cwd, timeout_s):
        calls.append(cmd)
        # on the rerun t1 passes (a flake), t2 fails again (a real regression)
        return "PASSED tests/a.py::t1\nFAILED tests/a.py::t2 - boom\n"

    monkeypatch.setattr(regression, "run_suites", fake_run_suites)
    monkeypatch.setattr(regression, "_exec", fake_exec)
    monkeypatch.setattr(regression, "_run_checked", lambda cmd, cwd: None)
    failing = regression.check_regression(work, base, list(first))
    assert failing == ["backend::tests/a.py::t2"]
    assert "tests/a.py::t1" in calls[0] and "tests/a.py::t2" in calls[0]
    assert "tests/b.py::t3" not in calls[0]
    # t2 still fails: a second rerun of t2 alone (REGRESSION_RERUNS = 2)
    assert len(calls) == 2 and "tests/a.py::t1" not in calls[1] and "tests/a.py::t2" in calls[1]


def _tree(root, lock="{}"):
    (root / "frontend").mkdir(parents=True)
    (root / "frontend" / "package-lock.json").write_text(lock)
    return root


def test_host_trees_with_the_same_lock_share_node_modules(tmp_path, monkeypatch):
    """Calibration and regression trees share one npm install per lock (hardlinks)."""
    from sdlc_harness.b3 import regression

    calls = []

    def fake_npm(cmd, cwd):
        calls.append((cmd[0], cwd))
        (cwd / "node_modules" / "pkg").mkdir(parents=True)
        (cwd / "node_modules" / "pkg" / "index.js").write_text("x")

    monkeypatch.setattr(regression, "_run_checked", fake_npm)
    cache = tmp_path / "nm-cache"
    a = _tree(tmp_path / "a")
    b = _tree(tmp_path / "b")
    regression.prepare_deps(a, npm_cache=cache)
    regression.prepare_deps(b, npm_cache=cache)
    assert [c for c in calls if c[0] == "npm"] == [("npm", a / "frontend")]  # one install
    fa = a / "frontend" / "node_modules" / "pkg" / "index.js"
    fb = b / "frontend" / "node_modules" / "pkg" / "index.js"
    assert fb.read_text() == "x" and fa.stat().st_ino == fb.stat().st_ino  # hardlinked
    assert (b / "frontend" / "node_modules" / ".b3-lock").is_file()  # the app-start stamp


def test_a_different_lock_installs_again(tmp_path, monkeypatch):
    from sdlc_harness.b3 import regression

    calls = []

    def fake_npm(cmd, cwd):
        calls.append(cwd)
        (cwd / "node_modules").mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(regression, "_run_checked", fake_npm)
    cache = tmp_path / "nm-cache"
    regression.prepare_deps(_tree(tmp_path / "a", "{}"), npm_cache=cache)
    regression.prepare_deps(_tree(tmp_path / "b", '{"x": 1}'), npm_cache=cache)
    assert len(calls) == 2


def test_agent_trees_get_a_private_copy_of_the_cached_install(tmp_path, monkeypatch):
    """With a sandbox the cached node_modules is copied, never linked: an agent may change it."""
    from sdlc_harness.b3 import regression

    cache = tmp_path / "nm-cache"
    seed = _tree(tmp_path / "seed")
    monkeypatch.setattr(
        regression,
        "_run_checked",
        lambda cmd, cwd: (
            (cwd / "node_modules" / "p").mkdir(parents=True)
            or (cwd / "node_modules" / "p" / "i.js").write_text("x")
        ),
    )
    regression.prepare_deps(seed, npm_cache=cache)

    class Sb:
        def __init__(self) -> None:
            self.ran: list = []

        def run(self, cmd, tree, cwd):
            self.ran.append(cmd)

    sb = Sb()
    agent = _tree(tmp_path / "agent")
    regression.prepare_deps(agent, sb, npm_cache=cache)
    assert not any(c[0] == "npm" for c in sb.ran)  # no npm ci in the container
    f = agent / "frontend" / "node_modules" / "p" / "i.js"
    assert f.read_text() == "x"
    assert f.stat().st_ino != (seed / "frontend" / "node_modules" / "p" / "i.js").stat().st_ino


def test_a_failing_regression_test_gets_two_reruns(tmp_path, monkeypatch):
    """Pilot 6: a Qdrant test failed its run and its one rerun under load (2026-11-27)."""
    from sdlc_harness.b3 import regression

    work, base = tmp_path / "w", tmp_path / "b"
    for t in (work, base):
        (t / "backend" / "tests").mkdir(parents=True)
    calls = []

    def fake_exec(cmd, cwd, timeout_s):
        calls.append(cmd)
        return "FAILED tests/a.py::t1 - slow\n" if len(calls) == 1 else "PASSED tests/a.py::t1\n"

    monkeypatch.setattr(
        regression, "run_suites", lambda tree, timeout_s=1800: {"backend::tests/a.py::t1": False}
    )
    monkeypatch.setattr(regression, "_exec", fake_exec)
    monkeypatch.setattr(regression, "_run_checked", lambda cmd, cwd: None)
    assert regression.check_regression(work, base, ["backend::tests/a.py::t1"]) == []
    assert len(calls) == 2


def test_reference_runs_are_computed_once_per_clean_sha(tmp_path, monkeypatch):
    """Every task's reference tree is the same clean tree: its suite runs are shared."""
    from sdlc_harness.b3 import regression

    calls = []

    def fake_run_suites(tree, timeout_s=1800):
        calls.append(tree)
        return {"backend::tests/a.py::t": True}

    monkeypatch.setattr(regression, "run_suites", fake_run_suites)
    made = []

    def make_ref():
        made.append(1)
        return tmp_path / "ref"

    cache = tmp_path / "ref-runs"
    a = regression.reference_runs("sha1", 3, make_ref, cache)
    b = regression.reference_runs("sha1", 3, make_ref, cache)
    assert a == b and len(a) == 3
    assert len(calls) == 3 and len(made) == 1  # the second task reuses the saved runs
    regression.reference_runs("sha2", 3, make_ref, cache)
    assert len(calls) == 6  # another clean commit runs again
