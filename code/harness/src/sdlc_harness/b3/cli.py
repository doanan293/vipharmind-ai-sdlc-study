"""`sdlc-harness b3 ...`: build task bases, run units, show status."""

import argparse
import contextlib
import hashlib
import json
import logging
import os
import shutil
import signal
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path

from sdlc_harness import runner
from sdlc_harness.b3 import (
    appstack,
    opus,
    orchestrate,
    quality,
    regression,
    removal,
    sandbox,
    wiring,
)
from sdlc_harness.b3.taskdef import B3Task, graded_items, load_b3_task, validate_b3_task

HARNESS = Path(__file__).resolve().parents[3]
DEFAULT_TASKS = HARNESS.parent / "tasks-b3"
DEFAULT_VIPHARMIND = Path.home() / "personal" / "vipharmind"  # one repo; tasks pin a clean SHA
DEFAULT_OUT = Path("/tmp/b3-runs")


def load_cohorts(path: Path = HARNESS / "cohorts.toml") -> dict[str, wiring.CohortCfg]:
    data = tomllib.loads(path.read_text())["cohort"]
    return {
        name: wiring.CohortCfg(
            c["agent"], c["model"], c["effort"], bool(c.get("prefix_use_superpowers", False))
        )
        for name, c in data.items()
    }


def accounts_of(path: Path = HARNESS / "cohorts.toml") -> dict[str, list[int]]:
    data = tomllib.loads(path.read_text())["cohort"]
    out: dict[str, list[int]] = {}
    for c in data.values():
        out.setdefault(c["agent"], list(c.get("accounts", [1])))
    return out


def cmd_build(args: argparse.Namespace) -> int:
    """Build the base of each task, check leaks and validity, and (with --runs) select the
    regression tests from repeated runs of base and reference."""
    status = 0
    for tid in args.task:
        task = load_b3_task(args.tasks / tid)
        problems = validate_b3_task(task)
        dest = args.work / tid / "base"
        if not dest.exists():
            removal.build_base(args.vipharmind, task, dest)
        needles = removal.needles_from_patch((task.dir / "remove.patch").read_text())
        leaks = removal.rare_leaks(removal.leak_scan(dest, needles))
        print(f"{tid}: {len(problems)} problems, {len(leaks)} leftover identifiers")
        for p in problems + leaks[:50]:
            print("  ", p)
        status |= bool(problems)
        if args.runs:
            ref = args.work / tid / "reference"

            def make_ref(ref: Path = ref, task: B3Task = task) -> Path:
                if not ref.exists():
                    removal.export_reference(args.vipharmind, task, ref)
                regression.prepare_deps(ref, npm_cache=regression.NPM_CACHE)
                return ref

            regression.prepare_deps(dest, npm_cache=regression.NPM_CACHE)
            base_runs = [regression.run_suites(dest) for _ in range(args.runs)]
            # the reference is the clean commit for every task: its runs are shared
            ref_runs = regression.reference_runs(task.clean_sha, args.runs, make_ref)
            touched = removal.touched_files((task.dir / "remove.patch").read_text())
            ids = regression.select_regression(base_runs, ref_runs, touched)
            (task.dir / "regression.txt").write_text("\n".join(ids) + "\n")
            print(f"  regression: {len(ids)} tests kept")
    return status


log = logging.getLogger(__name__)


def shutdown(signum: int) -> int:
    """Stop everything this runner started, so nothing it started works on after it: no new
    turn starts and the agent CLIs' docker clients are killed (the killed turn keeps no
    meta.json and is sent again on resume), then the agent containers they ran, the Opus
    sessions (simulated user, judges) and the app stacks. Returns the exit code, 128+signum
    (143 for SIGTERM, as a container stopped from outside)."""
    runner.kill_live_agents()
    names = sandbox.stop_owned()
    n_opus = opus.kill_live()
    stacks = appstack.stop_all()
    log.warning(
        "signal %d: removed %d agent container(s) %s, killed %d Opus session(s), stopped %d "
        "app stack(s); exiting",
        signum,
        len(names),
        names,
        n_opus,
        len(stacks),
    )
    return 128 + signum


