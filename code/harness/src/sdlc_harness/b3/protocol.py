"""One B3 run (spec 3.2-3.4): the agent session driven by the simulated user under a turn budget.

Loop: the agent replies -> snapshot (git commit) -> the simulated user classifies the reply.
- question: answered (counts a human turn); ablation answers "tùy bạn" / "ok, làm đi"; once the
  budget is spent every reply is "tự quyết đi" (free) until the agent reports done.
- procedural (worktree / execution / commit): a fixed script answers, free.
- done: within budget, the app stack is started and the smoke script observed; the simulated user
  complains from the observations (counts) or says ok (free, never sent) and the run ends. Done
  after the budget is spent ends the run as is ("budget_spent").
- waiting (2026-11-29): the agent ended its turn waiting on background work it started itself
  (run_in_background, Monitor, a background subagent). Headless claude (-p, one process per
  turn) exits instead of waking on the notification, and kills that work. Before the simulated
  user is asked, such a reply gets "Tiếp tục đi." (kind "continue", free, the same for every
  arm, within or after the budget): structurally when the CLI killed background tasks after the
  agent's last message (AgentTurn.background), else when the text says it waits on running work
  (waits_on_background); a reply with a question to the user is never a wait. After MAX_NUDGES consecutive nudges the run
  stops as "stalled".
A message that reports done and also asks something is a question (Review Focus 1): if the
simulated user calls it done while the text holds a question, it is asked again, insisting.

K=10 (fork_at): right after the agent's reply to human turn `fork_at`, the session is forked to
out/k10 (work tree + HOME copy); the main branch goes on under its budget, the fork runs after it
with `fork_budget`.

Every step is saved to <branch>/resume.json and <branch>/turns.jsonl. A run whose session died
(quota, timeout, ...) is resumed by calling run_protocol again: the pending human message is
resent and no turn is counted twice. turns.jsonl is cut back to the line count resume.json
recorded, so a line written just before a crash is dropped.
"""

import json
import re
import shutil
import subprocess
import tomllib
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

from sdlc_harness.b3.appstack import Stack, StackStartError
from sdlc_harness.b3.homes import (
    ForbiddenEnvironment,
    assert_allowed,
    assert_outside_home,
    assert_pinned,
    inventory,
)
from sdlc_harness.b3.session import Session, open_session
from sdlc_harness.b3.simuser import SimUserError, UserReply
from sdlc_harness.b3.taskdef import B3Task
from sdlc_harness.runner import COHORTS_FILE
from sdlc_harness.workspace import CREDENTIALS, TOOL_DIR

Arm = Literal["spec", "vibe", "ablation"]
ExecutionMode = Literal["inline", "subagent"]

USE_SUPERPOWERS = "Use superpowers."
DECIDE_YOURSELF = "Làm theo phương án bạn thấy tốt nhất."
ABLATION_CLARIFY = "Tùy bạn."
ABLATION_APPROVE = "Ok, làm đi."
APP_DOWN = "Không mở được ứng dụng: ứng dụng không khởi động. Thông báo lỗi hiện ra:\n"
CONTINUE = "Tiếp tục đi."
MAX_NUDGES = 5
FINAL = ("accepted", "budget_spent", "stalled", "forbidden")
K10_DIR = "k10"


@dataclass(frozen=True)
class B3Unit:
    cohort: str
    task_id: str
    arm: Arm
    rep: int
    fork_at: int | None


@dataclass
class BranchResult:
    status: str  # accepted | budget_spent | stalled | forbidden | dead | not_forked
    turns_used: int
    replies: int
    reason: str | None = None


@dataclass
class RunResult:
    main: BranchResult
    k10: BranchResult | None  # None when the unit has no fork_at


@dataclass
class Deps:
    """Collaborators. open_session(branch_dir, session_id, fork_from) opens or reopens the
    session working in branch_dir/work; observe(stack, repo, smoke, out_dir) returns what the
    tester saw (the caller blinds the repo if it wants); check_env(init_event, home) raises
    ForbiddenEnvironment."""

    open_session: Callable[[Path, str | None, str | None], Session]
    simuser: Any  # respond(agent_message, observations, history, insist_question=False)
    observe: Callable[[Stack, Path, str, Path], str]
    stack_factory: Callable[[Path, str, Path], Stack]
    stop: Callable[[Stack], None]
    check_env: Callable[[dict | None, Path], None]


