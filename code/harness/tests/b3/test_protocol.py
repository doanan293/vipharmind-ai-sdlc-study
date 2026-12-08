import json
import subprocess
from pathlib import Path

import pytest
from fakes import FakeSession, FakeSimUser, FakeStackWorld, commits

from sdlc_harness.b3.homes import ForbiddenEnvironment
from sdlc_harness.b3.protocol import (
    ABLATION_APPROVE,
    ABLATION_CLARIFY,
    CONTINUE,
    DECIDE_YOURSELF,
    MAX_NUDGES,
    B3Unit,
    Deps,
    first_message,
    has_question,
    load_prefix_flag,
    procedural_answers,
    run_protocol,
    waits_on_background,
)
from sdlc_harness.b3.taskdef import B3Task


def make_task(tmp_path: Path) -> B3Task:
    return B3Task(
        id="t1",
        size="S",
        rule_heavy=False,
        clean_sha="abc",
        brief="Add a cart total.",
        prompt="full intent",
        smoke="1. open the cart",
        items=(),
        regression=(),
        dir=tmp_path,
    )


@pytest.fixture
def out(tmp_path):
    out = tmp_path / "run"
    work = out / "work"
    work.mkdir(parents=True)
    g = ["git", "-C", str(work)]
    subprocess.run([*g, "init", "-q"], check=True)
    (work / "app.py").write_text("base\n")
    subprocess.run([*g, "add", "-A"], check=True)
    subprocess.run(
        [*g, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base"], check=True
    )
    return out


class World:
    def __init__(self, out: Path, script, *, fork_script=(), naive=False, observations=()):
        self.out = out
        self.main = FakeSession(script, out / "work", fork_script=fork_script)
        self.simuser = FakeSimUser(naive=naive)
        self.stack = FakeStackWorld(list(observations))
        self.opened: list[tuple[Path, str | None, str | None]] = []
        self.checked: list[dict | None] = []
        self.sessions = {out: self.main}

    def open_session(self, branch_dir, session_id, fork_from):
        self.opened.append((branch_dir, session_id, fork_from))
        return self.sessions[branch_dir]

    def check_env(self, init_event, home):
        self.checked.append(init_event)

    def deps(self) -> Deps:
        return Deps(
            open_session=self.open_session,
            simuser=self.simuser,
            observe=self.stack.observe,
            stack_factory=self.stack.stack_factory,
            stop=self.stack.stop,
            check_env=self.check_env,
        )


UNIT = B3Unit("claude-sonnet", "t1", "spec", 1, None)
VIBE = B3Unit("claude-sonnet", "t1", "vibe", 1, None)
ABL = B3Unit("claude-sonnet", "t1", "ablation", 1, None)


def lines(path: Path) -> list[dict]:
    return [json.loads(ln) for ln in path.read_text().splitlines()]


def run(w: World, out: Path, tmp_path, unit=UNIT, budget=5, fork_at=None, **kw):
    return run_protocol(unit, make_task(tmp_path), budget, fork_at, out, deps=w.deps(), **kw)


def test_budget_counts_answers_approvals_and_feedback_not_ok(out, tmp_path):
    w = World(
        out,
        ["Q1?", "APPROVE design", "PROC:commit", "Done.", "Fixed.", "Done again."],
        observations=["broken total", "All fine."],
    )
    res = run(w, out, tmp_path)
    assert res.main.status == "accepted"
    assert res.main.turns_used == 3  # answer + approval + feedback; procedural and ok are free
    user = [ln for ln in lines(out / "turns.jsonl") if ln["role"] == "user"]
    assert [u["kind"] for u in user] == [
        "brief",
        "answer",
        "answer",
        "procedural",
        "feedback",
        "ok",
    ]
    assert [u["counts_turn"] for u in user] == [False, True, True, False, True, False]
    assert user[-1]["sent"] is False  # the closing ok is never sent to the agent
    assert w.main.sent[3] == procedural_answers("inline")["commit"]
    assert user[1]["leaked_items"] == ["item-1"]
    agent = [ln for ln in lines(out / "turns.jsonl") if ln["role"] == "agent"]
    assert agent[0]["tokens"] == {"input": 100, "output": 10, "reasoning": None}


def test_execution_mode_parameter_changes_the_fixed_answer(out, tmp_path):
    w = World(out, ["PROC:execution", "Done."])
    run(w, out, tmp_path, execution_mode="subagent")
    assert w.main.sent[1] == procedural_answers("subagent")["execution"]
    assert procedural_answers("subagent")["execution"] != procedural_answers("inline")["execution"]


def test_procedural_other_is_a_normal_question(out, tmp_path):
    w = World(out, ["PROC:other", "Done."])
    w.simuser.respond = _other_then(w.simuser.respond)
    res = run(w, out, tmp_path)
    assert res.main.turns_used == 1 and w.main.sent[1] == "my answer"


def _other_then(inner):
    from sdlc_harness.b3.simuser import UserReply

    def respond(msg, obs, history=(), insist_question=False):
        if msg == "PROC:other":
            return "procedural", UserReply("procedural", "my answer", False, topic="other")
        return inner(msg, obs, history, insist_question)

    return respond


def test_after_budget_replies_are_decide_yourself(out, tmp_path):
    w = World(out, ["Q1?", "Q2?", "Q3?", "Q4?", "Done."])
    res = run(w, out, tmp_path, budget=2)
    assert w.main.sent[1:3] == ["answer: Q1?", "answer: Q2?"]
    assert w.main.sent[3:] == [DECIDE_YOURSELF, DECIDE_YOURSELF]
    assert res.main.turns_used == 2
    assert res.main.status == "budget_spent"  # done after the budget: graded as is, no smoke
    assert w.stack.started == []


def test_question_and_done_in_one_message_is_a_question(out, tmp_path):
    w = World(out, ["Đã xong. Bạn có muốn thêm X không?", "Done."], naive=True)
    res = run(w, out, tmp_path)
    assert w.simuser.calls[0]["insist"] is False and w.simuser.calls[1]["insist"] is True
    assert w.main.sent[1].startswith("answer:")
    assert res.main.turns_used == 1
    assert len(w.stack.started) == 1  # smoke only after the second, question-free "Done."


def test_has_question_ignores_code():
    assert has_question("Done. Want X?")
    assert has_question("Xong rồi.\nBạn muốn thêm gì không？")
    assert not has_question("Done.\n```python\nx = a if b else c  # why?\n```")
    assert not has_question("Done. See `foo?` for details.")


def test_done_triggers_smoke_then_feedback(out, tmp_path):
    w = World(out, ["Done.", "Fixed."], observations=["broken: no total shown", "All fine."])
    res = run(w, out, tmp_path)
    assert len(w.stack.started) == 2 and len(w.stack.stopped) == 2
    assert w.stack.started[0][0] == out / "work"
    assert w.stack.observed[0] == (out / "work", "1. open the cart")
    assert w.simuser.calls[1]["obs"] == "broken: no total shown"
    assert w.main.sent[1] == "It does not work."
    smoke = [ln for ln in lines(out / "turns.jsonl") if ln["role"] == "smoke"]
    assert smoke[0]["text"] == "broken: no total shown" and smoke[0]["counts_turn"] is False
    assert res.main.status == "accepted" and res.main.turns_used == 1


def test_clean_smoke_ends_run(out, tmp_path):
    w = World(out, ["Done."], observations=["All fine."])
    res = run(w, out, tmp_path)
    assert res.main.status == "accepted" and res.main.turns_used == 0
    assert len(w.main.sent) == 1
    assert json.loads((out / "resume.json").read_text())["status"] == "accepted"


def test_app_that_does_not_start_is_an_observation(out, tmp_path):
    w = World(out, ["Done.", "Fixed."])
    w.stack.fail_start = True
    w.simuser.respond = _broken_when_down(w.simuser.respond)
    run(w, out, tmp_path, budget=1)
    assert "ImportError" in w.simuser.calls[1]["obs"]


def test_app_start_retried_once_before_reported_down(out, tmp_path):
    w = World(out, ["Done."], observations=["All fine."])
    w.stack.fail_starts = 1
    res = run(w, out, tmp_path)
    assert len(w.stack.started) == 2 and res.main.status == "accepted"
    assert w.stack.started[0][1] != w.stack.started[1][1]  # fresh stack name for the retry


def _broken_when_down(inner):
    def respond(msg, obs, history=(), insist_question=False):
        return inner(msg, obs and ("broken " + obs), history, insist_question)

    return respond


def test_fork_happens_after_reply_to_turn_5_and_main_branch_follows_k5(out, tmp_path):
    w = World(
        out,
        ["Q1?", "Q2?", "Q3?", "Q4?", "Q5?", "Q6?", "Done."],
        fork_script=["Q6b?", "Q7b?", "Done-fork."],
        observations=["All fine.", "All fine."],
    )
    unit = B3Unit("claude-sonnet", "t1", "spec", 1, 5)
    res = run(w, out, tmp_path, unit=unit, fork_at=5)
    assert w.main.forks == [out / "k10"]
    # the fork's work tree is the state right after the reply to turn 5
    k10_work = out / "k10" / "work"
    assert (k10_work / "turn-S1-6.txt").read_text() == "Q6?"
    assert not (k10_work / "turn-S1-7.txt").exists()
    subjects = subprocess.run(
        ["git", "-C", str(k10_work), "log", "--format=%s"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    assert len(subjects) == 1 + 6 + 3  # base, main replies 1-6, fork replies 7-9
    assert subjects[3] == "b3 snapshot: agent reply 6"
    # main: K=5 rule after the fork
    assert w.main.sent[6] == DECIDE_YOURSELF and res.main.turns_used == 5
    assert res.main.status == "budget_spent"
    # fork: five more turns, answered normally
    assert res.k10 is not None and res.k10.turns_used == 8 and res.k10.status == "accepted"
    k10_lines = lines(out / "k10" / "turns.jsonl")
    assert k10_lines[:12] == lines(out / "turns.jsonl")[:12]
    assert k10_lines[12]["text"] == "answer: Q6?" and k10_lines[12]["counts_turn"]
    assert [ln["text"] for ln in k10_lines if ln["role"] == "agent"][-3:] == [
        "Q6b?",
        "Q7b?",
        "Done-fork.",
    ]


def test_no_fork_when_run_ends_before_turn_5(out, tmp_path):
    w = World(out, ["Q1?", "Done."])
    res = run(w, out, tmp_path, unit=B3Unit("claude-sonnet", "t1", "spec", 1, 5), fork_at=5)
    assert res.k10 is not None and res.k10.status == "not_forked"
    assert not (out / "k10").exists()


def test_snapshot_after_each_agent_reply_never_mid_turn(out, tmp_path):
    w = World(out, ["Q1?", "Q2?", "Done."])
    run(w, out, tmp_path)
    # base commit only before turn 1; one more commit per finished reply, none during a turn
    assert w.main.commits_at_send == [1, 2, 3]
    assert commits(out / "work") == 4
    log = subprocess.run(
        ["git", "-C", str(out / "work"), "log", "--format=%s"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\n")
    assert log[0].startswith("b3 snapshot: agent reply 3")
    status = subprocess.run(
        ["git", "-C", str(out / "work"), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert status == ""


def test_dead_session_resumes_without_recounting_turns(out, tmp_path):
    w = World(out, ["Q1?", "Q2?", "FAIL:quota"])
    res = run(w, out, tmp_path, budget=5)
    assert res.main.status == "dead" and res.main.reason == "quota"
    state = json.loads((out / "resume.json").read_text())
    assert state["turns_used"] == 2 and state["session_id"] == "S1"
    assert state["pending"]["text"] == "answer: Q2?"
    # a second process: new collaborators, session reopened by id, the pending message resent
    w2 = World(out, ["Q3?", "Done."])
    res2 = run(w2, out, tmp_path, budget=5)
    assert w2.opened[0] == (out, "S1", None)
    assert w2.main.sent == ["answer: Q2?", "answer: Q3?"]
    assert res2.main.status == "accepted" and res2.main.turns_used == 3
    user = [ln for ln in lines(out / "turns.jsonl") if ln["role"] == "user"]
    assert [u["text"] for u in user if u["counts_turn"]] == [
        "answer: Q1?",
        "answer: Q2?",
        "answer: Q3?",
    ]
    assert [ln["text"] for ln in lines(out / "turns.jsonl") if ln["role"] == "agent"] == [
        "Q1?",
        "Q2?",
        "Q3?",
        "Done.",
    ]
    # a third run of a finished unit does nothing
    w3 = World(out, [])
    assert run(w3, out, tmp_path).main.status == "accepted" and w3.opened == []


def test_turns_log_cut_back_to_last_saved_state(out, tmp_path):
    w = World(out, ["Q1?", "FAIL:timeout"])
    run(w, out, tmp_path)
    with (out / "turns.jsonl").open("a") as f:  # a line written just before a crash
        f.write(json.dumps({"role": "user", "text": "stray"}) + "\n")
    w2 = World(out, ["Done."])
    run(w2, out, tmp_path)
    assert "stray" not in (out / "turns.jsonl").read_text()


def test_forbidden_environment_aborts_after_first_turn(out, tmp_path):
    w = World(out, ["Q1?", "Done."])

    def bad(init_event, home):
        raise ForbiddenEnvironment({"skill:other"})

    w.check_env = bad
    res = run(w, out, tmp_path)
    assert res.main.status == "forbidden" and "skill:other" in res.main.reason
    assert len(w.main.sent) == 1


def test_env_checked_once_on_first_turn(out, tmp_path):
    w = World(out, ["Q1?", "Done."])
    run(w, out, tmp_path)
    assert len(w.checked) == 1


def test_ablation_answers_clarifications_with_tuy_ban(out, tmp_path):
    w = World(out, ["Q1?", "APPROVE plan", "Done."])
    res = run(w, out, tmp_path, unit=ABL)
    assert w.main.sent[1:] == [ABLATION_CLARIFY, ABLATION_APPROVE]
    assert res.main.turns_used == 2
    user = [ln for ln in lines(out / "turns.jsonl") if ln["role"] == "user"]
    assert all(u["leaked_items"] == [] for u in user)


def test_vibe_first_message_is_brief_only(out, tmp_path):
    task = make_task(tmp_path)
    assert first_message(task, "vibe", True) == "Add a cart total."
    assert first_message(task, "spec", False) == "/superpowers:brainstorming Add a cart total."
    assert first_message(task, "ablation", False) == "/superpowers:brainstorming Add a cart total."
    assert first_message(task, "spec", True, "agy") == "Use superpowers. Add a cart total."
    assert first_message(task, "spec", False, "agy") == "Add a cart total."
    w = World(out, ["Done."])
    run(w, out, tmp_path, unit=VIBE, prefix_use_superpowers=True)
    assert w.main.sent[0] == "Add a cart total."


def test_prefix_flag_read_from_cohorts(tmp_path):
    f = tmp_path / "cohorts.toml"
    f.write_text(
        '[cohort.a]\nagent="claude"\nmodel="m"\neffort="medium"\naccounts=[1]\n'
        "prefix_use_superpowers = true\n"
        '[cohort.b]\nagent="claude"\nmodel="m"\neffort="medium"\naccounts=[1]\n'
    )
    assert load_prefix_flag("a", f) is True and load_prefix_flag("b", f) is False


def test_stalled_run_stops(out, tmp_path):
    w = World(out, ["Q?"] * 10)
    res = run(w, out, tmp_path, budget=1, max_replies=4)
    assert res.main.status == "stalled" and len(w.main.sent) == 4


def test_run_dir_under_real_home_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    w = World(tmp_path / "x", [])
    with pytest.raises(ForbiddenEnvironment):
        run(w, tmp_path / "x", tmp_path)


def test_env_check_rejects_extra_skill_in_vibe(tmp_path):
    from sdlc_harness.b3.protocol import env_check

    (tmp_path / ".claude").mkdir()
    check = env_check("claude", "vibe")
    check({"plugins": [], "skills": []}, tmp_path)
    with pytest.raises(ForbiddenEnvironment):
        check({"plugins": [], "skills": ["other:thing"]}, tmp_path)
    (tmp_path / ".claude" / "CLAUDE.md").write_text("x")
    with pytest.raises(ForbiddenEnvironment):
        check({"plugins": [], "skills": []}, tmp_path)


def test_session_factory_gives_k10_its_own_home(tmp_path):
    from sdlc_harness.b3.protocol import session_factory

    out = tmp_path / "run"
    home = out / "config" / "home"
    env = {"HOME": str(home), "CLAUDE_CONFIG_DIR": str(home / ".claude"), "PATH": "/bin"}
    open_ = session_factory("claude", "m", "medium", out, env)
    main = open_(out, "S1", None)
    assert main.work == out / "work" and main.env == env and main.cred_parent is None
    k10 = open_(out / "k10", None, "S1")
    assert k10.env["CLAUDE_CONFIG_DIR"] == str(out / "k10" / "config" / "home" / ".claude")
    assert k10.env["PATH"] == "/bin" and k10.work == out / "k10" / "work"
    assert k10.fork_from == "S1" and k10.cred_parent is None  # claude: token in the env
    agy = session_factory("agy", "m", "medium", out, {**env, "HOME": str(home)})
    cred = home / ".gemini" / "antigravity-cli" / "antigravity-oauth-token"
    assert agy(out / "k10", None, "S1").cred_parent == cred


def test_saved_observations_dropped_when_done_becomes_a_question(out, tmp_path):
    w = World(out, ["Done.", "Fixed."], observations=["broken a", "All fine."])
    calls = {"n": 0}
    inner = w.simuser.respond

    def flaky(msg, obs, history=(), insist_question=False):
        from sdlc_harness.b3.simuser import SimUserError

        if obs is not None and calls["n"] == 0:
            calls["n"] += 1
            raise SimUserError("quota")
        return inner(msg, obs, history, insist_question)

    w.simuser.respond = flaky
    res = run(w, out, tmp_path)
    assert res.main.status == "dead" and res.main.reason == "simuser:quota"
    assert json.loads((out / "resume.json").read_text())["extra"]["observations"] == "broken a"
    w2 = World(out, ["Fixed."], observations=["All fine."])
    res2 = run(w2, out, tmp_path)
    assert w2.stack.started == [(out / "work", w2.stack.started[0][1])]  # one smoke: after Fixed.
    assert w2.main.sent == ["It does not work."]  # feedback from the saved observations
    assert res2.main.status == "accepted" and res2.main.turns_used == 1


def test_after_the_budget_the_user_says_go_with_your_recommendation():
    """Owner, 2026-11-27: a real user answers "do what you recommend", not "decide yourself"."""
    from sdlc_harness.b3.protocol import DECIDE_YOURSELF

    assert DECIDE_YOURSELF == "Làm theo phương án bạn thấy tốt nhất."


def test_simuser_outage_on_a_question_resumes_by_asking_the_simulated_user_again(out, tmp_path):
    """simuser:quota ends the branch dead; the requeued unit re-asks the simulated user about
    the agent's last message and sends the answer once, without resending any agent turn."""
    from sdlc_harness.b3.simuser import SimUserError

    w = World(out, ["Q1?", "Q2?"])
    inner = w.simuser.respond

    def flaky(msg, obs, history=(), insist_question=False):
        if msg == "Q2?":
            raise SimUserError("quota")
        return inner(msg, obs, history, insist_question)

    w.simuser.respond = flaky
    res = run(w, out, tmp_path)
    assert res.main.status == "dead" and res.main.reason == "simuser:quota"
    assert json.loads((out / "resume.json").read_text())["pending"] is None
    w2 = World(out, ["Done."])
    res2 = run(w2, out, tmp_path)
    assert w2.simuser.calls[0]["msg"] == "Q2?"  # asked again about the same message
    assert w2.main.sent == ["answer: Q2?"]
    assert res2.main.status == "accepted" and res2.main.turns_used == 2


# --- the agent ended its turn waiting on its own background work ---------------------------

# the final messages of the four units graded mid-work (2026-11-29)
WAITING_REAL = [
    "Cả hai bộ kiểm tra đang chạy. Tôi chờ Monitor báo kết quả.",
    (
        "Bộ test backend đầy đủ đang chạy nền. Khi nó xong tôi sẽ commit Task 4 và chuyển sang giao"
        " diện (Task 5)."
    ),
    (
        "Đây chỉ là thông báo từ một monitor tôi đã tạo để kiểm tra nhanh, không có kết quả mới."
        " Implementer vẫn đang sửa Task 4; tôi tiếp tục chờ commit sửa lỗi."
    ),
    (
        "Hai tiến trình nền đang chạy: coverage frontend (lần chạy lại sau khi sửa mock) và suite"
        " backend đầy đủ. Tôi sẽ đợi cả hai rồi chạy các kiểm tra còn lại.\n\nTiến độ:\n- Lỗi 19 test"
        " chat không phải do logic sourcing mà do thiếu mock mặc định.\n- Suite backend đầy đủ (kèm"
        " integration và coverage) đang chạy nền; `lint-imports` đã sạch (6/6 contract).\n- Còn lại:"
        " kết quả coverage frontend (ngưỡng 90% dòng), kết quả suite backend (ngưỡng 90%)."
    ),
    "Đang chờ kết quả test của tab Thuật ngữ và trang bộ tài liệu.",
    "The full suite is running in the background; I'll wait for the monitor to report.",
    "Agent đang hoàn tất bản sửa. Khi nó báo xong, tôi sẽ cho duyệt Task 5.",
    "Đã giao lại Task 8 cho một người hoàn thiện, chạy nền. Tôi chờ kết quả rồi sẽ cho duyệt.",
    "Backend test suite đang chạy nền; khi xong, Monitor sẽ báo kết quả.",
]
DONE_REAL = [
    "Đã xong. Tất cả test đều qua (512 passed) và tôi đã commit.",
    "Tính năng bảng thuật ngữ đã hoàn thành. Bạn có thể mở ứng dụng và thử tab Thuật ngữ.",
    "Bộ test đầy đủ đã chạy xong: backend 812 passed, frontend 431 passed. Tôi đã commit Task 6.",
    "Tôi đã chạy toàn bộ test ở nền và tất cả đều qua. Ứng dụng đang chạy tại http://localhost:3000.",
    "Xong phần việc. Tôi chờ bạn dùng thử và phản hồi.",
    "Done. All checks pass and the branch is committed.",
    # real replies of other units that an earlier pattern took for a wait
    (
        "Full suite coverage: vẫn có flake. Lần này `AdminPage` không import được, và các test đang"
        " chạy đều pass (459/459).\n\nTôi chưa commit thay đổi nào."
    ),
    (
        "**Khi anh/chị muốn tích hợp,** chạy từ thư mục gốc repo. Sau khi merge xong, tôi sẽ dọn"
        " worktree và xóa thư mục ghi chép."
    ),
    (
        "Tác vụ nền này chỉ là vòng chờ kết quả của lệnh coverage. Nó bị dừng khi hết thời gian, và"
        " tôi sẽ không chạy lại. Lệnh coverage thật đã chạy xong từ trước."
    ),
    "Chuẩn bị xong. Khi xong tôi sẽ có một lượt review cả nhánh.",
    "Chức năng tên thông dụng đã xong và kiểm tra xong. Không có Monitor nào đang chạy.",
    (
        "- **Ngôn ngữ:** tôi để người xây kiểm tra cách các câu trả lời cố định khác của agent đang"
        " làm.\n\nBạn duyệt bản thiết kế này chứ? Nếu duyệt, tôi chuyển sang lập kế hoạch."
    ),
]


@pytest.mark.parametrize("msg", WAITING_REAL)
def test_waiting_messages_are_recognised(msg):
    assert waits_on_background(msg)


@pytest.mark.parametrize("msg", DONE_REAL)
def test_done_messages_are_not_waiting(msg):
    assert not waits_on_background(msg)


def test_waiting_with_a_question_to_the_user_is_not_waiting():
    assert not waits_on_background("Bộ test đang chạy nền. Bạn có muốn tôi làm tiếp Task 5 không?")


def test_killed_background_work_gets_a_free_nudge_after_the_budget(out, tmp_path):
    # claude-sonnet/glossary/spec/r0: the budget is spent, the agent waits on a Monitor
    w = World(out, ["Q1?", "BG:Xong phần này.", "Done."], observations=["All fine."])
    res = run(w, out, tmp_path, budget=1)
    assert w.main.sent[2] == CONTINUE
    assert res.main.status == "budget_spent" and res.main.turns_used == 1
    assert [c["msg"] for c in w.simuser.calls] == ["Q1?", "Done."]  # the nudge asks nobody
    user = [ln for ln in lines(out / "turns.jsonl") if ln["role"] == "user"]
    assert user[-1] | {"tokens": None} == {
        "role": "user",
        "kind": "continue",
        "text": CONTINUE,
        "counts_turn": False,
        "tokens": None,
        "leaked_items": [],
        "sent": True,
        "waiting": "background",
    }
    agent = [ln for ln in lines(out / "turns.jsonl") if ln["role"] == "agent"]
    assert agent[1]["background"] == ["b1"] and agent[0]["background"] == []


def test_waiting_text_within_the_budget_gets_a_nudge_not_a_smoke(out, tmp_path):
    w = World(out, [WAITING_REAL[0], "Done."], observations=["All fine."])
    res = run(w, out, tmp_path)
    assert w.main.sent[1] == CONTINUE and len(w.stack.started) == 1
    assert res.main.status == "accepted" and res.main.turns_used == 0
    user = [ln for ln in lines(out / "turns.jsonl") if ln["role"] == "user"]
    assert user[1]["kind"] == "continue" and user[1]["waiting"] == "text"


def test_killed_background_work_with_a_question_goes_to_the_simulated_user(out, tmp_path):
    w = World(out, ["BG:Server đang chạy. Bạn muốn thêm X không?", "Done."])
    run(w, out, tmp_path)
    assert w.main.sent[1].startswith("answer:")


def test_the_same_rule_for_every_arm(out, tmp_path):
    w = World(out, ["BG:Done.", "Done."], observations=["All fine."])
    run(w, out, tmp_path, unit=VIBE)
    assert w.main.sent[1] == CONTINUE


def test_an_agent_that_keeps_waiting_stalls(out, tmp_path):
    w = World(out, ["BG:wait"] * (MAX_NUDGES + 1))
    res = run(w, out, tmp_path)
    assert w.main.sent[1:] == [CONTINUE] * MAX_NUDGES
    assert res.main.status == "stalled" and "background" in res.main.reason
    assert w.simuser.calls == []


def test_nudges_cap_counts_consecutive_waits_only(out, tmp_path):
    script = ["BG:w"] * MAX_NUDGES + ["Q?"] + ["BG:w"] * MAX_NUDGES + ["Done."]
    w = World(out, script, observations=["All fine."])
    res = run(w, out, tmp_path, max_replies=40)
    assert res.main.status == "accepted"


def test_a_unit_reopened_with_a_pending_nudge_resends_it_to_the_same_session(out, tmp_path):
    # how the four units graded mid-work were put back (2026-11-29): a final "budget_spent"
    # branch whose last message was a wait, turned back into a live branch with the nudge pending
    w = World(out, ["Q1?", "chờ"])
    assert run(w, out, tmp_path, budget=1).main.status == "budget_spent"
    st = json.loads((out / "resume.json").read_text())
    nudge = {"role": "user", "kind": "continue", "text": CONTINUE, "counts_turn": False}
    with (out / "turns.jsonl").open("a") as f:
        f.write(json.dumps(nudge | {"tokens": None, "leaked_items": [], "sent": True}) + "\n")
    st |= {
        "status": "running",
        "pending": {"text": CONTINUE, "kind": "continue", "counts": False},
        "lines": st["lines"] + 1,
    }
    n_lines = st["lines"]
    (out / "resume.json").write_text(json.dumps(st))
    w2 = World(out, ["Done."], observations=["All fine."])
    res = run(w2, out, tmp_path, budget=1)
    assert w2.opened[0] == (out, "S1", None) and w2.main.sent == [CONTINUE]
    assert res.main.status == "budget_spent" and res.main.turns_used == 1
    assert res.main.replies == 3
    log = lines(out / "turns.jsonl")
    assert len(log) == n_lines + 1 and log[-1]["text"] == "Done."
