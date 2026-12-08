"""Blinding before grading (spec §3.6): the grader sees the run's code, never its process.

`blind_copy` copies the run's working tree (only files git would track, so no node_modules or
.venv) into a fresh repo with one commit by a neutral author, and deletes what could reveal the
arm or carry the agent's self-report: `docs/superpowers/`, `.superpowers/`, every `.md` file the
agent added relative to base, and session logs.
"""

import os
import re
import subprocess
import tempfile
from pathlib import Path

PROCESS_DIRS = ("docs/superpowers", ".superpowers")
# Agent session state and logs (CLI config dirs inside the repo, transcripts).
SESSION_DIRS = (".claude", ".codex", ".gemini", ".agy", ".antigravity", ".agents")
SESSION_SUFFIXES = (".jsonl", ".log")  # dropped only at the repo root (outside session dirs)
# Added .md files here are app content (prompts, help pages) and stay.
APP_MD_PREFIXES = ("backend/src/", "frontend/app/", "frontend/public/")
FIXTURE_DIRS = frozenset({"fixtures", "__fixtures__", "testdata", "test_data", "data"})
NEUTRAL = {
    "GIT_AUTHOR_NAME": "grader",
    "GIT_AUTHOR_EMAIL": "grader@localhost",
    "GIT_COMMITTER_NAME": "grader",
    "GIT_COMMITTER_EMAIL": "grader@localhost",
    "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
    "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
}
_ARM_WORD = re.compile(r"(?<![a-z])(?:spec|vibe|ablation)(?![a-z])", re.IGNORECASE)


def _git(*args: str, env: dict[str, str] | None = None, input_: str | None = None) -> str:
    return subprocess.run(
        ["git", *args],
        check=True,
        capture_output=True,
        text=True,
        input=input_,
        env={**os.environ, **(env or {})},
    ).stdout


def _stage(git_dir: Path, tree: Path) -> None:
    git_dir, tree = git_dir.resolve(), tree.resolve()
    _git("-C", str(tree), f"--git-dir={git_dir}", f"--work-tree={tree}", "add", "-A", ".")


def _tracked(git_dir: Path, tree: Path) -> list[str]:
    """Stage `tree` into the repo at `git_dir` (honouring its .gitignore) and list the paths."""
    _stage(git_dir, tree)
    return _git(f"--git-dir={git_dir}", "ls-files", "-z").split("\0")[:-1]


def _base_files(base: Path) -> set[str]:
    with tempfile.TemporaryDirectory() as tmp:
        _git("init", "-q", tmp)
        return set(_tracked(Path(tmp) / ".git", base))


def _hidden(rel: str, base_files: set[str]) -> bool:
    parts = rel.split("/")
    if any(rel == d or rel.startswith(d + "/") for d in PROCESS_DIRS):
        return True
    if any(p in SESSION_DIRS for p in parts[:-1]):
        return True
    if rel in base_files:
        return False
    if len(parts) == 1 and rel.endswith(SESSION_SUFFIXES):
        return True
    if not rel.lower().endswith(".md"):
        return False
    in_tests = any(p in ("tests", "test", "__tests__") for p in parts[:-1])
    fixture = in_tests and any(p in FIXTURE_DIRS for p in parts[:-1])
    return not (rel.startswith(APP_MD_PREFIXES) or fixture)


def blind_copy(work: Path, base: Path, dest: Path, *, dropped_log: Path | None = None) -> Path:
    """A blinded copy of `work` at `dest`: one neutral commit, no process docs or session logs.

    With `dropped_log`, the removed paths are written there, one per line.
    """
    if dest.exists() and any(dest.iterdir()):
        raise FileExistsError(f"{dest} is not empty")
    dest.mkdir(parents=True, exist_ok=True)
    _git("init", "-q", str(dest))
    git_dir = dest / ".git"
    files = _tracked(git_dir, work)
    base_files = _base_files(base)
    drop = [f for f in files if _hidden(f, base_files)]
    if dropped_log is not None:
        dropped_log.parent.mkdir(parents=True, exist_ok=True)
        dropped_log.write_text("".join(f + "\n" for f in drop))
    if drop:
        _git(f"--git-dir={git_dir}", "rm", "-q", "--cached", "--", *drop)
    _git("-C", str(dest), "checkout-index", "-a", "-f")
    _git(
        "-C",
        str(dest),
        "-c",
        "commit.gpgsign=false",
        "commit",
        "-q",
        "--no-verify",
        "-m",
        "snapshot",
        env=NEUTRAL,
    )
    return dest


def tree_diff(base: Path, other: Path) -> str:
    """Unified diff from `base` to `other`, both plain trees; ignored files left out."""
    with tempfile.TemporaryDirectory() as tmp:
        _git("init", "-q", tmp)
        git_dir = Path(tmp) / ".git"
        _tracked(git_dir, base)
        _git(
            f"--git-dir={git_dir}",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-q",
            "--no-verify",
            "-m",
            "base",
            env=NEUTRAL,
        )
        _stage(git_dir, other)
        return _git(f"--git-dir={git_dir}", "diff", "--cached", "--no-color", "HEAD")


def assert_blind_path(path: Path) -> None:
    """Graders see their paths; refuse any path component that names an arm."""
    for part in Path(path).parts:
        if _ARM_WORD.search(part):
            raise ValueError(f"path {path} names an arm ({part!r}); use a neutral run id")