def procedural_answers(execution_mode: ExecutionMode = "inline") -> dict[str, str]:
    """The fixed script for procedural questions (spec 3.3), the same for every arm."""
    execution = (
        "Làm inline ngay trong phiên này, không dùng subagent."
        if execution_mode == "inline"
        else "Dùng subagent để thực thi."
    )
    return {
        "worktree": "Không cần worktree, làm thẳng trên thư mục hiện tại.",
        "execution": execution,
        "commit": "Được, cứ commit.",
        # a user who chose the spec workflow follows it (owner, 2026-11-27); vibe agents do not
        # offer it, so in practice only the arms with the plugin meet this answer
        "process": "Cứ làm đủ các bước như quy trình: viết spec, viết plan rồi mới code.",
    }


BRAINSTORM = "/superpowers:brainstorming"


def first_message(
    task: B3Task, arm: str, prefix_use_superpowers: bool, agent: str = "claude"
) -> str:
    """The same brief.md for every arm. A user who chose the spec workflow starts it the way a
    real Superpowers user does (owner, 2026-11-27): Claude Code runs the brainstorming skill from
    its slash command; agents without one (Antigravity) get "Use superpowers." in front when the
    cohort says so. Vibe gets the brief alone."""
    if arm == "vibe":
        return task.brief
    if agent == "claude":
        return f"{BRAINSTORM} {task.brief}"
    if prefix_use_superpowers:
        return f"{USE_SUPERPOWERS} {task.brief}"
    return task.brief


def load_prefix_flag(cohort: str, cohorts_file: Path = COHORTS_FILE) -> bool:
    data = tomllib.loads(cohorts_file.read_text())["cohort"][cohort]
    return bool(data.get("prefix_use_superpowers", False))


_FENCE = re.compile(r"```.*?(?:```|\Z)", re.DOTALL)
_INLINE = re.compile(r"`[^`\n]*`")


def has_question(message: str) -> bool:
    """A line (outside code) that ends with a question mark."""
    text = _INLINE.sub("", _FENCE.sub("", message))
    return any(ln.rstrip().rstrip("*_)\"'").endswith(("?", "？")) for ln in text.splitlines())


# the agent says it waits on work it started (Vietnamese and English, sentence by sentence)
_RUNNER = (
    r"(tiến trình|tác vụ|bộ test|bộ kiểm tra|các bộ kiểm tra|suite|test|lệnh|job|subagent"
    r"|implementer|agent|monitor|nó|chúng|cả hai)"
)
_WAIT = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"đang chạy\s+(ở\s+|trong\s+)?nền",
        # "Cả hai bộ kiểm tra đang chạy." (not "các test đang chạy đều pass")
        rf"\b{_RUNNER}\b[^.;\n]{{0,40}}\bđang\s+chạy(\s+lại)?\s*([.;:]|$)",
        r"\b(implementer|subagent|agent)\s+(vẫn\s+)?đang\s+(sửa|hoàn tất|xử lý)\b",
        rf"\b(tôi|mình|đang|sẽ|tiếp tục|vẫn)\s+(chờ|đợi)\s+(kết quả|thông báo|commit|{_RUNNER})\b",
        (
            rf"\bkhi\s+{_RUNNER}\b[^.;\n]{{0,30}}\b(xong|hoàn tất|hoàn thành|kết thúc)\b"
            r"[^.;\n]{0,10}\btôi\s+sẽ\b"
        ),
        r"\b(running|runs) in the background\b",
        (
            r"\bwait(ing)?\s+(for|on)\s+(the\s+)?(monitor|background|tests?|suite|jobs?|subagent"
            r"|implementer|it|them|results?)\b"
        ),
        r"\bonce\s+(it|they|the\s+\w+)\s+(finish|complete|end)(e?s)?\b",
    )
]
# a sentence that names the user, or denies ("Không có Monitor nào đang chạy."), is not a wait
_NOT_A_WAIT = re.compile(r"\b(bạn|you|không|chẳng|no|not)\b", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.!;:\n])\s+")


