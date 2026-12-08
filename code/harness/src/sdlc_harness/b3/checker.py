"""The checker and the grading of one run (spec §3.6).

The tester (tester.py) operates the app and gathers evidence; a separate Opus session with no
tools, the checker, sees only the assertion fields (action, expect, kind, value) and the evidence
text, never source code or scripts, and decides pass / fail / could_not_operate. `grade_run`
blinds the run, starts its app, runs the tester and the checker, re-runs could_not_operate items
once in a fresh tester session on a restarted app, and counts what is still could_not_operate as
fail with a flag. `read_judge` is the code-reading judge for the cohorts not graded by running
the app.

Layout of `out` in grade_run (all of it is reachable by the tester's Bash): repo/ (blinded
copy), tester/ and tester-retry/ (the tester's writable dirs), stack-logs/, stack-logs-retry/.
Grader records go to `records`, outside `out`: blind-dropped.txt, _tester_logs/,
_tester-retry_logs/, _checker_logs/.
"""

import json
import logging
import os
import re
import subprocess
import tempfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from sdlc_harness.b3 import procs
from sdlc_harness.b3.appstack import Stack, StackStartError, start_stack, stop_stack
from sdlc_harness.b3.blind import assert_blind_path, blind_copy, tree_diff
from sdlc_harness.b3.opus import (
    ModelAuthError,
    ModelError,
    ModelFn,
    ModelQuotaError,
    OpusModel,
    json_object,
    strip_verdicts,
)
from sdlc_harness.b3.regression import _run_checked
from sdlc_harness.b3.taskdef import Item
from sdlc_harness.b3.tester import Evidence, app_down_evidence, collect_evidence
from sdlc_harness.prompting import PROMPTS_DIR

log = logging.getLogger(__name__)

Verdict = Literal["pass", "fail", "could_not_operate"]
VERDICTS: tuple[str, ...] = ("pass", "fail", "could_not_operate")
CHECKER_PROMPT = PROMPTS_DIR / "b3" / "checker.md"
READJUDGE_PROMPT = PROMPTS_DIR / "b3" / "readjudge.md"
# Evidence shown to the checker as text; anything else (screenshots, scripts, HTML) by name only.
TEXT_EVIDENCE = (".txt", ".json", ".log", ".csv")
MAX_FILE_CHARS = 8_000
MAX_EVIDENCE_CHARS = 60_000
MAX_DIFF_CHARS = 400_000
DIFF_SKIP = ("package-lock.json", "uv.lock", "pnpm-lock.yaml", "yarn.lock")
# Code-leak guard: an evidence line equal to an added source line of at least this length that
# looks like code (has code punctuation) is redacted. Plain UI text lines are evidence and stay.
MIN_REDACT_CHARS = 30
_CODE_CHARS = re.compile(r"[(){}\[\];=<>]")
REDACTED = "[line redacted: matches source code]"
_TEST_PATH = re.compile(
    r"(?:^|/)(?:tests?|__tests__|e2e)/|(?:^|/)test_[^/]*$|_test\.py$|\.(?:test|spec)\.[jt]sx?$"
)


class CheckerError(RuntimeError):
    """The checker or read judge gave no usable answer."""


def added_code_lines(base: Path, blinded: Path) -> frozenset[str]:
    """Stripped lines the run added (vs base) that are long enough and look like code."""
    lines = set()
    for line in tree_diff(base, blinded).splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            text = line[1:].strip()
            if len(text) >= MIN_REDACT_CHARS and _CODE_CHARS.search(text):
                lines.add(text)
    return frozenset(lines)


def _redact(text: str, added: frozenset[str]) -> str:
    if not added:
        return text
    return "\n".join(
        REDACTED if len(s := ln.strip()) >= MIN_REDACT_CHARS and s in added else ln
        for ln in text.splitlines()
    )


