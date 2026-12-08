import json
from pathlib import Path

import pytest

from sdlc_harness.b3.appstack import Stack
from sdlc_harness.b3.opus import (
    OPUS_EFFORT,
    OPUS_MODEL,
    ModelError,
    OpusModel,
    final_message,
    opus_command,
    strip_verdicts,
)
from sdlc_harness.b3.taskdef import Item
from sdlc_harness.b3.tester import (
    MAX_SCRIPT_VERSIONS,
    app_down_evidence,
    collect_evidence,
    evidence_prompt,
    observe_smoke,
)


class FakeModel:
    """Records every call; `act(prompt, cwd)` plays the session and returns its final answer."""

    def __init__(self, act):
        self.act = act
        self.calls: list[dict] = []

    def __call__(self, prompt: str, *, tools: bool, cwd: Path, log: Path) -> str:
        self.calls.append({"prompt": prompt, "tools": tools, "cwd": cwd, "log": log})
        return self.act(prompt, cwd)


def _item(id_: str = "i1", **kw) -> Item:
    fields = {
        "id": id_,
        "action": "Mở trang tài khoản và đổi tên hiển thị",
        "expect": "Tên mới hiện ở đầu trang",
        "kind": "text_present",
        "value": "Tên mới",
        "label": "intent",
        "visibility": "heldout",
        "surface": "ui",
    }
    fields.update(kw)
    return Item(**fields)


def _stack(tmp_path: Path) -> Stack:
    return Stack("b3-x", 1001, 1002, 1003, "http://127.0.0.1:1003", tmp_path / "stack-logs")


def _write_versions(out: Path, item_id: str, n: int) -> None:
    d = out / item_id
    d.mkdir(parents=True, exist_ok=True)
    for v in range(1, n + 1):
        (d / f"script_v{v}.py").write_text(f"print('try {v}')\nselector = 'button#{v}'\n")
    (d / "observations.txt").write_text("Trang hiện tiêu đề 'Tài khoản'.\n")
    (d / "page_v1.txt").write_text("Tài khoản\nTên mới\n")
    (d / "shot_v1.png").write_bytes(b"\x89PNG")


def _answer(items: list[dict], guess: str = "unsure") -> str:
    return "Done.\n```json\n" + json.dumps({"items": items, "arm_guess": guess}) + "\n```"


def test_evidence_counts_revisions_and_keeps_diffs(tmp_path):
    out = tmp_path / "t"

    def act(prompt, cwd):
        _write_versions(cwd, "i1", 2)
        return _answer(
            [{"id": "i1", "status": "done", "revision_reasons": ["wrong button selector"]}],
            "vibe",
        )

    model = FakeModel(act)
    [ev] = collect_evidence(_stack(tmp_path), tmp_path / "repo", (_item(),), out, model=model)

    assert model.calls[0]["tools"] is True
    assert model.calls[0]["cwd"] == out
    assert ev.status == "ok"
    assert ev.revisions == 2
    assert ev.script == out / "i1" / "script_v2.py"
    assert len(ev.diffs) == 1
    assert "wrong button selector" in ev.diffs[0]
    assert "-selector = 'button#1'" in ev.diffs[0] and "+selector = 'button#2'" in ev.diffs[0]
    assert ev.arm_guess == "vibe"
    names = {p.name for p in ev.artifacts}
    assert names == {"observations.txt", "page_v1.txt", "shot_v1.png"}
    # the revision diffs are saved for audit, but never as evidence
    saved = (out / "i1" / "revisions.txt").read_text()
    assert "wrong button selector" in saved and "+selector = 'button#2'" in saved
    assert model.calls[0]["log"].parent != out and out not in model.calls[0]["log"].parents


def test_tester_prompt_confines_the_tester(tmp_path):
    prompt = evidence_prompt(_stack(tmp_path), tmp_path / "repo", (_item(),), tmp_path / "t")
    assert f"Read only {tmp_path / 'repo'}" in prompt
    assert f"write only {tmp_path / 't'}" in prompt
    assert "do not inspect other directories" in prompt


def test_fifth_script_version_is_capped(tmp_path):
    out = tmp_path / "t"

    def act(prompt, cwd):
        _write_versions(cwd, "i1", MAX_SCRIPT_VERSIONS + 1)
        _write_versions(cwd, "i2", MAX_SCRIPT_VERSIONS)
        return _answer([{"id": "i1", "status": "done"}, {"id": "i2", "status": "done"}], "spec")

    evs = collect_evidence(
        _stack(tmp_path), tmp_path / "repo", (_item("i1"), _item("i2")), out, model=FakeModel(act)
    )

    assert MAX_SCRIPT_VERSIONS == 4  # v1 + at most 3 edits (spec 3.6)
    assert evs[0].revisions == 5 and evs[0].status == "could_not_operate"
    assert evs[1].revisions == 4 and evs[1].status == "ok"


