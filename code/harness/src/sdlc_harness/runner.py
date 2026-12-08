"""Agent processes for the B3 harness: the scrubbed agent env and a killable agent invocation."""

import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

COHORTS_FILE = Path(__file__).resolve().parents[2] / "cohorts.toml"
# The agent env is an allowlist, the same for every agent: basic shell, locale and network
# settings only. Everything else in the parent env (provider keys and endpoints, a parent Claude
# Code session's AI_AGENT/CLAUDECODE, IDE hooks, uv's recursion counter, XDG dirs pointing into the
# real home) is dropped; prepare_config's own variables are added after the scrub.
ENV_KEEP = frozenset(
    {
        "PATH",
        "USER",
        "LOGNAME",
        "SHELL",
        "LANG",
        "LANGUAGE",
        "TERM",
        "TZ",
        "TMPDIR",
        "XDG_RUNTIME_DIR",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "no_proxy",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
    }
)
ENV_KEEP_PREFIXES = ("LC_", "FAKE_AGENT_")  # locale; the test fake agent's knobs


def scrub_env(agent: str, environ: dict[str, str], extra: dict[str, str]) -> dict[str, str]:
    """The agent's env: the ENV_KEEP allowlist, harness venv off PATH; then `extra` on top.

    `agent` is kept for the interface: the scrub is the same for every agent (parity).
    """
    del agent
    venv_bins = {Path(environ["VIRTUAL_ENV"]) / "bin"} if environ.get("VIRTUAL_ENV") else set()
    if sys.prefix != sys.base_prefix:
        venv_bins.add(Path(sys.prefix) / "bin")
    env = {k: v for k, v in environ.items() if k in ENV_KEEP or k.startswith(ENV_KEEP_PREFIXES)}
    if "PATH" in env:
        env["PATH"] = os.pathsep.join(
            p for p in env["PATH"].split(os.pathsep) if p and Path(p) not in venv_bins
        )
    env.update(extra)
    return env


def _kill_group(pid: int) -> None:
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


class RunCancelled(BaseException):
    """Ctrl-C: the unit stops without writing grade.json, so a rerun redoes it."""


_stop = threading.Event()
_live: set[subprocess.Popen] = set()
_live_lock = threading.Lock()


def kill_live_agents() -> None:
    """Stop new agent starts and kill the process group of every agent still running."""
    with _live_lock:
        _stop.set()
        for proc in _live:
            _kill_group(proc.pid)


def _invoke(
    cmd: list[str], work: Path, out: Path, env: dict, timeout_s: int
) -> tuple[int, bool, float]:
    """Run the agent in its own process group; kill the whole group on timeout or exit."""
    with (
        (out / "prompt.txt").open("rb") as stdin,
        (out / "transcript.jsonl").open("wb") as stdout,
        (out / "stderr.log").open("wb") as stderr,
    ):
        t0 = time.monotonic()
        with _live_lock:
            if _stop.is_set():
                raise RunCancelled
            proc = subprocess.Popen(
                cmd,
                cwd=work,
                stdin=stdin,
                stdout=stdout,
                stderr=stderr,
                env=env,
                start_new_session=True,
            )
            _live.add(proc)
        timed_out = False
        try:
            proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            _kill_group(proc.pid)  # also any background process the agent left behind
            returncode = proc.wait()
            with _live_lock:
                _live.discard(proc)
        if _stop.is_set():
            raise RunCancelled
        return returncode, timed_out, round(time.monotonic() - t0, 3)
