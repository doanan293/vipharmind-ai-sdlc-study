"""Select and run regression tests (backend pytest + frontend vitest) for B3."""

import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING

from sdlc_harness.b3 import procs

if TYPE_CHECKING:
    from sdlc_harness.b3.sandbox import Sandbox

PYTEST_CMD = ["uv", "run", "pytest", "-m", "", "-q", "-rA", "-p", "no:cacheprovider"]
VITEST_CMD = ["npx", "vitest", "run", "--reporter=json"]  # + --outputFile=<tmp>
_PY_LINE = re.compile(r"^(PASSED|FAILED|ERROR|XFAIL|XPASS) (\S.*)$")


class SuiteTimeout(RuntimeError):
    """A test suite did not finish within its time limit."""


def _exec(cmd: list[str], cwd: Path, timeout_s: int) -> str:
    """Run a command and return stdout then stderr (errors stay visible in logs); raise
    SuiteTimeout. Nothing the suite started outlives it (procs.run kills its whole session).
    Patched out in unit tests."""
    try:
        proc = procs.run(cmd, cwd, timeout_s)
    except subprocess.TimeoutExpired as e:
        raise SuiteTimeout(f"{' '.join(cmd)} exceeded {timeout_s}s in {cwd}") from e
    return proc.stdout + "\n" + proc.stderr


def parse_pytest(out: str) -> dict[str, bool]:
    """Parse `pytest -rA` summary lines into {backend::nodeid: passed}."""
    res: dict[str, bool] = {}
    for line in out.splitlines():
        m = _PY_LINE.match(line.rstrip())
        if m:
            kind, nodeid = m.groups()
            if kind in ("FAILED", "ERROR"):
                nodeid = nodeid.split(" - ", 1)[0]  # " - message" only follows failures
            res[f"backend::{nodeid}"] = kind in ("PASSED", "XFAIL", "XPASS")
    return res


def parse_vitest(out: str, frontend: Path) -> dict[str, bool]:
    """Parse vitest JSON text into {frontend::relpath > ancestors > title: passed}."""
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return {}
    res: dict[str, bool] = {}
    for suite in data.get("testResults", []):
        try:
            rel = Path(suite["name"]).relative_to(frontend).as_posix()
        except ValueError:
            rel = Path(suite["name"]).as_posix()
        for t in suite.get("assertionResults", []):
            if t.get("status") not in ("passed", "failed"):
                continue
            name = " > ".join([*t.get("ancestorTitles", []), t["title"]]).replace("\n", "\\n")
            res[f"frontend::{rel} > {name}"] = t["status"] == "passed"
        if not suite.get("assertionResults") and suite.get("status") == "failed":
            res[f"frontend::{rel} > <suite>"] = False  # suite failed to load
    return res


def run_suites(work: Path, timeout_s: int = 1800) -> dict[str, bool]:
    """Run backend and frontend suites of a tree; needs Docker for integration tests."""
    backend, frontend = work / "backend", work / "frontend"

    def run_backend() -> dict[str, bool]:
        return parse_pytest(_exec(PYTEST_CMD, backend, timeout_s)) if backend.is_dir() else {}

    def run_frontend() -> dict[str, bool]:
        if not frontend.is_dir():
            return {}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "vitest.json"
            _exec([*VITEST_CMD, f"--outputFile={out}"], frontend, timeout_s)
            text = out.read_text() if out.is_file() else ""
        return parse_vitest(text, frontend)

    # The two suites share nothing; running them side by side saves a few minutes per grading.
    with ThreadPoolExecutor(max_workers=2) as pool:
        b, f = pool.submit(run_backend), pool.submit(run_frontend)
        return {**b.result(), **f.result()}


def _file_of(test_id: str) -> str:
    """Repo-root-relative test file: backend::tests/a.py::t -> backend/tests/a.py."""
    suite, rest = test_id.split("::", 1)
    return f"{suite}/{rest.split('::', 1)[0] if suite == 'backend' else rest.split(' > ', 1)[0]}"


def select_regression(
    base_runs: list[dict[str, bool]], ref_runs: list[dict[str, bool]], touched: set[str]
) -> list[str]:
    """Tests that pass in every run of base and ref, outside files touched by remove.patch."""
    runs = [*base_runs, *ref_runs]
    if not runs:
        return []
    if any(not r for r in runs):
        raise ValueError("a suite run collected no tests (dependencies not installed?)")
    ids = set(runs[0])
    for r in runs[1:]:
        ids &= set(r)
    return sorted(i for i in ids if all(r[i] for r in runs) and _file_of(i) not in touched)


def _is_frontend_test(p: Path) -> bool:
    return ".test." in p.name


def check_regression(work: Path, base: Path, ids: list[str]) -> list[str]:
    """Run base's tests over a copy of work; return ids that fail or are missing.

    The copy drops .venv (absolute paths; uv builds a fresh one) and symlinks node_modules.
    Raises SuiteTimeout if a suite times out.
    """
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "tree"
        shutil.copytree(
            work,
            copy,
            symlinks=True,
            ignore=shutil.ignore_patterns(".git", "__pycache__", "node_modules", ".venv"),
        )
        nm = work / "frontend" / "node_modules"
        if nm.is_dir() and (copy / "frontend").is_dir():
            (copy / "frontend" / "node_modules").symlink_to(nm.resolve())
        for d in ("backend/tests", "frontend/tests"):
            shutil.rmtree(copy / d, ignore_errors=True)
            if (base / d).is_dir():
                shutil.copytree(base / d, copy / d, ignore=shutil.ignore_patterns("__pycache__"))
        app = copy / "frontend" / "app"
        for f in app.rglob("*") if app.is_dir() else []:
            if f.is_file() and _is_frontend_test(f):
                f.unlink()
        base_app = base / "frontend" / "app"
        for f in base_app.rglob("*") if base_app.is_dir() else []:
            if f.is_file() and _is_frontend_test(f):
                dest = copy / "frontend" / "app" / f.relative_to(base_app)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dest)
        root = copy if (copy / "uv.lock").exists() else copy / "backend"
        if (root / "uv.lock").exists():
            # .venv is not copied (absolute paths): build one with every group, tests included.
            _run_checked(["uv", "sync", "--frozen", "--all-packages", "--all-groups", "-q"], root)
        results = run_suites(copy)
        failing = [i for i in ids if not results.get(i, False)]
        for _ in range(REGRESSION_RERUNS):  # reruns of just those tests: a flake under load
            if not failing:  # is not a regression
                break
            again = _rerun(copy, failing)
            failing = [i for i in failing if not again.get(i, False)]
    return failing


