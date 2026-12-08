"""Code quality of a finished run (RQ3; spec §3.7 comparisons 11 and 12).

Two layers:
- `gates(tree)`: the repo's own quality gates (its pre-commit hooks): ruff, ruff format, pyrefly,
  lint-imports (the layering contracts), Biome lint and format, tsc, the API-client drift check.
  (oxlint and prettier until the base moved to Biome, 2026-11-27.)
  Each gate gives pass/fail and a violation count. `static_errors` = violations the run added
  over its base (base counts subtracted per gate, never below 0); `gates_broken` = gates that
  pass on the base and fail on the run.
- `review(...)`: a blinded Opus code review on a fixed rubric (code/prompts/b3/reviewer.md) for
  what tools cannot see: fit with the existing architecture and conventions (e.g. async I/O in
  an async codebase), error handling, test quality, readability, security. Scores 1-5.
"""

import json
import re
import subprocess
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from sdlc_harness.prompting import PROMPTS_DIR

GATE_TIMEOUT_S = 900
# a gate that could not run its tool at all: missing dependencies, not a finding about the code
TOOLING_FAILURE = re.compile(
    r"^(?:/bin/)?sh: \d+: .*: not found$|Failed to spawn|command not found", re.MULTILINE
)


class GateToolingError(RuntimeError):
    """A gate could not run its tool (dependencies not installed): its result would be wrong."""


@dataclass(frozen=True)
class Gate:
    name: str
    cwd: str  # relative to the tree
    cmd: tuple[str, ...]
    count: Callable[[str], int]


def _lines(pattern: str) -> Callable[[str], int]:
    rx = re.compile(pattern, re.MULTILINE)
    return lambda out: len(rx.findall(out))


def _biome(out: str) -> int:
    """Biome's summary: "Found N errors." / "Found N warnings." lines (absent when clean)."""
    return sum(
        int(n)
        for n in re.findall(r"^Found (\d+) (?:errors?|warnings?|infos?)\.", out, re.MULTILINE)
    )


GATES = (
    Gate(
        "ruff",
        "backend",
        ("uv", "run", "ruff", "check", "--output-format=concise", "."),
        _lines(r"^\S+:\d+:\d+: "),
    ),
    Gate(
        "ruff-format",
        "backend",
        ("uv", "run", "ruff", "format", "--check", "."),
        _lines(r"^Would reformat"),
    ),
    Gate(
        "pyrefly",
        "backend",
        ("uv", "run", "pyrefly", "check", "--min-severity", "warn"),
        _lines(r"^(ERROR|WARN)"),
    ),
    Gate("lint-imports", "backend", ("uv", "run", "lint-imports"), _lines(r"\bBROKEN\b")),
    Gate("biome-lint", "frontend", ("npm", "run", "--silent", "lint"), _biome),
    Gate("biome-format", "frontend", ("npm", "run", "--silent", "format"), _biome),
    Gate("tsc", "frontend", ("npm", "run", "--silent", "typecheck"), _lines(r"error TS\d+")),
    Gate(  # a drifted generated client is one defect, whatever the size of the diff
        "api-drift", "frontend", ("npm", "run", "--silent", "api:check"), lambda out: 0
    ),
)


def _run(gate: Gate, tree: Path) -> dict:
    cwd = tree / gate.cwd
    if not cwd.is_dir():
        return {"ok": True, "count": 0, "skipped": True}
    try:
        r = subprocess.run(
            gate.cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=GATE_TIMEOUT_S,
            check=False,
            env=None if gate.name != "api-drift" else {**_env(), "GIT_WORK_TREE": str(tree)},
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "count": 0, "timeout": True}
    out = r.stdout + r.stderr
    if r.returncode and TOOLING_FAILURE.search(out):
        raise GateToolingError(f"{gate.name} could not run its tool in {tree}: {out[-500:]}")
    n = gate.count(out)
    return {
        "ok": r.returncode == 0,
        "count": n if n or r.returncode == 0 else 1,
        "tail": out[-1500:] if r.returncode else "",
    }


