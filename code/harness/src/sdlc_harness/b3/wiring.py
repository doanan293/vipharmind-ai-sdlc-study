"""Real collaborators for one B3 unit: build the base, prepare the arm's HOME, drive the session
with the simulated user, then grade (regression tests, tester + checker or the read judge).

`make_run_one` / `make_grade_one` return the callables `orchestrate.run_b3` takes.
"""

import fcntl
import functools
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from sdlc_harness.b3 import (
    appstack,
    checker,
    homes,
    procs,
    protocol,
    quality,
    regression,
    removal,
    session,
)
from sdlc_harness.b3.blind import blind_copy
from sdlc_harness.b3.delivered import delivered_tree, merge_worktrees
from sdlc_harness.b3.opus import ModelError, ModelQuotaError, OpusModel
from sdlc_harness.b3.orchestrate import (
    INTERRUPTED_REASONS,
    JUDGE_DOWN,
    Interrupted,
    Quota,
    grading_dir,
)
from sdlc_harness.b3.protocol import B3Unit
from sdlc_harness.b3.sandbox import Sandbox
from sdlc_harness.b3.simuser import SimUser, pooled_opus_runner
from sdlc_harness.b3.taskdef import B3Task, graded_items, load_b3_task
from sdlc_harness.b3.tester import observe_smoke
from sdlc_harness.runner import scrub_env
from sdlc_harness.workspace import write_back_credentials

BUDGET = 5
SMOKE_MODEL = "claude-sonnet-5-5"
RUNNING_JUDGE = ("claude-sonnet", "claude-haiku")  # spec §3.5; others get the read judge
BASE_GATES_CACHE = Path("/var/tmp/b3/base-gates")  # base quality gates per (clean SHA, patch)


@dataclass(frozen=True)
class CohortCfg:
    agent: str
    model: str
    effort: str
    prefix_use_superpowers: bool = False


@dataclass(frozen=True)
class Config:
    vipharmind: Path
    tasks_dir: Path
    out_root: Path
    cohorts: dict[str, CohortCfg]
    accounts_file: Path | None = None
    sandbox: Sandbox | None = None  # agents in Docker (default for `b3 run`); None: on the host


def _opaque(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:12]


def _task(cfg: Config, task_id: str) -> B3Task:
    return load_b3_task(cfg.tasks_dir / task_id)


def _observe(base: Path) -> Callable:
    def observe(stack: appstack.Stack, repo: Path, smoke: str, out: Path) -> str:
        with tempfile.TemporaryDirectory(prefix="b3blind-") as tmp:
            blinded = blind_copy(repo, base, Path(tmp) / "repo")
            try:
                # Smoke only feeds the simulated user's feedback; Sonnet is faster here. Final
                # grading keeps Opus (spec 3.6).
                return observe_smoke(
                    stack, blinded, smoke, out / "smoke", model=OpusModel(model=SMOKE_MODEL)
                )
            finally:
                procs.kill_under(blinded)  # a server the smoke tester started itself

    return observe


