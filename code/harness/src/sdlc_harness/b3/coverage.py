"""EXPLORATORY coverage by the repo's own rule (design addition 2026-12-01; not in the composite).

The rule at base commit 39dbf0af (docs/engineering-guide.md "Tests", AGENTS.md,
frontend/vitest.config.ts): backend >= 90% over the whole suite
(`uv run pytest -m "" --cov=src --cov-fail-under=90`, in backend/), frontend >= 90% of lines and
of statements (`npm run test:coverage`, in frontend/).

For one graded tree (`measure`): the tree is copied without .git and dependencies, as the
regression check does (regression.check_regression), dependencies are installed into the copy
(regression.prepare_deps with NPM_CACHE, checked by quality.assert_deps), both suites run on the
host with the same commands the regression check uses plus the coverage options, and the copy
(deps included) is deleted. The tree's own tests run (the agent's included): this is the repo's
rule for the tree as delivered. The result goes to <unit>/coverage-<name>.json: total %, pass/fail
against 90, the exit codes, and diff coverage: the share of executable lines the agent added or
changed (git diff from the repo's root commit, the unit's base, to the tree as it is, untracked
files included) that the suite ran. The run's git index is never written (a scratch index, as
sdlc_harness.b3.snapshots does). Idempotent: a tree whose content is unchanged is not run again.

`unit_trees`: the K=5 tree (the graded worktree when result.json names one) and each exported
snapshot point (snapshots/<point>/work); a point that reused the K=5 grade is the K=5 tree.
"""

import json
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from sdlc_harness.b3 import quality, regression
from sdlc_harness.b3.regression import PYTEST_CMD, SuiteTimeout
from sdlc_harness.b3.snapshots import SNAP_DIR, _Scratch

THRESHOLD = 90.0
TIMEOUT_S = 3600
TMP_ROOT = regression.NPM_CACHE.parent / "coverage-tmp"  # same disk as NPM_CACHE (hard links)
LABEL = "exploratory (not preregistered, not in the composite; design addition 2026-12-01)"
COPY_IGNORE = shutil.ignore_patterns(".git", "__pycache__", "node_modules", ".venv", ".worktrees")
__all__ = ["SuiteTimeout", "measure", "run_all", "unit_trees"]

Runner = Callable[[list[str], Path, int], tuple[int, str]]


def _exec(cmd: list[str], cwd: Path, timeout_s: int) -> tuple[int, str]:
    """(exit code, stdout + stderr); raises SuiteTimeout (as regression._exec)."""
    try:
        p = subprocess.run(
            cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout_s, check=False
        )
    except subprocess.TimeoutExpired as e:
        raise SuiteTimeout(f"{' '.join(cmd)} exceeded {timeout_s}s in {cwd}") from e
    return p.returncode, p.stdout + "\n" + p.stderr


def _prepare(copy: Path) -> None:
    regression.prepare_deps(copy, npm_cache=regression.NPM_CACHE)
    quality.assert_deps(copy)


# --- what the agent changed ---------------------------------------------------------------------

_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def _scan(tree: Path) -> tuple[str, dict[str, list[int]]]:
    """(content key, added lines per repo-relative path) of the tree as it is now."""
    s = _Scratch(tree)
    try:
        s.git("add", "-A")
        tree_id = s.git("write-tree")
        root = s.git("rev-list", "--max-parents=0", "HEAD").split()[-1]
        diff = s.git(
            "-c", "core.quotePath=false", "diff", "-U0", "-M", "--no-color", "--no-ext-diff",
            root, tree_id,
        )  # fmt: skip
    finally:
        s.close()
    added: dict[str, list[int]] = {}
    path = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            p = line[4:].strip('"')
            path = None if p == "/dev/null" else p.removeprefix("b/")
        elif line.startswith("@@") and path is not None:
            m = _HUNK.match(line)
            if m:
                start = int(m.group(1))
                n = 1 if m.group(2) is None else int(m.group(2))
                if n:
                    added.setdefault(path, []).extend(range(start, start + n))
    return f"{root}:{tree_id}", added


def added_lines(tree: Path) -> dict[str, list[int]]:
    return _scan(tree)[1]


def tree_state(tree: Path) -> str:
    return _scan(tree)[0]


# --- reports ------------------------------------------------------------------------------------


def _rel(path: str, tree: Path, side: str) -> str:
    p = Path(path)
    if p.is_absolute():
        try:
            return p.relative_to(tree).as_posix()
        except ValueError:
            return p.as_posix()
    return f"{side}/{p.as_posix()}"