def _evidence_text(ev: Evidence, added: frozenset[str]) -> str:
    """Evidence files as the checker sees them: text content, or just the name."""
    blocks: list[str] = []
    budget = MAX_EVIDENCE_CHARS
    root = Path(os.path.commonpath([p.parent for p in ev.artifacts])) if ev.artifacts else None
    for path in ev.artifacts:
        name = path.relative_to(root).as_posix() if root else path.name
        if path.suffix.lower() not in TEXT_EVIDENCE:
            blocks.append(f"### {name}\n(binary or non-text file; content not shown)")
            continue
        text = _redact(path.read_text(errors="replace"), added)
        if path.name == "observations.txt":
            text = strip_verdicts(text)
        text = text[: min(MAX_FILE_CHARS, max(budget, 0))]
        budget -= len(text)
        blocks.append(f"### {name}\n```text\n{text}\n```")
    return "\n\n".join(blocks) if blocks else "(no evidence files)"


def checker_prompt(item: Item, ev: Evidence, added: frozenset[str] = frozenset()) -> str:
    """checker.md + the four assertion fields + the evidence; nothing else about the run."""
    return (
        CHECKER_PROMPT.read_text().rstrip()
        + "\n\n## Assertion\n\n"
        + f"- action: {item.action}\n"
        + f"- expectation: {item.expect}\n"
        + f"- kind: {item.kind}\n"
        + f"- value: {item.value}\n"
        + "\n## Evidence\n\n"
        + _evidence_text(ev, added)
        + "\n"
    )


def _ask(model: ModelFn, prompt: str, log_path: Path, parse: Callable[[dict], object]):
    """Run a no-tool session in an empty directory and parse its JSON answer with `parse`
    (which raises ValueError on a bad answer). A session error or a bad answer is a failed
    attempt: one retry, then CheckerError. Quota and auth errors go to the caller."""
    last: Exception | None = None
    for attempt in (1, 2):
        try:
            with tempfile.TemporaryDirectory() as cwd:
                answer = model(
                    prompt,
                    tools=False,
                    cwd=Path(cwd),
                    log=log_path.with_name(f"{log_path.stem}-{attempt}{log_path.suffix}"),
                )
            return parse(json_object(answer))
        except (ModelQuotaError, ModelAuthError):
            raise
        except (ModelError, ValueError, KeyError, TypeError) as e:
            last = e
    raise CheckerError(f"no usable answer: {type(last).__name__}: {last}")


def _parse_verdict(data: dict) -> tuple[Verdict, str]:
    verdict = str(data.get("verdict", "")).strip().lower()
    if verdict not in VERDICTS:
        raise ValueError(f"verdict {verdict!r}")
    why = data.get("evidence", data.get("reasoning", ""))
    return verdict, str(why)[:2000]  # type: ignore[return-value]


def _check(
    item: Item, ev: Evidence, model: ModelFn, log_path: Path, added: frozenset[str]
) -> tuple[Verdict, str]:
    if ev.status == "app_down":
        return "fail", "the app did not start"
    if ev.status == "could_not_operate":
        return "could_not_operate", "no script, or over the script version cap"
    return _ask(model, checker_prompt(item, ev, added), log_path, _parse_verdict)  # type: ignore[return-value]


def check(
    item: Item,
    ev: Evidence,
    *,
    model: ModelFn | None = None,
    log: Path | None = None,
    added: frozenset[str] = frozenset(),
) -> Verdict:
    """The checker's verdict on one item. app_down → fail without a model call.

    Without `log`, the transcript goes to a private temporary dir that is removed afterwards.
    """
    model = model or OpusModel()
    if log is not None:
        return _check(item, ev, model, log, added)[0]
    with tempfile.TemporaryDirectory(prefix="b3-check-") as tmp:
        return _check(item, ev, model, Path(tmp) / "check.jsonl", added)[0]


def _working_tree_state(repo: Path) -> str:
    r = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=False,
    )
    return r.stdout


# Tester sessions run side by side during grading (owner, 2026-11-26: shorter grading).
TESTER_SESSIONS = 3
TESTER_MODEL = "claude-sonnet-5-5"  # evidence collection; the checker stays Opus


