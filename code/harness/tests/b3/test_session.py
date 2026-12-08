import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from sdlc_harness.b3.session import (
    background_left,
    final_message,
    open_session,
    session_id_of,
    turn_command,
)

BIN = Path(__file__).parent / "bin"


def _env(home: Path) -> dict[str, str]:
    cfg = home / ".claude"
    cfg.mkdir(parents=True)
    (cfg / ".credentials.json").write_text('{"t": 1}')
    return {
        "PATH": f"{BIN}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(home),
        "CLAUDE_CONFIG_DIR": str(cfg),
    }


@pytest.fixture
def run(tmp_path):
    work = tmp_path / "run" / "work"
    work.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(work)], check=True)
    (work / "a.txt").write_text("a")
    env = _env(tmp_path / "run" / "config" / "home")
    return tmp_path / "run", work, env


def _argv(env) -> list[dict]:
    lines = (Path(env["CLAUDE_CONFIG_DIR"]) / "argv.jsonl").read_text().splitlines()
    return [json.loads(ln) for ln in lines]


# --- command lines ----------------------------------------------------------------------


def test_claude_first_turn_has_no_resume(tmp_path):
    cmd = turn_command("claude", "m", "medium", tmp_path / "p.txt", None, None)
    assert cmd[:2] == ["claude", "-p"]
    assert "--resume" not in cmd and "--fork-session" not in cmd
    assert "--no-session-persistence" not in cmd and "--safe-mode" not in cmd


def test_claude_later_turn_resumes_and_fork_adds_fork_session(tmp_path):
    cmd = turn_command("claude", "m", "medium", tmp_path / "p.txt", "S1", None)
    assert cmd[cmd.index("--resume") + 1] == "S1" and "--fork-session" not in cmd
    fork = turn_command("claude", "m", "medium", tmp_path / "p.txt", None, "S1")
    assert fork[fork.index("--resume") + 1] == "S1" and "--fork-session" in fork


def test_codex_resume_and_fork(tmp_path):
    first = turn_command("codex", "m", "medium", tmp_path / "p.txt", None, None)
    assert first[:2] == ["codex", "exec"] and first[-1] == "-"
    res = turn_command("codex", "m", "medium", tmp_path / "p.txt", "T1", None)
    assert res[:3] == ["codex", "exec", "resume"] and res[-2:] == ["T1", "-"]
    assert "--json" in res and "-m" in res
    fork = turn_command("codex", "m", "medium", tmp_path / "p.txt", None, "T1")
    assert fork[:3] == ["codex", "exec", "fork"] and fork[-2:] == ["T1", "-"]


def test_agy_continues_by_conversation(tmp_path):
    p = tmp_path / "p.txt"
    p.write_text("hello")
    first = turn_command("agy", "m", "medium", p, None, None)
    assert first[-1] == "-p=hello" and not any(a.startswith("--conversation") for a in first)
    later = turn_command("agy", "m", "medium", p, "C1", None)
    assert "--conversation=C1" in later and later[-1] == "-p=hello"


# --- transcript parsing -----------------------------------------------------------------


def _jl(*events) -> str:
    return "\n".join(json.dumps(e) for e in events)


def test_session_id_and_message_per_agent():
    claude = _jl(
        {"type": "system", "subtype": "init", "session_id": "S"},
        {"type": "result", "result": "hi", "session_id": "S"},
    )
    assert session_id_of("claude", claude) == "S" and final_message("claude", claude) == "hi"
    codex = _jl(
        {"type": "thread.started", "thread_id": "T"},
        {"type": "item.completed", "item": {"type": "agent_message", "text": "a"}},
        {"type": "item.completed", "item": {"type": "agent_message", "text": "b"}},
    )
    assert session_id_of("codex", codex) == "T" and final_message("codex", codex) == "b"
    agy = _jl(
        {"event": "init", "conversation_id": "C", "init": {}},
        {"event": "result", "result": {"conversation_id": "C", "response": "r"}},
    )
    assert session_id_of("agy", agy) == "C" and final_message("agy", agy) == "r"


# --- background work the CLI killed when the turn ended -------------------------------


def _asst(*content) -> dict:
    return {"type": "assistant", "message": {"content": list(content)}}


def _text(t: str) -> dict:
    return {"type": "text", "text": t}


def _tool(name: str, **inp) -> dict:
    return {"type": "tool_use", "id": "toolu_x", "name": name, "input": inp}


