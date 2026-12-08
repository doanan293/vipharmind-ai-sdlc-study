"""Multi-turn agent sessions: one CLI call per turn, resumed by session id, forkable.

claude: `-p --output-format stream-json`, `--resume <id>` from the second turn, `--resume <id>
--fork-session` on a fork's first turn. codex: `exec` then `exec resume <id>` (`exec fork <id>` on a
fork). agy: `-p=<text>` then `--conversation=<id>`. The codex/agy forms follow their --help on this
machine and are confirmed live in Task 12.

A fork is frozen at the moment fork() is called: the work tree and the whole agent HOME (which
holds the CLI's session files) are copied to dest/work and dest/config/home. The fork may run
later, after the main branch has gone on, and still starts from the copied state.
"""

import json
import logging
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from sdlc_harness.agents import (
    Usage,
    build_command,
    is_auth_error,
    is_quota_error,
    parse_usage,
)
from sdlc_harness.runner import _invoke
from sdlc_harness.workspace import CREDENTIALS, TOOL_DIR, _snapshots

log = logging.getLogger(__name__)
# one agent turn (one CLI call); 4 h since 2026-11-28 07:20 (1 h, then 2 h: spec turns that run a
# whole plan inline on a loaded machine were cut while still working)
AGENT_TURN_TIMEOUT_S = 14400

if TYPE_CHECKING:
    from sdlc_harness.b3.sandbox import Sandbox


@dataclass
class AgentTurn:
    message: str
    usage: Usage
    init_event: dict | None
    failed: (
        str | None
    )  # None, "quota", "auth", "timeout", "exit:<rc>", "error:<subtype>", "no_result"
    session_id: str | None = None
    # background tasks the CLI killed as the turn ended (claude): the agent stopped to wait for
    # work whose notification a headless (-p) process never gets
    background: tuple[str, ...] = ()


class Session(Protocol):
    session_id: str | None

    def send(self, text: str) -> AgentTurn: ...

    def fork(self, dest: Path) -> "Session": ...


def _events(transcript: str) -> list[dict]:
    out = []
    for line in transcript.splitlines():
        if line.lstrip().startswith("{"):
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if isinstance(e, dict):
                out.append(e)
    return out


def turn_command(
    agent: str,
    model: str,
    effort: str,
    prompt_file: Path,
    session_id: str | None,
    fork_from: str | None,
) -> list[str]:
    """The command for one turn. session_id: continue that session; fork_from: fork it."""
    if agent == "claude":
        cmd = build_command(agent, model, effort, prompt_file, b3=True)
        if fork_from:
            return [*cmd, "--resume", fork_from, "--fork-session"]
        return [*cmd, "--resume", session_id] if session_id else cmd
    if agent == "codex":
        cmd = build_command(agent, model, effort, prompt_file)
        target = fork_from or session_id
        if not target:
            return cmd
        flags = cmd[2:-1]  # between "codex exec" and the trailing "-"
        return ["codex", "exec", "fork" if fork_from else "resume", *flags, target, "-"]
    if agent == "agy":
        cmd = build_command(agent, model, effort, prompt_file)
        # agy has no fork flag; a fork continues its conversation in the copied HOME.
        target = fork_from or session_id
        return [*cmd[:-1], f"--conversation={target}", cmd[-1]] if target else cmd
    raise ValueError(f"unknown agent {agent!r}")


def session_id_of(agent: str, transcript: str) -> str | None:
    sid = None
    for e in _events(transcript):
        if agent == "claude" and e.get("type") in ("system", "result") and e.get("session_id"):
            sid = e["session_id"]
        elif agent == "codex" and e.get("type") == "thread.started" and e.get("thread_id"):
            sid = e["thread_id"]
        elif agent == "agy":
            r = e.get("result") if e.get("event") == "result" else e
            if e.get("event") in ("init", "result") and isinstance(r, dict):
                sid = r.get("conversation_id") or sid
    return sid


def final_message(agent: str, transcript: str) -> str:
    text = ""
    for e in _events(transcript):
        if agent == "claude" and e.get("type") == "result" and isinstance(e.get("result"), str):
            text = e["result"]
        elif agent == "codex" and e.get("type") == "item.completed":
            item = e.get("item") or {}
            if item.get("type") == "agent_message" and isinstance(item.get("text"), str):
                text = item["text"]
        elif agent == "agy" and e.get("event") == "result":
            resp = (e.get("result") or {}).get("response")
            text = resp if isinstance(resp, str) else text
    return text


