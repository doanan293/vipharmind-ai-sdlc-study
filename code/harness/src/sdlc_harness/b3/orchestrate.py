"""Plan and run B3 units in parallel (spec §8: per-run isolation, providers in parallel, each
limited by its own quota, grading as soon as a run ends).

Layout under `out_root`:
- `runs/<cohort>/<task>/<arm>/r<rep>/`: the run (work tree, HOME, turns), `result.json` once
  graded, `error.json` when the run failed. Grader records also live here.
- `grading/<opaque id>/`: what the tester may read; the id never names the arm.
"""

import hashlib
import json
import logging
import queue
import random
import threading
import time
import traceback
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sdlc_harness.b3.leakscan import write_process, write_scan
from sdlc_harness.b3.opus import ModelAuthError, ModelQuotaError
from sdlc_harness.b3.protocol import B3Unit
from sdlc_harness.b3.tester import SmokeToolingError
from sdlc_harness.claude_accounts import Cooldowns, PreferredAccounts

log = logging.getLogger(__name__)

SONNET = "claude-sonnet"
FORK_AT = 5
ARMS = ("spec", "vibe")

RunOne = Callable[[B3Unit, Path, int], dict]  # (unit, unit dir, account) -> run summary
GradeOne = Callable[[B3Unit, Path], dict]  # (unit, unit dir) -> grade summary


class Interrupted(RuntimeError):
    """The agent's container was killed from outside (docker restart, cleanup): infrastructure,
    not the agent. The unit is requeued and resumes from its saved turns."""


# exit codes of a container stopped from outside: SIGKILL, SIGTERM, docker run's own failure
INTERRUPTED_REASONS = ("exit:137", "exit:143", "exit:125")


class Quota(RuntimeError):
    """The provider's current account is out of quota; the unit is retried on another account."""


# Opus (simulated user, tester, checker) out of quota or logged out: wait and retry the same
# step instead of failing the unit, so an overnight run survives a quota reset or a re-login.
JUDGE_DOWN = (ModelQuotaError, ModelAuthError, SmokeToolingError)
log = logging.getLogger(__name__)


def plan_b3_units(
    task_ids: Sequence[str],
    cohorts: Sequence[str],
    reps: int | Mapping[str, int],
    seed: int,
    *,
    default_reps: int = 3,
    ablation_reps: int | None = None,
) -> list[B3Unit]:
    """Every (task, cohort, arm, rep); the ablation arm only for Sonnet; fork at turn 5 only for
    Sonnet spec/vibe. `reps` is one count for all cohorts or a per-cohort mapping (cohorts not in
    it get `default_reps`); the ablation gets `ablation_reps` (default: Sonnet's). Order shuffled
    with `seed` (spec §3.5)."""

    def n_reps(cohort: str) -> int:
        return reps if isinstance(reps, int) else reps.get(cohort, default_reps)

    units: list[B3Unit] = []
    for task in task_ids:
        for cohort in cohorts:
            for arm in ARMS:
                fork = FORK_AT if cohort == SONNET and not _no_fork() else None
                units.extend(B3Unit(cohort, task, arm, rep, fork) for rep in range(n_reps(cohort)))
            if cohort == SONNET:
                k = n_reps(cohort) if ablation_reps is None else ablation_reps
                units.extend(B3Unit(cohort, task, "ablation", rep, None) for rep in range(k))
    random.Random(seed).shuffle(units)
    return units


def _no_fork() -> bool:
    """B3_NO_K10=1: no K=10 fork for units not yet finished (owner 2026-11-28, quota); finished
    units keep their K=10 grade."""
    import os

    return os.environ.get("B3_NO_K10") == "1"


def provider_of(cohort: str, cohort_agents: Mapping[str, str]) -> str:
    return cohort_agents[cohort]


def unit_dir(out_root: Path, unit: B3Unit) -> Path:
    return out_root / "runs" / unit.cohort / unit.task_id / unit.arm / f"r{unit.rep}"


def grading_dir(out_root: Path, unit: B3Unit) -> Path:
    key = f"{unit.cohort}|{unit.task_id}|{unit.arm}|{unit.rep}".encode()
    return out_root / "grading" / hashlib.sha256(key).hexdigest()[:16]


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    tmp.replace(path)


class _Accounts:
    """agy/codex: round-robin over a provider's accounts; when every account has hit quota once in a row,
    wait `backoff_s` before trying again."""

    def __init__(self, accounts: Sequence[int], backoff_s: float):
        self.accounts = list(accounts) or [1]
        self.i = 0
        self.misses = 0
        self.backoff_s = backoff_s
        self.lock = threading.Lock()

    def current(self) -> int:
        with self.lock:
            return self.accounts[self.i]

    def hit(self, account: int) -> None:
        wait = 0.0
        with self.lock:
            if self.accounts[self.i] == account:
                self.i = (self.i + 1) % len(self.accounts)
                self.misses += 1
                if self.misses >= len(self.accounts):
                    self.misses = 0
                    wait = self.backoff_s
        if wait:
            log.warning("all accounts out of quota; waiting %.0fs", wait)
            time.sleep(wait)

    def ok(self) -> None:
        with self.lock:
            self.misses = 0