def _sys(subtype: str, **kw) -> dict:
    return {"type": "system", "subtype": subtype, **kw}


def _killed(tid: str) -> list[dict]:
    return [
        _sys("task_updated", task_id=tid, patch={"status": "killed", "end_time": 1}),
        _sys("task_notification", task_id=tid, status="stopped", summary=f"job {tid}"),
    ]


def test_background_killed_after_the_final_message_is_reported():
    # claude-sonnet/glossary/spec/r0 turn 18: Bash run_in_background + Monitor, final text,
    # result, then the CLI kills both tasks on exit
    t = _jl(
        _sys("init"),
        _asst(_tool("Bash", command="npm test", run_in_background=True)),
        _sys("task_started", task_id="b1", is_backgrounded=True, task_type="local_bash"),
        _asst(_tool("Monitor", command="until ...; done", description="results")),
        _sys("task_started", task_id="m1", is_backgrounded=True, task_type="local_bash"),
        _asst(_text("Cả hai bộ kiểm tra đang chạy. Tôi chờ Monitor báo kết quả.")),
        {"type": "result", "subtype": "success", "result": "Cả hai ...", "session_id": "S"},
        *_killed("b1"),
        _sys("background_tasks_changed", tasks=[{"task_id": "m1"}]),
        *_killed("m1"),
        _sys("background_tasks_changed", tasks=[]),
    )
    assert background_left("claude", t) == ["b1", "m1"]


def test_background_killed_before_queued_results_is_reported():
    # claude-haiku/collection-visibility/spec/r0: a background subagent and a watcher are
    # killed, then the queued result lines are flushed
    t = _jl(
        _asst(_tool("Agent", prompt="implement", run_in_background=True)),
        _sys("task_started", task_id="a1", is_backgrounded=True, task_type="local_agent"),
        _asst(_text("Đang chờ implementer sửa lỗi.")),
        *_killed("a1"),
        {"type": "result", "subtype": "success", "result": "r1"},
        {"type": "result", "subtype": "success", "result": "r2"},
    )
    assert background_left("claude", t) == ["a1"]


def test_a_task_the_agent_stopped_itself_mid_turn_is_not_reported():
    t = _jl(
        _asst(_tool("Bash", command="npm run dev", run_in_background=True)),
        _sys("task_started", task_id="b1", is_backgrounded=True),
        _asst(_tool("KillShell", shell_id="b1")),
        *_killed("b1"),
        _asst(_text("Đã xong, tất cả test đều qua.")),
        {"type": "result", "subtype": "success", "result": "Đã xong"},
    )
    assert background_left("claude", t) == []


def test_finished_background_work_is_not_reported():
    t = _jl(
        _asst(_tool("Bash", command="pytest", run_in_background=True)),
        _sys("task_started", task_id="b1", is_backgrounded=True),
        _sys("task_updated", task_id="b1", patch={"status": "completed"}),
        _sys("task_notification", task_id="b1", status="completed"),
        _asst(_text("Đã xong.")),
        {"type": "result", "subtype": "success", "result": "Đã xong."},
    )
    assert background_left("claude", t) == []
    assert background_left("codex", t) == []


# --- running against a fake claude -------------------------------------------------------


def test_send_resumes_the_same_session(run):
    out, work, env = run
    s = open_session("claude", "m", "medium", work, env, out / "agent")
    t1 = s.send("one")
    assert t1.failed is None and t1.message == "seen 1: one"
    assert t1.init_event and t1.init_event["subtype"] == "init"
    assert t1.usage.output_tokens == 5
    t2 = s.send("two")
    assert t2.message == "seen 2: two" and s.session_id == t1.session_id
    argv = _argv(env)
    assert "--resume" not in argv[0]["argv"]
    assert argv[1]["argv"][argv[1]["argv"].index("--resume") + 1] == t1.session_id
    assert (out / "agent" / "turn-01" / "transcript.jsonl").is_file()
    assert (out / "agent" / "turn-02" / "prompt.txt").read_text() == "two"


def test_turn_reports_the_background_work_left(run):
    out, work, env = run
    s = open_session("claude", "m", "medium", work, env, out / "agent")
    assert s.send("one").background == ()
    s.env = {**env, "FAKE_CLAUDE_MODE": "background"}
    t = s.send("two")
    assert t.failed is None and t.background == ("bg1",)


