"""Grading must leave no app process behind (2026-11-29: 27 app processes alive 2-23 h).

Every test uses real throwaway processes (sh, sleep, python) standing in for the app."""

import os
import signal
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from sdlc_harness.b3 import appstack, procs

# a child that ignores SIGTERM, as react-router-serve / uvicorn waiting on open connections
STUBBORN = f"{sys.executable} -c 'import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(600)'"


def _alive(pid: int) -> bool:
    st = procs._stat(pid)
    return st is not None


def _wait_pidfile(f: Path) -> int:
    for _ in range(200):
        if f.exists() and f.read_text().strip():
            return int(f.read_text().split()[0])
        time.sleep(0.05)
    raise AssertionError(f"{f} never written")


def _wait_dead(pid: int, timeout: float = 10) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if not _alive(pid):
            return True
        time.sleep(0.05)
    return False


@pytest.fixture
def cleanup():
    pids: list[int] = []
    yield pids
    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def test_kill_group_kills_a_stubborn_child_after_the_leader_exits_on_sigterm(tmp_path, cleanup):
    """The leak: `uv run` / npm exit on SIGTERM, their server ignores it, nobody SIGKILLs."""
    pidfile = tmp_path / "child"
    leader = subprocess.Popen(
        ["sh", "-c", f"{STUBBORN} & echo $! > {pidfile}; wait"], start_new_session=True
    )
    child = _wait_pidfile(pidfile)
    cleanup.append(child)
    time.sleep(0.3)  # the child has installed its SIG_IGN
    procs.kill_group(leader, grace=0.5)
    assert leader.poll() is not None
    assert _wait_dead(child)


def test_kill_group_works_when_the_leader_is_already_gone(tmp_path, cleanup):
    pidfile = tmp_path / "child"
    leader = subprocess.Popen(
        ["sh", "-c", f"sleep 600 & echo $! > {pidfile}"], start_new_session=True
    )
    child = _wait_pidfile(pidfile)
    cleanup.append(child)
    leader.wait()
    procs.kill_group(leader, grace=0.5)
    assert _wait_dead(child)


def test_kill_group_kills_a_process_that_left_the_group_but_not_the_session(tmp_path, cleanup):
    pidfile = tmp_path / "child"
    code = f"import os, time; os.setpgid(0, 0); open({str(pidfile)!r}, 'w').write(str(os.getpid())); time.sleep(600)"
    leader = subprocess.Popen(
        ["sh", "-c", f'{sys.executable} -c "{code}" & wait'], start_new_session=True
    )
    child = _wait_pidfile(pidfile)
    cleanup.append(child)
    assert procs._stat(child).pgrp != leader.pid
    procs.kill_group(leader, grace=0.5)
    assert _wait_dead(child)


def test_kill_under_stops_processes_working_in_the_tree_only(tmp_path, cleanup):
    """A tester's `npm run dev &` leaves the session: found by its working directory."""
    tree, other = tmp_path / "repo", tmp_path / "other"
    (tree / "frontend").mkdir(parents=True)
    other.mkdir()
    inside = subprocess.Popen(["setsid", "sleep", "600"], cwd=tree / "frontend")
    outside = subprocess.Popen(["sleep", "600"], cwd=other)
    cleanup += [inside.pid, outside.pid]
    time.sleep(0.2)
    found = procs.kill_under(tree, grace=0.5)
    assert inside.pid in found and outside.pid not in found
    assert inside.wait(timeout=10) is not None
    assert outside.poll() is None


def test_kill_under_never_kills_the_caller(tmp_path):
    tree = Path.cwd()
    assert os.getpid() not in procs.under(tree)


def test_run_kills_the_whole_session_on_timeout(tmp_path, cleanup):
    pidfile = tmp_path / "child"
    with pytest.raises(subprocess.TimeoutExpired):
        procs.run(["sh", "-c", f"sleep 600 & echo $! > {pidfile}; wait"], tmp_path, timeout=1)
    child = _wait_pidfile(pidfile)
    cleanup.append(child)
    assert _wait_dead(child)


def test_run_leaves_no_server_behind_a_finished_command(tmp_path, cleanup):
    pidfile = tmp_path / "child"
    r = procs.run(
        ["sh", "-c", f"sleep 600 >/dev/null 2>&1 & echo $! > {pidfile}; echo done"],
        tmp_path,
        timeout=30,
    )
    assert r.returncode == 0 and r.stdout.strip() == "done"
    child = _wait_pidfile(pidfile)
    cleanup.append(child)
    assert _wait_dead(child)


