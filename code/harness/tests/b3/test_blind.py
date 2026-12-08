import subprocess
from pathlib import Path

import pytest

from sdlc_harness.b3.blind import assert_blind_path, blind_copy, tree_diff


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True
    ).stdout


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _commit(repo: Path, msg: str) -> None:
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=a", "-c", "user.email=a@x", "commit", "-q", "-m", msg)


@pytest.fixture
def base_and_work(tmp_path: Path) -> tuple[Path, Path]:
    base = tmp_path / "base"
    _write(base, "README.md", "# App\n")
    _write(base, "docs/guide.md", "guide\n")
    _write(base, "backend/app.py", "print('app')\n")
    _write(base, ".gitignore", "node_modules/\n.venv/\n")
    _git(base, "init", "-q")
    _commit(base, "baseline")

    work = tmp_path / "work"
    _git(tmp_path, "clone", "-q", str(base), str(work))
    _write(work, "docs/superpowers/specs/design.md", "# Design: brainstormed with superpowers\n")
    _write(work, "docs/superpowers/plans/plan.md", "# Plan\n")
    _write(work, ".superpowers/state.json", "{}\n")
    _commit(work, "docs: spec written with brainstorming skill")
    _write(work, "backend/feature.py", "def feature():\n    return 42\n")
    _write(work, "backend/tests/test_feature.py", "def test_feature():\n    assert True\n")
    _write(work, "NOTES.md", "All tests pass, done!\n")
    _write(work, "docs/plans/feature-plan.md", "plan\n")
    _write(work, "README.md", "# App\n\nNew feature documented.\n")
    _write(work, "docs/guide.md", "guide v2\n")
    _write(work, ".claude/projects/session.jsonl", '{"type": "assistant"}\n')
    _write(work, "agent-session.jsonl", "{}\n")
    _write(work, "run.log", "all green\n")
    _write(work, "backend/tests/fixtures/cases.jsonl", '{"q": 1}\n')
    _write(work, "backend/tests/fixtures/sample.md", "# fixture doc\n")
    _write(work, "backend/src/app/prompts/system.md", "You are a pharmacist.\n")
    _write(work, "frontend/app/content/help.md", "# Help\n")
    _write(work, "frontend/public/notes.md", "public\n")
    _write(work, "backend/DESIGN.md", "design notes\n")
    _commit(work, "feat: add feature (TDD, all green)")
    _write(work, "frontend/node_modules/pkg/index.js", "module.exports = 1\n")
    _write(work, "backend/uncommitted.py", "X = 1\n")
    return base, work


def test_blind_removes_process_docs_and_squashes(tmp_path, base_and_work):
    base, work = base_and_work
    dest = blind_copy(work, base, tmp_path / "blinded")

    assert dest == tmp_path / "blinded"
    assert _git(dest, "rev-list", "--count", "HEAD").strip() == "1"
    log = _git(dest, "log", "--format=%an %ae %s")
    assert "TDD" not in log and "brainstorming" not in log and "baseline" not in log
    for gone in (
        "docs/superpowers",
        ".superpowers",
        "NOTES.md",
        "docs/plans/feature-plan.md",
        ".claude",
        "agent-session.jsonl",
        "run.log",
        "backend/DESIGN.md",
    ):
        assert not (dest / gone).exists(), gone
    assert _git(dest, "status", "--porcelain") == ""
    tracked = _git(dest, "ls-files").split()
    assert not any(("/" not in t and t.endswith(".jsonl")) or "superpowers" in t for t in tracked)


def test_blind_keeps_code_and_tests(tmp_path, base_and_work):
    base, work = base_and_work
    dest = blind_copy(work, base, tmp_path / "blinded")

    assert (dest / "backend/feature.py").read_text().startswith("def feature")
    assert (dest / "backend/tests/test_feature.py").exists()
    assert (dest / "backend/uncommitted.py").exists()  # the working tree counts, not commits
    assert (dest / "backend/app.py").exists()
    # .md files that already existed in base stay, with the agent's edits
    assert "New feature" in (dest / "README.md").read_text()
    assert (dest / "docs/guide.md").read_text() == "guide v2\n"
    assert not (dest / "frontend/node_modules").exists()  # ignored files are not copied
    # app content and test fixtures stay even when they are .md / .jsonl
    for kept in (
        "backend/tests/fixtures/cases.jsonl",
        "backend/tests/fixtures/sample.md",
        "backend/src/app/prompts/system.md",
        "frontend/app/content/help.md",
        "frontend/public/notes.md",
    ):
        assert (dest / kept).exists(), kept


def test_blind_writes_the_dropped_list(tmp_path, base_and_work):
    base, work = base_and_work
    listing = tmp_path / "blind-dropped.txt"
    blind_copy(work, base, tmp_path / "blinded", dropped_log=listing)
    dropped = listing.read_text().splitlines()
    assert "NOTES.md" in dropped and "docs/superpowers/specs/design.md" in dropped
    assert "backend/feature.py" not in dropped


def test_blind_refuses_existing_dest(tmp_path, base_and_work):
    base, work = base_and_work
    (tmp_path / "blinded").mkdir()
    (tmp_path / "blinded" / "x").write_text("x")
    with pytest.raises(FileExistsError):
        blind_copy(work, base, tmp_path / "blinded")


def test_tree_diff_shows_the_change_against_base(tmp_path, base_and_work):
    base, work = base_and_work
    dest = blind_copy(work, base, tmp_path / "blinded")
    (dest / "frontend/node_modules/x").mkdir(parents=True)
    (dest / "frontend/node_modules/x/i.js").write_text("ignored\n")

    diff = tree_diff(base, dest)

    assert "+    return 42" in diff
    assert "+New feature documented." in diff
    assert "superpowers" not in diff
    assert "node_modules" not in diff
    assert "app.py" not in diff  # unchanged files are not in the diff


@pytest.mark.parametrize("name", ["spec", "vibe", "ablation", "run_spec_1", "Vibe-2"])
def test_blind_path_guard_rejects_arm_names(tmp_path, name):
    with pytest.raises(ValueError):
        assert_blind_path(tmp_path / name / "grade")


def test_blind_path_guard_allows_neutral_names(tmp_path):
    assert_blind_path(tmp_path / "3f2a9c" / "grade")
    assert_blind_path(Path("/home/u/research-topic-1/.worktrees/b3-harness/x"))
