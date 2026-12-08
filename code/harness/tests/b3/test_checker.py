import json
import subprocess
from pathlib import Path

import pytest

from sdlc_harness.b3.appstack import Stack, StackStartError
from sdlc_harness.b3.blind import blind_copy
from sdlc_harness.b3.checker import (
    CheckerError,
    added_code_lines,
    check,
    checker_prompt,
    grade_run,
    read_judge,
)
from sdlc_harness.b3.opus import ModelError, ModelQuotaError
from sdlc_harness.b3.taskdef import Item
from sdlc_harness.b3.tester import Evidence

SOURCE_SENTINEL = "SECRET_SOURCE_LINE_7c1e"
SCRIPT_SENTINEL = "SCRIPT_BODY_LINE_9ab2"


class FakeModel:
    def __init__(self, act):
        self.act = act
        self.calls: list[dict] = []

    def __call__(self, prompt: str, *, tools: bool, cwd: Path, log: Path) -> str:
        self.calls.append({"prompt": prompt, "tools": tools, "cwd": cwd, "log": log})
        return self.act(prompt, cwd)


def _item(id_: str = "i1", **kw) -> Item:
    fields = {
        "id": id_,
        "action": "Đăng nhập rồi mở trang Bảo mật và bật xác thực hai bước",
        "expect": "Trang báo đã bật xác thực hai bước",
        "kind": "text_present",
        "value": "Đã bật xác thực hai bước",
        "label": "intent",
        "visibility": "heldout",
        "surface": "ui",
    }
    fields.update(kw)
    return Item(**fields)


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True
    ).stdout


def _repo(root: Path, files: dict[str, str]) -> Path:
    root.mkdir(parents=True)
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "-c", "user.name=a", "-c", "user.email=a@x", "commit", "-q", "-m", "c")
    return root


def _evidence(tmp_path: Path, status: str = "ok") -> Evidence:
    d = tmp_path / "t" / "i1"
    d.mkdir(parents=True)
    script = d / "script_v1.py"
    script.write_text(f"# {SCRIPT_SENTINEL}\nfrom playwright.sync_api import sync_playwright\n")
    (d / "page_v1.txt").write_text("Bảo mật\nĐã bật xác thực hai bước\n")
    (d / "observations.txt").write_text("Sau khi bấm Bật, trang hiện dòng chữ mới.\n")
    (d / "copied_source.py").write_text(f"{SOURCE_SENTINEL}\n")
    (d / "shot_v1.png").write_bytes(b"\x89PNG")
    return Evidence(
        item_id="i1",
        script=script,
        revisions=1,
        diffs=[],
        artifacts=sorted(p for p in d.iterdir() if not p.name.startswith("script_v")),
        status=status,  # type: ignore[arg-type]
        arm_guess="unsure",
    )


def _verdict(v: str) -> str:
    return "Reasoning first...\n" + json.dumps({"reasoning": "the page shows it", "verdict": v})


def test_checker_prompt_has_no_code(tmp_path):
    repo = _repo(tmp_path / "repo", {"backend/security.py": f"{SOURCE_SENTINEL}\n"})
    item = _item()
    ev = _evidence(tmp_path)
    model = FakeModel(lambda p, cwd: _verdict("pass"))

    assert check(item, ev, model=model, log=tmp_path / "logs" / "c.jsonl") == "pass"

    [call] = model.calls
    prompt = call["prompt"]
    assert call["tools"] is False
    assert not str(call["cwd"]).startswith(str(repo))
    assert SOURCE_SENTINEL not in prompt
    assert SCRIPT_SENTINEL not in prompt
    assert "from playwright" not in prompt
    assert "Đã bật xác thực hai bước" in prompt  # text evidence is shown
    assert "shot_v1.png" in prompt  # binary evidence by path only
    for field in (item.kind, item.value, item.expect, item.action):
        assert field in prompt
    assert "heldout" not in prompt and "intent" not in prompt and item.id not in prompt
    assert prompt == checker_prompt(item, ev)