def make_run_one(cfg: Config) -> Callable[[B3Unit, Path, int], dict]:
    def run_one(unit: B3Unit, d: Path, account: int) -> dict:
        homes.assert_outside_home(d)
        task = _task(cfg, unit.task_id)
        c = cfg.cohorts[unit.cohort]
        base = d / "base"
        if not base.exists():
            removal.build_base(cfg.vipharmind, task, base)
        work = d / "work"
        if not work.exists():
            shutil.copytree(base, work, symlinks=True)
            regression.prepare_deps(
                work, cfg.sandbox, npm_cache=regression.NPM_CACHE
            )  # same ready dev env for every arm
        env = (
            scrub_env(
                c.agent,
                dict(os.environ),
                homes.prepare_home(c.agent, unit.arm, d, account, accounts_file=cfg.accounts_file),
            )
            | homes.subagent_pin_env(c.agent, c.model)
            | homes.background_wait_env(c.agent)
        )
        user = SimUser(
            task,
            # preferred claude account, the next one at once on quota (shared cooldowns)
            run_model=pooled_opus_runner(d / "simuser", cfg.accounts_file),
            log_dir=d / "simuser" / "logs",
            procedural=protocol.procedural_answers("inline"),
        )

        def open_session(branch: Path, sid: str | None, fork_from: str | None):
            return session.open_session(
                c.agent,
                c.model,
                c.effort,
                branch / "work",
                env,
                branch / "logs",
                session_id=sid,
                fork_from=fork_from,
                sandbox=cfg.sandbox,
                account=account,  # recorded in each turn's meta.json
                unit_dir=d,  # main and k10 turn containers carry the unit's label
                # agy refreshes its login during a turn: save it to the account after each turn
                after_turn=functools.partial(
                    write_back_credentials, c.agent, d, account, cfg.accounts_file
                ),
            )

        def check_env(init_event: dict | None, home: Path) -> None:
            found = homes.inventory(c.agent, init_event, home)
            homes.assert_allowed(unit.arm, found)
            if unit.arm != "vibe" and c.agent == "agy":
                homes.assert_pinned_agy(home)
            elif unit.arm != "vibe" and init_event is not None:
                homes.assert_pinned(init_event, home)

        counter = iter(range(1_000_000))
        deps = protocol.Deps(
            open_session=open_session,
            simuser=user,
            observe=_observe(base),
            stack_factory=lambda w, rid, logs: appstack.start_stack(
                w,
                _opaque(rid, unit.task_id, str(unit.rep), str(next(counter))),
                logs,
                base=base,
                e2e_env=getattr(task, "e2e_env", None),
            ),
            stop=appstack.stop_stack,
            check_env=check_env,
        )
        res = protocol.run_protocol(
            unit,
            task,
            BUDGET,
            unit.fork_at,
            d,
            deps=deps,
            prefix_use_superpowers=c.prefix_use_superpowers and unit.arm != "vibe",
            agent=c.agent,
        )
        for b in (res.main, res.k10):
            if b is not None and b.status == "dead" and (b.reason or "").startswith("quota"):
                raise Quota(b.reason)
            # claude: a rejected login (expired token) also moves the unit to the next account
            if (
                c.agent == "claude"
                and b is not None
                and b.status == "dead"
                and (b.reason or "").startswith("auth")
            ):
                raise Quota(b.reason)
            if b is not None and b.status == "dead" and b.reason in INTERRUPTED_REASONS:
                raise Interrupted(b.reason)  # requeued: the dead turn is sent again on resume
            if (
                b is not None
                and b.status == "dead"
                and b.reason in ("simuser:quota", "simuser:auth")
            ):
                # every account out for the simulated user: the orchestrator waits and requeues;
                # the branch resumes by asking the simulated user again (no turn is lost)
                raise ModelQuotaError(b.reason)
        return {
            "main": res.main.__dict__,
            "k10": res.k10.__dict__ if res.k10 else None,
        }

    return run_one


def _delivered(root: Path) -> Path:
    """The tree with the agent's code: unmerged worktree branches are merged into the root
    first (owner, 2026-11-28); only if that conflicts is a worktree graded on its own, after
    getting its dependencies."""
    merged = merge_worktrees(root)
    if merged:
        (root.parent / f"merged-worktrees-{root.parent.name}.json").write_text(json.dumps(merged))
    tree = delivered_tree(root)
    try:
        quality.assert_deps(tree)
        stamped = _fe_stamped(tree)
    except quality.GateToolingError:
        stamped = False
    if not stamped:
        # a worktree has no install of its own, an earlier grade was cut while copying deps, or
        # the agent ran `npm ci` itself (no stamp: the app start would reinstall in the graded
        # tree, and a stop during that leaves node_modules half-installed for the gates)
        shutil.rmtree(tree / "frontend" / "node_modules", ignore_errors=True)
        regression.prepare_deps(tree, npm_cache=regression.NPM_CACHE)
    return tree


def _fe_stamped(tree: Path) -> bool:
    """frontend/node_modules carries the .b3-lock stamp of its package-lock (or there is no
    frontend lock): the app start will not run `npm ci` in it."""
    fe = tree / "frontend"
    if not (fe / "package-lock.json").exists():
        return True
    lock = hashlib.sha256((fe / "package-lock.json").read_bytes()).hexdigest()
    try:
        return (fe / "node_modules" / ".b3-lock").read_text().strip() == lock
    except OSError:
        return False


