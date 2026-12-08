from sdlc_harness.b3.opus import opus_command


def test_judge_sessions_avoid_the_flag_pair_opus_safeguards_reject():
    """--tools '' with --safe-mode or an inline --settings made Opus 5.5 refuse every checker
    prompt (`reasoning_extraction`, 2026-11-27); a judge runs in a fresh config dir anyway."""
    for tools in (False, True):
        cmd = opus_command(tools)
        assert "--safe-mode" not in cmd and "--settings" not in cmd
        assert cmd[cmd.index("--tools") + 1] == ("" if not tools else cmd[cmd.index("--tools") + 1])
        assert "--setting-sources" in cmd and "--strict-mcp-config" in cmd


def test_judge_sessions_share_the_machines_playwright_browsers(tmp_path, monkeypatch):
    """Testers ran `playwright install` into their fresh HOME every session (53 of 55 in
    calibration): they must find the shared browsers instead."""
    from sdlc_harness.b3 import opus

    seen = {}
    m = opus.OpusModel(home_env=lambda scratch: {"HOME": str(scratch / "home")})
    monkeypatch.setattr(m, "_run", lambda prompt, tools, cwd, log, env: seen.update(env) or "ok")
    m("p", tools=True, cwd=tmp_path, log=tmp_path / "l.jsonl")
    assert seen["PLAYWRIGHT_BROWSERS_PATH"] == str(opus.PLAYWRIGHT_BROWSERS)