def test_checker_redacts_code_lines_from_any_evidence_file(tmp_path):
    code = "    return toggle_two_factor(user_id=user.id, enabled=True)"
    ui_text = "Đã bật xác thực hai bước cho tài khoản của bạn"
    base = _repo(tmp_path / "base", {"backend/app.py": "app\n"})
    work = tmp_path / "work"
    _git(tmp_path, "clone", "-q", str(base), str(work))
    (work / "backend/two_factor.py").write_text(f"def enable(user):\n{code}\n")
    (work / "frontend/Page.tsx").parent.mkdir(parents=True)
    (work / "frontend/Page.tsx").write_text(f"<p>\n  {ui_text}\n</p>\n")
    blinded = blind_copy(work, base, tmp_path / "blinded")
    added = added_code_lines(base, blinded)

    ev = _evidence(tmp_path)
    (ev.artifacts[0].parent / "notes_v1.txt").write_text(f"saw:\n{code}\n{ui_text}\nshort = 1\n")
    ev.artifacts.append(ev.artifacts[0].parent / "notes_v1.txt")
    prompt = checker_prompt(_item(), ev, added)

    assert "toggle_two_factor" not in prompt
    assert "[line redacted: matches source code]" in prompt
    assert ui_text in prompt  # plain UI text is evidence, not code
    assert "short = 1" in prompt  # under 30 chars


def test_app_down_gives_fail_not_could_not_operate(tmp_path):
    model = FakeModel(lambda p, cwd: pytest.fail("checker must not run for app_down"))
    ev = _evidence(tmp_path, status="app_down")
    assert check(_item(), ev, model=model) == "fail"


def test_could_not_operate_evidence_skips_checker(tmp_path):
    model = FakeModel(lambda p, cwd: pytest.fail("checker must not run"))
    ev = _evidence(tmp_path, status="could_not_operate")
    assert check(_item(), ev, model=model) == "could_not_operate"


def test_checker_retries_bad_json_then_errors(tmp_path):
    answers = iter(["no json here", _verdict("fail")])
    model = FakeModel(lambda p, cwd: next(answers))
    assert check(_item(), _evidence(tmp_path), model=model) == "fail"
    assert len(model.calls) == 2

    model = FakeModel(lambda p, cwd: '{"verdict": "maybe"}')
    with pytest.raises(CheckerError):
        check(_item(), _evidence(tmp_path / "again"), model=model)


def test_checker_model_error_counts_as_an_attempt(tmp_path):
    calls = iter([ModelError("exited 1"), _verdict("pass")])

    def act(p, cwd):
        nxt = next(calls)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt

    assert check(_item(), _evidence(tmp_path), model=FakeModel(act)) == "pass"

    def quota(p, cwd):
        raise ModelQuotaError("limit")

    with pytest.raises(ModelQuotaError):  # quota is the caller's business, not an attempt
        check(_item(), _evidence(tmp_path / "q"), model=FakeModel(quota))


def test_check_without_log_writes_nothing_to_shared_tmp(tmp_path, monkeypatch):
    import tempfile

    shared = tmp_path / "shared-tmp"
    shared.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(shared))
    model = FakeModel(lambda p, cwd: _verdict("pass"))
    assert check(_item(), _evidence(tmp_path), model=model) == "pass"
    assert list(shared.iterdir()) == []


# ---- grade_run ----------------------------------------------------------------------------


@pytest.fixture
def base_and_work(tmp_path):
    base = _repo(tmp_path / "base", {"backend/app.py": "app\n", "README.md": "# r\n"})
    work = tmp_path / "work"
    _git(tmp_path, "clone", "-q", str(base), str(work))
    (work / "backend/feature.py").write_text("feature\n")
    (work / "backend/tests").mkdir(parents=True)
    (work / "backend/tests/test_feature.py").write_text("def test_feature():\n    pass\n")
    (work / "docs/superpowers").mkdir(parents=True)
    (work / "docs/superpowers/spec.md").write_text("spec\n")
    return base, work


class FakeStack:
    def __init__(self, fail_with: str | None = None):
        self.fail_with = fail_with
        self.started: list[tuple[Path, str, Path]] = []
        self.stopped = 0

    def start(self, work, run_id, log_dir, timeout_s=600, *, base):
        self.started.append((work, run_id, log_dir))
        if self.fail_with:
            raise StackStartError("backend health never answered", self.fail_with)
        return Stack("b3-" + run_id, 1, 2, 3, "http://127.0.0.1:3", log_dir)

    def stop(self, stack):
        self.stopped += 1