def equip(blinded: Path, work: Path) -> None:
    """Give the blinded copy the agent's installed frontend packages (symlink) and a Python
    environment built from its lock, so its app can start without revealing the run's path."""
    nm = work / "frontend" / "node_modules"
    if nm.is_dir() and (blinded / "frontend").is_dir():
        link = blinded / "frontend" / "node_modules"
        if not link.exists():
            link.symlink_to(nm.resolve())
    root = blinded if (blinded / "uv.lock").exists() else blinded / "backend"
    if (root / "uv.lock").exists():
        _run_checked(["uv", "sync", "--frozen", "--all-packages", "--all-groups", "-q"], root)


START_TRIES = 3  # a busy machine or a Docker hiccup must not grade a run as broken


def _start_with_retries(start, blinded: Path, run_id: str, out: Path, timeout_s: int, base: Path):
    err: StackStartError | None = None
    for attempt in range(START_TRIES):
        logs = out / ("stack-logs" if attempt == 0 else f"stack-logs-{attempt}")
        try:
            return start(blinded, run_id, logs, timeout_s, base=base)
        except StackStartError as e:
            err = e
    assert err is not None
    raise err


def grade_run(
    work: Path,
    base: Path,
    items: tuple[Item, ...],
    out: Path,
    *,
    records: Path,
    run_id: str,
    model: ModelFn | None = None,
    tester_model: ModelFn | None = None,
    start: Callable[..., Stack] = start_stack,
    stop: Callable[[Stack], None] = stop_stack,
    stack_timeout_s: int = 600,
    tester_sessions: int | None = None,
) -> dict:
    """Blind `work`, run its app, gather evidence, check each item.

    Neither `out` nor `run_id` (the compose project name) may name the arm. `records` holds what
    the tester must not read (dropped-file list, transcripts, checker verdicts); it must be
    neither inside `out` nor `out` itself nor an ancestor of it.
    Returns {"items": {id: {verdict, flag, retried, status, revisions, diffs, reasoning}},
    "app_down", "app_log_tail", "arm_guess", "flags", "n_items", "n_pass", "all_pass"}.
    verdict is "pass" or "fail"; flag is "could_not_operate" (still so after the retry),
    "checker_error" (the checker never answered usably) or "app_down_on_retry", else None.
    Run-level "flags" may hold "tester_modified_repo".
    """
    assert_blind_path(out)
    assert_blind_path(Path(run_id))
    _assert_apart(records, out)
    # the tester follows the item's steps and collects evidence: Sonnet (owner, 2026-11-27);
    # the checker decides pass/fail, the hard judgment: Opus. One `model` given = both roles.
    tester_model = tester_model or model or OpusModel(model=TESTER_MODEL)
    model = model or OpusModel()
    out.mkdir(parents=True, exist_ok=True)
    records.mkdir(parents=True, exist_ok=True)
    blinded = blind_copy(work, base, out / "repo", dropped_log=records / "blind-dropped.txt")
    added = added_code_lines(base, blinded)
    checker_logs = records / "_checker_logs"
    result: dict = {"app_down": False, "app_log_tail": "", "arm_guess": None, "flags": []}
    rows: dict[str, dict] = {}
    try:
        # The app runs from the blinded copy (no arm-revealing paths), equipped with the agent's
        # installed dependencies.
        equip(blinded, work)
        stack = _start_with_retries(start, blinded, run_id, out, stack_timeout_s, base)
    except StackStartError as e:
        result.update(app_down=True, app_log_tail=e.log_tail)
        for ev in app_down_evidence(items, out / "tester", e.log_tail):
            rows[ev.item_id] = _row("fail", None, False, ev, "the app did not start")
        return _summary(result, rows)

    stacks = [stack]
    try:
        before = _working_tree_state(blinded)
        evs = collect_evidence(
            stack,
            blinded,
            items,
            out / "tester",
            model=tester_model,
            log_dir=records / "_tester_logs",
            sessions=tester_sessions or TESTER_SESSIONS,
        )
        if _working_tree_state(blinded) != before:
            result["flags"].append("tester_modified_repo")
        stop(stacks.pop())  # the checker reads only the evidence: no app while it decides
        result["arm_guess"] = evs[0].arm_guess if evs else None
        verdicts = _check_all(items, evs, model, checker_logs, "", added)
        by_id = {ev.item_id: ev for ev in evs}

        again = tuple(i for i in items if verdicts[i.id][0] == "could_not_operate")
        if again:
            try:  # a fresh app and database for the retry
                stacks.append(
                    start(blinded, run_id, out / "stack-logs-retry", stack_timeout_s, base=base)
                )
            except StackStartError as e:
                for item, ev in zip(
                    again, app_down_evidence(again, out / "tester-retry", e.log_tail), strict=True
                ):
                    by_id[item.id] = ev
                    verdicts[item.id] = ("fail", "the app did not restart", "app_down_on_retry")
            else:
                before = _working_tree_state(blinded)
                evs2 = collect_evidence(
                    stacks[0],
                    blinded,
                    again,
                    out / "tester-retry",
                    model=tester_model,
                    log_dir=records / "_tester-retry_logs",
                )
                if (
                    _working_tree_state(blinded) != before
                    and "tester_modified_repo" not in result["flags"]
                ):
                    result["flags"].append("tester_modified_repo")
                stop(stacks.pop())
                by_id |= {ev.item_id: ev for ev in evs2}
                verdicts |= _check_all(again, evs2, model, checker_logs, "-retry", added)

        for item in items:
            verdict, reasoning, flag = verdicts[item.id]
            if verdict == "could_not_operate":
                verdict, flag = "fail", flag or "could_not_operate"
            rows[item.id] = _row(verdict, flag, item in again, by_id[item.id], reasoning)
    finally:
        for s in stacks:
            stop(s)
        procs.kill_under(blinded)  # a server a tester session started itself in the repo
    return _summary(result, rows)