def run_b3(
    units: Sequence[B3Unit],
    out_root: Path,
    run_one: RunOne,
    grade_one: GradeOne,
    cohort_agents: Mapping[str, str],
    *,
    jobs_per_provider: Mapping[str, int] | None = None,
    accounts: Mapping[str, Sequence[int]] | None = None,
    grade_jobs: int = 2,
    backoff_s: float = 600.0,
    judge_wait_s: float = 600.0,
    judge_wait_tries: int = 72,
    claude_state: Cooldowns | None = None,
) -> dict[str, int]:
    """Run every unit without `result.json`; providers run side by side, each with its own
    worker count and account rotation; a finished run goes straight to a grading pool.
    claude agents take their accounts preferred-first (claude_accounts.PreferredAccounts, the
    process-wide cooldowns `claude_state` shared with the judges); agy/codex round-robin.

    Restart-safe: a unit with `result.json` is skipped; one with `run.json` (agent finished,
    grading cut off) is only graded; any other unit resumes from its saved turns."""
    jobs_per_provider = jobs_per_provider or {}
    accounts = accounts or {}
    counts = {"done": 0, "skipped": 0, "failed": 0}
    lock = threading.Lock()

    def bump(key: str) -> None:
        with lock:
            counts[key] += 1

    grader = ThreadPoolExecutor(max_workers=grade_jobs)
    grading = []
    todo: dict[str, queue.Queue[B3Unit]] = {}

    def grade(u: B3Unit, run_summary: dict) -> None:
        d = unit_dir(out_root, u)
        try:
            for attempt in range(judge_wait_tries + 1):
                try:
                    g = grade_one(u, d)
                    break
                except JUDGE_DOWN as e:
                    if attempt == judge_wait_tries:
                        raise
                    log.warning("judge unavailable grading %s (%s); waiting", u, e)
                    time.sleep(judge_wait_s)
        except Exception as e:  # noqa: BLE001 - recorded, the queue goes on
            _write(
                d / "error.json",
                {"stage": "grade", "error": repr(e), "trace": traceback.format_exc()},
            )
            bump("failed")
            return
        _write(d / "result.json", {"unit": u.__dict__, "run": run_summary, "grade": g})
        (d / "error.json").unlink(missing_ok=True)
        bump("done")

    for u in units:
        d = unit_dir(out_root, u)
        if (d / "result.json").exists():
            bump("skipped")
        elif (d / "run.json").exists():
            grading.append(grader.submit(grade, u, json.loads((d / "run.json").read_text())))
        else:
            todo.setdefault(provider_of(u.cohort, cohort_agents), queue.Queue()).put(u)

    def worker(provider: str, q: queue.Queue[B3Unit], acc: "_Accounts | PreferredAccounts") -> None:
        while True:
            try:
                u = q.get_nowait()
            except queue.Empty:
                return
            d = unit_dir(out_root, u)
            d.mkdir(parents=True, exist_ok=True)
            account = acc.current()
            log.info("%s on %s account %d", u, provider, account)
            try:
                summary = run_one(u, d, account)
            except Interrupted as e:
                log.warning("agent interrupted in %s (%s); resuming", u, e)
                time.sleep(min(judge_wait_s, 60.0))
                q.put(u)
                continue
            except Quota:
                acc.hit(account)
                q.put(u)
                continue
            except JUDGE_DOWN as e:  # the simulated user is Opus: wait, then resume the unit
                log.warning("simulated user unavailable in %s (%s); waiting", u, e)
                time.sleep(judge_wait_s)
                q.put(u)
                continue
            except Exception as e:  # noqa: BLE001 - recorded, the queue goes on
                _write(
                    d / "error.json",
                    {"stage": "run", "error": repr(e), "trace": traceback.format_exc()},
                )
                bump("failed")
                continue
            acc.ok()
            write_scan(d)  # did the agent reach the answer? (excluded from analysis if so)
            write_process(d)  # skills fired, spec/plan/tests written (reported by arm)
            _write(d / "run.json", summary)
            with lock:
                grading.append(grader.submit(grade, u, summary))

    threads = []
    for provider, q in todo.items():
        acc: _Accounts | PreferredAccounts = (
            PreferredAccounts(accounts.get(provider, [1]), claude_state)
            if provider == "claude"
            else _Accounts(accounts.get(provider, [1]), backoff_s)
        )
        for _ in range(max(1, jobs_per_provider.get(provider, 1))):
            t = threading.Thread(target=worker, args=(provider, q, acc), daemon=True)
            t.start()
            threads.append(t)
    for t in threads:
        t.join()
    for f in grading:
        f.result()
    grader.shutdown()
    return counts
