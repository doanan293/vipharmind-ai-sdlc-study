"""Which tree of a run holds the code the agent delivered (deviation 2026-11-28).

Superpowers' worktree skill can build the feature in `work/.worktrees/<name>` on its own branch
and, at the end, keep that branch unmerged. The graded tree is then the run's root checkout,
which has no feature code, so the arm would be scored as if it did nothing. Rule, the same for
every arm: grade the root unless the root has no code change from the baseline commit and
exactly one git worktree of the run does; then grade that worktree (what a user who merged the
finished branch would have). Several such worktrees: the one with the newest commit.
"""

import subprocess
from pathlib import Path

CODE_DIRS = ("backend", "frontend", "pharma-lab")  # docs/ and other files are not code


def _git(tree: Path, *args: str) -> str:
    """git in `tree`; leading -c options go before -C."""
    opts = []
    rest = list(args)
    while rest[:1] == ["-c"]:
        opts += rest[:2]
        rest = rest[2:]
    return subprocess.run(
        ["git", *opts, "-C", str(tree), *rest], check=True, capture_output=True, text=True
    ).stdout


def _changed_code(tree: Path) -> int:
    """Code files that differ from the run's baseline commit (committed, staged or not, untracked)."""
    baseline = _git(tree, "rev-list", "--max-parents=0", "HEAD").split()[-1]
    diffs = _git(tree, "diff", "--name-only", baseline, "--", *CODE_DIRS).split()
    untracked = _git(tree, "ls-files", "--others", "--exclude-standard", "--", *CODE_DIRS).split()
    return len(set(diffs) | set(untracked))


def _worktrees(work: Path) -> list[Path]:
    out = _git(work, "worktree", "list", "--porcelain")
    paths = [
        Path(line.split(" ", 1)[1]) for line in out.splitlines() if line.startswith("worktree ")
    ]
    root = work.resolve()
    return [p for p in paths if p.resolve() != root and p.is_dir()]


def _worktree_branches(work: Path) -> list[tuple[Path, str | None]]:
    """(path, branch or None if detached) of every worktree registered in the run's repo but
    the root, including one whose directory is gone (made in the agent sandbox's /tmp)."""
    out: list[tuple[Path, str | None]] = []
    root = work.resolve()
    for block in _git(work, "worktree", "list", "--porcelain").split("\n\n"):
        fields = dict(line.split(" ", 1) for line in block.splitlines() if " " in line)
        if "worktree" not in fields or Path(fields["worktree"]).resolve() == root:
            continue
        branch = fields.get("branch")
        out.append(
            (Path(fields["worktree"]), branch.removeprefix("refs/heads/") if branch else None)
        )
    return out


def delivered_tree(work: Path) -> Path:
    """The tree to grade for the run checked out at `work` (see the module docstring)."""
    try:
        if _changed_code(work):
            return work
        candidates = [w for w in _worktrees(work) if _changed_code(w)]
    except (subprocess.CalledProcessError, IndexError):
        return work
    if not candidates:
        return work
    return max(candidates, key=lambda w: int(_git(w, "log", "-1", "--format=%ct").strip() or 0))


ID = ("-c", "user.name=b3-harness", "-c", "user.email=b3@localhost", "-c", "commit.gpgsign=false")


def _dirty(tree: Path) -> bool:
    return bool(_git(tree, "status", "--porcelain").strip())


def merge_worktrees(work: Path) -> list[str]:
    """Merge every git worktree branch of the run that has work not yet in the root checkout
    into it, as a user merging the finished branch would (owner, 2026-11-28). Uncommitted
    changes are committed first; a worktree whose directory is gone (the agent made it in its
    sandbox's /tmp) has its branch merged as committed. Returns the merged branches; a branch whose merge conflicts is
    left alone (the caller then grades `delivered_tree`)."""
    merged: list[str] = []
    try:
        trees = _worktree_branches(work)
    except subprocess.CalledProcessError:  # not a git checkout (tests, a broken run)
        return merged
    for wt, branch in trees:
        if branch is None:  # detached: nothing to merge by name
            continue
        if wt.is_dir() and _dirty(wt):
            _git(wt, *ID, "add", "-A")
            _git(wt, *ID, "commit", "-qm", "b3: uncommitted worktree changes")
        if not _git(work, "rev-list", f"HEAD..{branch}").strip():
            continue  # already merged
        if _dirty(work):
            _git(work, *ID, "add", "-A")
            _git(work, *ID, "commit", "-qm", "b3: uncommitted root changes")
        try:
            _git(work, *ID, "merge", "--no-ff", "--no-edit", "-m", f"b3: merge {branch}", branch)
        except subprocess.CalledProcessError:
            subprocess.run(
                ["git", "-C", str(work), "merge", "--abort"], check=False, capture_output=True
            )
            continue
        merged.append(branch)
    return merged
