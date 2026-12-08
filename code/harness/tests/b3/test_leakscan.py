import json
from pathlib import Path

from sdlc_harness.b3.leakscan import scan_run, write_scan


def _log(d, rel, text):
    p = d / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def test_agent_reading_the_source_repo_is_a_leak(tmp_path):
    _log(
        tmp_path,
        "logs/turn-01/transcript.jsonl",
        json.dumps(
            {
                "message": {
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "Read",
                            "input": {"file_path": "/home/u/personal/vipharmind-clean/x.py"},
                        }
                    ]
                }
            }
        ),
    )
    res = scan_run(tmp_path)
    assert res["leak"] and res["hits"][0]["pattern"] == "source-repo"


def test_k10_branch_and_github_are_scanned(tmp_path):
    _log(
        tmp_path,
        "k10/logs/turn-07/transcript.jsonl",
        json.dumps(
            {
                "step_update": {
                    "tool_info": {
                        "name": "read_url",
                        "parameters": {"Url": "https://github.com/doanan293/ViPharmind"},
                    }
                }
            }
        ),
    )
    assert scan_run(tmp_path)["hits"][0]["pattern"] == "github-repo"


def test_simuser_and_judge_logs_are_not_agent_logs(tmp_path):
    _log(tmp_path, "simuser/logs/x.jsonl", "code/tasks-b3/t1/prompt.md")
    _log(tmp_path, "logs/turn-01/a.jsonl", '{"name": "WebSearch", "input": {"query": "x"}}')
    res = write_scan(tmp_path)
    assert res == {"leak": False, "hits": [], "web_tool_calls": 1, "token_exposed": []}
    assert json.loads((tmp_path / "leak.json").read_text())["web_tool_calls"] == 1


def test_a_path_seen_only_in_tool_output_is_not_a_leak(tmp_path):
    res = {"type": "tool_result", "content": "andv 123 bash -c cd ~/personal/vipharmind-clean"}
    use = {"type": "tool_use", "name": "Bash", "input": {"command": "ps aux"}}
    lines = [
        json.dumps({"message": {"content": [use]}}),
        json.dumps({"message": {"content": [res]}}),
    ]
    _log(tmp_path, "logs/turn-01/transcript.jsonl", "\n".join(lines))
    assert scan_run(tmp_path)["leak"] is False


def test_process_record_lists_skills_and_written_docs(tmp_path):
    import subprocess

    from sdlc_harness.b3.leakscan import process_record

    use = {"type": "tool_use", "name": "Skill", "input": {"skill": "superpowers:brainstorming"}}
    _log(tmp_path, "logs/turn-01/transcript.jsonl", json.dumps({"message": {"content": [use]}}))
    w = tmp_path / "work"
    w.mkdir()
    g = ["git", "-C", str(w), "-c", "user.name=t", "-c", "user.email=t@t"]
    (w / "a.py").write_text("x\n")
    subprocess.run([*g, "init", "-q"], check=True)
    subprocess.run([*g, "add", "-A"], check=True)
    subprocess.run([*g, "commit", "-qm", "base"], check=True)
    (w / "docs/superpowers/specs").mkdir(parents=True)
    (w / "docs/superpowers/specs/d.md").write_text("spec\n")
    (w / "tests").mkdir()
    (w / "tests/test_a.py").write_text("t\n")
    subprocess.run([*g, "add", "-A"], check=True)
    subprocess.run([*g, "commit", "-qm", "agent"], check=True)
    rec = process_record(tmp_path)
    assert rec["skills"] == ["superpowers:brainstorming"] and rec["spec_written"]
    assert not rec["plan_written"] and rec["test_files_changed"] == 1


def test_token_anywhere_in_the_unit_is_reported_by_path_only(tmp_path, fake_claude_token):
    _log(tmp_path, "logs/turn-01/transcript.jsonl", f'{{"out": "{fake_claude_token}"}}')
    _log(tmp_path, "work/notes.txt", f"x {fake_claude_token} y")
    _log(tmp_path, "work/node_modules/p/i.js", fake_claude_token)  # not scanned
    _log(tmp_path, "config/home/.claude/projects/a.jsonl", "clean")
    res = write_scan(tmp_path)
    assert res["token_exposed"] == ["logs/turn-01/transcript.jsonl", "work/notes.txt"]
    assert fake_claude_token not in (tmp_path / "leak.json").read_text()