def _assert_apart(records: Path, out: Path) -> None:
    r, o = records.resolve(), out.resolve()
    if r == o or o in r.parents or r in o.parents:
        raise ValueError(f"records {records} must be outside {out} and not contain it")


CHECKER_JOBS = 4  # checker calls side by side


def _check_all(
    items: tuple[Item, ...],
    evs: list[Evidence],
    model: ModelFn,
    logs: Path,
    suffix: str,
    added: frozenset[str],
) -> dict[str, tuple[str, str, str | None]]:
    """_safe_check of every item, up to CHECKER_JOBS at a time: {item id: (verdict, ...)}."""
    pairs = list(zip(items, evs, strict=True))
    with ThreadPoolExecutor(max_workers=CHECKER_JOBS) as pool:
        res = pool.map(
            lambda p: _safe_check(p[0], p[1], model, logs / f"{p[0].id}{suffix}.jsonl", added),
            pairs,
        )
        return {item.id: r for (item, _), r in zip(pairs, res, strict=True)}


def _safe_check(
    item: Item, ev: Evidence, model: ModelFn, log_path: Path, added: frozenset[str]
) -> tuple[str, str, str | None]:
    """(verdict, reasoning, flag); a checker that never answers usably → could_not_operate +
    flag "checker_error" (so the item is retried), never an exception."""
    try:
        verdict, reasoning = _check(item, ev, model, log_path, added)
        return verdict, reasoning, None
    except CheckerError as e:
        log.warning("checker failed on %s: %s", item.id, e)
        return "could_not_operate", str(e), "checker_error"


def _row(verdict: str, flag: str | None, retried: bool, ev: Evidence, reasoning: str) -> dict:
    return {
        "verdict": verdict,
        "flag": flag,
        "retried": retried,
        "status": ev.status,
        "revisions": ev.revisions,
        "diffs": list(ev.diffs),
        "reasoning": reasoning,
    }


def _summary(result: dict, rows: dict[str, dict]) -> dict:
    n_pass = sum(r["verdict"] == "pass" for r in rows.values())
    return {
        **result,
        "items": rows,
        "n_items": len(rows),
        "n_pass": n_pass,
        "all_pass": bool(rows) and n_pass == len(rows),
    }


