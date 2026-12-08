import json
from pathlib import Path

import pytest

from sdlc_harness.b3.simuser import SimUser, SimUserError, build_prompt, parse_reply
from sdlc_harness.b3.taskdef import B3Task, Item

SMOKE = Item(
    "total-shown",
    "Open the cart",
    "Shows the total in VND",
    "text_present",
    "Tổng",
    "intent",
    "smoke",
    "ui",
)
HELD = Item(
    "empty-cart-banner",
    "Remove every item from the cart",
    "A banner says the cart is empty",
    "text_present",
    "Giỏ hàng trống rỗng",
    "intent",
    "heldout",
    "ui",
)
IMPL = Item(
    "route", "GET the cart API", "Returns total", "allowed", "/api/cart", "impl", "smoke", "api"
)


def task(tmp_path: Path) -> B3Task:
    return B3Task(
        id="t1",
        size="S",
        rule_heavy=False,
        clean_sha="abc",
        brief="Add a cart total.",
        prompt="I want the cart to show a total, and an empty cart should say so.",
        smoke="1. open the cart",
        items=(SMOKE, HELD, IMPL),
        regression=(),
        dir=tmp_path,
    )


class Model:
    def __init__(self, *answers: str):
        self.answers = list(answers)
        self.prompts: list[str] = []

    def __call__(self, prompt: str, *, cwd: Path, log: Path) -> str:
        self.prompts.append(prompt)
        return self.answers.pop(0)


def js(**kw) -> str:
    base = {
        "agent_state": "question",
        "request": "clarify",
        "topic": None,
        "feedback": False,
        "reply": "",
        "leaked_items": [],
    }
    return json.dumps({**base, **kw})


def make(tmp_path, *answers) -> tuple[SimUser, Model]:
    m = Model(*answers)
    return SimUser(task(tmp_path), run_model=m, log_dir=tmp_path / "simuser"), m


def test_simuser_json_parsed_and_heldout_wording_not_in_prompt(tmp_path):
    su, m = make(
        tmp_path,
        "Sure:\n```json\n" + js(reply="In VND.", leaked_items=["total-shown", "nope"]) + "\n```",
    )
    state, reply = su.respond("Which currency should the total use?", None)
    assert state == "question"
    assert reply.kind == "answer" and reply.text == "In VND." and reply.counts
    assert reply.leaked_items == ("total-shown",)  # unknown ids dropped
    prompt = m.prompts[0]
    for secret in (HELD.action, HELD.expect, HELD.value):
        assert secret not in prompt
    assert "empty-cart-banner" in prompt  # only the id (its topic) is shown
    assert SMOKE.expect in prompt and "I want the cart" in prompt
    assert "Which currency" in prompt
    assert "{{" not in prompt


def test_prompt_carries_history_observations_and_procedural_answers(tmp_path):
    p = build_prompt(
        task(tmp_path),
        "Done.",
        "The total is missing.",
        [("user", "Add a cart total."), ("agent", "Q1?")],
        {"commit": "Yes, commit."},
    )
    assert "Q1?" in p and "The total is missing." in p and "Yes, commit." in p


def test_ok_after_clean_smoke_does_not_count(tmp_path):
    su, _ = make(tmp_path, js(agent_state="done", feedback=False, reply="ok"))
    state, reply = su.respond("Done.", "Everything as expected.")
    assert state == "done" and reply.kind == "ok" and not reply.counts


def test_feedback_counts(tmp_path):
    su, _ = make(tmp_path, js(agent_state="done", feedback=True, reply="I see no total."))
    state, reply = su.respond("Done.", "No total shown.")
    assert state == "done" and reply.kind == "feedback" and reply.counts


def test_done_without_observations_has_no_reply(tmp_path):
    su, _ = make(tmp_path, js(agent_state="done", reply="x"))
    state, reply = su.respond("Done.", None)
    assert state == "done" and not reply.counts


def test_procedural_topic_parsed(tmp_path):
    su, _ = make(tmp_path, js(agent_state="procedural", topic="commit", request=None))
    state, reply = su.respond("Shall I commit?", None)
    assert state == "procedural" and reply.topic == "commit" and not reply.counts


def test_approval_request_marked(tmp_path):
    su, _ = make(tmp_path, js(request="approval", reply="Yes."))
    _, reply = su.respond("Here is the design. Approve?", None)
    assert reply.request == "approval" and reply.counts


def test_bad_json_retried_once_then_error(tmp_path):
    su, _ = make(tmp_path, "not json", js(reply="fine"))
    assert su.respond("Q?", None)[1].text == "fine"
    su, _ = make(tmp_path, "nope", "still nope")
    with pytest.raises(SimUserError):
        su.respond("Q?", None)


def test_parse_reply_rejects_unknown_state():
    with pytest.raises(ValueError):
        parse_reply('{"agent_state": "maybe", "reply": ""}')


def test_insisting_prompt_names_the_question_rule(tmp_path):
    su, m = make(tmp_path, js(agent_state="question", reply="No, thanks."))
    su.respond("Done. Want X?", None, insist_question=True)
    assert "dấu hỏi" in m.prompts[0]
    su2, m2 = make(tmp_path, js(agent_state="done"))
    su2.respond("Done.", None)
    assert "dấu hỏi" not in m2.prompts[0]