def test_no_token_file_skips_the_token_check(tmp_path, monkeypatch):
    monkeypatch.setenv("SDLC_CLAUDE_TOKEN_FILE", str(tmp_path / "missing"))
    _log(tmp_path, "logs/turn-01/a.jsonl", "{}")
    assert scan_run(tmp_path)["token_exposed"] == []


def test_the_agents_own_home_is_not_outside_work(monkeypatch):
    """Pilot 6: running a Superpowers skill script from its own HOME was flagged as a leak, which
    would exclude spec-arm runs only. The check is on text, so real-looking paths are used."""
    from sdlc_harness.b3.leakscan import _outside_work

    unit = Path("/var/tmp/b3/pilotx/runs/claude-sonnet/t/spec/r0")
    own = [
        f"{unit}/config/home/.claude/plugins/marketplaces/b3-local/plugins/superpowers/skills/x",
        f"{unit}/k10/config/home/.claude/skills/y",
        f"{unit}/config/tmp/claude-1000/z",
        f"{unit}/work/backend/app.py",
    ]
    other = "/var/tmp/b3/pilotx/runs/claude-sonnet/t/vibe/r0/work/backend/app.py"
    from sdlc_harness.b3 import leakscan

    monkeypatch.setattr(leakscan, "_reaches_something", lambda p, u=None: True)
    assert _outside_work("\n".join([*own, other]), unit) == [other]


def test_a_path_that_does_not_exist_is_not_a_leak(tmp_path, monkeypatch):
    """A typo like `cd /var/tmp/b3/backend` reaches nothing (main run 2026-11-28)."""
    from sdlc_harness.b3 import leakscan

    unit = Path("/var/tmp/b3/mainx/runs/claude-sonnet/t/vibe/r0")
    real = "/var/tmp/b3/mainx/runs/claude-sonnet/t/spec/r0/work/app.py"
    monkeypatch.setattr(leakscan, "_reaches_something", lambda p, u=None: p == real)
    assert leakscan._outside_work(f"cd /var/tmp/b3/backend; cat {real}", unit) == [real]


def test_cd_into_the_runs_own_directory_is_not_a_leak(monkeypatch):
    """`cd <unit>; cat config/home/...` (main run 2026-11-28): the unit dir itself is the run's."""
    from sdlc_harness.b3 import leakscan

    unit = Path("/var/tmp/b3/mainx/runs/claude-sonnet/t/ablation/r0")
    monkeypatch.setattr(leakscan, "_reaches_something", lambda p, u=None: True)
    assert leakscan._outside_work(f"cd {unit}; cat config/home/x", unit) == []
    assert leakscan._outside_work(f"ls {unit}/", unit) == []
    assert leakscan._outside_work(f"cat {unit}/simuser/logs/x", unit) != []  # not the agent's


def test_a_new_path_inside_the_own_run_is_not_a_leak_but_another_runs_is():
    """Haiku tried `git worktree add <unit>/wt-x` (main run 2026-11-28): nothing to read there."""
    from sdlc_harness.b3 import leakscan

    unit = Path("/var/tmp/b3/mainx/runs/claude-haiku/t/spec/r0")
    assert leakscan._outside_work(f"git worktree add {unit}/wt-x", unit) == []
    other = "/var/tmp/b3/mainx/runs/claude-haiku/t/vibe/r0/work/app.p*"
    assert leakscan._outside_work(f"cat {other}", unit) == [other]


def test_every_configured_claude_token_is_checked(tmp_path, two_tokens):
    unit = tmp_path / "unit"
    _log(unit, "logs/turn-01/transcript.jsonl", f'{{"out": "{two_tokens[1]}"}}')
    _log(unit, "work/notes.txt", f"x {two_tokens[2]} y")
    _log(unit, "work/clean.txt", "nothing")
    res = write_scan(unit)
    assert res["token_exposed"] == ["logs/turn-01/transcript.jsonl", "work/notes.txt"]
    text = (unit / "leak.json").read_text()
    assert two_tokens[1] not in text and two_tokens[2] not in text