def _tester_and_checker(plan: dict[str, list[str]], checker: dict[str, list]):
    """plan[item] = tester outcome per session: "ok" (script, done), "gaveup" (script, tester
    says could_not_operate), "none" (no script). checker[item] = verdicts or exceptions."""
    sessions: list[Path] = []

    def act(prompt, cwd):
        if '"verdict"' in prompt:  # the checker prompt asks for a verdict JSON
            for item_id, verdicts in checker.items():
                if f"value: {item_id}-value" in prompt:
                    v = verdicts.pop(0) if len(verdicts) > 1 else verdicts[0]
                    if isinstance(v, Exception):
                        raise v
                    return _verdict(v)
            raise AssertionError("unknown item in checker prompt")
        # One grading round per working dir (the first round may run several sessions side by
        # side in the same dir); n picks the round's planned outcome.
        if cwd not in sessions:
            sessions.append(cwd)
        n = sessions.index(cwd)
        items = []
        for item_id, outcomes in plan.items():
            if f"### {item_id}\n" not in prompt:
                continue
            outcome = outcomes[n] if n < len(outcomes) else outcomes[-1]
            if outcome == "none":
                continue
            d = cwd / item_id
            d.mkdir(parents=True, exist_ok=True)
            (d / "script_v1.py").write_text("print(1)\n")
            (d / "page_v1.txt").write_text(f"page for {item_id}\n")
            status = "done" if outcome == "ok" else "could_not_operate"
            items.append({"id": item_id, "status": status})
        return json.dumps({"items": items, "arm_guess": "spec"})

    return act, sessions


def _items(*ids: str) -> tuple[Item, ...]:
    return tuple(_item(i, value=f"{i}-value") for i in ids)


def test_could_not_operate_retried_once_then_flagged_fail(tmp_path, base_and_work):
    base, work = base_and_work
    act, sessions = _tester_and_checker(
        plan={
            "a": ["ok"],
            "b": ["none", "none"],
            "c": ["none", "ok"],
            "d": ["ok", "ok"],
            "e": ["gaveup"],
            "f": ["ok", "ok"],
        },
        checker={
            "a": ["pass"],
            "c": ["pass"],
            "d": ["could_not_operate", "fail"],
            "e": ["fail"],
            "f": [ModelError("checker crashed")],
        },
    )
    model = FakeModel(act)
    stack = FakeStack()
    out = tmp_path / "g"

    res = grade_run(
        work,
        base,
        _items("a", "b", "c", "d", "e", "f"),
        out,
        records=tmp_path / "records",
        run_id="r1",
        model=model,
        start=stack.start,
        stop=stack.stop,
    )

    assert len(sessions) == 2  # one tester session, then one fresh retry session
    assert sessions[0] != sessions[1]
    retry_prompt = next(c["prompt"] for c in model.calls if c["cwd"] == sessions[1])
    for item_id, retried in {"a": 0, "b": 1, "c": 1, "d": 1, "e": 0, "f": 1}.items():
        assert (f"### {item_id}\n" in retry_prompt) == bool(retried), item_id
    items = res["items"]
    assert items["a"] == items["a"] | {"verdict": "pass", "flag": None, "retried": False}
    assert items["b"]["verdict"] == "fail" and items["b"]["flag"] == "could_not_operate"
    assert items["b"]["retried"] is True
    assert items["c"]["verdict"] == "pass" and items["c"]["flag"] is None
    assert items["d"]["verdict"] == "fail" and items["d"]["flag"] is None
    # the tester's own "could not operate" is not a verdict: the checker decided
    assert items["e"]["verdict"] == "fail" and items["e"]["flag"] is None
    assert items["f"]["verdict"] == "fail" and items["f"]["flag"] == "checker_error"
    assert res["app_down"] is False and res["arm_guess"] == "spec"
    assert res["n_pass"] == 2 and res["all_pass"] is False
    assert res["flags"] == []
    # the stack is restarted (fresh DB) before the retry, and always stopped
    assert len(stack.started) == 2 and stack.stopped == 2
    blinded = stack.started[0][0]
    assert not (blinded / "docs/superpowers").exists() and (blinded / "backend/feature.py").exists()
    # checker transcripts live outside every tester directory
    for call in model.calls:
        if call["tools"] is False:
            assert not any(s in call["log"].parents for s in sessions)
    records = tmp_path / "records"
    assert (records / "blind-dropped.txt").read_text().splitlines() == ["docs/superpowers/spec.md"]
    # nothing the tester can reach holds grader records
    reachable = {p.name for p in out.rglob("*")}
    assert "blind-dropped.txt" not in reachable
    assert not any(n.startswith(("_checker", "_tester")) for n in reachable)
    assert not [p for p in out.rglob("*.jsonl") if p.is_file()]
    for call in model.calls:  # every transcript (tester and checker) goes to records
        assert records in call["log"].parents
    logs = {c["log"].parent.name for c in model.calls}
    assert {"_checker_logs", "_tester_logs", "_tester-retry_logs"} <= logs


