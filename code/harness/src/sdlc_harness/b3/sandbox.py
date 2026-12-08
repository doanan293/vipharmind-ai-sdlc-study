"""Per-session Docker isolation for B3 agents: the agent sees its own work tree and HOME only.

Every agent turn (and the dependency install of a run's tree) is one `docker run --rm` of the
pinned agent image (docker/agent/build.sh). Bind mounts, each at its host path so transcripts and
paths read the same as before: the branch's work tree, its HOME (config/home) and a per-branch
/tmp (config/tmp). Shared volumes hold the npm and uv package caches. Nothing else of the host is
visible: not ~/.claude, not the study repo, not /tmp/claude-*, not other runs under /var/tmp/b3.

Docker for the agent (testcontainers, compose) is one shared, isolated daemon (docker:dind, its
own volume, on its own network), never the host socket. Agent containers join the daemon's network
namespace: the daemon listens on 127.0.0.1:2375 there, and ports its containers publish are on
localhost, as on the host before (the app's E2E defaults to localhost:5433). A bind mount an agent
asks the daemon for (`docker run -v /home/x:/h`) resolves inside the daemon's own filesystem.

Secrets: values whose names are in SECRET_ENV go only into the `docker` client's environment and
reach the container by name (`-e NAME`); argv never carries them. All other values are on argv.
"""

import contextlib
import hashlib
import logging
import os
import re
import subprocess
import threading
import time
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from sdlc_harness.workspace import CLAUDE_TOKEN_ENV

log = logging.getLogger(__name__)

IMAGE = "b3-agent:1"
DIND_IMAGE = "docker:29.10.1-dind"
DIND = "b3dind"  # names outside "b3-*": stop.sh removes b3-* containers/volumes/networks
DIND_VOLUME = "b3dind-data"
NETWORK = "b3net"
NPM_CACHE = ("b3cache-npm", "/b3cache/npm")
UV_CACHE = ("b3cache-uv", "/b3cache/uv")
AGENT_LABEL = "b3.agent"  # every agent/deps container; b3.dir names its branch or tree dir
UNIT_LABEL = "b3.unit"  # turn containers: unit_key(unit dir), shared by its main and k10 branches
DIND_HOST = "tcp://127.0.0.1:2375"
# Images the app's tests and compose stack start, copied from the host (else pulled) once.
PRELOAD_IMAGES = (
    "postgres:17-alpine",
    "postgres:17.0-alpine",
    "qdrant/qdrant:v1.19.1",
    "testcontainers/ryuk:0.8.1",
)
SECRET_ENV = frozenset({CLAUDE_TOKEN_ENV})
# Host values that name host paths or host state; the image sets its own.
DROP_ENV = frozenset(
    {
        "PATH",
        "TMPDIR",
        "XDG_RUNTIME_DIR",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "UV_PYTHON_INSTALL_DIR",
        "PLAYWRIGHT_NODEJS_PATH",
        "SHELL",
    }
)
CONTAINER_ENV = {
    "UV_CACHE_DIR": UV_CACHE[1],
    "npm_config_cache": NPM_CACHE[1],
    "DOCKER_HOST": DIND_HOST,
    "TESTCONTAINERS_HOST_OVERRIDE": "127.0.0.1",
    # Ryuk mounts the daemon's socket: the dind container's own, not a host path.
    "TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE": "/var/run/docker.sock",
    "SHELL": "/bin/bash",
}


