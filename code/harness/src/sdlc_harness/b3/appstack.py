"""One app stack per run: private Postgres + Qdrant (Docker) and the app processes in `work`."""

import hashlib
import json
import logging
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from sdlc_harness.b3 import procs

COMPOSE_FILE = Path(__file__).with_name("compose.stack.yaml")
WORKER_LAUNCHER = Path(__file__).with_name("e2e_worker.py")
COMPOSE_CMD = ["docker", "compose"]

_PORT_LOCK = threading.Lock()
_HANDED_OUT: set[int] = set()
# app processes and app trees of the stacks up now, per compose project: stop_all() on runner
# shutdown (SIGTERM/SIGINT) stops them
_PROCS: dict[str, list[subprocess.Popen]] = {}
_TREES: dict[str, Path] = {}


# Reinstall packages only when the lock file changed since the last install (npm ci wipes
# node_modules, which in a blinded copy is a link to the agent's own install). Build, unless
# B3_FE_BUILD (FE_BUILD_CACHE/<frontend_build_key>) holds the build of an identical frontend
# tree: then copy it; a fresh build is published there atomically (mv -T of a whole dir).
FRONTEND_CMD = (
    "h=$(sha256sum package-lock.json | cut -c1-64); "
    'if [ "$(cat node_modules/.b3-lock 2>/dev/null)" != "$h" ]; then '
    'npm ci && echo "$h" > node_modules/.b3-lock; fi; '
    'if [ -n "$B3_FE_BUILD" ] && [ -d "$B3_FE_BUILD/build" ] '
    '&& rm -rf build && cp -a "$B3_FE_BUILD/build" build; then :; else '
    # prerender can time out when the machine is busy: retry the build before giving up
    "(npm run build || npm run build || npm run build) || exit 1; "
    'if [ -n "$B3_FE_BUILD" ] && [ ! -d "$B3_FE_BUILD" ]; then '
    't="$B3_FE_BUILD.tmp.$$"; rm -rf "$t"; mkdir -p "$t" && cp -a build "$t/build" '
    '&& mv -T "$t" "$B3_FE_BUILD" 2>/dev/null; rm -rf "$t"; fi; fi; '
    "npm start"
)
FE_BUILD_CACHE: Path | None = Path("/var/tmp/b3/fe-build")  # None: always build
_FE_OUTPUTS = ("build", ".react-router")  # top-level outputs of a frontend build/typegen
_BUILD_ENV = re.compile(r"^(VITE_|PUBLIC_|API_|THEME_|REACT_ROUTER|NODE_ENV$)")


def frontend_build_key(fe: Path) -> str:
    """Hash of what a frontend build reads: every file of `fe` (path, exec bit, content or
    link target) except node_modules, build and .react-router; the installed package set
    (node_modules/.package-lock.json); and the environment the build may read."""
    h = hashlib.sha256()

    def add(*parts: str | bytes) -> None:
        for part in parts:
            b = part.encode() if isinstance(part, str) else part
            h.update(len(b).to_bytes(8, "big") + b)

    for root, dirs, files in os.walk(fe):
        r = Path(root)
        keep = []
        for d in sorted(dirs):
            if d == "node_modules" or (r == fe and d in _FE_OUTPUTS):
                continue
            if (r / d).is_symlink():
                files.append(d)  # a link to a directory: hashed as a link
            else:
                keep.append(d)
        dirs[:] = keep
        for f in sorted(files):
            path = r / f
            rel = path.relative_to(fe).as_posix()
            if path.is_symlink():
                add("L", rel, os.readlink(path))
            else:
                add("F", rel, str(os.access(path, os.X_OK)), path.read_bytes())
    installed = fe / "node_modules" / ".package-lock.json"
    add("I", installed.read_bytes() if installed.is_file() else b"")
    for k in sorted(k for k in os.environ if _BUILD_ENV.match(k)):
        add("E", k, os.environ[k])
    return h.hexdigest()


def _build_cache_env(fe: Path) -> dict[str, str]:
    """B3_FE_BUILD for the frontend command, when node_modules matches the lock (no reinstall
    will change the packages after the key is taken); else {} (always build)."""
    if FE_BUILD_CACHE is None:
        return {}
    try:
        lock = hashlib.sha256((fe / "package-lock.json").read_bytes()).hexdigest()
        if (fe / "node_modules" / ".b3-lock").read_text().strip() != lock:
            return {}
        return {"B3_FE_BUILD": str(FE_BUILD_CACHE / frontend_build_key(fe))}
    except OSError:
        return {}


class StackStartError(RuntimeError):
    def __init__(self, message: str, log_tail: str = ""):
        super().__init__(f"{message}\n{log_tail}")
        self.log_tail = log_tail


@dataclass
class Stack:
    project: str
    api_port: int
    web_port: int
    proxy_port: int
    base_url: str
    log_dir: Path
    work: Path | None = None  # the tree the app runs from


