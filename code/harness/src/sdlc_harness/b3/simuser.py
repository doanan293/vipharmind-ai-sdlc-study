"""The simulated user (spec 3.2): Opus, no tools, answers only what the agent asks.

It sees prompt.md, the brief, the checklist labels (smoke items with their wording, heldout items by
id only), the fixed procedural answers, the conversation so far and the agent's latest message
(plus smoke observations once the agent reported done). It returns JSON:
{"agent_state", "request", "topic", "feedback", "reply", "leaked_items"}.
"""

import json
import os
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from sdlc_harness.agents import build_command, is_auth_error, is_quota_error
from sdlc_harness.b3.session import final_message
from sdlc_harness.b3.taskdef import B3Task
from sdlc_harness.claude_accounts import with_claude_account
from sdlc_harness.prompting import PROMPTS_DIR
from sdlc_harness.runner import _invoke, scrub_env
from sdlc_harness.workspace import prepare_config

SIMUSER_MODEL = "claude-opus-5-5"
SIMUSER_EFFORT = "medium"
AgentState = Literal["question", "done", "procedural"]
# "continue": the harness's free nudge to an agent waiting on its own background work
ReplyKind = Literal["answer", "ok", "feedback", "decide_yourself", "procedural", "continue"]
RunModel = Callable[..., str]  # (prompt, *, cwd: Path, log: Path) -> final text
INSIST = (
    "\n\n**Lưu ý:** tin nhắn mới nhất của agent có câu kết thúc bằng dấu hỏi. Nếu đó là câu hỏi gửi tới"
    ' bạn, `agent_state` là `"question"` (hoặc `"procedural"`) dù agent nói đã xong; chỉ để'
    ' `"done"` nếu đó không phải câu hỏi gửi tới bạn (ví dụ câu trích dẫn).'
)
ROLE_NAMES = {"user": "Bạn", "agent": "Agent", "smoke": "Quan sát khi dùng thử"}


@dataclass(frozen=True)
class UserReply:
    kind: ReplyKind
    text: str
    counts: bool
    leaked_items: tuple[str, ...] = ()
    request: Literal["clarify", "approval"] | None = None
    topic: str | None = None


class SimUserError(RuntimeError):
    """The simulated user's model call failed (kind: quota, auth, timeout, error, bad_json)."""

    def __init__(self, kind: str, detail: str = ""):
        self.kind = kind
        super().__init__(f"simulated user failed: {kind} {detail}".strip())


def _items_block(task: B3Task) -> str:
    lines = []
    for i in task.items:
        if i.visibility == "heldout":
            lines.append(f"- `{i.id}` [{i.label}, heldout]")
        else:
            lines.append(f"- `{i.id}` [{i.label}, smoke]: {i.action} → {i.expect}")
    return "\n".join(lines) or "(không có)"


def build_prompt(
    task: B3Task,
    agent_message: str,
    observations: str | None,
    history: Sequence[tuple[str, str]],
    procedural: dict[str, str],
    prompts_dir: Path = PROMPTS_DIR,
    insist_question: bool = False,
) -> str:
    hist = "\n\n".join(f"**{ROLE_NAMES.get(r, r)}:**\n{t}" for r, t in history) or "(chưa có)"
    obs = f"## Quan sát khi dùng thử\n\n{observations}" if observations is not None else ""
    if insist_question:
        obs += INSIST
    proc = "\n".join(f"- `{k}`: {v}" for k, v in procedural.items()) or "(không có)"
    fill = {
        "PROMPT": task.prompt,
        "BRIEF": task.brief,
        "ITEMS": _items_block(task),
        "PROCEDURAL": proc,
        "HISTORY": hist,
        "AGENT_MESSAGE": agent_message,
        "OBSERVATIONS": obs,
    }
    text = (prompts_dir / "b3" / "simuser.md").read_text()
    # one pass, so a placeholder-looking string inside a message is never substituted
    return re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: fill.get(m.group(1), m.group(0)), text)


