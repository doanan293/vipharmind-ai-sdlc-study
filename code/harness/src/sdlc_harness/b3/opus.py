"""Opus sessions for B3 grading (tester, checker, read judge): one `claude -p` call per session.

Every grading module takes a `ModelFn` so unit tests pass fakes; `OpusModel` is the real one.
"""

import json
import logging
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from sdlc_harness.agents import build_command, is_auth_error, is_quota_error
from sdlc_harness.b3 import procs
from sdlc_harness.claude_accounts import with_claude_account
from sdlc_harness.runner import scrub_env
from sdlc_harness.workspace import prepare_config

_log = logging.getLogger(__name__)

# process groups of the Opus sessions running now (kill_live() on runner shutdown)
_LIVE: set[int] = set()
_LIVE_LOCK = threading.Lock()


def kill_live() -> int:
    """SIGKILL the process group of every running Opus session (simulated user, judges)."""
    with _LIVE_LOCK:
        pids = list(_LIVE)
    for pid in pids:
        try:
            os.killpg(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    return len(pids)


OPUS_MODEL = "claude-opus-5-5"
OPUS_EFFORT = "medium"
# The tester writes and runs Playwright scripts; it never needs the web or subagents.
TESTER_TOOLS = "Bash,Read,Write,Edit,Glob,Grep"


class ModelFn(Protocol):
    def __call__(self, prompt: str, *, tools: bool, cwd: Path, log: Path) -> str: ...


class ModelError(RuntimeError):
    """The model session failed (non-zero exit or timeout)."""


class ModelQuotaError(ModelError):
    """Out of quota or rate limited: the caller should retry later or on another account."""


class ModelAuthError(ModelError):
    """The login was rejected."""


def _kind(e: BaseException) -> str | None:
    """Which account failure a session error is ("quota", "auth"), or None for any other."""
    if isinstance(e, ModelQuotaError):
        return "quota"
    if isinstance(e, ModelAuthError):
        return "auth"
    return None


def opus_command(tools: bool, model: str = OPUS_MODEL) -> list[str]:
    """`claude -p` (Opus by default) at medium effort; prompt on stdin. No tools unless `tools`."""
    cmd = build_command("claude", model, OPUS_EFFORT, Path("-"))
    # --tools together with --safe-mode or an inline --settings made Opus 5.5's safeguards refuse
    # every checker prompt ("reasoning_extraction", 2026-11-27). A judge already runs in a fresh
    # config dir with --setting-sources "", so both flags are redundant here.
    out: list[str] = []
    it = iter(cmd)
    for arg in it:
        if arg == "--settings":
            next(it)  # its value
        elif arg != "--safe-mode":
            out.append(arg)
    return [*out, "--tools", TESTER_TOOLS if tools else ""]


def final_message(transcript: str) -> str:
    """The text of the last `result` event of a claude stream-json transcript."""
    text = ""
    for line in transcript.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("type") == "result" and isinstance(e.get("result"), str):
            text = e["result"]
    return text


def json_object(message: str) -> dict:
    """The answer's JSON object: the last ```json fenced block if there is one, else the last
    complete top-level {...} in the text. Answers often quote JSON (an API body) while
    reasoning and put the verdict last; taking the first object read a quoted 404 body once."""
    fenced = re.findall(r"```json\s*(\{.*?\})\s*```", message, flags=re.DOTALL)
    for block in reversed(fenced):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    decoder = json.JSONDecoder()
    found: list = []
    i = 0
    while i < len(message):
        if message[i] != "{":
            i += 1
            continue
        try:
            data, end = decoder.raw_decode(message, i)
        except json.JSONDecodeError:
            i += 1
            continue
        found.append(data)
        i = end
    if not found:
        raise ValueError("no JSON object in the answer")
    if not isinstance(found[-1], dict):
        raise ValueError("answer is not a JSON object")  # noqa: TRY004 - callers catch ValueError
    return found[-1]


def account_home(account: int | None, accounts_file: Path | None = None) -> Callable[[Path], dict]:
    """A `home_env`: a fresh HOME under the session's scratch dir; the claude login is the
    account's long-lived token in the env (workspace.claude_token), no login file is copied."""

    def make(scratch: Path) -> dict[str, str]:
        return prepare_config("claude", scratch, account, accounts_file)

    return make


PLAYWRIGHT_BROWSERS = Path.home() / ".cache" / "ms-playwright"  # shared by tester sessions


class OpusModel:
    """Runs one Opus session: prompt on stdin, stream-json transcript to `log`, final text back.

    Every session gets a fresh HOME / CLAUDE_CONFIG_DIR in a temporary scratch dir that is
    removed afterwards: `home_env(scratch)` returns those variables (default: account_home). The
    rest of the environment is the runner's allow-list, so agents' session transcripts, memories
    and settings are not reachable through HOME. `prefix` lets tests or wrappers put a launcher
    in front of `claude`.

    Account: `account=None` (default) takes the preferred claude account and, on a quota or
    login error, the next one at once (claude_accounts.with_claude_account); ModelQuotaError /
    ModelAuthError only when every account failed. `<log>.meta.json` records the account used.
    """

    def __init__(
        self,
        home_env: Callable[[Path], dict[str, str]] | None = None,
        timeout_s: int = 3600,
        prefix: tuple[str, ...] = (),
        account: int | None = None,
        accounts_file: Path | None = None,
        model: str = OPUS_MODEL,
    ):
        self.model = model
        self.home_env = home_env
        self.timeout_s = timeout_s
        self.prefix = prefix
        self.account = account
        self.accounts_file = accounts_file

    def __call__(self, prompt: str, *, tools: bool, cwd: Path, log: Path) -> str:
        attempts: list[dict] = []

        def one(account: int | None, make: Callable[[Path], dict[str, str]]) -> str:
            try:
                out = self._session(prompt, tools, cwd, log, make)
            except ModelError as e:
                attempts.append({"account": account, "error": _kind(e) or "error"})
                self._write_meta(log, account, attempts)
                raise
            attempts.append({"account": account, "error": None})
            self._write_meta(log, account, attempts)
            return out

        if self.home_env is not None:
            return one(None, self.home_env)
        if self.account is not None:
            return one(self.account, account_home(self.account, self.accounts_file))
        return with_claude_account(
            lambda a: one(a, account_home(a, self.accounts_file)),
            kind=_kind,
            down=lambda: ModelQuotaError("every claude account is out of quota or logged out"),
            what=f"judge session {log.name}",
        )

    def _write_meta(self, log: Path, account: int | None, attempts: list[dict]) -> None:
        log.parent.mkdir(parents=True, exist_ok=True)
        meta = {"model": self.model, "account": account, "attempts": attempts}
        log.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2))

    def _session(
        self, prompt: str, tools: bool, cwd: Path, log: Path, make: Callable[[Path], dict]
    ) -> str:
        with tempfile.TemporaryDirectory(prefix="b3-opus-") as tmp:
            scratch = Path(tmp)
            env = scrub_env("claude", dict(os.environ), make(scratch))
            # Some Playwright drivers bundle a Node build needing libatomic, missing on this
            # machine; the system Node runs them (tester and smoke sessions write Playwright code).
            node = shutil.which("node")
            if node and "PLAYWRIGHT_NODEJS_PATH" not in env:
                env["PLAYWRIGHT_NODEJS_PATH"] = node
            # the machine's browsers, not a download into the fresh HOME on every session
            env.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(PLAYWRIGHT_BROWSERS))
            return self._run(prompt, tools, cwd, log, env)

    def _run(self, prompt: str, tools: bool, cwd: Path, log: Path, env: dict) -> str:
        log.parent.mkdir(parents=True, exist_ok=True)
        stderr_path = log.with_suffix(".stderr.log")
        prompt_path = log.with_suffix(".prompt.txt")
        prompt_path.write_text(prompt)
        cmd = [*self.prefix, *opus_command(tools, self.model)]
        with (
            prompt_path.open("rb") as stdin,
            log.open("wb") as stdout,
            stderr_path.open("wb") as stderr,
        ):
            proc = subprocess.Popen(
                cmd,
                cwd=cwd,
                stdin=stdin,
                stdout=stdout,
                stderr=stderr,
                env=env,
                start_new_session=True,
            )
            with _LIVE_LOCK:
                _LIVE.add(proc.pid)
            timed_out = False
            try:
                proc.wait(timeout=self.timeout_s)
            except subprocess.TimeoutExpired:
                timed_out = True
            finally:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
                rc = proc.wait()
                # what the session started and moved to a group of its own (a tester's server)
                procs.kill_group(proc.pid, grace=2)
                with _LIVE_LOCK:
                    _LIVE.discard(proc.pid)
        transcript = log.read_text(errors="replace")
        err = stderr_path.read_text(errors="replace")
        if is_quota_error("claude", rc, transcript, err):
            raise ModelQuotaError(f"quota: {err[-500:]}")
        if is_auth_error("claude", rc, transcript, err):
            raise ModelAuthError(f"auth: {err[-500:]}")
        if timed_out:
            raise ModelError(f"Opus session timed out after {self.timeout_s}s")
        if rc != 0:
            raise ModelError(f"Opus session exited {rc}: {err[-500:]}")
        return final_message(transcript)


# Verdict statements only: a "Kết luận: / Verdict:" line, or a line that is nothing but an
# upper-case ĐẠT / TRƯỢT / PASS / FAIL token (with punctuation). App text such as
# "Mật khẩu không đạt yêu cầu" or "LOGIN FAILED" stays.
_VERDICT_LINE = re.compile(r"^\s*(?:kết luận|verdict)\s*:", re.IGNORECASE)
_VERDICT_TOKEN = re.compile(r"^[\W_]*(?:ĐẠT|TRƯỢT|PASS|PASSED|FAIL|FAILED)[\W_]*$")


def strip_verdicts(text: str) -> str:
    """Drop every line that states a verdict; observations remain."""
    return "\n".join(
        ln
        for ln in text.splitlines()
        if not _VERDICT_LINE.search(ln) and not _VERDICT_TOKEN.search(ln)
    ).strip()