def test_tester_giving_up_does_not_decide(tmp_path):
    out = tmp_path / "t"

    def act(prompt, cwd):
        _write_versions(cwd, "i2", 1)
        return _answer([{"id": "i2", "status": "could_not_operate"}])

    evs = collect_evidence(
        _stack(tmp_path),
        tmp_path / "repo",
        (_item("i1"), _item("i2")),
        out,
        model=FakeModel(act),
    )
    # no script at all -> could_not_operate; a script exists -> the checker decides
    assert [e.status for e in evs] == ["could_not_operate", "ok"]
    assert evs[0].revisions == 0


def test_tester_crash_keeps_scripts_but_no_guess(tmp_path):
    out = tmp_path / "t"

    def act(prompt, cwd):
        _write_versions(cwd, "i1", 1)
        raise ModelError("exited 1")

    [ev] = collect_evidence(
        _stack(tmp_path), tmp_path / "repo", (_item(),), out, model=FakeModel(act)
    )
    assert ev.status == "ok" and ev.arm_guess is None


def test_invalid_arm_guess_becomes_unsure(tmp_path):
    def act(prompt, cwd):
        _write_versions(cwd, "i1", 1)
        return _answer([{"id": "i1", "status": "done"}], "definitely spec")

    [ev] = collect_evidence(
        _stack(tmp_path), tmp_path / "repo", (_item(),), tmp_path / "t", model=FakeModel(act)
    )
    assert ev.arm_guess == "unsure"


def test_tester_prompt_has_items_urls_and_e2e_helpers(tmp_path):
    item = _item(surface="api", kind="denied", value="403")
    prompt = evidence_prompt(_stack(tmp_path), tmp_path / "repo", (item,), tmp_path / "t")
    assert "http://127.0.0.1:1003" in prompt
    assert str(tmp_path / "repo") in prompt
    for text in (item.id, item.action, item.expect, item.kind, item.value, "api"):
        assert text in prompt
    assert "/api/v1/__e2e/outbox/code" in prompt
    assert "script_v" in prompt and "arm_guess" in prompt
    assert "intent" not in prompt and "heldout" not in prompt  # label/visibility stay hidden


def test_smoke_returns_observations_without_verdicts(tmp_path):
    answer = (
        "Mở trang /tai-khoan: thấy ô 'Tên hiển thị'.\n"
        "Kết luận: ĐẠT\n"
        "Bấm Lưu: thông báo 'Đã lưu' hiện ra, tải lại trang vẫn thấy tên mới.\n"
        "Verdict: PASS\n"
        "Trang báo lỗi 'failed to load avatar'.\n"
        "Ô mật khẩu hiện: 'Mật khẩu không đạt yêu cầu'.\n"
    )
    model = FakeModel(lambda prompt, cwd: answer)
    text = observe_smoke(
        _stack(tmp_path), tmp_path / "repo", "1. Đổi tên hiển thị", tmp_path / "s", model=model
    )

    assert model.calls[0]["tools"] is True
    assert "1. Đổi tên hiển thị" in model.calls[0]["prompt"]
    assert "arm_guess" not in model.calls[0]["prompt"]
    assert "thấy ô 'Tên hiển thị'" in text
    assert "tải lại trang vẫn thấy tên mới" in text
    assert "failed to load avatar" in text  # app text is an observation
    assert "Mật khẩu không đạt yêu cầu" in text
    assert "ĐẠT" not in text and "PASS" not in text and "Kết luận" not in text


def test_strip_verdicts_keeps_plain_observations():
    text = "a\nFAIL\nb không đạt yêu cầu\n  kết luận: ổn\n  **TRƯỢT.**\nTrang hiện: LOGIN FAILED\nc"
    assert strip_verdicts(text) == "a\nb không đạt yêu cầu\nTrang hiện: LOGIN FAILED\nc"


def test_app_down_evidence_carries_log_tail(tmp_path):
    evs = app_down_evidence((_item("i1"), _item("i2")), tmp_path / "t", "npm ERR! build failed")
    assert [e.status for e in evs] == ["app_down", "app_down"]
    for e in evs:
        assert e.revisions == 0 and e.arm_guess is None
        [log] = e.artifacts
        assert "npm ERR! build failed" in log.read_text()


