"""Read-only access to a git repo: export a tree."""

import subprocess
from pathlib import Path


def export_tree(repo: Path, sha: str, dest: Path) -> None:
    """Export the tree at sha into dest (no .git)."""
    archive = subprocess.run(
        ["git", "-C", str(repo), "archive", sha], check=True, capture_output=True
    ).stdout
    subprocess.run(["tar", "-x", "-C", str(dest)], input=archive, check=True)
