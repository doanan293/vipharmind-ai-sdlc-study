import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from sdlc_harness.b3 import sandbox
from sdlc_harness.b3.sandbox import Sandbox

TOKEN = "sk-ant-oat01-secret-value"


def _wrap(tmp_path: Path, **env_extra):
    run = tmp_path / "var/tmp/b3/runs/c/t/vibe/r0"
    work, home = run / "work", run / "config" / "home"
    work.mkdir(parents=True)
    home.mkdir(parents=True)
    env = {
        "HOME": str(home),
        "CLAUDE_CONFIG_DIR": str(home / ".claude"),
        "CLAUDE_CODE_OAUTH_TOKEN": TOKEN,
        "PATH": "/home/u/.local/bin:/usr/bin",
        "TMPDIR": "/tmp/claude-1000",
        "UV_CACHE_DIR": "/home/u/.cache/uv",
        "UV_PYTHON_INSTALL_DIR": "/home/u/.local/share/uv/python",
        "LANG": "C.UTF-8",
        **env_extra,
    }
    sb = Sandbox(image="img:1", memory="3g", cpus="1.5", uid=1000, gid=1001)
    argv, client = sb.wrap(
        ["claude", "-p", "--model", "m"], work=work, env=env, name="b3-agent-x", label_dir=run
    )
    return argv, client, work, home, run


def _pairs(argv: list[str], flag: str) -> list[str]:
    return [argv[i + 1] for i, a in enumerate(argv) if a == flag]


def test_wrap_runs_the_cli_in_a_limited_container(tmp_path):
    argv, _, work, _, run = _wrap(tmp_path)
    assert argv[:4] == ["docker", "run", "--rm", "-i"]
    assert argv[-5:] == ["img:1", "claude", "-p", "--model", "m"]
    assert _pairs(argv, "--name") == ["b3-agent-x"]
    assert _pairs(argv, "--label") == ["b3.agent=1", f"b3.dir={run}"]
    assert _pairs(argv, "--user") == ["1000:1001"]
    assert _pairs(argv, "--memory") == ["3g"] == _pairs(argv, "--memory-swap")
    assert _pairs(argv, "--cpus") == ["1.5"]
    assert _pairs(argv, "--network") == ["container:b3dind"]
    assert _pairs(argv, "-w") == [str(work)]
    assert "--privileged" not in argv and _pairs(argv, "--cap-drop") == ["ALL"]


def test_wrap_mounts_only_the_work_tree_home_tmp_and_caches(tmp_path):
    argv, _, work, home, _ = _wrap(tmp_path)
    mounts = _pairs(argv, "-v")
    assert mounts == [
        f"{work}:{work}",
        f"{home}:{home}",
        "b3cache-npm:/b3cache/npm",
        "b3cache-uv:/b3cache/uv",
        f"{home.parent / 'tmp'}:/tmp",
    ]
    assert (home.parent / "tmp").is_dir()
    assert not any("docker.sock" in m for m in mounts)


def test_token_reaches_the_container_by_name_only(tmp_path):
    argv, client, *_ = _wrap(tmp_path)
    assert not any(TOKEN in a for a in argv)
    assert "CLAUDE_CODE_OAUTH_TOKEN" in _pairs(argv, "-e")
    assert client["CLAUDE_CODE_OAUTH_TOKEN"] == TOKEN
    # the docker client itself talks to the host daemon, not the agents' daemon
    assert client.get("DOCKER_HOST") == os.environ.get("DOCKER_HOST")
    assert set(client) <= {*sandbox.client_environ(), "CLAUDE_CODE_OAUTH_TOKEN"}


def test_container_env_drops_host_paths_and_points_at_the_shared_daemon(tmp_path):
    argv, _, _, home, _ = _wrap(tmp_path)
    env = dict(e.split("=", 1) for e in _pairs(argv, "-e") if "=" in e)
    for name in ("PATH", "TMPDIR", "UV_PYTHON_INSTALL_DIR"):
        assert name not in env
    assert env["HOME"] == str(home) and env["LANG"] == "C.UTF-8"
    assert env["UV_CACHE_DIR"] == "/b3cache/uv" and env["npm_config_cache"] == "/b3cache/npm"
    assert env["DOCKER_HOST"] == "tcp://127.0.0.1:2375"
    assert env["TESTCONTAINERS_HOST_OVERRIDE"] == "127.0.0.1"