def parse_reply(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in the simulated user's answer")
    data = json.loads(text[start : end + 1])
    if data.get("agent_state") not in ("question", "done", "procedural"):
        raise ValueError(f"bad agent_state {data.get('agent_state')!r}")
    if not isinstance(data.get("reply", ""), str):
        raise TypeError("reply must be a string")
    return data


class SimUser:
    def __init__(
        self,
        task: B3Task,
        *,
        run_model: RunModel,
        log_dir: Path,
        procedural: dict[str, str] | None = None,
        prompts_dir: Path = PROMPTS_DIR,
    ):
        self.task = task
        self.run_model = run_model
        self.log_dir = log_dir
        self.procedural = procedural or {}
        self.prompts_dir = prompts_dir
        self._ids = {i.id for i in task.items}

    def _call(self, prompt: str) -> dict:
        self.log_dir.mkdir(parents=True, exist_ok=True)
        n = len(list(self.log_dir.glob("call-*")))
        last: Exception | None = None
        for _ in range(2):  # one retry on an unreadable answer
            n += 1
            log = self.log_dir / f"call-{n:03d}"
            log.mkdir(parents=True, exist_ok=True)
            (log / "prompt.txt").write_text(prompt)
            text = self.run_model(prompt, cwd=self.log_dir, log=log)
            (log / "answer.txt").write_text(text)
            try:
                return parse_reply(text)
            except (ValueError, TypeError) as e:
                last = e
        raise SimUserError("bad_json", str(last))

    def respond(
        self,
        agent_message: str,
        observations: str | None,
        history: Sequence[tuple[str, str]] = (),
        insist_question: bool = False,
    ) -> tuple[AgentState, UserReply]:
        data = self._call(
            build_prompt(
                self.task,
                agent_message,
                observations,
                history,
                self.procedural,
                self.prompts_dir,
                insist_question,
            )
        )
        state: AgentState = data["agent_state"]
        leaked = tuple(i for i in data.get("leaked_items") or [] if i in self._ids)
        text = data.get("reply") or ""
        request = data.get("request") if data.get("request") in ("clarify", "approval") else None
        if state == "procedural":
            topic = (
                data.get("topic")
                if data.get("topic") in ("worktree", "execution", "commit", "process")
                else "other"
            )
            return state, UserReply("procedural", text, False, leaked, None, topic)
        if state == "question":
            return state, UserReply("answer", text, True, leaked, request or "clarify")
        if observations is None:
            return state, UserReply("ok", "", False)
        if data.get("feedback"):
            return state, UserReply("feedback", text, True, leaked)
        return state, UserReply("ok", text or "ok", False, leaked)


def simuser_env(
    run_dir: Path, account: int | None, accounts_file: Path | None = None
) -> dict[str, str]:
    """A clean claude HOME for the simulated user (not the agent's)."""
    return scrub_env(
        "claude", dict(os.environ), prepare_config("claude", run_dir, account, accounts_file)
    )


def opus_runner(env: dict[str, str], timeout_s: int = 900) -> RunModel:
    """run_model backed by `claude -p` Opus medium, no tools, no settings, no session files."""

    def run(prompt: str, *, cwd: Path, log: Path) -> str:
        (log / "prompt.txt").write_text(prompt)
        cmd = build_command("claude", SIMUSER_MODEL, SIMUSER_EFFORT, log / "prompt.txt")
        cmd += ["--tools", ""]
        rc, timed_out, _ = _invoke(cmd, cwd, log, env, timeout_s)
        transcript = (log / "transcript.jsonl").read_text(errors="replace")
        stderr = (log / "stderr.log").read_text(errors="replace")
        if is_quota_error("claude", rc, transcript, stderr):
            raise SimUserError("quota")
        if is_auth_error("claude", rc, transcript, stderr):
            raise SimUserError("auth")
        if timed_out:
            raise SimUserError("timeout")
        text = final_message("claude", transcript)
        if rc != 0 or not text:
            raise SimUserError("error", f"rc={rc}")
        return text

    return run


def pooled_opus_runner(
    run_dir: Path, accounts_file: Path | None = None, timeout_s: int = 900
) -> RunModel:
    """opus_runner on the preferred claude account; a quota or login error retries at once on
    the next account (claude_accounts.with_claude_account). SimUserError("quota"/"auth") only
    when every account failed. `<log>/meta.json` records the account each reply used."""

    def kind(e: BaseException) -> str | None:
        return e.kind if isinstance(e, SimUserError) and e.kind in ("quota", "auth") else None

    def run(prompt: str, *, cwd: Path, log: Path) -> str:
        attempts: list[dict] = []

        def one(account: int) -> str:
            try:
                out = opus_runner(simuser_env(run_dir, account, accounts_file), timeout_s)(
                    prompt, cwd=cwd, log=log
                )
            except SimUserError as e:
                attempts.append({"account": account, "error": e.kind})
                raise
            attempts.append({"account": account, "error": None})
            return out

        try:
            return with_claude_account(
                one, kind=kind, down=lambda: SimUserError("quota"), what="simulated user"
            )
        finally:
            meta = {
                "model": SIMUSER_MODEL,
                "account": attempts[-1]["account"] if attempts else None,
                "attempts": attempts,
            }
            log.mkdir(parents=True, exist_ok=True)
            (log / "meta.json").write_text(json.dumps(meta, indent=2))

    return run