@dataclass(frozen=True)
class Sandbox:
    """How agent containers run. memory/cpus: per container (B3_AGENT_MEMORY / B3_AGENT_CPUS)."""

    image: str = os.environ.get("B3_AGENT_IMAGE", IMAGE)
    memory: str = os.environ.get("B3_AGENT_MEMORY", "6g")
    cpus: str = os.environ.get("B3_AGENT_CPUS", "2")
    dind: str = DIND
    uid: int = os.getuid()
    gid: int = os.getgid()

    def _base(
        self,
        name: str,
        label_dir: Path,
        mounts: Sequence[Path],
        cwd: Path,
        unit: Path | None = None,
    ) -> list[str]:
        cmd = [
            "docker",
            "run",
            "--rm",
            "-i",
            "--name",
            name,
            "--label",
            f"{AGENT_LABEL}=1",
            "--label",
            f"b3.dir={label_dir}",
            *(["--label", f"{UNIT_LABEL}={unit_key(unit)}"] if unit is not None else []),
            "--user",
            f"{self.uid}:{self.gid}",
            "--memory",
            self.memory,
            "--memory-swap",
            self.memory,
            "--cpus",
            self.cpus,
            "--pids-limit",
            "8192",
            "--shm-size",
            "1g",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--network",
            f"container:{self.dind}",
        ]
        for m in mounts:
            cmd += ["-v", f"{m}:{m}"]
        for vol, dest in (NPM_CACHE, UV_CACHE):
            cmd += ["-v", f"{vol}:{dest}"]
        return [*cmd, "-w", str(cwd)]

    def wrap(
        self,
        cmd: Sequence[str],
        *,
        work: Path,
        env: Mapping[str, str],
        name: str,
        label_dir: Path,
        unit: Path | None = None,
    ) -> tuple[list[str], dict[str, str]]:
        """(docker argv, env for the docker client) running `cmd` in `work` inside a container.

        Mounts work, env["HOME"] and HOME's sibling tmp/ (as /tmp); passes env minus DROP_ENV
        plus CONTAINER_ENV; secrets by name only. unit: the unit dir, labelled (UNIT_LABEL) so a
        later runner can find containers a killed one left behind."""
        home = Path(env["HOME"])
        tmp = home.parent / "tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        argv = self._base(name, label_dir, [work, home], work, unit)
        argv += ["-v", f"{tmp}:/tmp"]
        client_env = client_environ()
        inner = {k: v for k, v in env.items() if k not in DROP_ENV} | CONTAINER_ENV
        # one compose project per run: the repo's compose file is named `vipharmind`, and every
        # run shares the one daemon (the env var overrides the file's `name:`)
        inner["COMPOSE_PROJECT_NAME"] = re.sub(r"[^a-z0-9_-]", "-", name.lower())
        for k, v in sorted(inner.items()):
            if k in SECRET_ENV:
                argv += ["-e", k]
                client_env[k] = v
            else:
                argv += ["-e", f"{k}={v}"]
        return [*argv, self.image, *cmd], client_env

    def run(
        self, cmd: Sequence[str], tree: Path, cwd: Path, timeout_s: int = 1800
    ) -> subprocess.CompletedProcess:
        """Run a command (dependency install) in a container that mounts only `tree`, labelled
        as a container of the unit `tree.parent` (a unit's work tree is <unit>/work)."""
        name = container_name("deps", tree)
        argv = self._base(name, tree, [tree], cwd, tree.parent)
        for k, v in sorted((CONTAINER_ENV | {"HOME": "/tmp"}).items()):
            argv += ["-e", f"{k}={v}"]
        with owned(name):
            return subprocess.run(
                [*argv, self.image, *cmd],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                check=True,
                env=client_environ(),
            )


def client_environ() -> dict[str, str]:
    """The host `docker` client's own environment (host daemon, host config)."""
    keep = ("PATH", "HOME", "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG", "LANG")
    return {k: os.environ[k] for k in keep if k in os.environ}


def container_name(kind: str, path: Path) -> str:
    """b3-agent-<kind>-<hash of path>-<time>: unique per call, found again by its labels."""
    h = hashlib.sha256(str(path).encode()).hexdigest()[:10]
    return f"b3-agent-{kind}-{h}-{time.time_ns() % 10**9:09d}"


def remove_container(*names: str) -> None:
    """Force-remove containers (a killed `docker run` client leaves its container running)."""
    if not names:
        return
    subprocess.run(
        ["docker", "rm", "-f", *names],
        capture_output=True,
        check=False,
        env=client_environ(),
        timeout=120,
    )


def unit_key(unit: Path) -> str:
    """Stable label value for a unit dir (paths do not fit docker's label filter syntax)."""
    return hashlib.sha256(str(Path(unit)).encode()).hexdigest()[:16]


# Containers this process started and has not removed yet: stop_owned() removes them when the
# runner is told to stop (SIGTERM/SIGINT), sweep_unit() never touches them.
_OWNED: set[str] = set()
_OWNED_LOCK = threading.Lock()


@contextlib.contextmanager
def owned(name: str) -> Iterator[None]:
    """Track `name` while its `docker run` runs; force-remove it afterwards, however it ends."""
    with _OWNED_LOCK:
        _OWNED.add(name)
    try:
        yield
    finally:
        remove_container(name)
        with _OWNED_LOCK:
            _OWNED.discard(name)


def owned_containers() -> list[str]:
    with _OWNED_LOCK:
        return sorted(_OWNED)


def stop_owned() -> list[str]:
    """Force-remove every container this process started (runner shutdown)."""
    names = owned_containers()
    remove_container(*names)
    return names


def sweep_unit(unit: Path) -> list[str]:
    """Remove containers of `unit` that this process did not start: turns of a killed runner,
    still working in the unit's tree and session. Returns their names."""
    out = _docker(
        "ps",
        "-a",
        "--filter",
        f"label={UNIT_LABEL}={unit_key(unit)}",
        "--format",
        "{{.Names}}",
        check=False,
        timeout=120,
    ).stdout
    mine = set(owned_containers())
    stale = [n for n in out.split() if n not in mine]
    if stale:
        log.warning("removing %d leftover agent container(s) of %s: %s", len(stale), unit, stale)
        remove_container(*stale)
    return stale


