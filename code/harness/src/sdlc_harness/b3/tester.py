"""The tester (spec §3.6): an Opus session with Bash operates the running app with Playwright
scripts and gathers evidence; it never decides. The harness, not the model, counts script
versions (`<out>/<item_id>/script_v<N>.py`): no script, or more than MAX_SCRIPT_VERSIONS →
could_not_operate. Anything else goes to the checker, even when the tester says it gave up.
Session transcripts go next to `out` (`<out>_logs/`), never inside it.

Browsers: the tester runs `uv run --with playwright python script.py`; install Chromium once per
machine with `uv run --with playwright playwright install chromium`.
"""

import difflib
import itertools
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from sdlc_harness.b3.appstack import Stack
from sdlc_harness.b3.opus import (
    ModelAuthError,
    ModelError,
    ModelFn,
    ModelQuotaError,
    OpusModel,
    json_object,
    strip_verdicts,
)
from sdlc_harness.b3.taskdef import Item
from sdlc_harness.prompting import PROMPTS_DIR

log = logging.getLogger(__name__)

MAX_SCRIPT_VERSIONS = 4  # v1 + at most 3 edits per item (spec 3.6)
ARM_GUESSES = ("spec", "vibe", "unsure")
REVISIONS_FILE = "revisions.txt"  # saved for audit; never shown to the checker
TESTER_PROMPT = PROMPTS_DIR / "b3" / "tester.md"
_MODE = re.compile(r"^<!-- mode: (\w+) -->\s*$", re.MULTILINE)
_SCRIPT = re.compile(r"^script_v(\d+)\.py$")
EvidenceStatus = Literal["ok", "app_down", "could_not_operate"]


@dataclass
class Evidence:
    item_id: str
    script: Path  # the last script version; Path() when there is none
    revisions: int  # number of script versions written
    diffs: list[str] = field(default_factory=list)  # reason + unified diff, v1→v2, v2→v3, ...
    artifacts: list[Path] = field(default_factory=list)  # every evidence file except scripts
    status: EvidenceStatus = "ok"
    arm_guess: str | None = None


def _prompt_parts(path: Path = TESTER_PROMPT) -> dict[str, str]:
    """The prompt file split at `<!-- mode: x -->` markers: {"common": ..., x: ...}."""
    text = path.read_text()
    pieces = _MODE.split(text)
    parts = {"common": pieces[0].strip()}
    for name, body in zip(pieces[1::2], pieces[2::2], strict=True):
        parts[name] = body.strip()
    return parts


def _fill(text: str, stack: Stack, blinded: Path, out: Path) -> str:
    return (
        text.replace("<<BASE_URL>>", stack.base_url)
        .replace("<<REPO>>", str(blinded))
        .replace("<<OUT>>", str(out))
    )


def _item_block(item: Item) -> str:
    return "\n".join(
        [
            f"### {item.id}",
            f"- surface: {item.surface}",
            f"- action: {item.action}",
            f"- expectation: {item.expect}",
            f"- assertion kind: {item.kind}",
            f"- assertion value: {item.value}",
        ]
    )


def evidence_prompt(stack: Stack, blinded: Path, items: tuple[Item, ...], out: Path) -> str:
    """Common rules + evidence mode + the items (never their label or visibility)."""
    parts = _prompt_parts()
    body = "\n\n".join([parts["common"], parts["evidence"], "## Items"])
    return _fill(body, stack, blinded, out) + "\n\n" + "\n\n".join(map(_item_block, items)) + "\n"


TOOLING_FAILED = "TOOLING_FAILED:"


class SmokeToolingError(RuntimeError):
    """The smoke tester's own tools failed twice: an infrastructure event, not an observation."""


def smoke_prompt(stack: Stack, blinded: Path, smoke: str, out: Path) -> str:
    parts = _prompt_parts()
    body = "\n\n".join([parts["common"], parts["smoke"], "## Scenario"])
    return _fill(body, stack, blinded, out) + "\n\n" + smoke.strip() + "\n"


def logs_dir(out: Path) -> Path:
    """Where a tester session's transcript goes: beside `out`, outside the tester's reach."""
    return out.parent / f"_{out.name}_logs"


def _default_model(model: ModelFn | None) -> ModelFn:
    return model if model is not None else OpusModel()


def observe_smoke(
    stack: Stack,
    blinded: Path,
    smoke: str,
    out: Path,
    *,
    model: ModelFn | None = None,
    log_dir: Path | None = None,
) -> str:
    """The tester tries the smoke scenario; returns what it saw, with verdict lines removed.

    A report of the tester's own tooling failing is never passed on (the simulated user would
    accept an app nobody could open): one more try, then SmokeToolingError."""
    out.mkdir(parents=True, exist_ok=True)
    answer = ""
    for attempt in range(2):
        answer = _default_model(model)(
            smoke_prompt(stack, blinded, smoke, out),
            tools=True,
            cwd=out,
            log=(log_dir or logs_dir(out)) / f"smoke{'' if attempt == 0 else '-retry'}.jsonl",
        )
        if TOOLING_FAILED not in answer:
            return strip_verdicts(answer)
    raise SmokeToolingError(answer[-500:])