def test_run_mounts_only_the_tree_and_removes_the_container(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(
        sandbox.subprocess, "run", lambda argv, **k: calls.append((argv, k)) or None
    )
    tree = tmp_path / "tree"
    Sandbox(image="img:1").run(["npm", "ci"], tree, tree / "frontend")
    (argv, kw), (rm, _) = calls
    assert _pairs(argv, "-v")[0] == f"{tree}:{tree}" and len(_pairs(argv, "-v")) == 3
    assert _pairs(argv, "-w") == [str(tree / "frontend")] and argv[-3:] == ["img:1", "npm", "ci"]
    assert kw["check"] is True and kw["stdin"] is subprocess.DEVNULL
    assert rm[:3] == ["docker", "rm", "-f"] and rm[3] == _pairs(argv, "--name")[0]


def test_container_names_are_unique_and_prefixed(tmp_path):
    a = sandbox.container_name("turn", tmp_path)
    b = sandbox.container_name("turn", tmp_path)
    assert a.startswith("b3-agent-turn-") and a != b


def test_agent_containers_filters_by_root(monkeypatch):
    out = "b3-agent-a\t/var/tmp/b3/p2/runs/x\trunning\nb3-agent-b\t/var/tmp/b3/cal/y\texited\n"
    monkeypatch.setattr(
        sandbox, "_docker", lambda *a, **k: subprocess.CompletedProcess(a, 0, out, "")
    )
    assert sandbox.agent_containers() == [
        ("b3-agent-a", "/var/tmp/b3/p2/runs/x", True),
        ("b3-agent-b", "/var/tmp/b3/cal/y", False),
    ]
    assert [n for n, *_ in sandbox.agent_containers(Path("/var/tmp/b3/p2"))] == ["b3-agent-a"]


def test_clean_keeps_dind_workloads_while_an_agent_runs(monkeypatch):
    removed, execs = [], []
    rows = [[("b3-agent-a", "/r/x", False)], [("b3-agent-b", "/s/y", True)]]
    monkeypatch.setattr(sandbox, "agent_containers", lambda root=None: rows.pop(0))
    monkeypatch.setattr(sandbox, "remove_container", removed.append)
    monkeypatch.setattr(sandbox, "dind_exec", lambda *a, **k: execs.append(a))
    res = sandbox.clean(Path("/r"))
    assert removed == ["b3-agent-a"] and execs == [] and res["agent_containers"] == 1


def test_session_runs_each_turn_in_the_sandbox(tmp_path, monkeypatch):
    from sdlc_harness.b3.session import open_session

    bin_dir = Path(__file__).parent / "bin"
    work = tmp_path / "run" / "work"
    work.mkdir(parents=True)
    cfg = tmp_path / "run" / "config" / "home" / ".claude"
    cfg.mkdir(parents=True)
    env = {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(cfg.parent),
        "CLAUDE_CONFIG_DIR": str(cfg),
    }
    seen, removed, swept = [], [], []

    class Fake(Sandbox):
        def wrap(self, cmd, *, work, env, name, label_dir, unit=None):
            seen.append((list(cmd), work, name, label_dir, unit))
            return list(cmd), dict(env)  # run the fake CLI on the host

    monkeypatch.setattr(sandbox, "remove_container", lambda *n: removed.extend(n))
    monkeypatch.setattr(sandbox, "sweep_unit", swept.append)
    s = open_session("claude", "m", "medium", work, env, tmp_path / "run" / "agent", sandbox=Fake())
    turn = s.send("hello")
    assert turn.failed is None and seen[0][0][:2] == ["claude", "-p"]
    assert seen[0][1] == work and seen[0][3] == work.parent and removed == [seen[0][2]]
    # the unit's leftover containers are swept before the turn; its own carry the unit label
    assert swept == [work.parent] and seen[0][4] == work.parent
    assert sandbox.owned_containers() == []
    k10 = s.fork(tmp_path / "run" / "k10")
    assert isinstance(k10.sandbox, Fake) and k10.unit_dir == work.parent
    k10.send("again")
    assert swept[-1] == work.parent and seen[-1][4] == work.parent  # k10 sweeps the same unit


def test_prepare_deps_installs_inside_the_sandbox(tmp_path):
    from sdlc_harness.b3.regression import prepare_deps

    (tmp_path / "backend").mkdir()
    (tmp_path / "backend" / "uv.lock").write_text("")
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "package-lock.json").write_text("{}")
    calls = []

    class Fake:
        def run(self, cmd, tree, cwd):
            calls.append((cmd[:2], tree, cwd))

    prepare_deps(tmp_path, Fake())  # type: ignore[arg-type]
    assert calls == [
        (["uv", "sync"], tmp_path, tmp_path / "backend"),
        (["npm", "ci"], tmp_path, tmp_path / "frontend"),
    ]
    assert (tmp_path / "frontend" / "node_modules" / ".b3-lock").is_file()