# --- appstack ---------------------------------------------------------------------------------


def _fake_infra(monkeypatch, tmp_path):
    monkeypatch.setattr(appstack, "_compose", lambda *a, **k: "")
    monkeypatch.setattr(appstack, "_host_port", lambda *a, **k: 1)
    monkeypatch.setattr(appstack, "_wait_http", lambda *a, **k: None)
    monkeypatch.setattr(appstack, "_down", lambda project: None)
    monkeypatch.setattr(appstack, "FE_BUILD_CACHE", None)
    monkeypatch.setattr(appstack, "_PROCS", {})
    monkeypatch.setattr(appstack, "_TREES", {})
    base = tmp_path / "base"
    (base / "backend/tests/e2e").mkdir(parents=True)
    (base / "frontend/tests/e2e").mkdir(parents=True)
    (base / "frontend/tests/e2e/proxy.ts").write_text("")
    work = tmp_path / "work"
    (work / "backend").mkdir(parents=True)
    (work / "frontend").mkdir(parents=True)
    return base, work


def _stubborn_spawns(monkeypatch, tmp_path) -> list[Path]:
    """Every app command becomes a leader that exits on SIGTERM over a child that ignores it."""
    files: list[Path] = []
    real = appstack._spawn

    def spawn(cmd, cwd, env, log, project):
        f = tmp_path / f"child-{len(files)}"
        files.append(f)
        real(["sh", "-c", f"{STUBBORN} & echo $! > {f}; wait"], cwd, env, log, project)

    monkeypatch.setattr(appstack, "_spawn", spawn)
    monkeypatch.setattr(procs, "GRACE_S", 0.5)
    return files


def test_stop_stack_leaves_no_app_process(tmp_path, monkeypatch, cleanup):
    base, work = _fake_infra(monkeypatch, tmp_path)
    files = _stubborn_spawns(monkeypatch, tmp_path)
    stack = appstack.start_stack(work, "leak", tmp_path / "logs", timeout_s=20, base=base)
    children = [_wait_pidfile(f) for f in files]
    cleanup += children
    assert len(children) == 3 and all(map(_alive, children))
    time.sleep(0.3)
    appstack.stop_stack(stack)
    assert all(_wait_dead(c) for c in children)
    assert appstack._PROCS == {} and appstack._TREES == {}


def test_failed_start_leaves_no_app_process(tmp_path, monkeypatch, cleanup):
    base, work = _fake_infra(monkeypatch, tmp_path)
    files = _stubborn_spawns(monkeypatch, tmp_path)
    calls = []

    def wait_http(url, deadline, project, what):
        calls.append(what)
        if what == "backend health":
            raise appstack.StackStartError("backend health never answered")

    monkeypatch.setattr(appstack, "_wait_http", wait_http)
    with pytest.raises(appstack.StackStartError):
        appstack.start_stack(work, "fail", tmp_path / "logs", timeout_s=20, base=base)
    children = [_wait_pidfile(f) for f in files]
    cleanup += children
    assert all(_wait_dead(c) for c in children)


def test_start_stack_first_stops_stale_processes_in_its_tree(tmp_path, monkeypatch, cleanup):
    """A grader killed with SIGKILL leaves its app; the next start for that tree stops it."""
    base, work = _fake_infra(monkeypatch, tmp_path)
    monkeypatch.setattr(appstack, "_spawn", lambda *a, **k: None)
    stale = subprocess.Popen(["setsid", "sleep", "600"], cwd=work / "frontend")
    elsewhere = subprocess.Popen(["sleep", "600"], cwd=tmp_path)
    cleanup += [stale.pid, elsewhere.pid]
    time.sleep(0.2)
    stack = appstack.start_stack(work, "stale", tmp_path / "logs", timeout_s=20, base=base)
    assert stale.wait(timeout=10) is not None
    assert elsewhere.poll() is None
    appstack.stop_stack(stack)


def test_stop_stack_stops_what_a_tester_started_in_the_tree(tmp_path, monkeypatch, cleanup):
    base, work = _fake_infra(monkeypatch, tmp_path)
    monkeypatch.setattr(appstack, "_spawn", lambda *a, **k: None)
    stack = appstack.start_stack(work, "tester", tmp_path / "logs", timeout_s=20, base=base)
    dev = subprocess.Popen(["setsid", "sleep", "600"], cwd=work / "frontend")  # npm run dev &
    cleanup.append(dev.pid)
    time.sleep(0.2)
    appstack.stop_stack(stack)
    assert dev.wait(timeout=10) is not None


