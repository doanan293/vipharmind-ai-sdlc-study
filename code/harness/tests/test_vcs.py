from pathlib import Path

from sdlc_harness.vcs import export_tree

SRC = "backend/src/pharma_agent"


def _history(toy_repo):
    a = toy_repo.commit(
        "feat: add search",
        {f"{SRC}/domain/search.py": "a\nb\nc\n", "backend/tests/test_search.py": "t1\nt2\n"},
    )
    toy_repo.commit("feat: src only", {f"{SRC}/domain/only.py": "x\n"})
    toy_repo.commit(
        "fix: bug", {f"{SRC}/domain/search.py": "a\nb\nc\nd\n", "backend/tests/test_fix.py": "t\n"}
    )
    d = toy_repo.commit(
        "feat(api)!: breaking",
        {f"{SRC}/api/routes.py": "r\n", "backend/tests/test_routes.py": "t\n"},
    )
    return a, d


def test_export_tree_has_no_git_dir(toy_repo, tmp_path: Path):
    a, _ = _history(toy_repo)
    dest = tmp_path / "out"
    dest.mkdir()
    export_tree(toy_repo.path, a, dest)
    assert (dest / SRC / "domain" / "search.py").read_text() == "a\nb\nc\n"
    assert not (dest / ".git").exists()