@pytest.mark.parametrize("no_docker", [False, True])
def test_b3_run_uses_docker_unless_told_not_to(monkeypatch, tmp_path, no_docker):
    from sdlc_harness.b3 import cli

    started, cfgs = [], []
    monkeypatch.setattr(cli.sandbox, "ensure_infra", lambda sb=None: started.append(sb))
    monkeypatch.setattr(cli.wiring, "make_run_one", lambda cfg: cfgs.append(cfg))
    monkeypatch.setattr(cli.wiring, "make_grade_one", lambda cfg: None)
    monkeypatch.setattr(
        cli.orchestrate, "run_b3", lambda *a, **k: {"done": 0, "skipped": 0, "failed": 0}
    )
    argv = ["run", "t1", "--cohorts", "claude-haiku", "--out", str(tmp_path)]
    assert cli.main(argv + (["--no-docker"] if no_docker else [])) == 0
    assert (cfgs[0].sandbox is None) is no_docker and bool(started) is not no_docker


def test_each_run_gets_its_own_compose_project(tmp_path):
    """The repo's compose file is named `vipharmind`; runs sharing one daemon must not collide."""
    argv, *_ = _wrap(tmp_path)
    names = [
        e.split("=", 1)[1] for e in _pairs(argv, "-e") if e.startswith("COMPOSE_PROJECT_NAME=")
    ]
    assert names == ["b3-agent-x"]
    argv2, *_ = _wrap(tmp_path / "other", COMPOSE_PROJECT_NAME="host-value")
    names2 = [
        e.split("=", 1)[1] for e in _pairs(argv2, "-e") if e.startswith("COMPOSE_PROJECT_NAME=")
    ]
    assert names2 == ["b3-agent-x"]  # never inherited from the host


def test_wrap_labels_the_unit(tmp_path):
    run = tmp_path / "r0"
    (run / "config" / "home").mkdir(parents=True)
    env = {"HOME": str(run / "config" / "home")}
    argv, _ = Sandbox(image="i").wrap(
        ["x"], work=run / "k10" / "work", env=env, name="n", label_dir=run / "k10", unit=run
    )
    assert f"b3.unit={sandbox.unit_key(run)}" in _pairs(argv, "--label")
    assert sandbox.unit_key(run) == sandbox.unit_key(Path(str(run)))


def test_sweep_unit_removes_only_containers_this_process_did_not_start(monkeypatch):
    calls, removed = [], []

    def fake_docker(*args, **kw):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "b3-agent-turn-old\nb3-agent-turn-mine\n", "")

    monkeypatch.setattr(sandbox, "_docker", fake_docker)
    monkeypatch.setattr(sandbox, "remove_container", lambda *n: removed.append(n))
    unit = Path("/var/tmp/b3/main/runs/c/t/spec/r0")
    with sandbox.owned("b3-agent-turn-mine"):
        assert sandbox.sweep_unit(unit) == ["b3-agent-turn-old"]
    assert f"label=b3.unit={sandbox.unit_key(unit)}" in calls[0]
    assert removed == [("b3-agent-turn-old",), ("b3-agent-turn-mine",)]


def test_owned_removes_the_container_however_the_run_ends(monkeypatch):
    removed = []
    monkeypatch.setattr(sandbox, "remove_container", lambda *n: removed.extend(n))
    with pytest.raises(KeyboardInterrupt), sandbox.owned("a"):
        assert sandbox.owned_containers() == ["a"]
        raise KeyboardInterrupt
    assert removed == ["a"] and sandbox.owned_containers() == []


def test_stop_owned_removes_every_running_container(monkeypatch):
    removed = []
    monkeypatch.setattr(sandbox, "remove_container", lambda *n: removed.append(n))
    sandbox._OWNED.update({"b", "a"})
    try:
        assert sandbox.stop_owned() == ["a", "b"]
    finally:
        sandbox._OWNED.clear()
    assert removed == [("a", "b")]


FAKE_DOCKER = """#!/usr/bin/env python3
import json, os, sys, time
# the client gets only client_environ(): the log is found from the script's own place
log = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "calls.jsonl")
with open(log, "a") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "pid": os.getpid()}) + "\\n")
if sys.argv[1] == "run":
    print(json.dumps({"type": "system", "subtype": "init", "session_id": "s1"}), flush=True)
    time.sleep(600)  # an agent turn that runs on
"""

