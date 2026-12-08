from pathlib import Path

import pytest

from sdlc_harness.b3.taskdef import graded_items, load_b3_task, validate_b3_task

TASK_TOML = 'id = "t1"\nsize = "S"\nrule_heavy = false\nclean_sha = "abc123"\n'


def _item(id_, kind="text_present", label="intent", visibility="smoke", surface="ui"):
    return (
        f'[[item]]\nid = "{id_}"\naction = "open page"\nexpect = "shows total"\n'
        f'kind = "{kind}"\nvalue = "Total"\nlabel = "{label}"\n'
        f'visibility = "{visibility}"\nsurface = "{surface}"\n'
    )


def make(tmp_path: Path, brief="Add a total to the cart page.", items=None) -> Path:
    if items is None:
        items = [_item("a"), _item("b", visibility="heldout")]
    d = tmp_path / "t1"
    d.mkdir()
    (d / "task.toml").write_text(TASK_TOML)
    (d / "brief.md").write_text(brief)
    (d / "prompt.md").write_text("Do the thing.")
    (d / "smoke.md").write_text("Smoke steps.")
    (d / "checklist.toml").write_text("\n".join(items))
    (d / "regression.txt").write_text("tests/test_a.py::test_x\ntests/test_b.py::test_y\n")
    return d


def test_valid_task_loads(tmp_path):
    task = load_b3_task(make(tmp_path))
    assert task.id == "t1" and task.size == "S" and task.rule_heavy is False
    assert task.clean_sha == "abc123"
    assert task.prompt == "Do the thing." and task.smoke == "Smoke steps."
    assert len(task.items) == 2 and task.items[0].kind == "text_present"
    assert task.regression == ("tests/test_a.py::test_x", "tests/test_b.py::test_y")
    assert validate_b3_task(task) == []


def test_missing_regression_is_empty(tmp_path):
    d = make(tmp_path)
    (d / "regression.txt").unlink()
    assert load_b3_task(d).regression == ()


def test_brief_must_be_one_sentence(tmp_path):
    task = load_b3_task(make(tmp_path, brief="Add a total. Show it in bold."))
    assert any("sentence" in e for e in validate_b3_task(task))


@pytest.mark.parametrize(
    "brief",
    [
        "Add the cart_total field to the page.",
        "Call /api/cart for the total.",
        "Use the CartTotal widget on the page.",
        "Add a `total` to the page.",
    ],
)
def test_brief_rejects_identifiers(tmp_path, brief):
    task = load_b3_task(make(tmp_path, brief=brief))
    assert any("identifier" in e for e in validate_b3_task(task))


def test_unknown_assertion_kind_rejected(tmp_path):
    task = load_b3_task(
        make(tmp_path, items=[_item("a", kind="bogus"), _item("b", visibility="heldout")])
    )
    assert any("kind" in e for e in validate_b3_task(task))


@pytest.mark.parametrize("missing", ["smoke", "heldout"])
def test_needs_heldout_and_smoke_items(tmp_path, missing):
    other = "heldout" if missing == "smoke" else "smoke"
    task = load_b3_task(make(tmp_path, items=[_item("a", visibility=other)]))
    assert any(missing in e for e in validate_b3_task(task))


def test_impl_items_not_graded(tmp_path):
    items = [_item("a"), _item("b", label="impl"), _item("c", visibility="heldout")]
    task = load_b3_task(make(tmp_path, items=items))
    assert [i.id for i in graded_items(task)] == ["a", "c"]


def test_item_ids_unique(tmp_path):
    task = load_b3_task(make(tmp_path, items=[_item("a"), _item("a", visibility="heldout")]))
    assert any("unique" in e or "duplicate" in e for e in validate_b3_task(task))


def test_task_may_set_tester_sessions(tmp_path):
    from sdlc_harness.b3.taskdef import load_b3_task

    (tmp_path / "one").mkdir()
    d = make(tmp_path / "one")
    toml = (d / "task.toml").read_text() + "tester_sessions = 1\n"
    (d / "task.toml").write_text(toml)
    assert load_b3_task(d).tester_sessions == 1
    (tmp_path / "other").mkdir()
    d2 = make(tmp_path / "other")
    assert load_b3_task(d2).tester_sessions is None


def test_regression_ids_keep_control_characters_inside_a_test_name(tmp_path):
    """vitest names like '/\\r/evil.example -> /chat' must stay one id (pilot 6: splitlines()
    cut it in two, so every run "failed" a test that does not exist)."""
    import shutil

    from sdlc_harness.b3.taskdef import load_b3_task

    src = Path(__file__).parent.parent.parent.parent / "tasks-b3" / "active-sessions"
    d = tmp_path / "t"
    shutil.copytree(src, d)
    weird = "frontend::app/x.test.ts > safeNextPath > /\r/evil.example -> /chat"
    (d / "regression.txt").write_text("backend::tests/a.py::t\n" + weird + "\n")
    assert load_b3_task(d).regression == ("backend::tests/a.py::t", weird)


def test_reference_patch_is_optional_and_loaded(tmp_path):
    (tmp_path / "none").mkdir()
    assert load_b3_task(make(tmp_path / "none")).reference_patch is None
    (tmp_path / "with").mkdir()
    d = make(tmp_path / "with")
    (d / "task.toml").write_text(
        (d / "task.toml").read_text() + 'reference_patch = "calibration/reference-fix.patch"\n'
    )
    (d / "calibration").mkdir()
    (d / "calibration" / "reference-fix.patch").write_text("diff\n")
    task = load_b3_task(d)
    assert task.reference_patch == "calibration/reference-fix.patch"
    assert validate_b3_task(task) == []


def test_missing_reference_patch_file_is_rejected(tmp_path):
    d = make(tmp_path)
    (d / "task.toml").write_text(
        (d / "task.toml").read_text() + 'reference_patch = "calibration/nope.patch"\n'
    )
    assert any("reference_patch" in e for e in validate_b3_task(load_b3_task(d)))