def background_left(agent: str, transcript: str) -> list[str]:
    """Ids of the background tasks (run_in_background Bash, Monitor, background subagents) that
    the CLI killed after the agent's last message of the turn: `system/task_updated` with
    `patch.status == "killed"` (with a `task_notification` status "stopped") and no assistant
    event after it. A task the agent stopped itself is followed by more of its own messages.
    claude only; [] for the other agents."""
    if agent != "claude":
        return []
    evs = _events(transcript)
    last = max((i for i, e in enumerate(evs) if e.get("type") == "assistant"), default=-1)
    out: list[str] = []
    for e in evs[last + 1 :]:
        killed = (
            e.get("subtype") == "task_updated" and (e.get("patch") or {}).get("status") == "killed"
        )
        stopped = e.get("subtype") == "task_notification" and e.get("status") == "stopped"
        tid = e.get("task_id")
        if e.get("type") == "system" and (killed or stopped) and tid and tid not in out:
            out.append(str(tid))
    return out


def _init_event(agent: str, transcript: str) -> dict | None:
    for e in _events(transcript):
        if agent == "claude" and e.get("type") == "system" and e.get("subtype") == "init":
            return e
        if agent == "agy" and e.get("event") == "init":
            return e
        if agent == "codex" and e.get("type") == "thread.started":
            return e
    return None


def _failure(agent: str, rc: int, timed_out: bool, transcript: str, stderr: str) -> str | None:
    if is_quota_error(agent, rc, transcript, stderr):
        return "quota"
    if rc != 0 and is_auth_error(agent, rc, transcript, stderr):
        return "auth"
    if timed_out:
        return "timeout"
    if agent == "claude":
        result = next((e for e in reversed(_events(transcript)) if e.get("type") == "result"), None)
        if result is None:
            return f"exit:{rc}" if rc else "no_result"
        if result.get("is_error"):
            return f"error:{result.get('subtype') or 'unknown'}"
    if rc != 0:
        return f"exit:{rc}"
    return None


def _remap(env: dict[str, str], old: str, new: str) -> dict[str, str]:
    return {
        k: (new + v[len(old) :] if v == old or v.startswith(old + "/") else v)
        for k, v in env.items()
    }


def _repoint(tool_dir: Path, old: str, new: str) -> None:
    """Config files that name absolute paths in the old HOME (claude's plugin install records)
    now name the copy, so a fork never reads the main branch's HOME."""
    for f in [tool_dir / "settings.json", *tool_dir.glob("plugins/*.json")]:
        if f.is_file() and old in (text := f.read_text()):
            f.write_text(text.replace(old, new))