def test_reopen_by_id_continues_and_does_not_overwrite_logs(run):
    out, work, env = run
    s = open_session("claude", "m", "medium", work, env, out / "agent")
    sid = s.send("one").session_id
    s2 = open_session("claude", "m", "medium", work, env, out / "agent", session_id=sid)
    assert s2.send("two").message == "seen 2: two"
    assert (out / "agent" / "turn-02").is_dir()


def test_fork_copies_work_and_home_and_forks_frozen_session(run):
    out, work, env = run
    s = open_session("claude", "m", "medium", work, env, out / "agent")
    sid = s.send("one").session_id
    k10 = s.fork(out / "k10")
    s.send("main-two")  # the main branch goes on after the fork point
    (work / "a.txt").write_text("changed by main")
    t = k10.send("fork-two")
    assert t.message == "seen 2: fork-two"  # the main's later turn is not in the fork
    assert t.session_id != sid and k10.session_id == t.session_id
    assert (out / "k10" / "work" / "a.txt").read_text() == "a"
    assert (out / "k10" / "work" / ".git").is_dir()
    argv = _argv({"CLAUDE_CONFIG_DIR": out / "k10" / "config" / "home" / ".claude"})[-1]
    assert argv["cwd"] == str(out / "k10" / "work")
    assert "--fork-session" in argv["argv"]
    assert argv["argv"][argv["argv"].index("--resume") + 1] == sid
    assert k10.env["CLAUDE_CONFIG_DIR"] == str(out / "k10" / "config" / "home" / ".claude")
    assert k10.send("fork-three").message == "seen 3: fork-three"
    assert "--fork-session" not in _argv(k10.env)[-1]["argv"]


def test_fork_takes_parent_credentials_current_at_first_send(run):
    out, work, env = run
    s = open_session("claude", "m", "medium", work, env, out / "agent")
    s.send("one")
    k10 = s.fork(out / "k10")
    # a login file (agy, codex) the parent refreshed after the freeze reaches the fork
    k10.agent = "agy"
    parent = Path(env["HOME"]) / ".gemini" / "antigravity-cli" / "antigravity-oauth-token"
    parent.parent.mkdir(parents=True)
    parent.write_text('{"t": 2}')
    k10.cred_parent = parent
    mine = out / "k10" / "config" / "home" / ".gemini" / "antigravity-cli"
    mine.mkdir(parents=True)
    k10.agent = "claude"
    k10.cred_parent = None  # claude: nothing to copy, no error
    k10.send("two")
    assert not (mine / "antigravity-oauth-token").exists()


def test_quota_failure_is_reported_with_session_id(run):
    out, work, env = run
    s = open_session("claude", "m", "medium", work, {**env, "FAKE_CLAUDE_MODE": "quota"}, out)
    t = s.send("one")
    assert t.failed == "quota" and t.session_id


def test_timeout_is_reported(run):
    out, work, env = run
    s = open_session(
        "claude", "m", "medium", work, {**env, "FAKE_CLAUDE_MODE": "hang"}, out, timeout_s=1
    )
    assert s.send("one").failed == "timeout"


@pytest.mark.live
def test_live_claude_resume_and_fork(tmp_path):
    """Real claude-haiku-5-5: a resumed turn remembers, a fork made earlier does not see later turns."""
    from sdlc_harness.runner import scrub_env
    from sdlc_harness.workspace import ACCOUNTS_FILE, prepare_config, write_back_credentials

    common = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        check=True,
        capture_output=True,
        text=True,
        cwd=Path(__file__).parent,
    ).stdout.strip()
    candidates = [ACCOUNTS_FILE, Path(common).parent / "code/harness/accounts.local.toml"]
    accounts = next((c for c in candidates if c.is_file()), None)
    if accounts is None:
        pytest.skip("no accounts.local.toml")
    work = tmp_path / "work"
    work.mkdir()
    env = scrub_env("claude", dict(os.environ), prepare_config("claude", tmp_path, 1, accounts))
    s = open_session("claude", "claude-haiku-5-5", "low", work, env, tmp_path / "agent")
    assert s.send("Remember the word PELICAN. Reply only OK.").failed is None
    k10 = s.fork(tmp_path / "k10")
    assert s.send("Now remember ZEBRA instead. Reply only OK.").failed is None
    assert "ZEBRA" in s.send("Which word? One word.").message
    forked = k10.send("Which word did I ask you to remember? One word.").message
    assert "PELICAN" in forked and "ZEBRA" not in forked
    for run_dir in (tmp_path, tmp_path / "k10"):  # a refreshed token must reach the source
        write_back_credentials("claude", run_dir, 1, accounts)
    shutil.rmtree(tmp_path / "config", ignore_errors=True)


