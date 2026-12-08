"""Judge sessions (OpusModel, the simulated user) fall back to the next claude account."""

import json
import logging
from pathlib import Path

import pytest

from sdlc_harness import claude_accounts, workspace
from sdlc_harness.b3 import opus, simuser
from sdlc_harness.b3.opus import ModelAuthError, ModelQuotaError, OpusModel


@pytest.fixture(autouse=True)
def _no_uv(monkeypatch):
    monkeypatch.setattr(workspace, "host_uv_dirs", dict)


def _fake_run(outcomes: dict[str, Exception | str], seen: list[str]):
    """OpusModel._run stand-in: the outcome depends on the token in the session's env."""

    def run(prompt, tools, cwd, log, env):
        tok = env["CLAUDE_CODE_OAUTH_TOKEN"]
        seen.append(tok)
        out = outcomes[tok]
        if isinstance(out, Exception):
            raise out
        return out

    return run


def test_judge_quota_on_teams_retries_on_max_at_once(two_tokens, tmp_path, monkeypatch):
    seen: list[str] = []
    m = OpusModel()
    monkeypatch.setattr(
        m, "_run", _fake_run({two_tokens[1]: ModelQuotaError("q"), two_tokens[2]: "ok"}, seen)
    )
    log = tmp_path / "logs" / "check.jsonl"
    assert m("p", tools=False, cwd=tmp_path, log=log) == "ok"
    assert seen == [two_tokens[1], two_tokens[2]]
    meta = json.loads(log.with_suffix(".meta.json").read_text())
    assert meta["account"] == 2 and meta["model"] == opus.OPUS_MODEL
    assert meta["attempts"] == [{"account": 1, "error": "quota"}, {"account": 2, "error": None}]
    assert two_tokens[1] not in log.with_suffix(".meta.json").read_text()
    # the cooldown is process-wide: the next session goes straight to Max
    seen.clear()
    assert m("p", tools=False, cwd=tmp_path, log=log) == "ok"
    assert seen == [two_tokens[2]]
    assert claude_accounts.POOL.usage() == {2: 2}


def test_judge_raises_quota_only_when_every_account_is_out(two_tokens, tmp_path, monkeypatch):
    seen: list[str] = []
    m = OpusModel()
    q = {two_tokens[1]: ModelQuotaError("q1"), two_tokens[2]: ModelQuotaError("q2")}
    monkeypatch.setattr(m, "_run", _fake_run(q, seen))
    with pytest.raises(ModelQuotaError):
        m("p", tools=False, cwd=tmp_path, log=tmp_path / "a.jsonl")
    assert len(seen) == 2
    with pytest.raises(ModelQuotaError):  # both cooling down: nothing started
        m("p", tools=False, cwd=tmp_path, log=tmp_path / "b.jsonl")
    assert len(seen) == 2


def test_judge_auth_error_falls_back_and_logs_the_index(two_tokens, tmp_path, monkeypatch, caplog):
    seen: list[str] = []
    m = OpusModel()
    monkeypatch.setattr(
        m, "_run", _fake_run({two_tokens[1]: ModelAuthError("401"), two_tokens[2]: "ok"}, seen)
    )
    with caplog.at_level(logging.WARNING):
        assert m("p", tools=False, cwd=tmp_path, log=tmp_path / "a.jsonl") == "ok"
    assert "account 1" in caplog.text and "auth" in caplog.text
    assert two_tokens[1] not in caplog.text


def test_judge_with_only_the_max_file_behaves_as_before(two_tokens, tmp_path, monkeypatch):
    workspace.claude_token_files()[1].unlink()
    seen: list[str] = []
    m = OpusModel()
    monkeypatch.setattr(m, "_run", _fake_run({two_tokens[2]: "ok"}, seen))
    assert m("p", tools=False, cwd=tmp_path, log=tmp_path / "a.jsonl") == "ok"
    assert seen == [two_tokens[2]]


def test_judge_with_a_custom_home_runs_once(tmp_path, monkeypatch):
    m = OpusModel(home_env=lambda scratch: {"HOME": str(scratch)})
    monkeypatch.setattr(m, "_run", lambda *a: (_ for _ in ()).throw(ModelQuotaError("q")))
    with pytest.raises(ModelQuotaError):
        m("p", tools=False, cwd=tmp_path, log=tmp_path / "a.jsonl")


def _fake_invoke(outcomes: dict[str, str], seen: list[str]):
    """runner._invoke stand-in for the simulated user: a quota message or a result per token."""

    def invoke(cmd, cwd, log: Path, env, timeout_s):
        tok = env["CLAUDE_CODE_OAUTH_TOKEN"]
        seen.append(tok)
        out = outcomes[tok]
        if out == "quota":
            (log / "transcript.jsonl").write_text("")
            (log / "stderr.log").write_text("Claude usage limit reached")
            return 1, False, 0.1
        (log / "transcript.jsonl").write_text(json.dumps({"type": "result", "result": out}))
        (log / "stderr.log").write_text("")
        return 0, False, 0.1

    return invoke


def test_simulated_user_falls_back_to_the_next_account(two_tokens, tmp_path, monkeypatch):
    seen: list[str] = []
    monkeypatch.setattr(
        simuser, "_invoke", _fake_invoke({two_tokens[1]: "quota", two_tokens[2]: "hi"}, seen)
    )
    run = simuser.pooled_opus_runner(tmp_path / "simuser")
    log = tmp_path / "simlog"
    log.mkdir()
    assert run("prompt", cwd=tmp_path, log=log) == "hi"
    assert seen == [two_tokens[1], two_tokens[2]]
    meta = json.loads((log / "meta.json").read_text())
    assert meta["account"] == 2
    assert meta["attempts"] == [{"account": 1, "error": "quota"}, {"account": 2, "error": None}]


def test_simulated_user_quota_only_when_every_account_is_out(two_tokens, tmp_path, monkeypatch):
    seen: list[str] = []
    monkeypatch.setattr(
        simuser, "_invoke", _fake_invoke({two_tokens[1]: "quota", two_tokens[2]: "quota"}, seen)
    )
    run = simuser.pooled_opus_runner(tmp_path / "simuser")
    log = tmp_path / "simlog"
    log.mkdir()
    with pytest.raises(simuser.SimUserError) as e:
        run("prompt", cwd=tmp_path, log=log)
    assert e.value.kind == "quota" and len(seen) == 2
    with pytest.raises(simuser.SimUserError) as e:
        run("prompt", cwd=tmp_path, log=log)
    assert e.value.kind == "quota" and len(seen) == 2
