import subprocess

from sdlc_harness.b3 import quality


def test_compare_counts_only_what_the_run_added():
    base = {"ruff": {"ok": True, "count": 0}, "tsc": {"ok": False, "count": 3}}
    run = {"ruff": {"ok": False, "count": 2}, "tsc": {"ok": False, "count": 1}}
    out = quality.compare(run, base)
    assert out["static_errors"] == 2 and out["gates_broken"] == ["ruff"]


def test_biome_summary_is_parsed():
    out = "x.tsx:1:1 lint/style/useConst\n...\nChecked 9 files in 4ms. No fixes applied.\nFound 2 errors.\nFound 1 warning.\n"
    assert quality._biome(out) == 3
    assert quality._biome("Checked 9 files in 4ms. No fixes applied.") == 0


def test_frontend_gates_are_biome_since_the_standardized_base():
    names = [g.name for g in quality.GATES]
    assert "biome-lint" in names and "biome-format" in names
    assert "oxlint" not in names and "prettier" not in names


def _repo(path, files):
    path.mkdir()
    g = ["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*g, "init", "-q"], check=True)
    for k, v in files.items():
        (path / k).write_text(v)
    subprocess.run([*g, "add", "-A"], check=True)
    subprocess.run([*g, "commit", "-qm", "x"], check=True)
    return path


def test_review_tree_shows_the_change_against_the_base(tmp_path):
    base = _repo(tmp_path / "base", {"a.py": "x = 1\n"})
    change = _repo(tmp_path / "change", {"a.py": "x = 2\n", "b.py": "y = 1\n"})
    tree = quality.review_tree(base, change, tmp_path / "review")
    diff = subprocess.run(
        ["git", "-C", str(tree), "diff", "--stat", "HEAD~1"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "a.py" in diff and "b.py" in diff


def test_review_parses_scores(tmp_path):
    def model(prompt, tools, cwd, log):
        assert "HEAD~1" in prompt
        s = dict.fromkeys(quality.DIMENSIONS, 4) | {"tests": 1}
        return "thinking...\n" + __import__("json").dumps({"scores": s, "notes": "n"})

    out = quality.review(tmp_path, model, tmp_path / "log.jsonl")
    expected = (4 * (len(quality.DIMENSIONS) - 1) + 1) / len(quality.DIMENSIONS)
    assert out["scores"]["tests"] == 1 and abs(out["review_score"] - expected) < 1e-9


def _tree(tmp_path, *, deps=True):
    t = tmp_path / "tree"
    (t / "backend").mkdir(parents=True)
    (t / "backend" / "uv.lock").write_text("")
    (t / "frontend").mkdir()
    (t / "frontend" / "package-lock.json").write_text("{}")
    if deps:
        (t / "backend" / ".venv").mkdir()
        (t / "frontend" / "node_modules" / ".bin").mkdir(parents=True)
    return t


def _fake_run(outputs):
    def run(cmd, cwd, **k):
        out, rc = outputs.get(cmd[-1] if cmd[0] == "npm" else cmd[2], ("", 0))
        return subprocess.CompletedProcess(cmd, rc, out, "")

    return run


def test_gate_failing_for_a_missing_tool_raises(tmp_path, monkeypatch):
    import pytest

    tree = _tree(tmp_path)
    monkeypatch.setattr(
        quality.subprocess, "run", _fake_run({"lint": ("sh: 1: biome: not found\n", 127)})
    )
    with pytest.raises(quality.GateToolingError, match="biome-lint"):
        quality.gates(tree)


def test_gate_failing_to_spawn_raises(tmp_path, monkeypatch):
    import pytest

    tree = _tree(tmp_path)
    out = "error: Failed to spawn: `lint-imports`\n  Caused by: No such file or directory\n"
    monkeypatch.setattr(quality.subprocess, "run", _fake_run({"lint-imports": (out, 2)}))
    with pytest.raises(quality.GateToolingError, match="lint-imports"):
        quality.gates(tree)


def test_gates_need_installed_dependencies(tmp_path, monkeypatch):
    import pytest

    tree = _tree(tmp_path, deps=False)
    monkeypatch.setattr(quality.subprocess, "run", _fake_run({}))
    with pytest.raises(quality.GateToolingError, match="dependencies"):
        quality.gates(tree)


def test_ordinary_gate_failure_is_counted(tmp_path, monkeypatch):
    tree = _tree(tmp_path)
    monkeypatch.setattr(
        quality.subprocess,
        "run",
        _fake_run({"typecheck": ("app/x.ts(1,1): error TS2322: no\n", 2)}),
    )
    g = quality.gates(tree)
    assert g["tsc"] == {"ok": False, "count": 1, "tail": "app/x.ts(1,1): error TS2322: no\n"}
    assert g["ruff"]["ok"] is True


def test_backend_and_frontend_gates_run_side_by_side(tmp_path, monkeypatch):
    import threading

    tree = _tree(tmp_path)
    both = threading.Barrier(2, timeout=5)  # the first gate of each side waits for the other
    inner = _fake_run({"typecheck": ("error TS1: x\n", 2)})

    def run(cmd, cwd, **k):
        if cmd[-1] == "." and cmd[2:4] == ("ruff", "check") or cmd[-1] == "lint":
            both.wait()
        return inner(cmd, cwd, **k)

    monkeypatch.setattr(quality.subprocess, "run", run)
    g = quality.gates(tree)
    assert list(g) == [gate.name for gate in quality.GATES]  # same order as before
    assert g["tsc"]["ok"] is False and g["ruff"]["ok"] is True