def test_fork_repoints_plugin_records_to_the_copied_home(run):
    out, work, env = run
    plugins = Path(env["CLAUDE_CONFIG_DIR"]) / "plugins"
    plugins.mkdir()
    (plugins / "installed_plugins.json").write_text(json.dumps({"p": env["HOME"] + "/.claude/x"}))
    s = open_session("claude", "m", "medium", work, env, out / "agent")
    s.send("one")
    s.fork(out / "k10")
    copied = out / "k10" / "config" / "home" / ".claude" / "plugins" / "installed_plugins.json"
    assert json.loads(copied.read_text()) == {
        "p": str(out / "k10" / "config" / "home") + "/.claude/x"
    }
    assert json.loads((plugins / "installed_plugins.json").read_text())["p"].startswith(env["HOME"])


def test_after_turn_runs_after_every_turn_even_a_failed_one(run):
    """agy refreshes its login file during a turn; the run saves it back after each turn."""
    out, work, env = run
    calls: list[int] = []
    s = open_session(
        "claude", "m", "medium", work, env, out / "agent", after_turn=lambda: calls.append(1)
    )
    s.send("one")
    s.send("two")
    assert calls == [1, 1]


def test_after_turn_errors_never_fail_the_turn(run):
    out, work, env = run

    def boom() -> None:
        raise OSError("disk full")

    s = open_session("claude", "m", "medium", work, env, out / "agent", after_turn=boom)
    assert s.send("one").failed is None


def test_b3_claude_turn_pins_every_model_to_the_cohort_model(tmp_path):
    """Superpowers tells the agent to review with the most capable model (Fable in pilot 5): a
    stronger helper only in the spec arm would confound the comparison (2026-11-27)."""
    import json as _json

    from sdlc_harness.b3.session import turn_command

    cmd = turn_command("claude", "claude-haiku-5-5", "medium", tmp_path / "p", None, None)
    settings = _json.loads(cmd[cmd.index("--settings") + 1])
    assert settings["availableModels"] == ["claude-haiku-5-5"]
    assert settings["model"] == "claude-haiku-5-5"
    assert settings["autoMemoryEnabled"] is False


def test_headless_claude_waits_for_its_background_work_up_to_the_ceiling():
    from sdlc_harness.b3.homes import BG_WAIT_CEILING_MS, background_wait_env
    from sdlc_harness.b3.session import AGENT_TURN_TIMEOUT_S

    env = background_wait_env("claude")
    assert env == {"CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": str(BG_WAIT_CEILING_MS)}
    assert 600_000 < BG_WAIT_CEILING_MS < AGENT_TURN_TIMEOUT_S * 1000
    assert background_wait_env("agy") == {} and background_wait_env("codex") == {}


def test_subagent_pin_env_forces_the_cohort_model():
    from sdlc_harness.b3.homes import subagent_pin_env

    assert subagent_pin_env("claude", "claude-sonnet-5-5") == {
        "CLAUDE_CODE_SUBAGENT_MODEL": "claude-sonnet-5-5",
        "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1",
    }
    assert subagent_pin_env("agy", "gemini-4-hydrogen") == {}


def test_fork_copies_the_work_tree_with_cp(run, monkeypatch):
    import shutil

    from sdlc_harness.b3 import session

    out, work, env = run
    (work / "link").symlink_to("a.txt")
    real = shutil.copytree

    def copytree(src, *a, **k):
        assert src != work, "the work tree is copied with cp -a"
        return real(src, *a, **k)

    monkeypatch.setattr(session.shutil, "copytree", copytree)
    s = open_session("claude", "m", "medium", work, env, out / "agent")
    s.send("one")
    k10 = s.fork(out / "k10")
    assert (out / "k10" / "work" / "a.txt").read_text() == "a"
    assert (out / "k10" / "work" / "link").is_symlink()
    assert k10.send("fork-two").message == "seen 2: fork-two"


def test_turn_meta_records_the_account_and_forks_keep_it(run):
    out, work, env = run
    s = open_session("claude", "m", "medium", work, env, out / "agent", account=2)
    s.send("one")
    meta = json.loads((out / "agent" / "turn-01" / "meta.json").read_text())
    assert meta["account"] == 2
    f = s.fork(out / "fork")
    f.send("two")
    assert (
        json.loads((out / "fork" / "agent" / "turn-01" / "meta.json").read_text())["account"] == 2
    )