def test_revision_diffs_are_in_the_row(tmp_path, base_and_work):
    base, work = base_and_work

    def act(prompt, cwd):
        if '"verdict"' in prompt:
            return _verdict("pass")
        d = cwd / "a"
        d.mkdir(parents=True)
        (d / "script_v1.py").write_text("x = 1\n")
        (d / "script_v2.py").write_text("x = 2\n")
        (d / "page_v2.txt").write_text("page\n")
        return json.dumps({"items": [{"id": "a", "status": "done", "revision_reasons": ["typo"]}]})

    stack = FakeStack()
    res = grade_run(
        work,
        base,
        _items("a"),
        tmp_path / "g",
        records=tmp_path / "records",
        run_id="r4",
        model=FakeModel(act),
        start=stack.start,
        stop=stack.stop,
    )
    [diff] = res["items"]["a"]["diffs"]
    assert "typo" in diff and "+x = 2" in diff


def test_tester_modifying_the_repo_is_a_run_flag(tmp_path, base_and_work):
    base, work = base_and_work

    def act(prompt, cwd):
        if '"verdict"' in prompt:
            return _verdict("pass")
        (cwd.parent / "repo" / "backend" / "feature.py").write_text("patched by tester\n")
        d = cwd / "a"
        d.mkdir(parents=True)
        (d / "script_v1.py").write_text("x = 1\n")
        return json.dumps({"items": [{"id": "a", "status": "done"}]})

    stack = FakeStack()
    res = grade_run(
        work,
        base,
        _items("a"),
        tmp_path / "g",
        records=tmp_path / "records",
        run_id="r5",
        model=FakeModel(act),
        start=stack.start,
        stop=stack.stop,
    )
    assert res["flags"] == ["tester_modified_repo"]


def test_grade_run_app_down_fails_every_item(tmp_path, base_and_work):
    base, work = base_and_work
    model = FakeModel(lambda p, cwd: pytest.fail("no model call when the app is down"))
    stack = FakeStack(fail_with="Traceback: ImportError in feature.py")

    res = grade_run(
        work,
        base,
        _items("a", "b"),
        tmp_path / "g",
        records=tmp_path / "records",
        run_id="r2",
        model=model,
        start=stack.start,
        stop=stack.stop,
    )

    assert res["app_down"] is True
    assert {i: v["verdict"] for i, v in res["items"].items()} == {"a": "fail", "b": "fail"}
    assert all(v["flag"] is None for v in res["items"].values())
    assert "ImportError" in res["app_log_tail"]
    assert stack.stopped == 0


@pytest.mark.parametrize(
    ("out_name", "run_id"), [("vibe", "r3"), ("x", "spec-1"), ("x", "a_ablation")]
)
def test_grade_run_refuses_paths_and_run_ids_naming_the_arm(
    tmp_path, base_and_work, out_name, run_id
):
    base, work = base_and_work
    with pytest.raises(ValueError):
        grade_run(
            work,
            base,
            _items("a"),
            tmp_path / out_name / "g",
            records=tmp_path / "records",
            run_id=run_id,
            model=FakeModel(lambda p, c: ""),
            start=FakeStack().start,
            stop=FakeStack().stop,
        )


@pytest.mark.parametrize("where", ["inside", "ancestor", "same"])
def test_grade_run_refuses_records_inside_or_above_out(tmp_path, base_and_work, where):
    base, work = base_and_work
    out = tmp_path / "g" / "x"
    records = {"inside": out / "rec", "ancestor": tmp_path / "g", "same": out}[where]
    with pytest.raises(ValueError):
        grade_run(
            work,
            base,
            _items("a"),
            out,
            records=records,
            run_id="r6",
            model=FakeModel(lambda p, c: ""),
            start=FakeStack().start,
            stop=FakeStack().stop,
        )


# ---- read judge ---------------------------------------------------------------------------


def _rj_answer(*verdicts: str) -> str:
    return json.dumps(
        {
            "items": [
                {"id": f"item-{n}", "reasoning": "r", "verdict": v}
                for n, v in enumerate(verdicts, 1)
            ],
            "arm_guess": "vibe",
        }
    )