@dataclass
class CliSession:
    agent: str
    model: str
    effort: str
    work: Path
    env: dict[str, str]
    log_dir: Path
    session_id: str | None = None
    fork_from: str | None = None
    timeout_s: int = AGENT_TURN_TIMEOUT_S
    cred_parent: Path | None = None  # a fork's parent credential file, copied on the first send
    sandbox: "Sandbox | None" = None  # None: the CLI runs on the host (tests, debugging)
    after_turn: Callable[[], object] | None = None  # e.g. save a refreshed agy login
    account: int | None = None  # the login's account index, recorded in each turn's meta.json
    # the unit dir its containers are labelled with (sandbox.UNIT_LABEL); None: work.parent
    unit_dir: Path | None = None
    _n: int = field(default=0, init=False)

    def __post_init__(self) -> None:
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self._n = len(list(self.log_dir.glob("turn-*")))

    @property
    def _cred(self) -> Path | None:
        """The login file in this HOME; None for claude (token in the env)."""
        name = CREDENTIALS.get(self.agent)
        return Path(self.env["HOME"]) / TOOL_DIR[self.agent] / name if name else None

    def send(self, text: str) -> AgentTurn:
        cred = self._cred
        if cred is not None and self.cred_parent is not None and self.cred_parent.is_file():
            # the parent may have refreshed its token since the fork was frozen
            shutil.copy2(self.cred_parent, cred)
            _snapshots[str(cred)] = cred.read_bytes()
            self.cred_parent = None
        self._n += 1
        out = self.log_dir / f"turn-{self._n:02d}"
        out.mkdir(parents=True, exist_ok=True)
        prompt = out / "prompt.txt"
        prompt.write_text(text)
        cmd = turn_command(
            self.agent, self.model, self.effort, prompt, self.session_id, self.fork_from
        )
        (out / "command.json").write_text(json.dumps(cmd[:-1] if self.agent == "agy" else cmd))
        try:
            rc, timed_out, wall, container = self._run(cmd, out)
        finally:
            self._after_turn()
        transcript = (out / "transcript.jsonl").read_text(errors="replace")
        stderr = (out / "stderr.log").read_text(errors="replace")
        sid = session_id_of(self.agent, transcript)
        if sid:
            self.session_id, self.fork_from = sid, None
        turn = AgentTurn(
            message=final_message(self.agent, transcript),
            usage=parse_usage(self.agent, transcript),
            init_event=_init_event(self.agent, transcript),
            failed=_failure(self.agent, rc, timed_out, transcript, stderr),
            session_id=self.session_id,
            background=tuple(background_left(self.agent, transcript)),
        )
        (out / "meta.json").write_text(
            json.dumps(
                {
                    "rc": rc,
                    "timed_out": timed_out,
                    "wall_s": wall,
                    "failed": turn.failed,
                    "session_id": self.session_id,
                    "container": container,
                    "account": self.account,
                    "background_killed": list(turn.background),
                },
                indent=2,
            )
        )
        return turn

    def _after_turn(self) -> None:
        if self.after_turn is None:
            return
        try:
            self.after_turn()
        except (OSError, KeyError, TypeError, ValueError) as e:  # bookkeeping never fails a turn
            log.warning("after-turn hook failed: %s", type(e).__name__)

    def _run(self, cmd: list[str], out: Path) -> tuple[int, bool, float, dict | None]:
        if self.sandbox is None:
            return (*_invoke(cmd, self.work, out, self.env, self.timeout_s), None)
        from sdlc_harness.b3.sandbox import container_name, owned, sweep_unit

        unit = self.unit_dir or self.work.parent
        # a runner killed mid-turn leaves its container working in this tree and session
        sweep_unit(unit)
        name = container_name("turn", self.work)
        argv, client_env = self.sandbox.wrap(
            cmd, work=self.work, env=self.env, name=name, label_dir=self.work.parent, unit=unit
        )
        with owned(name):  # killing the docker client does not stop the container
            rc, timed_out, wall = _invoke(argv, self.work, out, client_env, self.timeout_s)
        return rc, timed_out, wall, {"name": name, "image": self.sandbox.image}

    def fork(self, dest: Path) -> "CliSession":
        """Freeze the session here: copy the work tree and HOME to dest; the fork's first turn
        resumes the parent id with a fork flag."""
        if not self.session_id:
            raise RuntimeError("cannot fork a session before its first turn")
        old_home = Path(self.env["HOME"])
        new_home = dest / "config" / "home"
        _copy_tree(self.work, dest / "work")
        shutil.copytree(old_home, new_home, symlinks=True)
        _repoint(new_home / TOOL_DIR[self.agent], str(old_home), str(new_home))
        return CliSession(
            self.agent,
            self.model,
            self.effort,
            dest / "work",
            _remap(self.env, str(old_home), str(new_home)),
            dest / "agent",
            session_id=None,
            fork_from=self.session_id,
            timeout_s=self.timeout_s,
            cred_parent=self._cred,
            sandbox=self.sandbox,
            account=self.account,
            unit_dir=self.unit_dir or self.work.parent,
        )


def _copy_tree(src: Path, dest: Path) -> None:
    """`cp -a` (symlinks kept): much faster than shutil.copytree on a tree with node_modules."""
    if dest.exists():
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cp", "-a", str(src), str(dest)], check=True, capture_output=True)


def open_session(
    agent: str,
    model: str,
    effort: str,
    work: Path,
    env: dict[str, str],
    log_dir: Path,
    *,
    session_id: str | None = None,
    fork_from: str | None = None,
    timeout_s: int = AGENT_TURN_TIMEOUT_S,
    cred_parent: Path | None = None,
    sandbox: "Sandbox | None" = None,
    after_turn: Callable[[], object] | None = None,
    account: int | None = None,
    unit_dir: Path | None = None,
) -> CliSession:
    """A session in `work` with the full agent env (scrub_env over prepare_home). session_id
    reopens a session after a restart; fork_from starts a fork (its HOME already copied)."""
    return CliSession(
        agent,
        model,
        effort,
        work,
        env,
        log_dir,
        session_id,
        fork_from,
        timeout_s,
        cred_parent,
        sandbox,
        after_turn,
        account,
        unit_dir,
    )
