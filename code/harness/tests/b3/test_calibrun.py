import json
import subprocess
from pathlib import Path

from sdlc_harness.b3 import calibrun
from sdlc_harness.b3.taskdef import B3Task, Item


def _git(d: Path, *a: str) -> None:
    subprocess.run(["git", "-C", str(d), *a], check=True, capture_output=True)


def _tree(path: Path, text: str) -> Path:
    path.mkdir(parents=True)
    (path / "f.txt").write_text(text)
    _git(path, "init", "-q")
    _git(path, "add", "-A")
    _git(path, "-c", "user.email=a@a", "-c", "user.name=a", "commit", "-qm", "x")
    return path


def _item(i):
    return Item(i, "a", "e", "text_present", "v", "intent", "smoke", "ui")


def test_run_calibration_grades_every_tree_and_writes_a_report(tmp_path, monkeypatch):
    task_dir = tmp_path / "task"
    mut = task_dir / "calibration" / "mutants"
    mut.mkdir(parents=True)
    task = B3Task("t", "M", True, "sha", "", "", "", (_item("c1"), _item("c2")), (), task_dir)

    monkeypatch.setattr(calibrun.removal, "build_base", lambda vp, t, dest: _tree(dest, "base\n"))
    monkeypatch.setattr(
        calibrun.removal, "export_reference", lambda vp, t, dest: _tree(dest, "ref\n")
    )
    prepared = []
    # the app runs from the blinded copy, which builds its own venv: node_modules only
    monkeypatch.setattr(
        calibrun.regression, "prepare_deps", lambda tree, **kw: prepared.append(kw["python"])
    )
    # a mutant patch on the reference
    scratch = _tree(tmp_path / "scratch", "ref\n")
    (scratch / "f.txt").write_text("mutant\n")
    diff = subprocess.run(
        ["git", "-C", str(scratch), "diff"], check=True, capture_output=True, text=True
    ).stdout
    (mut / "m1.patch").write_text(diff)
    (mut / "m1.toml").write_text('expect_fail = ["c2"]\nwhy = "x"\n')

    graded = {}

    def grade(tree, base, tag, items):
        graded[tag] = {i.id for i in items}
        text = (tree / "f.txt").read_text()
        verdicts = {
            "base\n": ("fail", "fail"),
            "ref\n": ("pass", "pass"),
            "mutant\n": ("pass", "fail"),
        }
        a, b = verdicts[text]
        return {"items": {"c1": {"verdict": a, "flag": None}, "c2": {"verdict": b, "flag": None}}}

    (task_dir / "checklist.toml").write_text("[[item]]\n")
    rep = calibrun.run_calibration(tmp_path / "vp", task, tmp_path / "work", grade)
    assert rep.ok, rep.problems
    data = json.loads((task_dir / "calibration" / "report.json").read_text())
    assert data["checklist_sha256"] == calibrun.file_sha256(task_dir / "checklist.toml")
    assert set(data["results"]) == {"base", "reference", "mutant-m1"}
    # mutants only on their targets; the base and the reference on every item
    assert graded == {"base": {"c1", "c2"}, "reference": {"c1", "c2"}, "mutant-m1": {"c2"}}
    assert prepared == [False, False, False]


def _cache_task(tmp_path, items):
    d = tmp_path / "task"
    (d / "calibration" / "mutants").mkdir(parents=True, exist_ok=True)
    (d / "remove.patch").write_text("rm\n")
    (d / "calibration" / "mutants" / "m1.patch").write_text("m1\n")
    return B3Task("t", "M", True, "sha", "", "", "", items, (), d)


def _counting_grader(calls, verdict="pass"):
    def grade(items):
        calls.append(tuple(i.id for i in items))
        rows = {i.id: {"verdict": verdict, "flag": None} for i in items}
        return {"items": rows, "app_down": False, "flags": []}

    return grade


def test_cached_grade_regrades_only_changed_or_missing_items(tmp_path):
    a, b = _item("a"), _item("b")
    task = _cache_task(tmp_path, (a, b))
    saved, calls = tmp_path / "g" / "mutant-m1.json", []
    r1 = calibrun.cached_grade(saved, task, "mutant-m1", (a, b), _counting_grader(calls))
    assert calls == [("a", "b")] and r1["n_pass"] == 2
    r2 = calibrun.cached_grade(saved, task, "mutant-m1", (a, b), _counting_grader(calls))
    assert calls == [("a", "b")] and r2["items"] == r1["items"]  # nothing graded again
    b2 = Item("b", "a", "changed", "text_present", "v", "intent", "smoke", "ui")
    r3 = calibrun.cached_grade(saved, task, "mutant-m1", (a, b2), _counting_grader(calls, "fail"))
    assert calls[-1] == ("b",)  # only the edited item
    assert r3["items"]["a"]["verdict"] == "pass" and r3["items"]["b"]["verdict"] == "fail"
    assert r3["n_items"] == 2 and r3["n_pass"] == 1 and r3["all_pass"] is False


