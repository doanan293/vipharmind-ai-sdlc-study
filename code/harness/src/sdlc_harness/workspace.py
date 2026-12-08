"""Per-run isolation: contaminant stripping, agent logins and a clean agent config dir."""

import functools
import json
import logging
import os
import shutil
import subprocess
import threading
import tomllib
from pathlib import Path
from typing import Literal

log = logging.getLogger(__name__)

Agent = Literal["claude", "agy", "codex"]

ACCOUNTS_FILE = Path(__file__).resolve().parents[2] / "accounts.local.toml"
# Files that would steer or inform the agent: the project's historical design specs and plans
# (written before the commit, they can describe the very feature), agent instruction files and
# agent config/skill dirs. Removed from the exported tree before the baseline commit.
# Names are matched case-insensitively, at any depth.
CONTAMINANT_DIRS = frozenset(
    {"superpowers", ".claude", ".agents", ".codex", ".gemini", ".cursor", ".windsurf"}
)
CONTAMINANT_FILES = frozenset(
    {
        "claude.md",
        "gemini.md",
        "skills-lock.json",
        ".cursorrules",
        ".windsurfrules",
    }
)
COPILOT_FILE = ("copilot-instructions.md", ".github")  # (name, parent dir name)
SCAN_SKIP = frozenset({".git", ".venv", "node_modules"})


def find_contaminants(root: Path, keep: frozenset[str] = frozenset()) -> list[str]:
    """Top-most contaminant paths under root (relative, sorted); .git/.venv are not scanned.
    `keep` names root-level files that are project content for this experiment."""
    found: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        for d in sorted(dirnames):
            if d.lower() in CONTAMINANT_DIRS:
                found.append((here / d).relative_to(root).as_posix())
        dirnames[:] = sorted(
            d for d in dirnames if d.lower() not in CONTAMINANT_DIRS and d not in SCAN_SKIP
        )
        for f in filenames:
            low = f.lower()
            kept = here == root and f in keep
            if not kept and (
                low in CONTAMINANT_FILES
                or (low, here.name.lower()) == COPILOT_FILE
                or (low == "agents.md" and here == root)  # elsewhere it may be project docs
            ):
                found.append((here / f).relative_to(root).as_posix())
    return sorted(found)


def strip_contaminants(root: Path, keep: frozenset[str] = frozenset()) -> list[str]:
    """Delete every contaminant under root (except root files in `keep`); return what was removed."""
    removed = find_contaminants(root, keep)
    for rel in removed:
        target = root / rel
        if target.is_dir() and not target.is_symlink():
            shutil.rmtree(target)
        else:
            target.unlink()
    return removed


def _account_source(agent: str, account: int, accounts_file: Path) -> Path:
    data = tomllib.loads(accounts_file.read_text())
    try:
        src = data[agent][str(account)]
    except KeyError:
        raise KeyError(f"no {agent} account {account} in {accounts_file}") from None
    if not isinstance(src, str):
        raise TypeError(f"{agent} account {account}: expected a path")
    return Path(src).expanduser()


def _credential_source(agent: str, account: int, accounts_file: Path) -> Path:
    """The account's credential file: the path itself, or CREDENTIALS[agent] inside a dir."""
    path = _account_source(agent, account, accounts_file)
    return path / CREDENTIALS[agent] if path.is_dir() else path


# Login files copied into the run HOME (and written back when the CLI refreshes them). claude has
# none: it logs in with a long-lived token in CLAUDE_CODE_OAUTH_TOKEN (claude_token), so nothing
# reads or writes the owner's own ~/.claude/.credentials.json.
CREDENTIALS = {
    "codex": "auth.json",
    "agy": "antigravity-oauth-token",
}
CLAUDE_TOKEN_ENV = "CLAUDE_CODE_OAUTH_TOKEN"
# account -> token file, e.g. "1=~/.config/claude/oauth-token-sun,2=~/.config/claude/oauth-token"
CLAUDE_TOKEN_FILES_ENV = "SDLC_CLAUDE_TOKEN_FILES"
CLAUDE_TOKEN_FILE_ENV = "SDLC_CLAUDE_TOKEN_FILE"  # older single-file override: account 1 only
DEFAULT_CLAUDE_TOKEN_FILE = "~/.config/claude/oauth-token"  # the Max subscription
# 1 = Teams (5-hour window, used first whenever it has quota), 2 = Max (fallback)
DEFAULT_CLAUDE_TOKEN_FILES = {
    1: "~/.config/claude/oauth-token-bao",  # Bảo, first (owner 2026-11-28 17:0x)
    2: "~/.config/claude/oauth-token-thinh",  # Thịnh, second
    3: "~/.config/claude/oauth-token-sun",  # Teams (sun), third
    4: DEFAULT_CLAUDE_TOKEN_FILE,  # Max, last, capped at 70% weekly
}


class MissingTokenError(RuntimeError):
    """The claude token file is missing or empty (the message names the path, never a value)."""


def claude_token_files() -> dict[int, Path]:
    """Every configured claude account and its token file (present or not), in account order."""
    spec = os.environ.get(CLAUDE_TOKEN_FILES_ENV)
    if spec:
        files: dict[int, str] = {}
        for part in spec.split(","):
            if part.strip():
                k, _, v = part.partition("=")
                files[int(k)] = v.strip()
    elif os.environ.get(CLAUDE_TOKEN_FILE_ENV):
        files = {1: os.environ[CLAUDE_TOKEN_FILE_ENV]}
    else:
        files = DEFAULT_CLAUDE_TOKEN_FILES
    return {k: Path(files[k]).expanduser() for k in sorted(files)}