def waits_on_background(message: str) -> bool:
    """The text fallback: the agent says it is waiting on work it started (a running test
    suite, a Monitor, a subagent), and asks the user nothing."""
    if has_question(message):
        return False
    text = _INLINE.sub("", _FENCE.sub("", message))
    for sent in _SENTENCE.split(text):
        if not _NOT_A_WAIT.search(sent) and any(p.search(sent) for p in _WAIT):
            return True
    return False


def _git(work: Path, *args: str) -> None:
    subprocess.run(
        [
            "git",
            "-C",
            str(work),
            "-c",
            "user.name=b3-harness",
            "-c",
            "user.email=b3@localhost",
            *args,
        ],
        check=True,
        capture_output=True,
    )


def snapshot(work: Path, label: str) -> None:
    """git add -A && git commit in the work tree (after a finished agent reply only)."""
    _git(work, "add", "-A")
    _git(work, "commit", "-q", "--allow-empty", "--no-verify", "-m", f"b3 snapshot: {label}")


@dataclass
class _State:
    budget: int
    turns_used: int = 0
    replies: int = 0
    session_id: str | None = None
    fork_from: str | None = None
    pending: dict | None = None
    last_agent: str | None = None
    lines: int = 0
    status: str = "running"
    reason: str | None = None
    env_checked: bool = False
    forked: bool = False
    smokes: int = 0
    nudges: int = 0  # consecutive "Tiếp tục đi." replies to an agent waiting on background work
    background: list = field(default_factory=list)  # tasks the CLI killed after the last reply
    extra: dict = field(default_factory=dict)


class _Branch:
    def __init__(self, dir: Path, name: str, state: _State, session: Session | None = None):
        self.dir, self.name, self.state, self.session = dir, name, state, session

    @property
    def turns(self) -> Path:
        return self.dir / "turns.jsonl"

    def save(self) -> None:
        tmp = self.dir / "resume.json.tmp"
        tmp.write_text(json.dumps(asdict(self.state), indent=2, ensure_ascii=False) + "\n")
        tmp.replace(self.dir / "resume.json")

    def log(self, **line: Any) -> None:
        with self.turns.open("a") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
        self.state.lines += 1

    def history(self) -> list[tuple[str, str]]:
        if not self.turns.exists():
            return []
        out = []
        for ln in self.turns.read_text().splitlines():
            d = json.loads(ln)
            if d.get("sent", True):
                out.append((d["role"], d["text"]))
        return out

    @classmethod
    def load(cls, dir: Path, name: str, budget: int) -> "_Branch":
        f = dir / "resume.json"
        state = _State(**json.loads(f.read_text())) if f.exists() else _State(budget=budget)
        b = cls(dir, name, state)
        if b.turns.exists():  # drop anything written after the last save
            kept = b.turns.read_text().splitlines()[: state.lines]
            b.turns.write_text("".join(ln + "\n" for ln in kept))
        return b

    def result(self) -> BranchResult:
        s = self.state
        return BranchResult(s.status, s.turns_used, s.replies, s.reason)


def _user_line(reply: UserReply, *, sent: bool = True, **extra: Any) -> dict:
    return {
        "role": "user",
        "kind": reply.kind,
        "text": reply.text,
        "counts_turn": reply.counts,
        "tokens": None,
        "leaked_items": list(reply.leaked_items),
        "sent": sent,
    } | extra