def _docker(
    *args: str, check: bool = True, timeout: int = 600, **kw
) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["docker", *args],
        capture_output=True,
        text=True,
        check=check,
        timeout=timeout,
        env=client_environ(),
        **kw,
    )


def _exists(kind: str, name: str) -> bool:
    return _docker(kind, "inspect", name, check=False).returncode == 0


def dind_exec(*args: str, check: bool = True, timeout: int = 600) -> subprocess.CompletedProcess:
    return _docker("exec", DIND, "docker", *args, check=check, timeout=timeout)


def ensure_infra(sandbox: Sandbox | None = None, preload: Sequence[str] = PRELOAD_IMAGES) -> None:
    """Idempotent: network, volumes, the shared dind daemon (started, ready), cache volumes
    owned by the agent uid, test images loaded into the daemon, the agent image present."""
    sb = sandbox or Sandbox()
    if not _exists("image", sb.image):
        raise RuntimeError(
            f"agent image {sb.image} missing: run code/harness/docker/agent/build.sh"
        )
    if not _exists("network", NETWORK):
        _docker("network", "create", "--label", "b3.infra=1", NETWORK)
    for vol in (DIND_VOLUME, NPM_CACHE[0], UV_CACHE[0]):
        if not _exists("volume", vol):
            _docker("volume", "create", "--label", "b3.infra=1", vol)
    state = _docker("inspect", "-f", "{{.State.Running}}", DIND, check=False)
    if state.returncode != 0:
        _docker(
            "run",
            "-d",
            "--name",
            DIND,
            "--label",
            "b3.infra=1",
            "--privileged",
            "--restart",
            "unless-stopped",
            "--network",
            NETWORK,
            "-e",
            "DOCKER_TLS_CERTDIR=",
            "-v",
            f"{DIND_VOLUME}:/var/lib/docker",
            DIND_IMAGE,
            "dockerd",  # first arg not a flag: the entrypoint adds no tcp://0.0.0.0 listener
            "--host=unix:///var/run/docker.sock",
            f"--host={DIND_HOST}",
            "--tls=false",
        )
    elif state.stdout.strip() != "true":
        _docker("start", DIND)
    for _ in range(120):
        if dind_exec("info", check=False, timeout=30).returncode == 0:
            break
        time.sleep(1)
    else:
        raise RuntimeError(f"{DIND} did not become ready")
    for vol, dest in (NPM_CACHE, UV_CACHE):
        _docker(
            "run", "--rm", "--user", "0:0", "-v", f"{vol}:{dest}", "--entrypoint", "chown",
            sb.image, f"{sb.uid}:{sb.gid}", dest,
        )  # fmt: skip
    for image in preload:
        if dind_exec("image", "inspect", image, check=False).returncode == 0:
            continue
        if _exists("image", image):
            save = subprocess.Popen(
                ["docker", "save", image], stdout=subprocess.PIPE, env=client_environ()
            )
            _docker("exec", "-i", DIND, "docker", "load", stdin=save.stdout)
            save.wait()
        else:
            dind_exec("pull", image)


def agent_containers(root: Path | None = None) -> list[tuple[str, str, bool]]:
    """(name, b3.dir, running) of agent containers, optionally only those under `root`."""
    out = _docker(
        "ps",
        "-a",
        "--filter",
        f"label={AGENT_LABEL}",
        "--format",
        '{{.Names}}\t{{.Label "b3.dir"}}\t{{.State}}',
    ).stdout
    rows = []
    for line in out.splitlines():
        name, d, state = (line.split("\t") + ["", ""])[:3]
        if root is None or Path(d) == root or Path(root) in Path(d).parents:
            rows.append((name, d, state == "running"))
    return rows


def clean(root: Path | None = None, *, workloads: bool = True) -> dict[str, int]:
    """Remove leftover agent containers (under `root` if given); then, if no agent container is
    left anywhere, every container, volume and network the agents started inside the shared
    daemon (they cannot be told apart by run). The image, the daemon and the caches stay."""
    gone = [n for n, _, _ in agent_containers(root)]
    for n in gone:
        remove_container(n)
    res = {"agent_containers": len(gone), "dind_containers": 0, "dind_volumes": 0}
    if not workloads or agent_containers() or not _exists("container", DIND):
        return res
    if dind_exec("info", check=False, timeout=30).returncode != 0:
        return res
    ids = dind_exec("ps", "-aq").stdout.split()
    if ids:
        dind_exec("rm", "-f", "-v", *ids)
    vols = dind_exec("volume", "ls", "-q").stdout.split()
    if vols:
        dind_exec("volume", "rm", "-f", *vols, check=False)
    dind_exec("network", "prune", "-f", check=False)
    res.update(dind_containers=len(ids), dind_volumes=len(vols))
    return res