def _rerun(tree: Path, ids: list[str], timeout_s: int = 1800) -> dict[str, bool]:
    """Run only the given tests again: backend node ids, frontend whole files."""
    res: dict[str, bool] = {}
    back = [i.split("::", 1)[1] for i in ids if i.startswith("backend::")]
    front = sorted(
        {i.split("::", 1)[1].split(" > ", 1)[0] for i in ids if i.startswith("frontend::")}
    )
    if back and (tree / "backend").is_dir():
        res.update(parse_pytest(_exec([*PYTEST_CMD, *back], tree / "backend", timeout_s)))
    if front and (tree / "frontend").is_dir():
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "vitest.json"
            _exec([*VITEST_CMD, f"--outputFile={out}", *front], tree / "frontend", timeout_s)
            text = out.read_text() if out.is_file() else ""
        res.update(parse_vitest(text, tree / "frontend"))
    return res


def _run_checked(cmd: list[str], cwd: Path) -> None:
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, timeout=1800)


REGRESSION_RERUNS = 2  # a regression must fail its run and both reruns (2026-11-27; was 1)
NPM_CACHE = Path("/var/tmp/b3/nm-cache")  # node_modules per package-lock hash (host trees)


REF_RUNS_CACHE = Path("/var/tmp/b3/ref-runs")  # suite runs of a clean commit, shared by tasks


def reference_runs(
    clean_sha: str, n: int, make_ref: "Callable[[], Path]", cache: Path = REF_RUNS_CACHE
) -> list[dict[str, bool]]:
    """`n` suite runs of the reference tree (the clean commit, identical for every task), run
    once per clean commit and reused: regression selection needs them for every task.
    A lock file serialises tasks selecting at the same time."""
    cache.mkdir(parents=True, exist_ok=True)
    saved = cache / f"{clean_sha}.json"
    with (cache / f"{clean_sha}.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        runs = json.loads(saved.read_text()) if saved.exists() else []
        if len(runs) < n:
            ref = make_ref()
            runs += [run_suites(ref) for _ in range(n - len(runs))]
            saved.write_text(json.dumps(runs))
    return runs[:n]


def _link_tree(src: Path, dest: Path) -> None:
    """Copy a directory tree with hard links (instant, no extra disk)."""
    subprocess.run(["cp", "-al", str(src), str(dest)], check=True, capture_output=True)


def prepare_deps(
    tree: Path,
    sandbox: "Sandbox | None" = None,
    npm_cache: Path | None = None,
    *,
    python: bool = True,
) -> None:
    """Install the tree's dependencies so its suites can run: `uv sync` at the uv workspace root
    (or in backend/), `npm ci` in frontend/. With a sandbox both run in the agent image (the
    agent then uses binaries built for its own container), else on the host.

    npm_cache: trees with the same package-lock reuse one install instead of a fresh `npm ci`:
    host trees (calibration, regression selection, grading) through hard links, agent work trees
    (sandbox) as a private copy, since an agent may change its own node_modules.
    python=False: node_modules only (a tree whose app runs from a blinded copy, which syncs
    its own venv)."""

    def run(cmd: list[str], cwd: Path) -> None:
        if sandbox is None:
            _run_checked(cmd, cwd)
        else:
            sandbox.run(cmd, tree, cwd)

    root = tree if (tree / "uv.lock").exists() else tree / "backend"
    if python and (root / "uv.lock").exists():
        run(["uv", "sync", "--frozen", "--all-packages", "--all-groups", "-q"], root)
    if (tree / "frontend" / "package-lock.json").exists():
        fe = tree / "frontend"
        lock = hashlib.sha256((fe / "package-lock.json").read_bytes()).hexdigest()
        cached = npm_cache / lock if npm_cache is not None else None
        if cached is not None and cached.is_dir():
            shutil.rmtree(fe / "node_modules", ignore_errors=True)
            if sandbox is None:
                _link_tree(cached, fe / "node_modules")
            else:  # an agent may change its own node_modules: a private copy, never links
                subprocess.run(
                    ["cp", "-a", str(cached), str(fe / "node_modules")],
                    check=True,
                    capture_output=True,
                )
        else:
            run(["npm", "ci", "--silent"], fe)
            if cached is not None and sandbox is None:  # publish atomically: installs may race
                cached.parent.mkdir(parents=True, exist_ok=True)
                tmp = cached.parent / f".{lock}.{os.getpid()}.{threading.get_ident()}"
                _link_tree(fe / "node_modules", tmp)
                try:
                    tmp.rename(cached)
                except OSError:  # another tree published the same lock first
                    shutil.rmtree(tmp, ignore_errors=True)
        # the stamp appstack.FRONTEND_CMD checks: without it every app start reinstalls
        (fe / "node_modules").mkdir(exist_ok=True)
        (fe / "node_modules" / ".b3-lock").write_text(lock + "\n")