def test_opus_command_tools_and_model():
    with_tools = opus_command(tools=True)
    without = opus_command(tools=False)
    assert with_tools[:2] == ["claude", "-p"]
    assert OPUS_MODEL == "claude-opus-5-5" and OPUS_EFFORT == "medium"
    assert with_tools[with_tools.index("--model") + 1] == OPUS_MODEL
    assert with_tools[with_tools.index("--effort") + 1] == OPUS_EFFORT
    assert "Bash" in with_tools[with_tools.index("--tools") + 1]
    assert without[without.index("--tools") + 1] == ""


def test_opus_model_returns_final_message(tmp_path):
    fake_cli = tmp_path / "fake_claude.py"
    probe = tmp_path / "home_probe"
    fake_cli.write_text(
        "import json, sys\n"
        "prompt = sys.stdin.read()\n"
        "print(json.dumps({'type': 'system', 'model': 'claude-opus-5-5'}))\n"
        "import os\n"
        "print(json.dumps({'type': 'result', 'result': 'echo:' + prompt}))\n"
        f"open({str(probe)!r}, 'w').write(os.environ['HOME'])\n"
    )
    homes: list[Path] = []

    def home_env(scratch: Path) -> dict[str, str]:
        homes.append(scratch)
        return {"HOME": str(scratch / "home"), "CLAUDE_CONFIG_DIR": str(scratch / "home/.claude")}

    model = OpusModel(prefix=("python3", str(fake_cli)), home_env=home_env)
    text = model("hello", tools=False, cwd=tmp_path, log=tmp_path / "logs" / "s.jsonl")
    assert text == "echo:hello"
    assert (tmp_path / "logs" / "s.prompt.txt").read_text() == "hello"
    assert final_message((tmp_path / "logs" / "s.jsonl").read_text()) == "echo:hello"
    # every session gets a fresh HOME, removed afterwards
    [scratch] = homes
    assert probe.read_text() == str(scratch / "home")
    assert not scratch.exists()


def test_opus_model_raises_on_nonzero_exit(tmp_path):
    fake_cli = tmp_path / "fake_claude.py"
    fake_cli.write_text("import sys\nsys.stderr.write('boom')\nsys.exit(3)\n")
    model = OpusModel(prefix=("python3", str(fake_cli)), home_env=lambda d: {"HOME": str(d)})
    with pytest.raises(ModelError):
        model("hi", tools=True, cwd=tmp_path, log=tmp_path / "s.jsonl")


def test_model_fn_can_run_another_claude_model():
    from sdlc_harness.b3.opus import OpusModel, opus_command

    assert "claude-sonnet-5-5" in opus_command(True, model="claude-sonnet-5-5")
    assert OpusModel(model="claude-sonnet-5-5").model == "claude-sonnet-5-5"
    assert "claude-opus-5-5" in opus_command(False)


def test_items_are_split_across_parallel_tester_sessions(tmp_path):
    import re
    import threading
    import time

    items = tuple(_item(f"i{n}") for n in range(1, 8))
    running, peak, lock = [0], [0], threading.Lock()

    def act(prompt, cwd):
        with lock:
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        ids = sorted(set(re.findall(r"### (i\d+)\n", prompt)))
        for i in ids:
            _write_versions(cwd, i, 1)
        time.sleep(0.2)
        with lock:
            running[0] -= 1
        return _answer([{"id": i, "status": "done"} for i in ids], "spec")

    model = FakeModel(act)
    evs = collect_evidence(
        _stack(tmp_path), tmp_path / "repo", items, tmp_path / "t", model=model, sessions=3
    )
    assert len(model.calls) == 3 and peak[0] == 3
    seen = [sorted(set(re.findall(r"### (i\d+)\n", c["prompt"]))) for c in model.calls]
    assert sorted(i for s in seen for i in s) == sorted(i.id for i in items)
    assert [e.item_id for e in evs] == [i.id for i in items]
    assert all(e.status == "ok" and e.arm_guess == "spec" for e in evs)
    assert len({c["log"] for c in model.calls}) == 3


def test_smoke_tooling_failure_is_retried_then_raised(tmp_path):
    import pytest

    from sdlc_harness.b3.appstack import Stack
    from sdlc_harness.b3.tester import SmokeToolingError, observe_smoke

    calls = []

    def model(prompt, tools, cwd, log):
        calls.append(1)
        return "Bước 1: không mở được.\nTOOLING_FAILED: playwright driver crashed"

    stack = Stack("b3-x", 1, 2, 3, "http://127.0.0.1:3", tmp_path)
    with pytest.raises(SmokeToolingError):
        observe_smoke(stack, tmp_path, "1. mở app", tmp_path / "s", model=model)
    assert len(calls) == 2