RUNNER = """
import signal, sys, threading
from pathlib import Path
from sdlc_harness.b3 import cli
from sdlc_harness.b3.sandbox import Sandbox
from sdlc_harness.b3.session import open_session

unit = Path(sys.argv[1])
home = unit / "config" / "home"
s = open_session("claude", "m", "medium", unit / "work", {"HOME": str(home)}, unit / "logs",
                 sandbox=Sandbox(image="img:1"), unit_dir=unit)
signal.signal(signal.SIGTERM, cli._on_signal)  # as cmd_run installs it
t = threading.Thread(target=s.send, args=("hi",), daemon=True)  # an orchestrator worker
t.start()
t.join()
sys.exit(0)
"""


def _calls(d: Path) -> list[dict]:
    f = d / "calls.jsonl"
    return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []


def test_sigterm_removes_the_runners_containers_and_exits_143(tmp_path):
    """A killed runner used to leave its `docker run` client and container working on."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "docker").write_text(FAKE_DOCKER)
    (bin_dir / "docker").chmod(0o755)
    unit = tmp_path / "r0"
    (unit / "work").mkdir(parents=True)
    (unit / "config" / "home").mkdir(parents=True)
    script = tmp_path / "runner.py"
    script.write_text(RUNNER)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    proc = subprocess.Popen([sys.executable, str(script), str(unit)], env=env)
    try:
        for _ in range(300):
            if any(c["argv"][0] == "run" for c in _calls(tmp_path)):
                break
            time.sleep(0.05)
        else:
            raise AssertionError("the turn never started")
        proc.send_signal(signal.SIGTERM)
        assert proc.wait(timeout=60) == 143
    finally:
        proc.kill()
    calls = _calls(tmp_path)
    ps, run = calls[0], next(c for c in calls if c["argv"][0] == "run")
    assert ps["argv"][:2] == ["ps", "-a"]  # the sweep before the turn
    name = run["argv"][run["argv"].index("--name") + 1]
    assert f"b3.unit={sandbox.unit_key(unit)}" in run["argv"]
    assert any(c["argv"][:2] == ["rm", "-f"] and name in c["argv"] for c in calls)
    with pytest.raises(ProcessLookupError):  # the docker client was killed too
        os.kill(run["pid"], 0)
    assert not (unit / "logs" / "turn-01" / "meta.json").exists()  # resent on resume


def test_shutdown_stops_new_turns_first_then_everything_the_runner_started(monkeypatch):
    from sdlc_harness.b3 import cli

    order = []
    monkeypatch.setattr(cli.runner, "kill_live_agents", lambda: order.append("agents"))
    monkeypatch.setattr(cli.sandbox, "stop_owned", lambda: order.append("containers") or ["a"])
    monkeypatch.setattr(cli.opus, "kill_live", lambda: order.append("opus") or 1)
    monkeypatch.setattr(cli.appstack, "stop_all", lambda: order.append("stacks") or [])
    assert cli.shutdown(signal.SIGTERM) == 143 and cli.shutdown(signal.SIGINT) == 130
    assert order[:4] == ["agents", "containers", "opus", "stacks"]


def test_b3_run_restores_the_signal_handlers(monkeypatch, tmp_path):
    from sdlc_harness.b3 import cli

    seen = []
    monkeypatch.setattr(cli.wiring, "make_run_one", lambda cfg: None)
    monkeypatch.setattr(cli.wiring, "make_grade_one", lambda cfg: None)

    def run_b3(*a, **k):
        seen.append(signal.getsignal(signal.SIGTERM))
        return {"done": 0, "skipped": 0, "failed": 0}

    monkeypatch.setattr(cli.orchestrate, "run_b3", run_b3)
    before = signal.getsignal(signal.SIGTERM)
    argv = ["run", "t1", "--cohorts", "claude-haiku", "--out", str(tmp_path), "--no-docker"]
    assert cli.main(argv) == 0
    assert seen == [cli._on_signal] and signal.getsignal(signal.SIGTERM) is before


def test_opus_kill_live_kills_running_sessions():
    from sdlc_harness.b3 import opus

    p = subprocess.Popen(["sleep", "60"], start_new_session=True)
    opus._LIVE.add(p.pid)
    try:
        assert opus.kill_live() == 1
        assert p.wait(timeout=10) == -signal.SIGKILL
    finally:
        opus._LIVE.discard(p.pid)


def test_appstack_stop_all_downs_every_known_project(monkeypatch):
    from sdlc_harness.b3 import appstack

    downs = []
    monkeypatch.setattr(appstack, "_down", downs.append)
    monkeypatch.setattr(appstack, "_PROCS", {"b3-x": [], "b3-y": []})
    assert appstack.stop_all() == ["b3-x", "b3-y"]
    assert downs == ["b3-x", "b3-y"] and appstack._PROCS == {}