def _env() -> dict:
    import os

    return dict(os.environ)


def assert_deps(tree: Path) -> None:
    """The tree's dependencies are installed (a .venv at the uv root, frontend/node_modules)."""
    root = tree if (tree / "uv.lock").exists() else tree / "backend"
    if (root / "uv.lock").exists() and not (root / ".venv").is_dir():
        raise GateToolingError(f"python dependencies not installed in {root}")
    fe = tree / "frontend"
    if (fe / "package-lock.json").exists() and not (fe / "node_modules" / ".bin").is_dir():
        raise GateToolingError(f"node dependencies not installed in {fe}")


def gates(tree: Path) -> dict[str, dict]:
    """Every gate on `tree`; raises GateToolingError if its dependencies are missing or a gate
    could not run its tool."""
    assert_deps(tree)

    def side(cwd: str) -> dict[str, dict]:  # one side's gates in order (they share its env)
        return {g.name: _run(g, tree) for g in GATES if g.cwd == cwd}

    sides = list(dict.fromkeys(g.cwd for g in GATES))
    with ThreadPoolExecutor(max_workers=len(sides)) as pool:  # backend beside frontend
        done: dict[str, dict] = {}
        for res in pool.map(side, sides):
            done |= res
    return {g.name: done[g.name] for g in GATES}


def compare(run: dict[str, dict], base: dict[str, dict]) -> dict:
    added = {k: max(0, run[k]["count"] - base.get(k, {}).get("count", 0)) for k in run}
    broken = [k for k in run if not run[k]["ok"] and base.get(k, {}).get("ok", True)]
    return {"static_errors": sum(added.values()), "added_by_gate": added, "gates_broken": broken}


# --- blinded code review -----------------------------------------------------------------------

DIMENSIONS = (
    "architecture_fit",
    "conventions",
    "error_handling",
    "tests",
    "readability",
    "security",
    "reuse",
)
PROMPT = PROMPTS_DIR / "b3" / "reviewer.md"


def review_tree(base: Path, blinded: Path, dest: Path) -> Path:
    """A repo at `dest` whose HEAD~1 is the base and HEAD the blinded change, so the reviewer
    reads the change with `git diff HEAD~1` and the whole codebase around it."""

    def git(*a: str) -> str:
        return subprocess.run(
            ["git", "-C", str(dest), *a], check=True, capture_output=True, text=True
        ).stdout.strip()

    dest.mkdir(parents=True, exist_ok=True)
    git("init", "-q")
    git("fetch", "-q", str(base), "HEAD:refs/b3/base")
    git("fetch", "-q", str(blinded), "HEAD:refs/b3/change")
    tree = git("rev-parse", "refs/b3/change^{tree}")
    env_id = ["-c", "user.name=review", "-c", "user.email=review@localhost"]
    commit = subprocess.run(
        [
            "git",
            *env_id,
            "-C",
            str(dest),
            "commit-tree",
            tree,
            "-p",
            "refs/b3/base",
            "-m",
            "change",
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    git("checkout", "-q", commit)
    return dest


def review(tree: Path, model, log: Path) -> dict:
    """Opus reviews the run's change in `tree` (from `review_tree`): HEAD~1 is the base."""
    prompt = PROMPT.read_text().replace("<<REPO>>", str(tree))
    answer = model(prompt, tools=True, cwd=tree, log=log)
    from sdlc_harness.b3.opus import json_object

    data = json_object(answer)
    scores = {d: int(data["scores"][d]) for d in DIMENSIONS}
    if not all(1 <= v <= 5 for v in scores.values()):
        raise ValueError(f"score out of range: {scores}")
    return {
        "scores": scores,
        "review_score": sum(scores.values()) / len(scores),
        "notes": str(data.get("notes", ""))[:2000],
    }


def write_quality(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