def parse_backend(rep: dict, tree: Path) -> dict:
    """coverage.py JSON: total %, pass as --cov-fail-under judges it (the total rounded to the
    report's precision, `percent_covered_display`), executed/missing lines per file."""
    t = rep.get("totals") or {}
    pct = t.get("percent_covered")
    shown = t.get("percent_covered_display", pct)
    lines = {
        _rel(f, tree, "backend"): {
            "executed": sorted(v.get("executed_lines") or []),
            "missing": sorted(v.get("missing_lines") or []),
        }
        for f, v in (rep.get("files") or {}).items()
    }
    ok = None if shown is None else float(shown) >= THRESHOLD
    return {"percent": pct, "pass": ok, "lines": lines}


def parse_frontend(summary: dict, lcov: str, tree: Path) -> dict:
    """vitest (v8) json-summary totals and lcov line data. Pass: lines and statements >= 90 (the
    thresholds of frontend/vitest.config.ts, compared unrounded as vitest does)."""
    t = summary.get("total") or {}
    lp = (t.get("lines") or {}).get("pct")
    sp = (t.get("statements") or {}).get("pct")
    lines: dict[str, dict[str, list[int]]] = {}
    cur = None
    for ln in lcov.splitlines():
        if ln.startswith("SF:"):
            cur = lines.setdefault(_rel(ln[3:].strip(), tree, "frontend"),
                                   {"executed": [], "missing": []})  # fmt: skip
        elif ln.startswith("DA:") and cur is not None:
            no, hits = ln[3:].split(",")[:2]
            cur["executed" if int(float(hits)) > 0 else "missing"].append(int(no))
        elif ln.startswith("end_of_record"):
            cur = None
    for v in lines.values():
        v["executed"], v["missing"] = sorted(set(v["executed"])), sorted(set(v["missing"]))
    ok = None if lp is None or sp is None else (lp >= THRESHOLD and sp >= THRESHOLD)
    return {"lines_pct": lp, "statements_pct": sp, "pass": ok, "lines": lines}


def _pct(covered: int, n: int) -> float | None:
    return round(100.0 * covered / n, 2) if n else None


def diff_coverage(added: dict[str, list[int]], lines: dict[str, dict]) -> dict:
    """Added lines the coverage tool counts as executable, and how many of them ran; per side
    (backend/, frontend/) and in total. Lines the tools do not measure (tests, docs, generated
    code, config) are left out. percent is None when the agent added no executable line."""
    acc = {k: {"lines": 0, "covered": 0, "files": 0} for k in ("backend", "frontend", "total")}
    for path, nos in added.items():
        cov = lines.get(path)
        if cov is None:
            continue
        exe = set(cov["executed"]) | set(cov["missing"])
        new = set(nos) & exe
        if not new:
            continue
        hit = len(new & set(cov["executed"]))
        for k in (path.split("/", 1)[0], "total"):
            if k in acc:
                acc[k]["lines"] += len(new)
                acc[k]["covered"] += hit
                acc[k]["files"] += 1
    return {k: v | {"percent": _pct(v["covered"], v["lines"])} for k, v in acc.items()}


# --- running ------------------------------------------------------------------------------------


def _backend(copy: Path, tmp: Path, run: Runner, timeout_s: int) -> dict:
    if not (copy / "backend").is_dir():
        return {"status": "absent"}
    out = tmp / "coverage-backend.json"
    cmd = [*PYTEST_CMD, "--cov=src", f"--cov-report=json:{out}"]
    try:
        rc, log = run(cmd, copy / "backend", timeout_s)
    except SuiteTimeout as e:
        return {"status": "timeout", "percent": None, "pass": None, "error": str(e)}
    if not out.is_file():
        return {"status": "error", "exit_code": rc, "percent": None, "pass": None,
                "tail": log[-1500:]}  # fmt: skip
    return {"status": "ok", "exit_code": rc, **parse_backend(json.loads(out.read_text()), copy)}


def _frontend(copy: Path, tmp: Path, run: Runner, timeout_s: int) -> dict:
    if not (copy / "frontend" / "package.json").is_file():
        return {"status": "absent"}
    rd = tmp / "coverage-frontend"
    cmd = [
        "npm", "run", "test:coverage", "--",
        "--coverage.reporter=json-summary", "--coverage.reporter=lcov",
        "--coverage.reportOnFailure=true", f"--coverage.reportsDirectory={rd}",
    ]  # fmt: skip
    none = {"lines_pct": None, "statements_pct": None, "pass": None}
    try:
        rc, log = run(cmd, copy / "frontend", timeout_s)
    except SuiteTimeout as e:
        return {"status": "timeout", **none, "error": str(e)}
    summary, lcov = rd / "coverage-summary.json", rd / "lcov.info"
    if not summary.is_file():
        return {"status": "error", "exit_code": rc, **none, "tail": log[-1500:]}
    text = lcov.read_text() if lcov.is_file() else ""
    return {"status": "ok", "exit_code": rc,
            **parse_frontend(json.loads(summary.read_text()), text, copy)}  # fmt: skip


