"""Judge calibration for one task (spec §3.6, "Kiểm chính judge"), before any experiment run.

Four conditions, all on the graded (`intent`) items:
- the reference solution passes every item;
- every alternative correct implementation passes every item;
- every mutant fails each item listed as expected to fail;
- the base (feature removed, no agent) fails every item it could pass without the feature
  (`base_ids`: denials and "must not see" items; the rest fail by construction).
A flagged verdict (could_not_operate, checker_error, app_down_on_retry) is itself a problem: the
judge could not show the item works or fails.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

Grade = Callable[[Path], dict]  # tree -> grade_run result


@dataclass
class CalibrationReport:
    ok: bool
    problems: list[str] = field(default_factory=list)
    results: dict[str, dict] = field(default_factory=dict)


def _verdicts(result: dict) -> dict[str, tuple[str, str | None]]:
    return {i: (r["verdict"], r.get("flag")) for i, r in result["items"].items()}


def calibrate_task(
    item_ids: Sequence[str],
    *,
    base: Path,
    reference: Path,
    alt_impls: Sequence[Path | tuple[Path, set[str]]],
    mutants: Sequence[tuple[Path, Sequence[str]]],
    grade: Grade,
    base_ids: Sequence[str] | None = None,
) -> CalibrationReport:
    problems: list[str] = []
    results: dict[str, dict] = {}

    def run(label: str, tree: Path, ids: Sequence[str]) -> dict[str, tuple[str, str | None]]:
        res = grade(tree)
        results[label] = res
        v = _verdicts(res)
        for i in ids:
            flag = v.get(i, ("fail", "missing"))[1]
            if flag:
                problems.append(f"{label}: {i} flagged {flag}")
        return v

    def must(label: str, tree: Path, ids: Sequence[str], want: str) -> None:
        v = run(label, tree, ids)
        for i in ids:
            got = v.get(i, ("fail", None))[0]
            if got != want:
                problems.append(f"{label}: {i} expected {want}, got {got}")

    must(f"base {base.name}", base, item_ids if base_ids is None else base_ids, "fail")
    must(f"reference {reference.name}", reference, item_ids, "pass")
    for entry in alt_impls:
        # (tree, known_fail): items the alternative really gets wrong, listed with a reason in
        # calibration/alt-<name>.toml; every other item must pass
        alt, known = entry if isinstance(entry, tuple) else (entry, set())
        must(f"alternative {alt.name}", alt, [i for i in item_ids if i not in known], "pass")
    for tree, expect_fail in mutants:
        must(f"mutant {tree.name}", tree, expect_fail, "fail")
    return CalibrationReport(ok=not problems, problems=problems, results=results)