def project_name(run_id: str) -> str:
    return f"b3-{run_id}"


def free_ports(n: int) -> list[int]:
    """n distinct free TCP ports, never handed out twice by this process."""
    with _PORT_LOCK:
        ports: list[int] = []
        while len(ports) < n:
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
            if port not in _HANDED_OUT:
                _HANDED_OUT.add(port)
                ports.append(port)
        return ports


def _tail(log_dir: Path, lines: int = 40) -> str:
    out = []
    if log_dir.exists():
        for f in sorted(log_dir.glob("*.log")):
            text = f.read_text(errors="replace").splitlines()[-lines:]
            out.append(f"--- {f.name} ---\n" + "\n".join(text))
    return "\n".join(out)


def _compose(project: str, args: list[str], log: Path, timeout: int) -> str:
    cmd = [*COMPOSE_CMD, "-p", project, "-f", str(COMPOSE_FILE), *args]
    r = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=timeout)
    with log.open("a") as f:
        f.write(f"$ {' '.join(cmd)}\n{r.stdout}{r.stderr}\n")
    if r.returncode != 0:
        raise StackStartError(f"compose {' '.join(args)} failed ({r.returncode})")
    return r.stdout


def _host_port(project: str, service: str, port: int, log: Path) -> int:
    out = _compose(project, ["port", service, str(port)], log, 60).strip()
    return int(out.splitlines()[0].rsplit(":", 1)[1])


def _spawn(cmd: list[str], cwd: Path, env: dict[str, str], log: Path, project: str) -> None:
    """Start an app process in its own session (its group and session are killed on stop) and
    register it before anything else can fail."""
    with log.open("ab") as fh:
        p = subprocess.Popen(
            cmd, cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT, start_new_session=True
        )
    _PROCS.setdefault(project, []).append(p)


def _wait_http(url: str, deadline: float, procs_project: str, what: str) -> None:
    while time.monotonic() < deadline:
        for p in _PROCS.get(procs_project, []):
            if p.poll() not in (None, 0):
                raise StackStartError(f"{what}: a process exited with {p.returncode}")
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                if r.status < 500:
                    return
        except OSError:  # URLError, timeouts and refused connections are all OSError
            time.sleep(0)
        time.sleep(1)
    raise StackStartError(f"timed out waiting for {what} at {url}")