def _where(tree: Path, root: Path) -> dict:
    out: dict = {} if tree == root else {"graded_tree": str(tree.relative_to(root))}
    note = root.parent / f"merged-worktrees-{root.parent.name}.json"
    if note.exists():
        out["merged_worktrees"] = json.loads(note.read_text())
    return out


def _grade_tree(
    cfg: Config,
    unit: B3Unit,
    task: B3Task,
    work: Path,
    base: Path,
    tag: str,
    g_out: Path | None = None,
) -> dict:
    """Grade one tree. g_out: where the judges write (default: the unit's grading dir / tag;
    the exploratory snapshot grader passes a dir inside the unit's snapshots/)."""
    d_records = work.parent / f"grading-records-{tag}"
    g_out = g_out if g_out is not None else grading_dir(cfg.out_root, unit) / tag
    for stale in (d_records, g_out):  # a regrade starts from scratch
        shutil.rmtree(stale, ignore_errors=True)
    items = graded_items(task)
    # the regression suites run on their own copy of the tree, beside the app grading
    with ThreadPoolExecutor(max_workers=1) as pool:
        reg = pool.submit(regression.check_regression, work, base, list(task.regression))
        g, verdicts = _judge(cfg, unit, task, work, base, tag, items, d_records, g_out)
        failing = reg.result()
    n_pass = sum(v == "pass" for v in verdicts.values())
    return {
        "regression_failing": failing,
        "quality": _quality(task, work, base, g_out, d_records),
        "judge": g,
        "n_items": len(items),
        "n_pass": n_pass,
        "passed": not failing and n_pass == len(items),
    }


def _judge(
    cfg: Config,
    unit: B3Unit,
    task: B3Task,
    work: Path,
    base: Path,
    tag: str,
    items: tuple,
    d_records: Path,
    g_out: Path | None = None,
) -> tuple[dict, dict[str, str]]:
    """The app-running judge (running-judge cohorts) or the read judge: (grade, verdicts)."""
    if unit.cohort in RUNNING_JUDGE:
        g = checker.grade_run(
            work,
            base,
            items,
            g_out if g_out is not None else grading_dir(cfg.out_root, unit) / tag,
            records=d_records,
            # the arms of a cell are graded at once: each needs its own compose project
            run_id=_opaque(unit.task_id, str(unit.rep), tag, unit.cohort, unit.arm),
            tester_sessions=getattr(task, "tester_sessions", None),
            start=functools.partial(appstack.start_stack, e2e_env=getattr(task, "e2e_env", None)),
        )
        verdicts = {i: r["verdict"] for i, r in g["items"].items()}
    else:
        with tempfile.TemporaryDirectory(prefix="b3blind-") as tmp:
            blinded = blind_copy(work, base, Path(tmp) / "repo")
            verdicts = checker.read_judge(blinded, base, items, out=d_records)
        g = {"items": verdicts, "judge": "read"}
    return g, verdicts