def _diff_files(diff: str) -> list[tuple[str, str]]:
    """(path, section) per file of a unified diff."""
    sections = re.split(r"(?m)^(?=diff --git )", diff)
    out = []
    for sec in sections:
        if not sec.startswith("diff --git "):
            continue
        header = sec.split("\n", 1)[0]
        path = header.rsplit(" b/", 1)[-1].strip()
        out.append((path, sec))
    return out


def judge_diff(base: Path, blinded: Path) -> tuple[str, bool]:
    """The diff the read judge sees: no lockfiles, app code before tests, capped in size.
    Returns (diff, truncated)."""
    files = [
        (p, s)
        for p, s in _diff_files(tree_diff(base, blinded))
        if p.rsplit("/", 1)[-1] not in DIFF_SKIP
    ]
    ordered = [s for p, s in files if not _TEST_PATH.search(p)] + [
        s for p, s in files if _TEST_PATH.search(p)
    ]
    diff = "".join(ordered)
    if len(diff) > MAX_DIFF_CHARS:
        return diff[:MAX_DIFF_CHARS] + "\n[diff truncated]\n", True
    return diff, False


def readjudge_prompt(diff: str, items: tuple[Item, ...]) -> str:
    """readjudge.md + the items under neutral labels (item-1, item-2, ...) + the diff."""
    blocks = [
        "\n".join(
            [
                f"### item-{n}",
                f"- surface: {i.surface}",
                f"- action: {i.action}",
                f"- expectation: {i.expect}",
                f"- assertion kind: {i.kind}",
                f"- assertion value: {i.value}",
            ]
        )
        for n, i in enumerate(items, 1)
    ]
    return (
        READJUDGE_PROMPT.read_text().rstrip()
        + "\n\n## Items\n\n"
        + "\n\n".join(blocks)
        + "\n\n## Diff\n\n```diff\n"
        + diff
        + "\n```\n"
    )


def read_judge(
    blinded: Path,
    base: Path,
    items: tuple[Item, ...],
    *,
    model: ModelFn | None = None,
    out: Path | None = None,
) -> dict[str, str]:
    """Opus reads the diff (blinded vs base) and decides each item: {id: "pass" | "fail"}.

    With `out`, writes the transcript and readjudge.json (reasons, arm guess, truncated) there;
    without it, the transcript goes to a temporary dir that is removed.
    """
    diff, truncated = judge_diff(base, blinded)
    prompt = readjudge_prompt(diff, items)
    labels = {f"item-{n}": i.id for n, i in enumerate(items, 1)}

    def parse(data: dict) -> tuple[dict[str, str], dict[str, str], dict]:
        entries = {str(e.get("id")): e for e in data.get("items", []) if isinstance(e, dict)}
        verdicts: dict[str, str] = {}
        reasons: dict[str, str] = {}
        for label, item_id in labels.items():
            entry = entries.get(label, {})
            v = str(entry.get("verdict", "")).strip().lower()
            if v not in ("pass", "fail"):
                raise ValueError(f"{label} verdict {v!r}")
            verdicts[item_id] = v
            reasons[item_id] = str(entry.get("evidence", entry.get("reasoning", "")))
        return verdicts, reasons, data

    with tempfile.TemporaryDirectory(prefix="b3-readjudge-") as tmp:
        log_dir = out if out is not None else Path(tmp)
        verdicts, reasons, data = _ask(  # type: ignore[misc]
            model or OpusModel(), prompt, log_dir / "_logs" / "readjudge.jsonl", parse
        )
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
        guess = str(data.get("arm_guess", "")).strip().lower()
        record = {
            "verdicts": verdicts,
            "reasons": reasons,
            "arm_guess": guess if guess in ("spec", "vibe", "unsure") else "unsure",
            "diff_chars": len(diff),
            "truncated": truncated,
        }
        (out / "readjudge.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    return verdicts
