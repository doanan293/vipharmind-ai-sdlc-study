"""Build a task base by removing a feature from the clean tree (git archive + remove.patch)."""

import re
import subprocess
import tempfile
from pathlib import Path

from sdlc_harness.b3.taskdef import B3Task
from sdlc_harness.vcs import export_tree
from sdlc_harness.workspace import strip_contaminants

# The repo's own coding rules (AGENTS.md -> docs/engineering-guide.md; CLAUDE.md imports
# AGENTS.md) are project content both arms see, like any real repository (owner, 2026-11-27).
PROJECT_GUIDES = frozenset({"AGENTS.md", "CLAUDE.md"})

LEAK_PATHS: tuple[str, ...] = (
    "docs/superpowers",
    ".superpowers",
    ".claude",
    ".agents",
    "docs/features.md",
    "docs/cleanup",
    "frontend/demo-videos",
    "docs/demo",
    "frontend/coverage",  # coverage reports quote the source of every file (one was committed once)
)

# Generic identifiers that appear in many unrelated files; never useful as leak needles.
COMMON_WORDS = frozenset(
    {
        "function",
        "response",
        "request",
        "component",
        "components",
        "settings",
        "handler",
        "service",
        "session",
        "payload",
        "exception",
        "database",
        "callback",
        "template",
        "required",
        "optional",
        "property",
        "interface",
        "default",
        "options",
        "context",
    }
)

_ROUTE = re.compile(r"/api/v1/[\w\-/{}:.]*[\w}]")
_ERROR_CODE = re.compile(r"\b[A-Z][A-Z_]{3,}\b")
_TEST_NAME = re.compile(r"\btest_\w+")
_DEFN = re.compile(r"\b(?:def|class|function|const|interface|type)\s+([A-Za-z_]\w{7,})")


def _git(cwd: Path, *args: str, input_: str | None = None) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], check=True, text=True, capture_output=True, input=input_
    ).stdout


def _export_clean(repo: Path, task: B3Task, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    export_tree(repo, task.clean_sha, dest)
    for rel in LEAK_PATHS:
        target = dest / rel
        if target.is_dir() and not target.is_symlink():
            subprocess.run(["rm", "-rf", str(target)], check=True)
        elif target.exists() or target.is_symlink():
            target.unlink()
    strip_contaminants(dest, keep=PROJECT_GUIDES)


def _init(dest: Path) -> None:
    _git(dest, "init", "-q")
    _git(dest, "config", "user.email", "harness@example.invalid")
    _git(dest, "config", "user.name", "harness")
    _git(dest, "config", "commit.gpgsign", "false")


def build_base(vipharmind: Path, task: B3Task, dest: Path) -> Path:
    """Export the clean tree, drop leak paths, remove the feature, commit as a fresh repo."""
    _export_clean(vipharmind, task, dest)
    _init(dest)
    _git(dest, "add", "-A")
    _git(dest, "apply", "--index", str(task.dir / "remove.patch"))
    _git(dest, "add", "-A")
    _git(dest, "commit", "-q", "-m", "baseline")
    return dest


def reference_diff(vipharmind: Path, task: B3Task) -> str:
    """The reverse of remove.patch: what an agent must add back."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "w"
        _export_clean(vipharmind, task, work)
        _init(work)
        _git(work, "add", "-A")
        _git(work, "commit", "-q", "-m", "clean")
        _git(work, "apply", str(task.dir / "remove.patch"))
        return _git(work, "diff", "-R")


def needles_from_patch(patch: str) -> list[str]:
    """Identifiers on removed lines: routes, error codes, test names, long def/class names."""
    removed = [
        line[1:]
        for line in patch.splitlines()
        if line.startswith("-") and not line.startswith("---")
    ]
    found: dict[str, None] = {}
    for line in removed:
        for rx in (_ROUTE, _ERROR_CODE, _TEST_NAME):
            for m in rx.finditer(line):
                found[m.group(0)] = None
        for m in _DEFN.finditer(line):
            found[m.group(1)] = None
    return [n for n in found if n.lower() not in COMMON_WORDS]


def leak_scan(base: Path, needles: list[str]) -> list[str]:
    """Return 'path:line: needle' for every needle still present in a non-.git file."""
    hits: list[str] = []
    for path in sorted(base.rglob("*")):
        rel = path.relative_to(base)
        if ".git" in rel.parts or not path.is_file() or path.is_symlink():
            continue
        try:
            text = path.read_text()
        except (UnicodeDecodeError, OSError):
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for needle in needles:
                if needle in line:
                    hits.append(f"{rel}:{lineno}: {needle}")
    return hits


def export_reference(vipharmind: Path, task: B3Task, dest: Path) -> Path:
    """The clean tree with the leak paths dropped and no patch: the reference solution, as a
    fresh repo with one commit (same preparation as `build_base`)."""
    _export_clean(vipharmind, task, dest)
    _init(dest)
    _git(dest, "add", "-A")
    _git(dest, "commit", "-qm", "reference")
    return dest


def touched_files(patch: str) -> set[str]:
    """Repo-root-relative paths the patch modifies, adds or deletes."""
    return {
        m.group(1) for m in re.finditer(r"^diff --git a/(\S+) b/\S+$", patch, flags=re.MULTILINE)
    }


def rare_leaks(hits: list[str], max_files: int = 3) -> list[str]:
    """Keep leak_scan hits whose identifier appears in at most `max_files` files: identifiers
    spread across the codebase (UUID, messages) are shared vocabulary, not leftovers."""
    files: dict[str, set[str]] = {}
    for h in hits:
        path, _, rest = h.partition(":")
        files.setdefault(rest.rsplit(": ", 1)[-1], set()).add(path)
    return [h for h in hits if len(files[h.rsplit(": ", 1)[-1]]) <= max_files]
