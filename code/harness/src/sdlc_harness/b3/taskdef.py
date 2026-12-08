"""B3 task format: a task directory with a brief, prompt, smoke steps and an observable checklist."""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, get_args

from sdlc_harness.tasks import count_sentences

AssertionKind = Literal["text_present", "text_absent", "allowed", "denied", "persists"]
Label = Literal["intent", "impl"]
Visibility = Literal["smoke", "heldout"]
Surface = Literal["ui", "api"]
Size = Literal["S", "M", "L"]


@dataclass(frozen=True)
class Item:
    id: str
    action: str
    expect: str
    kind: AssertionKind
    value: str
    label: Label
    visibility: Visibility
    surface: Surface


@dataclass(frozen=True)
class B3Task:
    id: str
    size: Size
    rule_heavy: bool
    clean_sha: str
    brief: str
    prompt: str
    smoke: str
    items: tuple[Item, ...]
    regression: tuple[str, ...]
    dir: Path
    # Grading tester sessions run side by side; 1 when items share state (e.g. per-IP limits).
    tester_sessions: int | None = None
    e2e_env: dict | None = None  # overrides appstack.E2E_ENV for this task
    # A patch (relative to the task dir) applied on the clean export to make the calibration
    # reference: fixes a bug of the clean commit. The base (agents' start) is unaffected.
    reference_patch: str | None = None


_IDENTIFIER_PATTERNS = (
    ("snake_case word", re.compile(r"[A-Za-z]_[A-Za-z]")),
    ("path", re.compile(r"(?:^|\s)/\S")),
    ("/api/ path", re.compile(r"/api/")),
    ("CamelCase word", re.compile(r"[a-z][A-Z]")),
    ("backtick", re.compile(r"`")),
)


def load_b3_task(dir: Path) -> B3Task:
    meta = tomllib.loads((dir / "task.toml").read_text())
    checklist = tomllib.loads((dir / "checklist.toml").read_text())
    items = tuple(
        Item(**{k: raw[k] for k in Item.__dataclass_fields__}) for raw in checklist.get("item", [])
    )
    reg_path = dir / "regression.txt"
    regression = (
        # split on "\n" only: a vitest name may hold "\r" or other line breaks (splitlines() would
        # cut such an id in two and every run would "fail" a test that does not exist)
        tuple(ln.strip(" ") for ln in reg_path.read_bytes().decode().split("\n") if ln.strip())
        if reg_path.exists()
        else ()
    )
    return B3Task(
        id=meta["id"],
        size=meta["size"],
        rule_heavy=meta["rule_heavy"],
        clean_sha=meta["clean_sha"],
        brief=(dir / "brief.md").read_text().strip(),
        prompt=(dir / "prompt.md").read_text().strip(),
        smoke=(dir / "smoke.md").read_text().strip(),
        items=items,
        regression=regression,
        dir=dir,
        tester_sessions=meta.get("tester_sessions"),
        e2e_env=meta.get("e2e_env"),
        reference_patch=meta.get("reference_patch"),
    )


def graded_items(task: B3Task) -> tuple[Item, ...]:
    """Items that count toward grading: intent items only (impl items are not graded)."""
    return tuple(i for i in task.items if i.label == "intent")


def validate_b3_task(task: B3Task) -> list[str]:
    errors: list[str] = []
    if task.size not in get_args(Size):
        errors.append(f"size {task.size!r} must be one of S, M, L")
    if count_sentences(task.brief) != 1:
        errors.append("brief must be exactly one sentence")
    for name, pattern in _IDENTIFIER_PATTERNS:
        if pattern.search(task.brief):
            errors.append(f"brief contains an identifier ({name})")
    if task.reference_patch is not None and not (task.dir / task.reference_patch).is_file():
        errors.append(f"reference_patch {task.reference_patch!r} not found in the task dir")
    seen: set[str] = set()
    for item in task.items:
        if item.id in seen:
            errors.append(f"duplicate item id {item.id!r}: ids must be unique")
        seen.add(item.id)
        for field, allowed in (
            ("kind", AssertionKind),
            ("label", Label),
            ("visibility", Visibility),
            ("surface", Surface),
        ):
            if getattr(item, field) not in get_args(allowed):
                errors.append(f"item {item.id!r}: unknown {field} {getattr(item, field)!r}")
    for vis in get_args(Visibility):
        if not any(i.visibility == vis for i in task.items):
            errors.append(f"needs at least one {vis} item")
    return errors