def _on_signal(signum: int, _frame: object) -> None:
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, signal.SIG_IGN)  # a second signal must not cut the cleanup short
    code = shutdown(signum)
    logging.shutdown()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)  # worker threads may be mid-turn: do not wait for them


@contextlib.contextmanager
def signal_cleanup() -> Iterator[None]:
    """While inside, SIGTERM/SIGINT stop everything this process started (shutdown()) and exit
    128+signum. For `b3 run` and any script that runs or grades units (regrade_unit.py): a
    killed grader without it left its app processes running (2026-11-29)."""
    previous = {s: signal.signal(s, _on_signal) for s in (signal.SIGTERM, signal.SIGINT)}
    try:
        yield
    finally:
        for s, h in previous.items():
            signal.signal(s, h)


def cmd_run(args: argparse.Namespace) -> int:
    with signal_cleanup():
        return _run(args)


def _run(args: argparse.Namespace) -> int:
    cohorts = load_cohorts()
    names = args.cohorts.split(",")
    sb = None
    if not args.no_docker:
        sb = sandbox.Sandbox()
        sandbox.ensure_infra(sb)
    cfg = wiring.Config(
        vipharmind=args.vipharmind,
        tasks_dir=args.tasks,
        out_root=args.out,
        cohorts={n: cohorts[n] for n in names},
        sandbox=sb,
    )
    arms = set(args.arms.split(","))
    units = [
        u
        for u in orchestrate.plan_b3_units(
            args.task,
            names,
            {"claude-sonnet": args.sonnet_reps} if args.sonnet_reps else args.reps,
            args.seed,
            default_reps=args.reps,
            ablation_reps=args.ablation_reps,
        )
        if u.arm in arms
    ]
    jobs = dict(kv.split("=") for kv in args.jobs.split(",")) if args.jobs else {}
    counts = orchestrate.run_b3(
        units,
        args.out,
        wiring.make_run_one(cfg),
        wiring.make_grade_one(cfg),
        {n: cohorts[n].agent for n in names},
        jobs_per_provider={k: int(v) for k, v in jobs.items()},
        accounts=accounts_of(),
    )
    print(json.dumps(counts))
    return 0 if counts["failed"] == 0 else 1


def cmd_sandbox(args: argparse.Namespace) -> int:
    """up: start the shared Docker infrastructure; clean: remove leftover agent containers (and
    the agents' containers/volumes inside the shared daemon when no agent is running)."""
    if args.action == "up":
        sandbox.ensure_infra()
        print("sandbox infrastructure ready")
    else:
        print(json.dumps(sandbox.clean(args.root)))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    rows = sorted((args.out / "runs").glob("*/*/*/r*"))
    for d in rows:
        state = (
            "done"
            if (d / "result.json").exists()
            else "error"
            if (d / "error.json").exists()
            else "pending"
        )
        print(d.relative_to(args.out / "runs"), state)
    return 0


def cmd_regrade(args: argparse.Namespace) -> int:
    """Grade again every finished run (one with result.json), keeping its run summary.
    --quality-only: recompute only the quality gates (static_errors, added_by_gate,
    gates_broken); verdicts and the code review stay."""
    cohorts = load_cohorts()
    cfg = wiring.Config(
        vipharmind=args.vipharmind, tasks_dir=args.tasks, out_root=args.out, cohorts=cohorts
    )
    grade = None if args.quality_only else wiring.make_grade_one(cfg)
    status = 0
    for res_file in sorted((args.out / "runs").glob("*/*/*/r*/result.json")):
        res = json.loads(res_file.read_text())
        unit = orchestrate.B3Unit(**res["unit"])
        if grade is None:
            try:
                res["grade"] = wiring.regate(cfg, unit, res_file.parent, res["grade"])
            except (FileNotFoundError, quality.GateToolingError) as e:
                print(res_file.parent.relative_to(args.out / "runs"), "NOT regraded:", e)
                status = 1
                continue
        else:
            res["grade"] = grade(unit, res_file.parent)
        res_file.write_text(json.dumps(res, ensure_ascii=False, indent=2))
        print(res_file.parent.relative_to(args.out / "runs"), "regraded")
    return status