def _overall(sides: list[dict]) -> bool | None:
    if any(s["status"] not in ("ok", "absent") for s in sides):
        return None
    present = [s["pass"] for s in sides if s["status"] == "ok"]
    return all(present) if present else None


def measure(
    tree: Path,
    dest: Path,
    *,
    name: str,
    run: Runner = _exec,
    prepare: Callable[[Path], None] = _prepare,
    tmp_root: Path = TMP_ROOT,
    timeout_s: int = TIMEOUT_S,
    force: bool = False,
) -> dict:
    """Coverage of one tree into `dest` (module docstring). {"status": "done" | "measured",
    "doc": the report}. Dependency install failures raise (nothing is written)."""
    state, added = _scan(tree)
    if dest.is_file() and not force:
        try:
            old = json.loads(dest.read_text())
        except json.JSONDecodeError:
            old = {}
        if old.get("state") == state:
            return {"status": "done", "doc": old}
    tmp_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="b3-cov-", dir=tmp_root) as t:
        tmp = Path(t)
        copy = tmp / "tree"
        shutil.copytree(tree, copy, symlinks=True, ignore=COPY_IGNORE)
        prepare(copy)
        with ThreadPoolExecutor(max_workers=2) as pool:  # as regression.run_suites
            fb = pool.submit(_backend, copy, tmp, run, timeout_s)
            ff = pool.submit(_frontend, copy, tmp, run, timeout_s)
            back, front = fb.result(), ff.result()
    lines = {**back.pop("lines", {}), **front.pop("lines", {})}
    doc = {
        "label": LABEL,
        "name": name,
        "tree": str(tree),
        "state": state,
        "threshold": THRESHOLD,
        "rule": "backend >= 90% whole suite; frontend >= 90% lines and statements (39dbf0af)",
        "backend": back,
        "frontend": front,
        "pass": _overall([back, front]),
        "diff": diff_coverage(added, lines),
        "measured_at": datetime.now().isoformat(timespec="seconds"),
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(".json.tmp")
    part.write_text(json.dumps(doc, ensure_ascii=False, indent=2))
    part.replace(dest)
    return {"status": "measured", "doc": doc}


def unit_trees(d: Path, *, points: bool = True) -> list[tuple[str, Path]]:
    """(name, tree) of a graded unit: ("k5", the graded tree), then each snapshot point with an
    exported tree, by point dir name. A point that reused the K=5 grade is the K=5 tree."""
    try:
        res = json.loads((d / "result.json").read_text())
    except (OSError, json.JSONDecodeError):
        return []
    g = (res.get("grade") or {}).get("k5")
    if not isinstance(g, dict):
        return []
    out = []
    k5 = d / "work" / g["graded_tree"] if g.get("graded_tree") else d / "work"
    if k5.is_dir():
        out.append(("k5", k5))
    if points:
        for f in sorted((d / SNAP_DIR).glob("*/grade.json")):
            try:
                src = str(json.loads(f.read_text()).get("source", ""))
            except json.JSONDecodeError:
                continue
            if not src.startswith("result.json") and (f.parent / "work").is_dir():
                out.append((f.parent.name, f.parent / "work"))
    return out


def run_all(
    out_root: Path,
    *,
    measure: Callable[..., dict] = measure,
    arms: tuple[str, ...] | None = None,
    points: bool = True,
    echo: Callable[[str], None] = lambda s: None,
) -> list[str]:
    """Every graded unit's trees, one at a time; a failing tree is reported and skipped."""
    lines = []
    for res in sorted(out_root.glob("runs/*/*/*/r*/result.json")):
        d = res.parent
        if arms is not None and d.parts[-2] not in arms:
            continue
        for name, tree in unit_trees(d, points=points):
            label = f"{d.relative_to(out_root / 'runs')} {name}"
            try:
                r = measure(tree, d / f"coverage-{name}.json", name=name)
                line = f"{label}: {r['status']}"
            except Exception as e:  # noqa: BLE001 - one bad tree must not stop the rest
                line = f"{label}: error {type(e).__name__}: {str(e)[-300:]}"
            lines.append(line)
            echo(line)
    return lines