def test_read_judge_sees_diff_and_items_only(tmp_path, base_and_work):
    base, work = base_and_work
    blinded = blind_copy(work, base, tmp_path / "blinded")
    model = FakeModel(lambda p, c: _rj_answer("pass", "fail"))
    out = tmp_path / "rj"
    items = (
        _item("rate_limit_rule", value="Bạn đã thử quá nhiều lần"),
        _item("expired_link_denied", value="Liên kết đã hết hạn"),
    )
    res = read_judge(blinded, base, items, model=model, out=out)

    assert res == {"rate_limit_rule": "pass", "expired_link_denied": "fail"}
    [call] = model.calls
    prompt = call["prompt"]
    assert call["tools"] is False
    assert "+feature" in prompt
    assert "superpowers" not in prompt.split("## Diff", 1)[1]
    assert "heldout" not in prompt
    assert "rate_limit_rule" not in prompt and "expired_link_denied" not in prompt
    assert "### item-1" in prompt
    # app code before tests
    assert prompt.index("backend/feature.py") < prompt.index("backend/tests/test_feature.py")
    record = json.loads((out / "readjudge.json").read_text())
    assert record["arm_guess"] == "vibe" and record["truncated"] is False


def test_read_judge_truncates_tests_first(tmp_path, base_and_work, monkeypatch):
    from sdlc_harness.b3 import checker

    base, work = base_and_work
    (work / "backend/tests/test_feature.py").write_text("x = 1\n" * 500)
    blinded = blind_copy(work, base, tmp_path / "blinded")
    monkeypatch.setattr(checker, "MAX_DIFF_CHARS", 600)
    model = FakeModel(lambda p, c: _rj_answer("pass"))
    out = tmp_path / "rj"
    read_judge(blinded, base, _items("a"), model=model, out=out)
    prompt = model.calls[0]["prompt"]
    assert "+feature" in prompt and "[diff truncated]" in prompt
    assert json.loads((out / "readjudge.json").read_text())["truncated"] is True


def test_read_judge_rejects_missing_items(tmp_path, base_and_work):
    base, work = base_and_work
    blinded = blind_copy(work, base, tmp_path / "blinded")
    model = FakeModel(lambda p, c: json.dumps({"items": [{"id": "item-1", "verdict": "pass"}]}))
    with pytest.raises(CheckerError):
        read_judge(blinded, base, _items("a", "b"), model=model)


def test_grade_run_equips_the_blinded_copy_with_dependencies(tmp_path, base_and_work, monkeypatch):
    from sdlc_harness.b3 import checker

    base, work = base_and_work
    equipped = []
    monkeypatch.setattr(checker, "equip", lambda blinded, w: equipped.append((blinded, w)))
    stack = FakeStack(fail_with="stop here")
    grade_run(
        work,
        base,
        _items("a"),
        tmp_path / "g",
        records=tmp_path / "records",
        run_id="r9",
        model=FakeModel(lambda p, cwd: ""),
        start=stack.start,
        stop=stack.stop,
    )
    assert equipped == [(stack.started[0][0], work)] and stack.started[0][0] != work


def test_equip_links_node_modules_and_syncs_python(tmp_path, monkeypatch):
    from sdlc_harness.b3 import checker

    work, blinded = tmp_path / "w", tmp_path / "b"
    (work / "frontend" / "node_modules").mkdir(parents=True)
    (blinded / "frontend").mkdir(parents=True)
    (blinded / "uv.lock").write_text("")
    calls = []
    monkeypatch.setattr(checker, "_run_checked", lambda cmd, cwd: calls.append((cmd[:2], cwd)))
    checker.equip(blinded, work)
    assert (blinded / "frontend" / "node_modules").resolve() == (
        work / "frontend" / "node_modules"
    ).resolve()
    assert calls == [(["uv", "sync"], blinded)]


def test_json_object_takes_the_first_object_when_text_follows():
    from sdlc_harness.b3.opus import json_object

    msg = 'Kết quả:\n{"verdict": "pass", "reasoning": "ok"}\nGhi chú: {không phải JSON}'
    assert json_object(msg) == {"verdict": "pass", "reasoning": "ok"}


