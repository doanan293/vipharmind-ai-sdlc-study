from pathlib import Path

from sdlc_harness.b3.calibrate import calibrate_task


def _result(passing: set[str], items=("c1", "c2", "c3")) -> dict:
    rows = {i: {"verdict": "pass" if i in passing else "fail", "flag": None} for i in items}
    return {"items": rows, "app_down": False}


def _grader(table: dict[str, set[str]]):
    """Fake grade(tree) -> result, keyed by the tree's name."""
    return lambda tree: _result(table[Path(tree).name])


def test_calibration_passes_when_all_conditions_hold():
    grade = _grader(
        {"base": set(), "ref": {"c1", "c2", "c3"}, "alt1": {"c1", "c2", "c3"}, "m1": {"c1", "c3"}}
    )
    rep = calibrate_task(
        ("c1", "c2", "c3"),
        base=Path("base"),
        reference=Path("ref"),
        alt_impls=[Path("alt1")],
        mutants=[(Path("m1"), ("c2",))],
        grade=grade,
    )
    assert rep.ok and rep.problems == []


def test_calibration_flags_reference_failing_an_item():
    grade = _grader({"base": set(), "ref": {"c1", "c3"}})
    rep = calibrate_task(
        ("c1", "c2", "c3"),
        base=Path("base"),
        reference=Path("ref"),
        alt_impls=[],
        mutants=[],
        grade=grade,
    )
    assert not rep.ok
    assert any("ref" in p and "c2" in p for p in rep.problems)


def test_calibration_flags_alternative_failing_an_item():
    grade = _grader({"base": set(), "ref": {"c1", "c2", "c3"}, "alt1": {"c1"}})
    rep = calibrate_task(
        ("c1", "c2", "c3"),
        base=Path("base"),
        reference=Path("ref"),
        alt_impls=[Path("alt1")],
        mutants=[],
        grade=grade,
    )
    assert not rep.ok and any("alt1" in p for p in rep.problems)


def test_calibration_flags_mutant_passing():
    grade = _grader({"base": set(), "ref": {"c1", "c2", "c3"}, "m1": {"c1", "c2", "c3"}})
    rep = calibrate_task(
        ("c1", "c2", "c3"),
        base=Path("base"),
        reference=Path("ref"),
        alt_impls=[],
        mutants=[(Path("m1"), ("c2",))],
        grade=grade,
    )
    assert not rep.ok and any("m1" in p and "c2" in p for p in rep.problems)


def test_calibration_flags_base_passing_an_item():
    grade = _grader({"base": {"c3"}, "ref": {"c1", "c2", "c3"}})
    rep = calibrate_task(
        ("c1", "c2", "c3"),
        base=Path("base"),
        reference=Path("ref"),
        alt_impls=[],
        mutants=[],
        grade=grade,
    )
    assert not rep.ok and any("base" in p and "c3" in p for p in rep.problems)


def test_flagged_item_counts_as_problem_even_if_verdict_matches():
    def grade(tree):
        r = _result({"c1", "c2", "c3"} if Path(tree).name == "ref" else set())
        if Path(tree).name == "ref":
            r["items"]["c2"]["flag"] = "could_not_operate"
        return r

    rep = calibrate_task(
        ("c1", "c2", "c3"),
        base=Path("base"),
        reference=Path("ref"),
        alt_impls=[],
        mutants=[],
        grade=grade,
    )
    assert not rep.ok and any("could_not_operate" in p for p in rep.problems)