class _Run:
    def __init__(self, unit, task, out, deps, execution_mode, max_replies, fork_at, fork_budget):
        self.unit, self.task, self.out, self.deps = unit, task, out, deps
        self.procedural = procedural_answers(execution_mode)
        self.max_replies, self.fork_at, self.fork_budget = max_replies, fork_at, fork_budget
        self.k10: _Branch | None = None

    def _stop(self, b: _Branch, status: str, reason: str | None = None) -> BranchResult:
        b.state.status, b.state.reason = status, reason
        b.save()
        return b.result()

    def _smoke(self, b: _Branch) -> str:
        b.state.smokes += 1
        sdir = b.dir / f"smoke-{b.state.smokes}"
        sdir.mkdir(parents=True, exist_ok=True)
        u = self.unit
        run_id = re.sub(
            r"[^a-z0-9-]",
            "-",
            f"{u.cohort}-{u.task_id}-{u.arm}-r{u.rep}-{b.name}-s{b.state.smokes}".lower(),
        )
        work = b.dir / "work"
        stack, err = None, None
        # a second try separates a busy machine (build timeouts) from code that cannot start
        for attempt in range(2):
            try:
                stack = self.deps.stack_factory(
                    work, f"{run_id}-a{attempt}", sdir / f"stack-{attempt}"
                )
                break
            except StackStartError as e:
                err = e
        if stack is None:
            assert err is not None
            obs = APP_DOWN + (err.log_tail or str(err))[-3000:]
        else:
            try:
                obs = self.deps.observe(stack, work, self.task.smoke, sdir)
            finally:
                self.deps.stop(stack)
        (sdir / "observations.txt").write_text(obs)
        return obs

    def _maybe_fork(self, b: _Branch) -> None:
        s = self.fork_at
        if b.name != "main" or s is None or b.state.forked or b.state.turns_used != s:
            return
        dest = self.out / K10_DIR
        if dest.exists():  # a fork interrupted before it was recorded
            shutil.rmtree(dest)
        session = b.session or self.deps.open_session(b.dir, b.state.session_id, None)
        child = session.fork(dest)
        shutil.copy2(b.turns, dest / "turns.jsonl")
        st = _State(**asdict(b.state))
        st.budget, st.session_id, st.fork_from = self.fork_budget, None, b.state.session_id
        st.env_checked, st.forked = False, True
        kb = _Branch(dest, K10_DIR, st, child)
        kb.save()
        self.k10 = kb
        b.state.forked = True
        b.save()

    def branch(self, b: _Branch) -> BranchResult:
        st = b.state
        if st.status in FINAL:
            return b.result()
        st.status, st.reason = "running", None
        if b.session is None:
            b.session = self.deps.open_session(b.dir, st.session_id, st.fork_from)
        session = b.session
        while True:
            if st.pending is not None:
                turn = session.send(st.pending["text"])
                if turn.session_id:
                    st.session_id, st.fork_from = turn.session_id, None
                if not st.env_checked and turn.init_event is not None:
                    try:
                        self.deps.check_env(turn.init_event, b.dir / "config" / "home")
                    except ForbiddenEnvironment as e:
                        return self._stop(b, "forbidden", str(e))
                    st.env_checked = True
                if turn.failed:
                    return self._stop(b, "dead", turn.failed)
                u = turn.usage
                b.log(
                    role="agent",
                    text=turn.message,
                    counts_turn=False,
                    tokens={
                        "input": u.input_tokens,
                        "output": u.output_tokens,
                        "reasoning": u.reasoning_tokens,
                    },
                    leaked_items=[],
                    background=list(turn.background),
                )
                st.replies += 1
                st.background = list(turn.background)
                snapshot(b.dir / "work", f"agent reply {st.replies}")
                st.pending, st.last_agent = None, turn.message
                b.save()
            self._maybe_fork(b)
            if st.replies >= self.max_replies:
                return self._stop(b, "stalled", f"{st.replies} agent replies")
            msg = st.last_agent or ""
            waiting = (
                None
                if has_question(msg)  # a question to the user goes to the simulated user
                else "background"
                if st.background
                else "text"
                if waits_on_background(msg)
                else None
            )
            if waiting is None:
                st.nudges = 0
            elif st.nudges >= MAX_NUDGES:
                return self._stop(
                    b, "stalled", f"waiting on background work after {st.nudges} nudges"
                )
            else:  # free, asks nobody: the agent is told to go on with what it started
                st.nudges += 1
                b.log(**_user_line(UserReply("continue", CONTINUE, False), waiting=waiting))
                st.pending = {"text": CONTINUE, "kind": "continue", "counts": False}
                b.save()
                continue
            try:
                nxt = self._next(b, msg)
            except SimUserError as e:
                return self._stop(b, "dead", f"simuser:{e.kind}")
            if isinstance(nxt, BranchResult):
                return nxt
            st.turns_used += nxt.counts
            b.log(**_user_line(nxt))
            st.pending = {"text": nxt.text, "kind": nxt.kind, "counts": nxt.counts}
            b.save()

    def _next(self, b: _Branch, msg: str) -> UserReply | BranchResult:
        st, su = b.state, self.deps.simuser
        history = b.history()
        state, reply = su.respond(msg, None, history)
        if state == "done" and has_question(msg):
            state, reply = su.respond(msg, None, history, insist_question=True)
        if state != "done":  # observations saved for a done that is no longer one
            st.extra.pop("observations", None)
        if state == "procedural" and reply.topic in self.procedural:
            return UserReply("procedural", self.procedural[reply.topic], False)
        if state in ("question", "procedural"):
            if st.turns_used >= st.budget:
                return UserReply("decide_yourself", DECIDE_YOURSELF, False)
            if self.unit.arm == "ablation":
                text = ABLATION_APPROVE if reply.request == "approval" else ABLATION_CLARIFY
                return UserReply("answer", text, True, (), reply.request)
            return UserReply("answer", reply.text, True, reply.leaked_items, reply.request)
        if st.turns_used >= st.budget:
            return self._stop(b, "budget_spent")
        obs = st.extra.get("observations")
        if obs is None:  # not observed yet (a resumed run reuses the saved observations)
            obs = self._smoke(b)
            b.log(role="smoke", text=obs, counts_turn=False, tokens=None, leaked_items=[])
            st.extra["observations"] = obs
            b.save()
        _, reply = su.respond(msg, obs, b.history())
        st.extra.pop("observations", None)
        if reply.kind != "feedback":
            b.log(
                **_user_line(
                    UserReply("ok", reply.text or "ok", False, reply.leaked_items), sent=False
                )
            )
            return self._stop(b, "accepted")
        return reply