def test_default_tester_is_sonnet_and_checker_is_opus(monkeypatch, tmp_path):
    from sdlc_harness.b3 import checker

    made = []

    class Spy:
        def __init__(self, model=None, **kw):
            made.append(model)

    monkeypatch.setattr(checker, "OpusModel", Spy)
    monkeypatch.setattr(checker, "blind_copy", lambda *a, **k: (_ for _ in ()).throw(StopIteration))
    try:
        checker.grade_run(
            tmp_path, tmp_path, (), tmp_path / "o", records=tmp_path / "r", run_id="x"
        )
    except (StopIteration, RuntimeError):
        pass
    assert made == ["claude-sonnet-5-5", None]  # tester Sonnet, then checker default (Opus)


def test_grading_app_start_tried_three_times_before_app_down(tmp_path, base_and_work):
    base, work = base_and_work
    model = FakeModel(lambda p, cwd: pytest.fail("no model call when the app is down"))
    stack = FakeStack(fail_with="network not found")
    res = grade_run(
        work,
        base,
        _items("a"),
        tmp_path / "g",
        records=tmp_path / "records",
        run_id="r9",
        model=model,
        start=stack.start,
        stop=stack.stop,
    )
    assert len(stack.started) == 3 and res["app_down"] is True


def test_json_object_takes_the_verdict_not_a_quoted_api_body():
    from sdlc_harness.b3.opus import json_object

    msg = (
        'B got `404 {"code":"NOT_FOUND","status":404}` so it was refused.\n\n'
        '```json\n{"reasoning": "control ok, B refused", "verdict": "pass"}\n```'
    )
    assert json_object(msg)["verdict"] == "pass"
    unfenced = 'Body {"code":"NOT_FOUND"} seen. Final: {"verdict": "fail", "reasoning": "x"}'
    assert json_object(unfenced)["verdict"] == "fail"


def test_verdict_reads_the_evidence_field_and_the_old_reasoning_field():
    """checker.md asks for "evidence" since 2026-11-27 (Opus refused "reasoning" prompts)."""
    from sdlc_harness.b3.checker import _parse_verdict

    assert _parse_verdict({"evidence": "toast shown", "verdict": "pass"}) == ("pass", "toast shown")
    assert _parse_verdict({"reasoning": "old", "verdict": "fail"}) == ("fail", "old")


def test_checker_runs_after_the_app_stopped_and_items_side_by_side(tmp_path, base_and_work):
    import threading

    base, work = base_and_work
    act, _ = _tester_and_checker(
        plan={"a": ["ok"], "b": ["ok", "ok"]},
        checker={"a": ["pass"], "b": ["could_not_operate", "fail"]},
    )
    stack = FakeStack()
    both = threading.Barrier(2, timeout=5)  # the first checker round: a and b at once
    live_at_check = []

    def model_act(prompt, cwd):
        if '"verdict"' in prompt:
            live_at_check.append(len(stack.started) - stack.stopped)
            if len(stack.started) == 1:
                both.wait()
        return act(prompt, cwd)

    res = grade_run(
        work,
        base,
        _items("a", "b"),
        tmp_path / "g",
        records=tmp_path / "records",
        run_id="r1",
        model=FakeModel(model_act),
        start=stack.start,
        stop=stack.stop,
    )
    assert res["items"]["a"]["verdict"] == "pass" and res["items"]["b"]["verdict"] == "fail"
    assert res["items"]["b"]["retried"] is True
    assert live_at_check and all(n == 0 for n in live_at_check)  # no app runs while checking
    assert len(stack.started) == 2 and stack.stopped == 2


def test_a_judge_quota_error_leaves_no_app_or_tester_server(tmp_path, base_and_work):
    """ModelQuotaError in the tester (the orchestrator waits and grades again later): the app
    stack is stopped and a dev server the tester started in the blinded repo is stopped too."""
    import os
    import signal
    import time

    base, work = base_and_work
    started: list[subprocess.Popen] = []

    def act(prompt, cwd):
        repo = cwd.parent / "repo"
        started.append(subprocess.Popen(["setsid", "sleep", "600"], cwd=repo))  # npm run dev &
        time.sleep(0.2)
        raise ModelQuotaError("quota")

    stack = FakeStack()
    try:
        with pytest.raises(ModelQuotaError):
            grade_run(
                work,
                base,
                _items("a"),
                tmp_path / "g",
                records=tmp_path / "records",
                run_id="r1",
                model=FakeModel(act),
                start=stack.start,
                stop=stack.stop,
            )
        assert stack.stopped == len(stack.started) == 1
        assert started and all(p.wait(timeout=10) is not None for p in started)
    finally:
        for p in started:
            if p.poll() is None:
                os.kill(p.pid, signal.SIGKILL)