def test_cached_grade_regrades_everything_when_the_tree_patch_changes(tmp_path):
    a = _item("a")
    task = _cache_task(tmp_path, (a,))
    saved, calls = tmp_path / "g" / "mutant-m1.json", []
    calibrun.cached_grade(saved, task, "mutant-m1", (a,), _counting_grader(calls))
    (task.dir / "calibration" / "mutants" / "m1.patch").write_text("m1 edited\n")
    calibrun.cached_grade(saved, task, "mutant-m1", (a,), _counting_grader(calls))
    assert calls == [("a",), ("a",)]


def test_cached_grade_keeps_no_flagged_item_and_nothing_when_the_app_was_down(tmp_path):
    a, b = _item("a"), _item("b")
    task = _cache_task(tmp_path, (a, b))
    saved, calls = tmp_path / "g" / "base.json", []

    def flaky(items):
        calls.append(tuple(i.id for i in items))
        rows = {
            i.id: {"verdict": "fail", "flag": "checker_error" if i.id == "b" else None}
            for i in items
        }
        return {"items": rows, "app_down": False, "flags": []}

    calibrun.cached_grade(saved, task, "base", (a, b), flaky)
    calibrun.cached_grade(saved, task, "base", (a, b), _counting_grader(calls))
    assert calls == [("a", "b"), ("b",)]

    def down(items):
        calls.append(tuple(i.id for i in items))
        return {
            "items": {i.id: {"verdict": "fail", "flag": None} for i in items},
            "app_down": True,
            "flags": [],
        }

    saved2 = tmp_path / "g" / "reference.json"
    calibrun.cached_grade(saved2, task, "reference", (a,), down)
    calibrun.cached_grade(saved2, task, "reference", (a,), _counting_grader(calls))
    assert calls[-2:] == [("a",), ("a",)]


def test_cached_grade_ignores_a_legacy_grade_without_hashes(tmp_path):
    a = _item("a")
    task = _cache_task(tmp_path, (a,))
    saved, calls = tmp_path / "g" / "base.json", []
    saved.parent.mkdir(parents=True)
    saved.write_text(json.dumps({"items": {"a": {"verdict": "pass", "flag": None}}}))
    calibrun.cached_grade(saved, task, "base", (a,), _counting_grader(calls))
    assert calls == [("a",)]


def test_a_tree_is_rebuilt_when_its_patch_changed(tmp_path, monkeypatch):
    """audit-log 2026-11-28: a repaired alt patch was never graded because the old alt tree
    was reused (trees were reused whenever their directory existed)."""
    task_dir = tmp_path / "task"
    (task_dir / "calibration").mkdir(parents=True)
    (task_dir / "remove.patch").write_text("")
    alt = task_dir / "calibration" / "alt-x.patch"
    task = B3Task("t", "M", True, "sha", "", "", "", (_item("c1"),), (), task_dir)
    monkeypatch.setattr(calibrun.removal, "build_base", lambda vp, t, dest: _tree(dest, "base\n"))
    monkeypatch.setattr(
        calibrun.removal, "export_reference", lambda vp, t, dest: _tree(dest, "r\n")
    )
    applied = []
    monkeypatch.setattr(
        calibrun,
        "_apply",
        lambda t, p: applied.append(p.read_text()) or (t / "alt.txt").write_text(p.read_text()),
    )
    work = tmp_path / "work"
    alt.write_text("v1")
    calibrun.build_trees(tmp_path, task, work)
    calibrun.build_trees(tmp_path, task, work)  # unchanged: reused
    assert applied == ["v1"]
    alt.write_text("v2")
    trees = calibrun.build_trees(tmp_path, task, work)  # changed: rebuilt
    assert applied == ["v1", "v2"]
    assert (trees["alt-x"] / "alt.txt").read_text() == "v2"