def _compose_commands(root: Path) -> list[list[str]]:
    """The `command` of every service in root's compose*.yaml/yml files (docker compose config,
    no interpolation), as argument lists; [] when there is none or a file does not parse."""
    out: list[list[str]] = []
    for f in sorted([*root.glob("compose*.yaml"), *root.glob("compose*.yml")]):
        r = subprocess.run(
            [
                *COMPOSE_CMD,
                "-f",
                str(f),
                "config",
                "--no-interpolate",
                "--no-path-resolution",
                "--format",
                "json",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
            cwd=root,
        )
        if r.returncode != 0:
            continue
        try:
            services = json.loads(r.stdout).get("services", {})
        except ValueError:
            continue
        for svc in services.values():
            cmd = svc.get("command")
            if isinstance(cmd, str):
                cmd = cmd.split()
            if cmd:
                out.append([str(c) for c in cmd])
    return out


def agent_workers(work: Path, base: Path) -> list[list[str]]:
    """`pharma-agent` commands (arguments after `pharma-agent`) that a compose service of `work`
    runs and no compose service of `base` does: background processes the agent added (design
    §13, 2026-12-04). The grading app starts them next to the e2e server (e2e_worker.py)."""
    known = {tuple(c) for c in _compose_commands(base)}
    found: list[list[str]] = []
    for cmd in _compose_commands(work):
        if cmd[0] == "pharma-agent" and tuple(cmd) not in known and cmd[1:] not in found:
            found.append(cmd[1:])
    return found


def _kill_procs(project: str) -> None:
    """Stop the app processes of `project` with everything they started, then every process
    still working in its tree (a tester's own dev server). Killing only a leader that was still
    alive left servers running for hours (2026-11-29)."""
    for p in _PROCS.pop(project, []):
        try:
            procs.kill_group(p)
        except Exception:  # one failure must not leave the other processes up
            logging.getLogger(__name__).exception("stopping app process %d", p.pid)
    tree = _TREES.pop(project, None)
    if tree is not None:
        procs.kill_under(tree)


def _down(project: str) -> None:
    subprocess.run(
        [*COMPOSE_CMD, "-p", project, "-f", str(COMPOSE_FILE), "down", "-v"],
        capture_output=True,
        check=False,
    )


# The e2e server's knobs while the app is used by the simulated user and the judge. Every test
# user signs up from 127.0.0.1 and each sign-up sends a code: the production limit of 20 sends
# per address per hour stalled testers. A task that grades that limit keeps 20 (task.toml).
E2E_ENV = {"E2E_CODE_SENDS_PER_IP_PER_HOUR": "1000"}


def start_stack(
    work: Path,
    run_id: str,
    log_dir: Path,
    timeout_s: int = 600,
    *,
    base: Path,
    e2e_env: Mapping[str, str] | None = None,
) -> Stack:
    """Start Postgres + Qdrant (compose project b3-<run_id>) and the app from `work`.

    `base` is the baseline checkout; its `backend/tests/e2e/` and `frontend/tests/e2e/proxy.ts`
    are copied into `work` first so the e2e server and proxy always come from baseline code.
    Raises StackStartError (with a log tail) and tears everything down on failure.
    """
    project = project_name(run_id)
    log_dir.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout_s
    _PROCS.setdefault(project, [])  # known to stop_all() from before its containers start
    _TREES[project] = work
    try:
        # an app left by a grader or runner killed with SIGKILL still runs from this tree
        procs.kill_under(work)
        e2e_dst = work / "backend/tests/e2e"
        if e2e_dst.is_symlink():
            e2e_dst.unlink()
        shutil.rmtree(e2e_dst, ignore_errors=True)
        shutil.copytree(base / "backend/tests/e2e", e2e_dst)
        (work / "frontend/tests/e2e").mkdir(parents=True, exist_ok=True)
        proxy_dst = work / "frontend/tests/e2e/proxy.ts"
        proxy_dst.unlink(missing_ok=True)
        shutil.copy2(base / "frontend/tests/e2e/proxy.ts", proxy_dst)

        compose_log = log_dir / "compose.log"
        _compose(
            project,
            ["up", "-d", "--wait", "--wait-timeout", str(timeout_s)],
            compose_log,
            timeout_s + 30,
        )
        pg = _host_port(project, "postgres", 5432, compose_log)
        qd = _host_port(project, "qdrant", 6333, compose_log)
        _wait_http(f"http://127.0.0.1:{qd}/readyz", deadline, project, "qdrant")

        api, web, proxy = free_ports(3)
        env = dict(os.environ)
        server_env = {
            **env,
            "E2E_POSTGRES_DSN": f"postgresql+psycopg://vipharmind:vipharmind@127.0.0.1:{pg}/pharma_e2e",
            "E2E_QDRANT_URL": f"http://127.0.0.1:{qd}",
            **E2E_ENV,
            **(e2e_env or {}),
        }
        _spawn(
            ["uv", "run", "python", "-m", "tests.e2e.server", "--port", str(api)],
            work / "backend",
            server_env,
            log_dir / "backend.log",
            project,
        )
        _spawn(
            ["sh", "-c", FRONTEND_CMD],
            work / "frontend",
            {**env, "PORT": str(web), "HOST": "127.0.0.1", **_build_cache_env(work / "frontend")},
            log_dir / "frontend.log",
            project,
        )
        _spawn(
            ["node", "tests/e2e/proxy.ts"],
            work / "frontend",
            {
                **env,
                "E2E_PROXY_PORT": str(proxy),
                "E2E_API_TARGET": f"http://127.0.0.1:{api}",
                "E2E_WEB_TARGET": f"http://127.0.0.1:{web}",
            },
            log_dir / "proxy.log",
            project,
        )
        _wait_http(f"http://127.0.0.1:{api}/api/v1/health", deadline, project, "backend health")
        # after the e2e server reset its database: the agent's background processes, if any
        path = os.pathsep.join([str(work / "backend"), env.get("PYTHONPATH", "")]).rstrip(
            os.pathsep
        )
        for i, args in enumerate(agent_workers(work, base)):
            _spawn(
                ["uv", "run", "python", str(WORKER_LAUNCHER), *args],
                work / "backend",
                {**server_env, "PYTHONPATH": path},
                log_dir / f"worker-{i}.log",
                project,
            )
        _wait_http(f"http://127.0.0.1:{proxy}/", deadline, project, "frontend via proxy")
        return Stack(project, api, web, proxy, f"http://127.0.0.1:{proxy}", log_dir, work)
    except BaseException as e:
        _kill_procs(project)
        _down(project)
        if isinstance(e, StackStartError):
            raise StackStartError(str(e).split("\n", 1)[0], _tail(log_dir)) from e
        if isinstance(e, Exception):
            raise StackStartError(f"{type(e).__name__}: {e}", _tail(log_dir)) from e
        raise


def stop_all() -> list[str]:
    """Runner shutdown: stop the app processes and compose projects of every stack still up."""
    projects = sorted(_PROCS)
    for project in projects:
        _kill_procs(project)
    for project in projects:
        _down(project)
    return projects


def stop_stack(stack: Stack) -> None:
    """Stop the app processes (and any process working in the app's tree) and remove the
    compose project with its volumes."""
    _kill_procs(stack.project)
    _down(stack.project)
    if stack.work is not None:
        procs.kill_under(stack.work)