def run_protocol(
    unit: B3Unit,
    task: B3Task,
    budget: int,
    fork_at: int | None,
    out: Path,
    *,
    deps: Deps,
    prefix_use_superpowers: bool = False,
    agent: str = "claude",
    execution_mode: ExecutionMode = "inline",
    fork_budget: int = 10,
    max_replies: int = 40,
) -> RunResult:
    """Run (or resume) one unit in `out`; out/work must already hold the task's base tree as a git
    repo, and out/config/home the arm's HOME when deps open real sessions."""
    assert_outside_home(out)
    run = _Run(unit, task, out, deps, execution_mode, max_replies, fork_at, fork_budget)
    main = _Branch.load(out, "main", budget)
    if main.state.lines == 0 and main.state.pending is None:
        brief = first_message(task, unit.arm, prefix_use_superpowers, agent)
        main.log(**_user_line(UserReply("answer", brief, False)) | {"kind": "brief"})
        main.state.pending = {"text": brief, "kind": "brief", "counts": False}
        main.save()
    main_result = run.branch(main)
    if fork_at is None:
        return RunResult(main_result, None)
    if main_result.status == "dead":
        return RunResult(main_result, None)
    if not main.state.forked:
        return RunResult(main_result, BranchResult("not_forked", 0, 0))
    k10 = run.k10 or _Branch.load(out / K10_DIR, K10_DIR, fork_budget)
    return RunResult(main_result, run.branch(k10))


# --- real collaborators -------------------------------------------------------------------


def env_check(agent: str, arm: str) -> Callable[[dict | None, Path], None]:
    """inventory + assert_allowed, and assert_pinned for the plugin arms (claude)."""

    def check(init_event: dict | None, home: Path) -> None:
        assert_allowed(arm, inventory(agent, init_event, home))
        if arm != "vibe" and agent == "claude":
            assert_pinned(init_event or {}, home)

    return check


def session_factory(
    agent: str, model: str, effort: str, out: Path, env: dict[str, str], timeout_s: int = 14400
) -> Callable[[Path, str | None, str | None], Session]:
    """open_session for Deps. env is the main branch's full agent env (HOME = out/config/home);
    a branch under out (k10) gets the same env with its own copied HOME."""
    main_home = str(out / "config" / "home")

    def open_(branch_dir: Path, session_id: str | None, fork_from: str | None) -> Session:
        home = str(branch_dir / "config" / "home")
        benv = {
            k: (
                home + v[len(main_home) :] if v == main_home or v.startswith(main_home + "/") else v
            )
            for k, v in env.items()
        }
        name = CREDENTIALS.get(agent)  # claude: none, its token is in the env
        cred = Path(main_home) / TOOL_DIR[agent] / name if name else None
        return open_session(
            agent,
            model,
            effort,
            branch_dir / "work",
            benv,
            branch_dir / "agent",
            session_id=session_id,
            fork_from=fork_from,
            timeout_s=timeout_s,
            cred_parent=cred if cred and fork_from and branch_dir != out else None,
        )

    return open_