def test_alternative_known_defects_are_not_required_to_pass(tmp_path):
    """An alternative is a real earlier agent run and can have real defects; they are listed
    with a reason in alt-<name>.toml (known_fail) instead of loosening the items."""
    from sdlc_harness.b3.calibrate import calibrate_task

    trees = {n: tmp_path / n for n in ("base", "reference", "alt-x")}
    verdicts = {
        "base": {"a": "fail", "b": "fail"},
        "reference": {"a": "pass", "b": "pass"},
        "alt-x": {"a": "pass", "b": "fail"},
    }

    def grade(tree):
        return {"items": {i: {"verdict": v} for i, v in verdicts[tree.name].items()}}

    rep = calibrate_task(
        ["a", "b"],
        base=trees["base"],
        reference=trees["reference"],
        alt_impls=[(trees["alt-x"], {"b"})],
        mutants=[],
        grade=grade,
    )
    assert rep.ok, rep.problems
    rep2 = calibrate_task(
        ["a", "b"],
        base=trees["base"],
        reference=trees["reference"],
        alt_impls=[(trees["alt-x"], set())],
        mutants=[],
        grade=grade,
    )
    assert not rep2.ok


def _fix_task(tmp_path, fix: str | None):
    """A task whose reference is the clean tree ("ref\n") plus an optional reference fix that
    rewrites f.txt; one mutant adds m.txt."""
    task_dir = tmp_path / "task"
    mut = task_dir / "calibration" / "mutants"
    mut.mkdir(parents=True, exist_ok=True)
    (task_dir / "remove.patch").write_text("")
    scratch = tmp_path / "scratch-m"
    if not scratch.exists():
        _tree(scratch, "ref\n")
    (scratch / "m.txt").write_text("m\n")
    _git(scratch, "add", "-N", "m.txt")
    diff = subprocess.run(
        ["git", "-C", str(scratch), "diff"], check=True, capture_output=True, text=True
    ).stdout
    (mut / "m1.patch").write_text(diff)
    (mut / "m1.toml").write_text('expect_fail = ["c1"]\n')
    rel = None
    if fix is not None:
        fs = tmp_path / f"scratch-fix-{len(fix)}"
        if not fs.exists():
            _tree(fs, "ref\n")
        (fs / "f.txt").write_text(fix)
        fix_diff = subprocess.run(
            ["git", "-C", str(fs), "diff"], check=True, capture_output=True, text=True
        ).stdout
        rel = "calibration/reference-fix.patch"
        (task_dir / rel).write_text(fix_diff)
    return B3Task(
        "t", "M", True, "sha", "", "", "", (_item("c1"),), (), task_dir, reference_patch=rel
    )


def test_reference_patch_is_applied_to_the_reference_and_its_mutants(tmp_path, monkeypatch):
    monkeypatch.setattr(calibrun.removal, "build_base", lambda vp, t, dest: _tree(dest, "base\n"))
    monkeypatch.setattr(
        calibrun.removal, "export_reference", lambda vp, t, dest: _tree(dest, "ref\n")
    )
    work = tmp_path / "work"
    trees = calibrun.build_trees(tmp_path, _fix_task(tmp_path, None), work)
    assert (trees["reference"] / "f.txt").read_text() == "ref\n"
    # adding a fix rebuilds the reference and the mutants built on it
    trees = calibrun.build_trees(tmp_path, _fix_task(tmp_path, "fixed\n"), work)
    ref, m = trees["reference"], trees["mutant-m1"]
    assert (ref / "f.txt").read_text() == "fixed\n"
    # the fix is part of the reference's commit, not a working-tree change
    assert (
        subprocess.run(
            ["git", "-C", str(ref), "status", "--porcelain"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        == ""
    )
    assert (m / "f.txt").read_text() == "fixed\n" and (m / "m.txt").read_text() == "m\n"
    # a changed fix rebuilds them again
    trees = calibrun.build_trees(tmp_path, _fix_task(tmp_path, "fixed again\n"), work)
    assert (trees["reference"] / "f.txt").read_text() == "fixed again\n"
    assert (trees["mutant-m1"] / "f.txt").read_text() == "fixed again\n"


def test_tree_hash_of_reference_and_mutants_covers_the_reference_patch(tmp_path):
    plain = _fix_task(tmp_path, None)
    h = {t: calibrun.tree_hash(plain, t) for t in ("base", "reference", "mutant-m1")}
    fixed = _fix_task(tmp_path, "fixed\n")
    assert calibrun.tree_hash(fixed, "base") == h["base"]
    assert calibrun.tree_hash(fixed, "reference") != h["reference"]
    assert calibrun.tree_hash(fixed, "mutant-m1") != h["mutant-m1"]
