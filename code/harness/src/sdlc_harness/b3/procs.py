"""Stopping processes the harness starts, and the ones they start (Linux /proc).

Each app process starts in its own session (start_new_session): killing only the leader left
its children behind (2026-11-29: `uv run` exited on SIGTERM while its python server, or npm
while react-router-serve, kept shutting down "gracefully" for hours). `kill_group` signals the
whole process group and every process still in the session, then SIGKILLs what is left after a
grace period, whether or not the leader is already gone. `kill_under` stops what escaped the
session (a tester's `npm run dev &`) by its working directory.
"""

import logging
import os
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

PROC = Path("/proc")
GRACE_S = 10.0


@dataclass(frozen=True)
class Proc:
    pid: int
    ppid: int
    pgrp: int
    session: int


def _stat(pid: int) -> Proc | None:
    try:
        text = (PROC / str(pid) / "stat").read_text()
    except OSError:
        return None
    # pid (comm) state ppid pgrp session ...; comm may hold spaces and parentheses
    fields = text[text.rindex(")") + 2 :].split()
    if fields[0] == "Z":
        return None  # a zombie runs nothing; its parent reaps it
    return Proc(pid, int(fields[1]), int(fields[2]), int(fields[3]))


def _pids() -> list[int]:
    try:
        return [int(p.name) for p in PROC.iterdir() if p.name.isdigit()]
    except OSError:
        return []


def _protected() -> set[int]:
    """This process and its ancestors: never killed by a sweep."""
    out, pid = set(), os.getpid()
    while pid > 1 and pid not in out:
        out.add(pid)
        st = _stat(pid)
        if st is None:
            break
        pid = st.ppid
    return out


def members(sid: int) -> list[int]:
    """Live processes in session or process group `sid` (not this process or its ancestors)."""
    keep = _protected()
    return [
        p.pid
        for pid in _pids()
        if (p := _stat(pid)) is not None
        and (p.session == sid or p.pgrp == sid)
        and p.pid not in keep
    ]


def _signal(pids: list[int], sig: int) -> None:
    for pid in pids:
        try:
            os.kill(pid, sig)
        except (ProcessLookupError, PermissionError):
            pass


def _signal_group(pgid: int, sig: int) -> None:
    try:
        os.killpg(pgid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def _wait_gone(pids_of, leader: subprocess.Popen | None, grace: float) -> None:
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        if leader is not None:
            leader.poll()  # reap it, or it stays a zombie member of its group
        if not pids_of():
            return
        time.sleep(0.05)


def kill_group(leader: subprocess.Popen | int, grace: float | None = None) -> None:
    """Stop a process started with start_new_session=True and everything in its group and
    session: SIGTERM, then SIGKILL after `grace` seconds to whatever is still alive. Works when
    the leader has already exited; never raises for a process that is gone."""
    grace = GRACE_S if grace is None else grace
    proc = leader if isinstance(leader, subprocess.Popen) else None
    sid = proc.pid if proc is not None else int(leader)  # type: ignore[arg-type]
    _signal_group(sid, signal.SIGTERM)
    _signal(members(sid), signal.SIGTERM)
    _wait_gone(lambda: members(sid), proc, grace)
    left = members(sid)
    if left:
        log.warning("process group %d: SIGKILL to %d process(es) %s", sid, len(left), left)
    _signal_group(sid, signal.SIGKILL)
    _signal(left, signal.SIGKILL)
    if proc is not None:
        try:
            proc.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            log.warning("process %d did not exit after SIGKILL", proc.pid)
    _wait_gone(lambda: members(sid), None, grace)


def _cwd(pid: int) -> Path | None:
    try:
        cwd = os.readlink(PROC / str(pid) / "cwd")
    except OSError:
        return None  # gone, or not ours
    return Path(cwd.removesuffix(" (deleted)"))


def _mnt_ns(pid: int | str) -> str | None:
    try:
        return os.readlink(PROC / str(pid) / "ns" / "mnt")
    except OSError:
        return None


def under(tree: Path) -> list[int]:
    """Processes of this machine's namespace (not containers: the sandbox stops those) whose
    working directory is `tree` or inside it, except this process and its ancestors."""
    root = Path(os.path.realpath(tree))
    own_ns = _mnt_ns("self")
    keep = _protected()
    out = []
    for pid in _pids():
        if pid in keep:
            continue
        cwd = _cwd(pid)
        if cwd is None or not (cwd == root or root in cwd.parents):
            continue
        if _mnt_ns(pid) != own_ns or _stat(pid) is None:
            continue
        out.append(pid)
    return out


def kill_under(tree: Path, grace: float = 5.0) -> list[int]:
    """Stop every process (see `under`) working in `tree`: SIGTERM, then SIGKILL after
    `grace` seconds. Returns the pids found."""
    pids = under(tree)
    if not pids:
        return []
    log.warning("stopping %d process(es) left in %s: %s", len(pids), tree, pids)
    _signal(pids, signal.SIGTERM)
    _wait_gone(lambda: [p for p in pids if _stat(p) is not None], None, grace)
    _signal([p for p in pids if _stat(p) is not None], signal.SIGKILL)
    return pids


def run(cmd: list[str], cwd: Path, timeout: float, **kw) -> subprocess.CompletedProcess:
    """subprocess.run(capture_output, text) in its own session; on timeout (or any exception)
    the whole session is killed, not just the child, and TimeoutExpired is raised."""
    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
        **kw,
    )
    try:
        out, err = proc.communicate(timeout=timeout)
    except BaseException:
        kill_group(proc, grace=2)
        proc.communicate()
        raise
    # a test runner may leave a server behind it: nothing of this call outlives it
    if members(proc.pid):
        kill_group(proc, grace=2)
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)