def base_gates(task: B3Task, base: Path, cache: Path = BASE_GATES_CACHE) -> dict:
    """The quality gates of the task's base, run once per task (key: clean SHA and the hash of
    remove.patch) on a copy of the base with its dependencies installed on the host, and shared
    by every unit and grader (a lock file serialises them). A gate that cannot run its tool
    raises (quality.GateToolingError) and nothing is cached."""
    patch = hashlib.sha256((task.dir / "remove.patch").read_bytes()).hexdigest()
    key = f"{task.clean_sha[:12]}-{patch[:16]}"
    cache.mkdir(parents=True, exist_ok=True)
    saved = cache / f"{key}.json"
    with (cache / f"{key}.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if saved.exists():
            return json.loads(saved.read_text())
        with tempfile.TemporaryDirectory(prefix=f".{key}-", dir=cache) as tmp:
            copy = Path(tmp) / "base"
            shutil.copytree(
                base,
                copy,
                symlinks=True,
                ignore=shutil.ignore_patterns("node_modules", ".venv", "__pycache__"),
            )
            regression.prepare_deps(copy, npm_cache=regression.NPM_CACHE)
            g = quality.gates(copy)
        tmp_file = cache / f".{key}.json.tmp"
        tmp_file.write_text(json.dumps(g))
        tmp_file.replace(saved)
    return g


def _gate_block(task: B3Task, work: Path, base: Path) -> dict:
    """static_errors, added_by_gate, gates_broken of the run tree against its task's base."""
    return quality.compare(quality.gates(work), base_gates(task, base))


def _quality(task: B3Task, work: Path, base: Path, g_out: Path, records: Path) -> dict:
    """RQ3: the repo's quality gates on the run vs its base, and a blinded Opus code review.
    A review that cannot be read is recorded, not fatal."""
    out = _gate_block(task, work, base)
    src = g_out / "review-src"
    shutil.rmtree(src, ignore_errors=True)
    blind_copy(work, base, src)
    tree = quality.review_tree(base, src, g_out / "review")
    try:
        out |= quality.review(tree, OpusModel(), records / "_review_logs" / "review.jsonl")
    except JUDGE_DOWN:
        raise
    except (ValueError, KeyError, TypeError, ModelError) as e:
        out["review_error"] = repr(e)[:500]
    return out


def regate(cfg: Config, unit: B3Unit, d: Path, grade: dict) -> dict:
    """`grade` with the gate part of each tree's quality block (static_errors, added_by_gate,
    gates_broken) computed again; verdicts and the code review are kept."""
    task = _task(cfg, unit.task_id)
    trees = {"k5": d / "work", "k10": d / protocol.K10_DIR / "work"}
    out = dict(grade)
    for tag, g in grade.items():
        if tag in trees and isinstance(g, dict) and "quality" in g:
            if not trees[tag].is_dir():
                raise FileNotFoundError(f"{trees[tag]}: the run tree is gone")
            out[tag] = {
                **g,
                "quality": {**g["quality"], **_gate_block(task, trees[tag], d / "base")},
            }
    return out


def _tree_state(repo: Path) -> str | None:
    """Git tree id of the working tree as it is (committed, uncommitted and untracked files;
    ignored ones excluded), built in a throwaway index and object store (the repo is not
    written); None if `repo` is not a git repo."""

    def git(*a: str, env: dict | None = None) -> str:
        return subprocess.run(
            ["git", "-C", str(repo), *a], env=env, check=True, capture_output=True, text=True
        ).stdout.strip()

    with tempfile.TemporaryDirectory(prefix="b3-index-") as tmp:
        try:
            objects = git("rev-parse", "--path-format=absolute", "--git-path", "objects")
            (Path(tmp) / "objects").mkdir()  # git needs the object directory to exist
            env = {
                **os.environ,
                "GIT_INDEX_FILE": str(Path(tmp) / "index"),
                "GIT_OBJECT_DIRECTORY": str(Path(tmp) / "objects"),
                "GIT_ALTERNATE_OBJECT_DIRECTORIES": objects,
            }
            git("add", "-A", env=env)
            return git("write-tree", env=env) or None
        except (subprocess.CalledProcessError, OSError):
            return None


def grade_snapshot(
    cfg: Config, unit: B3Unit, work: Path, base: Path, tag: str, g_out: Path
) -> dict:
    """One tree graded exactly like a K=5 tree of `make_grade_one` (same regression suites,
    judge, quality gates and review), with every judge output under `g_out` (exploratory
    snapshot grading, sdlc_harness.b3.snapshots). `work` must already have its dependencies."""
    return _grade_tree(cfg, unit, _task(cfg, unit.task_id), work, base, tag, g_out)


def make_grade_one(cfg: Config) -> Callable[[B3Unit, Path], dict]:
    def grade_one(unit: B3Unit, d: Path) -> dict:
        task = _task(cfg, unit.task_id)
        k10_root = d / protocol.K10_DIR / "work"
        has_k10 = unit.fork_at is not None and k10_root.exists()
        # the code the agent delivered: an unmerged worktree when the root has none (design section 13)
        k5 = _delivered(d / "work")
        k10 = _delivered(k10_root) if has_k10 else k10_root
        # identical trees: grading k10 again would only add judge noise (design section 13)
        state = _tree_state(k10) if has_k10 else None
        same = state is not None and state == _tree_state(k5)
        out = {"k5": _grade_tree(cfg, unit, task, k5, d / "base", "k5") | _where(k5, d / "work")}
        if same:
            out["k10"] = {**out["k5"], "same_tree_as_k5": True}
        elif has_k10:
            out["k10"] = _grade_tree(cfg, unit, task, k10, d / "base", "k10") | _where(
                k10, k10_root
            )
        return out

    return grade_one
