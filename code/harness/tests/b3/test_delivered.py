import subprocess
from pathlib import Path

from sdlc_harness.b3.delivered import delivered_tree


def _git(d: Path, *a: str) -> str:
    return subprocess.run(
        ["git", "-C", str(d), "-c", "user.email=a@a", "-c", "user.name=a", *a],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _repo(tmp_path: Path) -> Path:
    w = tmp_path / "work"
    (w / "backend" / "src").mkdir(parents=True)
    (w / "backend" / "src" / "app.py").write_text("x = 1\n")
    (w / ".gitignore").write_text(".worktrees/\n")
    _git(w, "init", "-q", "-b", "main")
    _git(w, "add", "-A")
    _git(w, "commit", "-qm", "baseline")
    return w


def test_root_with_the_work_is_graded(tmp_path):
    w = _repo(tmp_path)
    (w / "backend" / "src" / "app.py").write_text("x = 2\n")
    assert delivered_tree(w) == w


def test_unmerged_worktree_with_the_only_code_is_graded(tmp_path):
    """Superpowers made a worktree and kept the branch unmerged (main run 2026-11-28)."""
    w = _repo(tmp_path)
    (w / "docs").mkdir()
    (w / "docs" / "spec.md").write_text("spec\n")  # docs in the root do not count as code
    _git(w, "worktree", "add", "-q", "-b", "feat/x", str(w / ".worktrees" / "x"))
    wt = w / ".worktrees" / "x"
    (wt / "backend" / "src" / "app.py").write_text("x = 3\n")
    _git(wt, "commit", "-qam", "feature")
    assert delivered_tree(w) == wt


def test_root_code_wins_over_a_worktree(tmp_path):
    w = _repo(tmp_path)
    _git(w, "worktree", "add", "-q", "-b", "feat/x", str(w / ".worktrees" / "x"))
    (w / ".worktrees" / "x" / "backend" / "src" / "app.py").write_text("x = 3\n")
    (w / "backend" / "src" / "app.py").write_text("x = 2\n")  # merged or worked in root
    assert delivered_tree(w) == w


def test_no_worktree_and_no_change_is_the_root(tmp_path):
    w = _repo(tmp_path)
    assert delivered_tree(w) == w


def test_unmerged_worktree_branches_are_merged_into_the_root(tmp_path):
    """Owner 2026-11-28: a finished worktree branch is merged back, as a user would."""
    from sdlc_harness.b3.delivered import merge_worktrees

    w = _repo(tmp_path)
    (w / "backend" / "src" / "root.py").write_text("r = 1\n")  # the root has work of its own
    _git(w, "add", "-A")
    _git(w, "commit", "-qm", "root work")
    _git(w, "worktree", "add", "-q", "-b", "feat/x", str(w / ".worktrees" / "x"))
    wt = w / ".worktrees" / "x"
    (wt / "backend" / "src" / "feature.py").write_text("f = 1\n")
    _git(wt, "add", "-A")
    _git(wt, "commit", "-qm", "feature")
    (wt / "backend" / "src" / "wip.py").write_text("w = 1\n")  # uncommitted work in the worktree
    merged = merge_worktrees(w)
    assert merged == ["feat/x"]
    assert (w / "backend" / "src" / "feature.py").exists()
    assert (w / "backend" / "src" / "wip.py").exists()
    assert (w / "backend" / "src" / "root.py").exists()
    assert merge_worktrees(w) == []  # idempotent


def test_branch_of_a_worktree_whose_directory_is_gone_is_merged(tmp_path):
    """The agent made its worktree in the sandbox's /tmp, which is gone after the run; the
    branch is in the run's repo (main run, Haiku conversation-history spec, 2026-11-28)."""
    import shutil

    from sdlc_harness.b3.delivered import merge_worktrees

    w = _repo(tmp_path)
    wt = tmp_path / "sandbox-tmp" / "wt"
    _git(w, "worktree", "add", "-q", "-b", "feat/x", str(wt))
    (wt / "backend" / "src" / "feature.py").write_text("f = 1\n")
    _git(wt, "add", "-A")
    _git(wt, "commit", "-qm", "feature")
    shutil.rmtree(wt)
    assert merge_worktrees(w) == ["feat/x"]
    assert (w / "backend" / "src" / "feature.py").exists()
    assert merge_worktrees(w) == []