def cmd_calibrate(args: argparse.Namespace) -> int:
    """Judge calibration (plan Task 11) for each task; writes calibration/report.json."""
    from sdlc_harness.b3 import calibrun, checker

    def grade(tree: Path, base: Path, tag: str) -> dict:
        key = hashlib.sha256(f"{tree}".encode()).hexdigest()[:12]
        out = args.work / "grading" / key
        records = args.work / "records" / key
        shutil.rmtree(out, ignore_errors=True)
        shutil.rmtree(records, ignore_errors=True)
        return checker.grade_run(tree, base, items, out, records=records, run_id=f"cal{key}")

    status = 0
    for tid in args.task:
        task = load_b3_task(args.tasks / tid)
        items = graded_items(task)
        rep = calibrun.run_calibration(
            args.vipharmind, task, args.work / tid, grade, jobs=args.jobs
        )
        print(f"{tid}: {'ok' if rep.ok else 'PROBLEMS'}")
        for p in rep.problems:
            print("  ", p)
        status |= not rep.ok
    return status


def cmd_alt(args: argparse.Namespace) -> int:
    from sdlc_harness.b3 import calibrun

    for tid in args.task:
        task = load_b3_task(args.tasks / tid)
        print(
            calibrun.make_alternative(
                args.vipharmind, task, args.work / tid, args.agent, args.model
            )
        )
    return 0


def main(argv: list[str]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = argparse.ArgumentParser(prog="sdlc-harness b3")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("build", "run", "status", "regrade", "calibrate", "alt"):
        s = sub.add_parser(name)
        s.add_argument("--tasks", type=Path, default=DEFAULT_TASKS)
        s.add_argument("--vipharmind", type=Path, default=DEFAULT_VIPHARMIND)
        s.add_argument("--out", type=Path, default=DEFAULT_OUT)
        if name in ("calibrate", "alt"):
            s.add_argument("task", nargs="+")
            s.add_argument("--work", type=Path, default=Path("/tmp/b3-calibration"))
            s.add_argument("--jobs", type=int, default=3)
            s.add_argument("--agent", default="claude")
            s.add_argument("--model", default="claude-sonnet-5-5")
        if name == "regrade":
            s.add_argument("--quality-only", action="store_true")
        if name == "build":
            s.add_argument("task", nargs="+")
            s.add_argument("--work", type=Path, default=DEFAULT_OUT / "build")
            s.add_argument("--runs", type=int, default=0)
        if name == "run":
            s.add_argument("task", nargs="+")
            s.add_argument("--cohorts", default="claude-sonnet")
            s.add_argument("--arms", default="spec,vibe,ablation")
            s.add_argument("--reps", type=int, default=3)
            s.add_argument("--seed", type=int, default=20261126)
            s.add_argument("--sonnet-reps", type=int, default=None, help="reduced scope: 3")
            s.add_argument("--ablation-reps", type=int, default=None, help="reduced scope: 1")
            s.add_argument("--jobs", default="", help="provider=n,... e.g. claude=2,codex=1")
            s.add_argument(
                "--no-docker", action="store_true", help="agents on the host (tests, debugging)"
            )
    s = sub.add_parser("sandbox")
    s.add_argument("action", choices=("up", "clean"))
    s.add_argument("--root", type=Path, default=None, help="clean: only containers under this dir")
    args = p.parse_args(argv)
    return {
        "build": cmd_build,
        "run": cmd_run,
        "status": cmd_status,
        "regrade": cmd_regrade,
        "calibrate": cmd_calibrate,
        "alt": cmd_alt,
        "sandbox": cmd_sandbox,
    }[args.cmd](args)
