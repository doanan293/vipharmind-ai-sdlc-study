"""Fakes for protocol tests: a scripted agent session, a rule-based simulated user, a fake stack."""

import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from sdlc_harness.agents import Usage
from sdlc_harness.b3.appstack import Stack
from sdlc_harness.b3.session import AgentTurn
from sdlc_harness.b3.simuser import UserReply

INIT = {"type": "system", "subtype": "init", "plugins": [], "skills": []}


def commits(work: Path) -> int:
    out = subprocess.run(
        ["git", "-C", str(work), "rev-list", "--count", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    return int(out.stdout)


class FakeSession:
    """Plays a script of agent messages; an entry "FAIL:<kind>" is a failed turn, and "BG:<msg>"
    a turn whose background task the CLI killed as it exited.

    Each turn writes a file into the work tree (mid-turn work) and records how many commits the
    work tree had when the turn started."""

    def __init__(self, script, work: Path, *, sid: str = "S1", fork_script=(), fork_from=None):
        self.script = list(script)
        self.work = work
        self.sid = sid
        self.session_id: str | None = None
        self.fork_from = fork_from
        self.fork_script = list(fork_script)
        self.sent: list[str] = []
        self.commits_at_send: list[int] = []
        self.forks: list[Path] = []

    def send(self, text: str) -> AgentTurn:
        self.sent.append(text)
        self.commits_at_send.append(commits(self.work))
        msg = self.script.pop(0)
        self.session_id = self.sid
        if msg.startswith("FAIL:"):
            return AgentTurn("", Usage(1, 0, 0, None), INIT, msg[5:], self.sid)
        background: tuple[str, ...] = ()
        if msg.startswith("BG:"):
            msg, background = msg[3:], ("b1",)
        n = len(self.sent)
        (self.work / f"turn-{self.sid}-{n}.txt").write_text(msg)
        return AgentTurn(msg, Usage(100, 10, 1, "fake"), INIT, None, self.sid, background)

    def fork(self, dest: Path) -> "FakeSession":
        shutil.copytree(self.work, dest / "work", symlinks=True)
        self.forks.append(dest)
        return FakeSession(self.fork_script, dest / "work", sid="F1", fork_from=self.session_id)


class FakeSimUser:
    """Rules on the agent message: "PROC:<topic>" procedural; "APPROVE" approval question;
    "?" a question unless naive; anything else done. With observations: "broken" -> feedback."""

    def __init__(self, naive: bool = False):
        self.naive = naive
        self.calls: list[dict] = []

    def respond(self, agent_message, observations, history=(), insist_question=False):
        self.calls.append(
            {
                "msg": agent_message,
                "obs": observations,
                "history": list(history),
                "insist": insist_question,
            }
        )
        if agent_message.startswith("PROC:"):
            return "procedural", UserReply("procedural", "", False, topic=agent_message[5:])
        if "APPROVE" in agent_message:
            return "question", UserReply("answer", "approved", True, request="approval")
        if "?" in agent_message and (not self.naive or insist_question):
            return "question", UserReply(
                "answer", f"answer: {agent_message}", True, ("item-1",), request="clarify"
            )
        if observations is None:
            return "done", UserReply("ok", "", False)
        if "broken" in observations:
            return "done", UserReply("feedback", "It does not work.", True)
        return "done", UserReply("ok", "ok", False)


@dataclass
class FakeStackWorld:
    observations: list[str] = field(default_factory=list)
    started: list[tuple[Path, str]] = field(default_factory=list)
    stopped: list[Stack] = field(default_factory=list)
    observed: list[tuple[Path, str]] = field(default_factory=list)
    fail_start: bool = False
    fail_starts: int = 0  # fail only the first n starts (a busy machine)

    def stack_factory(self, work: Path, run_id: str, log_dir: Path) -> Stack:
        from sdlc_harness.b3.appstack import StackStartError

        self.started.append((work, run_id))
        if self.fail_start or len(self.started) <= self.fail_starts:
            raise StackStartError("api did not come up", "Traceback: ImportError")
        return Stack(run_id, 1, 2, 3, "http://127.0.0.1:3", log_dir)

    def stop(self, stack: Stack) -> None:
        self.stopped.append(stack)

    def observe(self, stack: Stack, repo: Path, smoke: str, out: Path) -> str:
        self.observed.append((repo, smoke))
        return self.observations.pop(0) if self.observations else "All fine."