def test_stop_all_stops_app_processes_and_trees_of_every_live_stack(tmp_path, monkeypatch, cleanup):
    base, work = _fake_infra(monkeypatch, tmp_path)
    files = _stubborn_spawns(monkeypatch, tmp_path)
    appstack.start_stack(work, "live", tmp_path / "logs", timeout_s=20, base=base)
    children = [_wait_pidfile(f) for f in files]
    dev = subprocess.Popen(["setsid", "sleep", "600"], cwd=work)
    cleanup += [*children, dev.pid]
    time.sleep(0.3)
    assert appstack.stop_all() == ["b3-live"]
    assert all(_wait_dead(c) for c in [*children, dev.pid])


GRADER = """
import sys, time
from pathlib import Path
from sdlc_harness.b3 import appstack, cli, procs

procs.GRACE_S = 0.5
work, pidfile = Path(sys.argv[1]), sys.argv[2]
appstack._down = lambda project: None
with cli.signal_cleanup():
    appstack._spawn(["sh", "-c", sys.argv[3] + " & echo $! > " + pidfile + "; wait"],
                    work, {}, work / "app.log", "b3-grading")
    time.sleep(600)  # a tester session runs on
"""


def test_sigterm_to_a_grader_stops_its_app(tmp_path, cleanup):
    """regrade_unit.py had no signal handler: a killed regrade left its app running."""
    work = tmp_path / "repo"
    work.mkdir()
    script = tmp_path / "grader.py"
    script.write_text(textwrap.dedent(GRADER))
    pidfile = tmp_path / "child"
    proc = subprocess.Popen([sys.executable, str(script), str(work), str(pidfile), STUBBORN])
    try:
        child = _wait_pidfile(pidfile)
        cleanup.append(child)
        time.sleep(0.5)
        proc.send_signal(signal.SIGTERM)
        assert proc.wait(timeout=60) == 143
    finally:
        proc.kill()
    assert _wait_dead(child)


# --- judge sessions, regression suites, smoke ---------------------------------------------------


def test_a_judge_session_leaves_nothing_behind(tmp_path, cleanup):
    """A tester session's background server that left the session's group is stopped when the
    session ends."""
    from sdlc_harness.b3 import opus

    pidfile = tmp_path / "child"
    code = f"import os, time; os.setpgid(0, 0); open({str(pidfile)!r}, 'w').write(str(os.getpid())); time.sleep(600)"
    fake_claude = (
        f'{sys.executable} -c "{code}" >/dev/null 2>&1 & '
        'sleep 0.5; echo \'{"type":"result","result":"ok"}\''
    )
    m = opus.OpusModel(
        home_env=lambda scratch: {"HOME": str(scratch)}, prefix=("sh", "-c", fake_claude, "x")
    )
    assert m("p", tools=True, cwd=tmp_path, log=tmp_path / "s.jsonl") == "ok"
    child = _wait_pidfile(pidfile)
    cleanup.append(child)
    assert _wait_dead(child)


def test_regression_suite_timeout_kills_the_whole_suite(tmp_path, cleanup):
    from sdlc_harness.b3 import regression

    pidfile = tmp_path / "child"
    with pytest.raises(regression.SuiteTimeout):
        regression._exec(["sh", "-c", f"sleep 600 & echo $! > {pidfile}; wait"], tmp_path, 1)
    child = _wait_pidfile(pidfile)
    cleanup.append(child)
    assert _wait_dead(child)


def test_smoke_observer_stops_what_the_smoke_tester_started(tmp_path, monkeypatch, cleanup):
    from sdlc_harness.b3 import wiring

    started = []

    def observe_smoke(stack, blinded, smoke, out, *, model):
        p = subprocess.Popen(["setsid", "sleep", "600"], cwd=blinded)
        started.append(p)
        cleanup.append(p.pid)
        time.sleep(0.2)
        raise RuntimeError("smoke failed")

    monkeypatch.setattr(wiring, "observe_smoke", observe_smoke)
    monkeypatch.setattr(wiring, "blind_copy", lambda repo, base, dest: dest.mkdir() or dest)
    with pytest.raises(RuntimeError):
        wiring._observe(tmp_path)(None, tmp_path, "smoke", tmp_path / "out")
    assert started[0].wait(timeout=10) is not None