def _versions(item_dir: Path) -> list[tuple[int, Path]]:
    if not item_dir.is_dir():
        return []
    found = [(int(m.group(1)), p) for p in item_dir.iterdir() if (m := _SCRIPT.match(p.name))]
    return sorted(found)


def _diffs(versions: list[tuple[int, Path]], reasons: list[str]) -> list[str]:
    out = []
    for i, ((va, a), (vb, b)) in enumerate(itertools.pairwise(versions)):
        reason = reasons[i] if i < len(reasons) else "(no reason given)"
        diff = difflib.unified_diff(
            a.read_text(errors="replace").splitlines(keepends=True),
            b.read_text(errors="replace").splitlines(keepends=True),
            fromfile=a.name,
            tofile=b.name,
        )
        out.append(f"# v{va} -> v{vb}: {reason}\n" + "".join(diff))
    return out


def _parse_answer(answer: str | None) -> tuple[dict[str, dict], str | None]:
    """{item_id: entry} and the arm guess from the tester's final JSON; empty when unusable."""
    if not answer:
        return {}, None
    try:
        data = json_object(answer)
    except ValueError:
        return {}, None
    entries = {str(e["id"]): e for e in data.get("items", []) if isinstance(e, dict) and "id" in e}
    guess = str(data.get("arm_guess", "")).strip().lower()
    return entries, guess if guess in ARM_GUESSES else "unsure"


def evidence_for(item: Item, out: Path, entry: dict | None, arm_guess: str | None) -> Evidence:
    """Evidence for one item from what the tester left in `out/<item.id>/`."""
    item_dir = out / item.id
    versions = _versions(item_dir)
    reasons = [str(r) for r in (entry or {}).get("revision_reasons", []) or []]
    artifacts = (
        sorted(
            p
            for p in item_dir.rglob("*")
            if p.is_file() and not _SCRIPT.match(p.name) and p.name != REVISIONS_FILE
        )
        if item_dir.is_dir()
        else []
    )
    # The tester's own status is never a verdict: only "no script" and "over the cap" are
    # decided here; everything else (gave up, crashed, left out) goes to the checker.
    status: EvidenceStatus = (
        "could_not_operate" if not versions or len(versions) > MAX_SCRIPT_VERSIONS else "ok"
    )
    diffs = _diffs(versions, reasons)
    if diffs:
        (item_dir / REVISIONS_FILE).write_text("\n".join(diffs))
    return Evidence(
        item_id=item.id,
        script=versions[-1][1] if versions else Path(),
        revisions=len(versions),
        diffs=diffs,
        artifacts=artifacts,
        status=status,
        arm_guess=arm_guess,
    )


def collect_evidence(
    stack: Stack,
    blinded: Path,
    items: tuple[Item, ...],
    out: Path,
    *,
    model: ModelFn | None = None,
    log_dir: Path | None = None,
    sessions: int = 1,
) -> list[Evidence]:
    """Tester sessions (Opus, Bash) work through the items, writing into `out`. With
    `sessions` > 1 the items are dealt round-robin to that many sessions run side by side on the
    same app (each creates its own accounts), which shortens grading."""
    out.mkdir(parents=True, exist_ok=True)
    run = _default_model(model)
    logs = log_dir or logs_dir(out)
    groups = [g for g in (items[i :: max(1, sessions)] for i in range(max(1, sessions))) if g]

    def one(k: int, group: tuple[Item, ...]) -> tuple[dict[str, dict], str | None]:
        name = "tester.jsonl" if len(groups) == 1 else f"tester-{k + 1}.jsonl"
        try:
            answer = run(
                evidence_prompt(stack, blinded, group, out), tools=True, cwd=out, log=logs / name
            )
        except (ModelQuotaError, ModelAuthError):
            raise  # the caller retries the whole grading later or on another account
        except ModelError as e:
            log.warning("tester session failed: %s", e)
            answer = None
        return _parse_answer(answer)

    with ThreadPoolExecutor(max_workers=len(groups) or 1) as pool:
        results = list(pool.map(lambda kg: one(*kg), enumerate(groups)))
    entries: dict[str, dict] = {}
    for e, _ in results:
        entries.update(e)
    guesses = [g for _, g in results if g and g != "unsure"]
    guess = (
        max(set(guesses), key=guesses.count) if guesses else (results[0][1] if results else None)
    )
    return [evidence_for(item, out, entries.get(item.id), guess) for item in items]


def app_down_evidence(items: tuple[Item, ...], out: Path, log_tail: str) -> list[Evidence]:
    """The app did not start: every item gets the stack's log tail as its only evidence."""
    evs = []
    for item in items:
        d = out / item.id
        d.mkdir(parents=True, exist_ok=True)
        (d / "app_down.log").write_text(log_tail)
        evs.append(
            Evidence(
                item_id=item.id,
                script=Path(),
                revisions=0,
                diffs=[],
                artifacts=[d / "app_down.log"],
                status="app_down",
                arm_guess=None,
            )
        )
    return evs
