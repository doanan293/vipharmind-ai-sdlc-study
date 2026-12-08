import os
import stat
import subprocess
import threading
import urllib.request
from pathlib import Path

import pytest

from sdlc_harness.b3 import appstack
from sdlc_harness.b3.appstack import (
    StackStartError,
    free_ports,
    project_name,
    start_stack,
    stop_stack,
)


def test_free_ports_unique_across_threads():
    results: list[list[int]] = []
    lock = threading.Lock()

    def grab():
        ports = free_ports(3)
        with lock:
            results.append(ports)

    threads = [threading.Thread(target=grab) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    flat = [p for r in results for p in r]
    assert len(flat) == 24
    assert len(set(flat)) == 24


def test_project_names_unique_per_run():
    assert project_name("r1") == "b3-r1"
    assert project_name("r1") != project_name("r2")


def test_start_failure_raises_with_log_tail(tmp_path, monkeypatch):
    fake = tmp_path / "fakecompose"
    fake.write_text("#!/bin/sh\necho boom-from-compose >&2\nexit 1\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setattr(appstack, "COMPOSE_CMD", [str(fake)])
    base = tmp_path / "base"
    (base / "backend/tests/e2e").mkdir(parents=True)
    (base / "frontend/tests/e2e").mkdir(parents=True)
    (base / "frontend/tests/e2e/proxy.ts").write_text("")
    work = tmp_path / "work"
    work.mkdir()
    with pytest.raises(StackStartError) as exc:
        start_stack(work, "failrun", tmp_path / "logs", timeout_s=20, base=base)
    assert "boom-from-compose" in exc.value.log_tail


def _get(url: str) -> int:
    with urllib.request.urlopen(url, timeout=10) as r:
        return r.status


@pytest.mark.docker
def test_two_stacks_side_by_side(tmp_path):
    repo = Path(os.path.expanduser("~/personal/vipharmind-clean"))
    if not repo.exists():
        pytest.skip("~/personal/vipharmind-clean is missing")
    app = tmp_path / "app"
    app.mkdir()
    archive = subprocess.Popen(["git", "-C", str(repo), "archive", "clean"], stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-C", str(app)], stdin=archive.stdout, check=True)
    assert archive.wait() == 0
    subprocess.run(["uv", "sync", "--frozen"], cwd=app / "backend", check=True)
    subprocess.run(["npm", "ci"], cwd=app / "frontend", check=True)

    works = []
    for i in range(2):
        works.append(tmp_path / f"work{i}")
        subprocess.run(["cp", "-a", str(app), str(works[i])], check=True)

    uid = os.urandom(3).hex()
    stacks = []
    errors: list[BaseException] = []

    def run(i: int):
        try:
            stacks.append(
                start_stack(works[i], f"t4{uid}{i}", tmp_path / f"logs{i}", timeout_s=900, base=app)
            )
        except BaseException as e:  # noqa: BLE001
            errors.append(e)

    try:
        threads = [threading.Thread(target=run, args=(i,)) for i in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert not errors, errors
        assert len(stacks) == 2
        a, b = stacks
        assert a.project != b.project
        assert (
            len({a.api_port, a.web_port, a.proxy_port, b.api_port, b.web_port, b.proxy_port}) == 6
        )
        for s in stacks:
            assert _get(f"http://127.0.0.1:{s.api_port}/api/v1/health") == 200
            assert _get(s.base_url + "/") == 200
    finally:
        for s in stacks:
            stop_stack(s)
        for i in range(2):
            subprocess.run(
                [
                    "docker",
                    "compose",
                    "-p",
                    project_name(f"t4{uid}{i}"),
                    "-f",
                    str(appstack.COMPOSE_FILE),
                    "down",
                    "-v",
                ],
                check=False,
            )


def test_base_e2e_replaces_work_copy(tmp_path, monkeypatch):
    fake = tmp_path / "fakecompose"
    fake.write_text("#!/bin/sh\nexit 1\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setattr(appstack, "COMPOSE_CMD", [str(fake)])
    base = tmp_path / "base"
    (base / "backend/tests/e2e").mkdir(parents=True)
    (base / "backend/tests/e2e/server.py").write_text("base server")
    (base / "frontend/tests/e2e").mkdir(parents=True)
    (base / "frontend/tests/e2e/proxy.ts").write_text("base proxy")
    work = tmp_path / "work"
    (work / "backend/tests/e2e").mkdir(parents=True)
    (work / "backend/tests/e2e/server.py").write_text("tampered")
    (work / "backend/tests/e2e/extra.py").write_text("extra")
    (work / "frontend/tests/e2e").mkdir(parents=True)
    outside = tmp_path / "outside.ts"
    outside.write_text("tampered proxy")
    (work / "frontend/tests/e2e/proxy.ts").symlink_to(outside)
    with pytest.raises(StackStartError):
        start_stack(work, "overlay", tmp_path / "logs", timeout_s=20, base=base)
    assert (work / "backend/tests/e2e/server.py").read_text() == "base server"
    assert not (work / "backend/tests/e2e/extra.py").exists()
    proxy = work / "frontend/tests/e2e/proxy.ts"
    assert not proxy.is_symlink() and proxy.read_text() == "base proxy"
    assert outside.read_text() == "tampered proxy"


def test_frontend_reinstalls_only_when_the_lock_changes(tmp_path):
    import os
    import subprocess

    from sdlc_harness.b3.appstack import FRONTEND_CMD

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "npm.log"
    npm = bin_dir / "npm"
    npm.write_text(
        f'#!/bin/sh\necho "$1 $2" >> {log}\n[ "$1" = ci ] && mkdir -p node_modules\nexit 0\n'
    )
    npm.chmod(0o755)
    fe = tmp_path / "fe"
    fe.mkdir()
    (fe / "package-lock.json").write_text("v1")
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"}
    for _ in range(2):
        subprocess.run(
            ["sh", "-c", FRONTEND_CMD.replace("npm start", "true")], cwd=fe, env=env, check=True
        )
    (fe / "package-lock.json").write_text("v2")
    subprocess.run(
        ["sh", "-c", FRONTEND_CMD.replace("npm start", "true")], cwd=fe, env=env, check=True
    )
    calls = log.read_text().split()
    assert calls.count("ci") == 2 and calls.count("run") == 3


def _fe(path, app="v1"):
    (path / "app").mkdir(parents=True)
    (path / "app" / "root.tsx").write_text(app)
    (path / "package-lock.json").write_text("lock")
    (path / "node_modules").mkdir()
    (path / "node_modules" / ".package-lock.json").write_text("installed")
    return path


def test_frontend_build_key_follows_sources_not_outputs(tmp_path):
    a, b = _fe(tmp_path / "a"), _fe(tmp_path / "b")
    for junk in ("build/client/x.js", ".react-router/types/x.ts", "node_modules/pkg/x.js"):
        (b / junk).parent.mkdir(parents=True, exist_ok=True)
        (b / junk).write_text("output")
    assert appstack.frontend_build_key(a) == appstack.frontend_build_key(b)
    (b / "app" / "root.tsx").write_text("v2")
    assert appstack.frontend_build_key(a) != appstack.frontend_build_key(b)
    c = _fe(tmp_path / "c")
    (c / "node_modules" / ".package-lock.json").write_text("other install")
    assert appstack.frontend_build_key(a) != appstack.frontend_build_key(c)


def test_frontend_build_is_reused_for_an_identical_tree(tmp_path):
    import os
    import subprocess

    from sdlc_harness.b3.appstack import FRONTEND_CMD

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "npm.log"
    npm = bin_dir / "npm"
    npm.write_text(
        f'#!/bin/sh\necho "$1 $2" >> {log}\n'
        'if [ "$2" = build ]; then mkdir -p build/server && echo built > build/server/index.js; fi\n'
        "exit 0\n"
    )
    npm.chmod(0o755)
    cache = tmp_path / "cache" / "key1"
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "B3_FE_BUILD": str(cache)}
    cmd = ["sh", "-c", FRONTEND_CMD.replace("npm start", "true")]
    for name in ("a", "b"):
        fe = _fe(tmp_path / name)
        lock = __import__("hashlib").sha256(b"lock").hexdigest()
        (fe / "node_modules" / ".b3-lock").write_text(lock + "\n")
        subprocess.run(cmd, cwd=fe, env=env, check=True)
        assert (fe / "build" / "server" / "index.js").read_text() == "built\n"
    assert log.read_text().split().count("build") == 1  # the second tree copied the build
    assert (cache / "build" / "server" / "index.js").exists()
    assert [p.name for p in cache.parent.iterdir()] == ["key1"]  # no temporary left


def test_start_stack_gives_the_frontend_its_build_cache(tmp_path, monkeypatch):
    spawned = {}
    monkeypatch.setattr(appstack, "_compose", lambda *a, **k: "")
    monkeypatch.setattr(appstack, "_host_port", lambda *a, **k: 1)
    monkeypatch.setattr(appstack, "_wait_http", lambda *a, **k: None)
    monkeypatch.setattr(
        appstack, "_spawn", lambda cmd, cwd, env, log, project: spawned.update({cmd[-1]: env})
    )
    monkeypatch.setattr(appstack, "FE_BUILD_CACHE", tmp_path / "fe-build")
    base = tmp_path / "base"
    (base / "backend/tests/e2e").mkdir(parents=True)
    (base / "frontend/tests/e2e").mkdir(parents=True)
    (base / "frontend/tests/e2e/proxy.ts").write_text("")
    work = tmp_path / "work"
    fe = _fe(work / "frontend")
    lock = __import__("hashlib").sha256(b"lock").hexdigest()
    (fe / "node_modules" / ".b3-lock").write_text(lock + "\n")
    start_stack(work, "cache", tmp_path / "logs", timeout_s=20, base=base)
    key = appstack.frontend_build_key(work / "frontend")
    assert spawned[appstack.FRONTEND_CMD]["B3_FE_BUILD"] == str(tmp_path / "fe-build" / key)


def test_no_build_cache_when_packages_will_be_reinstalled(tmp_path, monkeypatch):
    monkeypatch.setattr(appstack, "FE_BUILD_CACHE", tmp_path / "fe-build")
    fe = _fe(tmp_path / "fe")
    (fe / "node_modules" / ".b3-lock").write_text("stale\n")
    assert appstack._build_cache_env(fe) == {}


def _compose_file(root: Path, services: dict[str, list[str] | None]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    lines = ["services:"]
    for name, cmd in services.items():
        lines += [f"  {name}:", "    image: busybox"]
        if cmd is not None:
            lines.append("    command: [" + ", ".join(f'"{c}"' for c in cmd) + "]")
    (root / "compose.yaml").write_text("\n".join(lines) + "\n")


def test_agent_workers_are_new_pharma_agent_commands_in_compose(tmp_path):
    base, work = tmp_path / "base", tmp_path / "work"
    _compose_file(base, {"backend": ["pharma-agent", "serve"], "postgres": None})
    _compose_file(
        work,
        {
            "backend": ["pharma-agent", "serve"],
            "postgres": None,
            "publish-worker": ["pharma-agent", "worker"],
            "other": ["python", "-m", "something"],
        },
    )
    assert appstack.agent_workers(work, base) == [["worker"]]


def test_no_agent_workers_when_compose_adds_none(tmp_path):
    base, work = tmp_path / "base", tmp_path / "work"
    _compose_file(base, {"backend": ["pharma-agent", "serve"]})
    _compose_file(work, {"backend": ["pharma-agent", "serve"]})
    assert appstack.agent_workers(work, base) == []
    assert appstack.agent_workers(tmp_path / "none", base) == []


def test_start_stack_runs_agent_workers_with_the_e2e_settings(tmp_path, monkeypatch):
    spawned = []
    monkeypatch.setattr(appstack, "_compose", lambda *a, **k: "")
    monkeypatch.setattr(appstack, "_host_port", lambda *a, **k: 1)
    monkeypatch.setattr(appstack, "_wait_http", lambda *a, **k: None)
    monkeypatch.setattr(appstack, "agent_workers", lambda work, base: [["worker"]])
    monkeypatch.setattr(
        appstack, "_spawn", lambda cmd, cwd, env, log, project: spawned.append((cmd, cwd, env))
    )
    monkeypatch.setattr(appstack, "FE_BUILD_CACHE", None)
    base = tmp_path / "base"
    (base / "backend/tests/e2e").mkdir(parents=True)
    (base / "frontend/tests/e2e").mkdir(parents=True)
    (base / "frontend/tests/e2e/proxy.ts").write_text("")
    work = tmp_path / "work"
    _fe(work / "frontend")
    start_stack(work, "wk", tmp_path / "logs", timeout_s=20, base=base)
    server = next(env for cmd, _, env in spawned if "tests.e2e.server" in cmd)
    cmd, cwd, env = spawned[-1]
    assert cmd[-2:] == [str(appstack.WORKER_LAUNCHER), "worker"]
    assert cwd == work / "backend"
    assert env["E2E_POSTGRES_DSN"] == server["E2E_POSTGRES_DSN"]
    assert env["E2E_QDRANT_URL"] == server["E2E_QDRANT_URL"]
    assert env["PYTHONPATH"].split(os.pathsep)[0] == str(work / "backend")
