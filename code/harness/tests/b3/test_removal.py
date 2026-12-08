import subprocess
from pathlib import Path

from sdlc_harness.b3.removal import (
    LEAK_PATHS,
    build_base,
    leak_scan,
    needles_from_patch,
    reference_diff,
)
from sdlc_harness.b3.taskdef import B3Task

APP = "def list_members():\n    return []\n\n\ndef invite_member(email):\n    return email\n"
APP_REMOVED = "def list_members():\n    return []\n"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, text=True, capture_output=True
    ).stdout


def make_world(tmp_path: Path) -> tuple[Path, B3Task]:
    src = tmp_path / "src"
    src.mkdir()
    _git(src, "init", "-q")
    _git(src, "config", "user.email", "t@t")
    _git(src, "config", "user.name", "t")
    (src / "app.py").write_text(APP)
    for rel in ("docs/superpowers/x.md", ".claude/skills/s.md", "frontend/coverage/app.py.html"):
        p = src / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("leak\n")
    _git(src, "add", "-A")
    _git(src, "commit", "-qm", "clean")
    sha = _git(src, "rev-parse", "HEAD").strip()
    # patch = diff clean -> removed
    (src / "app.py").write_text(APP_REMOVED)
    patch = _git(src, "diff")
    _git(src, "checkout", "-q", "app.py")
    d = tmp_path / "task"
    d.mkdir()
    (d / "remove.patch").write_text(patch)
    task = B3Task("t", "S", False, sha, "", "", "", (), (), d)
    return src, task


def test_base_has_no_leak_paths(tmp_path):
    src, task = make_world(tmp_path)
    base = build_base(src, task, tmp_path / "base")
    for rel in LEAK_PATHS:
        assert not (base / rel).exists()
    assert not (base / ".claude").exists()
    assert not (base / "frontend" / "coverage").exists()  # reports quote the removed source


def test_patch_applied(tmp_path):
    src, task = make_world(tmp_path)
    base = build_base(src, task, tmp_path / "base")
    assert (base / "app.py").read_text() == APP_REMOVED


def test_base_is_a_fresh_repo_with_baseline_commit(tmp_path):
    src, task = make_world(tmp_path)
    base = build_base(src, task, tmp_path / "base")
    assert _git(base, "rev-list", "--count", "HEAD").strip() == "1"
    assert _git(base, "log", "-1", "--format=%s").strip() == "baseline"
    assert _git(base, "remote").strip() == ""
    assert _git(base, "status", "--porcelain").strip() == ""


def test_reference_diff_is_reverse_of_patch(tmp_path):
    src, task = make_world(tmp_path)
    base = build_base(src, task, tmp_path / "base")
    diff = reference_diff(src, task)
    assert "+def invite_member" in diff
    (tmp_path / "ref.patch").write_text(diff)
    _git(base, "apply", str(tmp_path / "ref.patch"))
    assert (base / "app.py").read_text() == APP


def test_needles_from_patch_finds_route_error_code_and_test_names():
    patch = (
        "--- a/x.py\n+++ b/x.py\n@@ -1,4 +0,0 @@\n"
        '-@router.post("/api/v1/members/invite")\n'
        '-    raise HTTPException(detail="MEMBER_ALREADY_INVITED")\n'
        "-def test_invite_rejects_duplicates():\n"
        "-def invite_member(response, request):\n"
        "+kept_line_identifier_long = 1\n"
    )
    needles = needles_from_patch(patch)
    assert "/api/v1/members/invite" in needles
    assert "MEMBER_ALREADY_INVITED" in needles
    assert "test_invite_rejects_duplicates" in needles
    assert "invite_member" in needles
    assert "response" not in needles
    assert "kept_line_identifier_long" not in needles


def test_leak_scan_reports_leftover_identifier(tmp_path):
    base = tmp_path / "b"
    base.mkdir()
    (base / "a.py").write_text("x = 1\ninvite_member()\n")
    assert leak_scan(base, ["invite_member"]) == ["a.py:2: invite_member"]
    assert leak_scan(base, ["nothing_here"]) == []


def test_export_reference_is_clean_tree_without_leak_paths(tmp_path):
    from sdlc_harness.b3.removal import export_reference

    src, task = make_world(tmp_path)
    ref = export_reference(src, task, tmp_path / "ref")
    assert (ref / "app.py").read_text() == APP
    assert not (ref / "docs" / "superpowers").exists() and not (ref / ".claude").exists()


def test_touched_files_lists_paths_of_the_patch():
    from sdlc_harness.b3.removal import touched_files

    patch = (
        "diff --git a/backend/tests/a.py b/backend/tests/a.py\n"
        "deleted file mode 100644\n--- a/backend/tests/a.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n"
        "diff --git a/frontend/app/x.tsx b/frontend/app/x.tsx\n--- a/frontend/app/x.tsx\n"
        "+++ b/frontend/app/x.tsx\n@@ -1 +1 @@\n-a\n+b\n"
    )
    assert touched_files(patch) == {"backend/tests/a.py", "frontend/app/x.tsx"}


def test_rare_leaks_keep_identifiers_found_in_few_files():
    from sdlc_harness.b3.removal import rare_leaks

    hits = [f"f{i}.py:1: UUID" for i in range(10)] + [
        "a.py:3: invite_member",
        "b.py:9: invite_member",
    ]
    assert rare_leaks(hits, max_files=3) == ["a.py:3: invite_member", "b.py:9: invite_member"]


def test_export_keeps_the_projects_own_guides(tmp_path):
    from sdlc_harness.workspace import strip_contaminants

    (tmp_path / "AGENTS.md").write_text("@docs/engineering-guide.md\n")
    (tmp_path / "CLAUDE.md").write_text("@AGENTS.md\n")
    (tmp_path / ".claude").mkdir()
    from sdlc_harness.b3.removal import PROJECT_GUIDES

    removed = strip_contaminants(tmp_path, keep=PROJECT_GUIDES)
    assert removed == [".claude"]
    assert (tmp_path / "AGENTS.md").exists() and (tmp_path / "CLAUDE.md").exists()