def claude_accounts() -> list[int]:
    """The configured claude accounts whose token file exists, preferred first (1, 2, ...)."""
    return [k for k, p in claude_token_files().items() if p.is_file()]


def claude_token_file(account: int | None = None) -> Path:
    """The token file of `account`; None: the preferred account that has a file (else the
    first configured, so the error names a path)."""
    files = claude_token_files()
    if account is None:
        present = claude_accounts()
        account = present[0] if present else next(iter(files))
    try:
        return files[account]
    except KeyError:
        raise MissingTokenError(f"no claude token file configured for account {account}") from None


def claude_token(account: int | None = None) -> str:
    """The long-lived claude login token (`claude setup-token`) of `account` (None: the
    preferred one). Never log or write it."""
    path = claude_token_file(account)
    try:
        token = path.read_text().strip()
    except OSError as e:
        raise MissingTokenError(f"claude token file {path} not readable") from e
    if not token:
        raise MissingTokenError(f"claude token file {path} is empty")
    return token


def claude_tokens() -> list[str]:
    """The tokens of every configured account that has one (for the token exposure check)."""
    out = []
    for account in claude_accounts():
        try:
            out.append(claude_token(account))
        except MissingTokenError:
            continue
    return out


# where each CLI keeps its state under HOME; HOME is the per-attempt config/home for every agent
TOOL_DIR = {"claude": ".claude", "codex": ".codex", "agy": ".gemini/antigravity-cli"}
CODEX_CONFIG = """# written by sdlc-harness: user-level extras off, stock tools untouched (ruling R11)
project_doc_max_bytes = 0

[skills]
bundled = { enabled = false }
include_instructions = false

[features]
apps = false
plugins = false
remote_plugin = false
memories = false
hooks = false
"""


@functools.cache
def host_uv_dirs() -> dict[str, str]:
    """The host's uv cache and Python dirs: agents run with a fresh HOME but must not need the
    network to `uv run` the already-synced project."""
    out = {}
    for var, args in (
        ("UV_CACHE_DIR", ("cache", "dir")),
        ("UV_PYTHON_INSTALL_DIR", ("python", "dir")),
    ):
        out[var] = (
            os.environ.get(var)
            or subprocess.run(
                ["uv", *args], check=True, capture_output=True, text=True
            ).stdout.strip()
        )
    return out


def prepare_config(
    agent: Agent, run_dir: Path, account: int | None, accounts_file: Path | None = None
) -> dict[str, str]:
    """Create run_dir/config/home, a fresh HOME holding only one account's login; return the env.

    Every agent gets the same layout: HOME is the fresh dir (so nothing under the real ~ is
    found: memories, skills, plugins, instructions), uv uses the host cache read-only-in-spirit.
    claude: no file is copied; the env carries `account`'s token (CLAUDE_TOKEN_ENV; None: the
    preferred account).
    """
    home = run_dir / "config" / "home"
    tool = home / TOOL_DIR[agent]
    tool.mkdir(parents=True, exist_ok=True)
    env = {"HOME": str(home), **host_uv_dirs()}
    if agent == "claude":
        return {**env, "CLAUDE_CONFIG_DIR": str(tool), CLAUDE_TOKEN_ENV: claude_token(account)}
    account = 1 if account is None else account
    source = _credential_source(agent, account, accounts_file or ACCOUNTS_FILE)
    dest = tool / CREDENTIALS[agent]
    shutil.copy2(source, dest)
    _snapshots[str(dest)] = dest.read_bytes()
    if agent == "codex":
        (tool / "config.toml").write_text(CODEX_CONFIG)
        return {**env, "CODEX_HOME": str(tool)}
    return env


_snapshots: dict[str, bytes] = {}  # credential copy path -> bytes as copied from the source
_cred_locks: dict[tuple[str, int], threading.Lock] = {}
_cred_locks_guard = threading.Lock()


def _is_json(data: bytes) -> bool:
    try:
        json.loads(data)
    except ValueError:
        return False
    return True


def write_back_credentials(
    agent: str, run_dir: Path, account: int, accounts_file: Path | None = None
) -> bool:
    """Copy a token the agent refreshed back to the account source (temp file + os.replace, 0600).

    Only when the run's copy differs from what prepare_config copied; serialised per account.
    Returns whether the source was updated.
    """
    if agent not in CREDENTIALS:  # claude: token from the environment, nothing to write back
        return False
    dest = run_dir / "config" / "home" / TOOL_DIR[agent] / CREDENTIALS[agent]
    original = _snapshots.get(str(dest))
    if original is None or not dest.is_file():
        return False
    new = dest.read_bytes()
    if new == original or not new.strip() or not _is_json(new):
        return False
    source = _credential_source(agent, account, accounts_file or ACCOUNTS_FILE).resolve()
    with _cred_locks_guard:
        lock = _cred_locks.setdefault((agent, account), threading.Lock())
    with lock:
        # compare-and-swap: only replace the token this unit started from
        if not source.is_file() or source.read_bytes() != original:
            log.warning(
                "%s account %d: source changed during the run, not written back", agent, account
            )
            return False
        tmp = source.with_name(f".{source.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(new)
            os.chmod(tmp, 0o600)
            os.replace(tmp, source)
        finally:
            tmp.unlink(missing_ok=True)
    _snapshots[str(dest)] = new
    return True
