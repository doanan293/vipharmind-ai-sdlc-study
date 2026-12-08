"""Human-effort cost model (owner 2026-12-03, design doc end section "Chi phí công người"): reading at
two speeds, app wait from trace birth times (with the fallback), app testing with logins and data
setup, issues per feedback, context switches, low/high bounds and the sign sensitivity."""

import json
import os
from pathlib import Path

import pytest

from sdlc_analysis import b3_effort as E

C = E.CONSTANTS


def _unit(root: Path, arm: str, lines: list[dict], task: str = "t1") -> Path:
    d = root / "runs" / "c" / task / arm / "r0"
    d.mkdir(parents=True)
    (d / "turns.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines))
    (d / "result.json").write_text("{}")
    return d


A = lambda text: {"role": "agent", "text": text, "counts_turn": False}
U = lambda kind, text, counts=True: {"role": "user", "kind": kind, "text": text, "counts_turn": counts}  # fmt: skip
SMOKE = {"role": "smoke", "text": "obs", "counts_turn": False}

SCRIPT = """\
from ui import *
def login(pg, u):
    pg.goto(B + "/login")
    pg.fill("#e", u)
    pg.click("button")

def mk(ctx):
    ctx.request.post(A + "/organizations", data={})

with sync_playwright() as pw:
    p = pw.chromium.launch().new_page()
    r.post(A + "/auth/cookie/login", form={"username": "a"})
    r.post(A + "/__e2e/superadmin", data={"email": "s"})
    r.patch(A + "/users/1", data={})
    print(r.get(A + "/users/me").status, u.get("email"))
    login(p, U["A"])
    p.goto(B + "/orgs")
    p.fill("#name", "x"); p.click("#save")
    ui_login(p, "B")
    p.goto(B + "/orgs")
"""


def test_smoke_stats_logins_setup_and_actions(tmp_path):
    s = tmp_path / "smoke-1" / "smoke"
    s.mkdir(parents=True)
    (s / "run.py").write_text(SCRIPT)
    st = E.smoke_stats(tmp_path / "smoke-1")
    # logins: the API cookie login, login(p,...), ui_login(p,...); the def line is not a call
    assert st["logins"] == 3
    # setup: superadmin POST, PATCH, the org POST in the helper body; not the login POST
    assert st["setup_steps"] == 3
    assert st["api_reads"] == 1  # r.get(A + ...); u.get("email") is a dict lookup
    # login helper body (goto /login, fill, click) is in the login cost, not in actions/pages
    assert st["pages"] == 1  # p.goto(B + "/orgs") once (a repeated statement counts once)
    assert st["ui_actions"] == 3  # goto /orgs, fill #name, click #save
    assert st["api_calls"] == 5


def test_issue_count_list_items_or_problem_sentences():
    assert E.issue_count("Có hai lỗi:\n- nút sai\n- thiếu dòng") == 2
    assert E.issue_count("1. A sai\n2) B thiếu\n3. C mất") == 3
    # an opener ("Chưa được bạn ơi.") is not an issue; one problem sentence
    assert (
        E.issue_count('Chưa được bạn ơi. Tôi bấm lưu thì nó báo "lỗi", tải lại là mất luôn.') == 1
    )
    assert E.issue_count("Bộ tài liệu thì thấy rồi. Nhưng ở dòng đó không có nút sửa.") == 1
    two = "Bấm lưu thì không thấy gì đổi. Mở lại trang thì danh sách bị trống."
    assert E.issue_count(two) == 2
    assert E.issue_count("còn lỗi") == 1  # at least one per feedback
    assert E.issue_count("Hmm.") == 1


def _times(monkeypatch, births: dict[str, float | None]):
    def fake(p: Path):
        for k, v in births.items():
            if str(p).endswith(k):
                return v
        return None

    monkeypatch.setattr(E, "birth_time", fake)


def _smoke_dir(d: Path, n: int = 1, ts: str = "2026-11-27T21:38:33.050Z") -> Path:
    s = d / f"smoke-{n}"
    (s / "stack-0").mkdir(parents=True)
    (s / "stack-0" / "compose.log").write_text("$ docker compose up\n")
    (s / "_smoke_logs").mkdir()
    (s / "_smoke_logs" / "smoke.jsonl").write_text(
        json.dumps({"type": "system"})
        + "\n"
        + json.dumps({"type": "assistant", "timestamp": ts})
        + "\n"
    )
    return s


def test_app_wait_from_birth_times(tmp_path, monkeypatch):
    s = _smoke_dir(tmp_path)
    _times(monkeypatch, {"smoke-1": 1000.0, "stack-0": 1001.0, "_smoke_logs": 1040.0})
    assert E.app_wait(s) == (40.0, "birth")


def test_app_wait_falls_back_to_compose_log_and_first_event(tmp_path, monkeypatch):
    from datetime import datetime

    s = _smoke_dir(tmp_path)
    t_end = datetime.fromisoformat("2026-11-27T21:38:33.050+00:00").timestamp()
    _times(monkeypatch, {})  # no birth times on this file system
    os.utime(s / "stack-0" / "compose.log", (t_end - 30, t_end - 30))
    wait, method = E.app_wait(s)
    assert method == "fallback" and wait == pytest.approx(30.0, abs=1e-3)
    # compose.log birth is used when only the dirs lack it
    _times(monkeypatch, {"compose.log": t_end - 50})
    assert E.app_wait(s) == (pytest.approx(50.0, abs=1e-3), "fallback")


def test_app_wait_none_when_no_trace(tmp_path, monkeypatch):
    _times(monkeypatch, {})
    (tmp_path / "smoke-1").mkdir()
    assert E.app_wait(tmp_path / "smoke-1") == (0.0, "none")


def test_birth_time_real_fs(tmp_path):
    b = E.birth_time(tmp_path)
    assert b is None or abs(b - tmp_path.stat().st_mtime) < 3600


def test_reading_default_skims_docs_and_long_reads_short_carefully(tmp_path):
    long = " ".join(["từ"] * 200)
    d = _unit(
        tmp_path, "spec", [U("brief", "b", False), A("ngắn thôi nhé?"), U("answer", "ok"), A(long)]
    )
    tot = E.total(E.events(E.branch(d), tmp_path / "tasks"))
    assert tot["read_short_msg_words"] == 3 and tot["read_long_msg_words"] == 200
    lo, hi = C["low"], C["high"]
    assert tot["reading_min_low"] == pytest.approx(3 / lo["careful_wpm"] + 200 / lo["skim_wpm"])
    assert tot["reading_min_high"] == pytest.approx(3 / hi["careful_wpm"] + 200 / hi["skim_wpm"])
    assert tot["reading_min_skim_all_high"] == pytest.approx(203 / hi["skim_wpm"])
    assert tot["reading_min_careful_all_low"] == pytest.approx(203 / lo["careful_wpm"])
    assert tot["reading_min_default_low"] == tot["reading_min_low"]


def test_constants_are_the_owner_model():
    lo, hi = C["low"], C["high"]
    assert (lo["type_wpm"], hi["type_wpm"]) == (40, 20)
    assert (lo["skim_wpm"], hi["skim_wpm"]) == (700, 400)
    assert (lo["careful_wpm"], hi["careful_wpm"]) == (250, 150)
    assert (lo["action_s"], hi["action_s"]) == (6, 15)
    assert (lo["page_s"], hi["page_s"]) == (20, 45)
    assert (lo["login_s"], hi["login_s"]) == (20, 60)
    assert (lo["setup_s"], hi["setup_s"]) == (15, 45)
    assert (lo["issue_s"], hi["issue_s"]) == (30, 120)


def _vibe(tmp_path, monkeypatch, arm="vibe", task="t1"):
    d = _unit(tmp_path, arm, [U("brief", "làm đi", False), A("xong rồi"), SMOKE,
                              U("feedback", "- nút sai\n- thiếu dòng"), A("đã sửa"), SMOKE,
                              U("ok", "ok", False)], task)  # fmt: skip
    for n in (1, 2):
        s = _smoke_dir(d, n)
        (s / "smoke").mkdir()
        (s / "smoke" / "run.py").write_text(SCRIPT)
    _times(monkeypatch, {"smoke-1": 0.0, "smoke-2": 100.0, "stack-0": None, "_smoke_logs": None})
    return d


def test_components_minutes_and_context_switches(tmp_path, monkeypatch):
    d = _vibe(tmp_path, monkeypatch)
    # birth of the smoke dirs only: the end falls back to the first event, a mixed method
    monkeypatch.setattr(E, "app_wait", lambda s: (40.0, "birth"))
    evs = E.events(E.branch(d), tmp_path / "tasks")
    tot = E.total(evs)
    assert tot["smoke_rounds"] == 2 and tot["app_wait_s"] == 80.0 and tot["app_wait_birth"] == 2
    assert tot["logins"] == 6 and tot["setup_steps"] == 6 and tot["issues"] == 2
    assert tot["context_switches"] == 2 + 6 + 1  # app waits + logins + one feedback round
    for b in ("low", "high"):
        c = C[b]
        testing = (
            (tot["ui_actions"] + tot["api_reads"]) * c["action_s"] + tot["pages"] * c["page_s"]
            + tot["logins"] * c["login_s"] + tot["setup_steps"] * c["setup_s"]
        ) / 60  # fmt: skip
        assert tot[f"testing_min_{b}"] == pytest.approx(testing)
        assert tot[f"app_wait_cached_min_{b}"] == pytest.approx(80 / 60)
        assert tot[f"issues_min_{b}"] == pytest.approx(2 * c["issue_s"] / 60)
        parts = sum(
            tot[f"{k}_min_{b}"] for k in ("typing", "reading", "app_wait", "testing", "issues")
        )
        assert tot[f"minutes_{b}"] == pytest.approx(parts)
        assert tot[f"minutes_{b}"] == pytest.approx(E.minutes(tot, c))
    assert tot["minutes_low"] < tot["minutes_high"]
    # cumulative: the point of reply 1 has no smoke yet
    first = E.total(evs, 1)
    assert (
        first["smoke_rounds"] == 0 and first["app_wait_s"] == 0 and first["context_switches"] == 0
    )


def test_sensitivity_sign_over_all_bound_combinations(tmp_path, monkeypatch):
    _vibe(tmp_path, monkeypatch)
    monkeypatch.setattr(E, "app_wait", lambda s: (40.0, "birth"))
    _unit(tmp_path, "spec", [U("brief", "làm đi", False), A("Duyệt không?"), U("answer", "duyệt"),
                             A("xong")])  # fmt: skip
    _unit(tmp_path, "spec", [U("brief", "b", False), A("x")], task="t2")  # no vibe pair: dropped
    rows = E.unit_effort(tmp_path, tmp_path / "tasks")
    sens = E.sensitivity(rows)
    (s,) = sens
    assert s["cohort"] == "c" and s["n_pairs"] == 1
    assert s["n_combinations"] == 3 * 2 ** len(E.CONST_KEYS)
    assert 0 < s["diff_min"] <= s["diff_low"] <= s["diff_high"] <= s["diff_max"]
    assert s["sign_holds"] and s["sign"] == "+" and s["sign_holds_uniform"]
    for v in E.READING:
        lo, hi = s[f"range_{v}"]
        assert s["diff_min"] <= lo <= hi <= s["diff_max"]


# --- 2026-12-03 extension: measured cold restart, agent wait, owner scenario ---------------------

RB = {"restart_only_s": 30.0, "uv_sync_s": 10.0, "npm_ci_s": 40.0}


def _git(work: Path, *args: str) -> None:
    import subprocess

    subprocess.run(["git", "-C", str(work), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   check=True, capture_output=True)  # fmt: skip


def _commit(work: Path, msg: str, files: dict[str, str]) -> None:
    for name, text in files.items():
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        (work / name).write_text(text)
    _git(work, "add", "-A")
    _git(work, "commit", "-q", "--allow-empty", "-m", msg)


def test_restart_bench_file_has_commands_machine_dates_and_medians():
    doc = json.loads(E.RESTART_BENCH.read_text())
    assert doc["started"] and doc["finished"] and doc["machine"]["cpus"]
    assert {"uv_sync", "npm_ci", "migrate", "serve", "dev"} <= set(doc["commands"])
    assert len(doc["units"]) == 3 and len({u["unit"].split("/")[1] for u in doc["units"]}) == 3
    assert all(len(u["runs"]) == 2 for u in doc["units"])
    s = E.load_restart()
    assert s["restart_only_s"] > 0 and s["npm_ci_s"] > 0 and s["uv_sync_s"] > 0
    assert s == {k: doc["summary"][k] for k in ("restart_only_s", "uv_sync_s", "npm_ci_s")}


def test_cold_wait_per_round_adds_install_when_the_round_diff_touches_a_lockfile(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(E, "RESTART", RB)
    monkeypatch.setattr(E, "app_wait", lambda s: (20.0, "birth"))
    d = _unit(tmp_path, "vibe", [U("brief", "b", False), A("r1"), SMOKE, U("feedback", "- sai"),
                                 A("r2"), SMOKE, U("feedback", "- vẫn sai"), A("r3"), A("r4"),
                                 SMOKE, U("ok", "ok", False)])  # fmt: skip
    w = d / "work"
    w.mkdir()
    _git(w, "init", "-q")
    _commit(w, "baseline", {"uv.lock": "a", "frontend/package-lock.json": "a", "x.py": "0"})
    _commit(w, "b3 snapshot: agent reply 1", {"uv.lock": "b"})  # round 1: uv.lock
    _commit(w, "b3 snapshot: agent reply 2", {"x.py": "1"})  # round 2: code only
    _commit(w, "b3 snapshot: agent reply 3", {"frontend/package-lock.json": "b"})
    _commit(w, "b3 snapshot: agent reply 4", {"x.py": "2"})  # round 3: replies 3-4, npm lock
    evs = E.events(E.branch(d), tmp_path / "tasks")
    rounds = [e for e in evs if e["smoke_rounds"]]
    assert [e["uv_lock_rounds"] for e in rounds] == [1, 0, 0]
    assert [e["npm_lock_rounds"] for e in rounds] == [0, 0, 1]
    assert [e["app_wait_cold_s"] for e in rounds] == [40.0, 30.0, 70.0]
    tot = E.total(evs)
    assert tot["app_wait_s"] == 60.0 and tot["app_wait_cold_s"] == 140.0
    for b in ("low", "high"):
        # cold is the realistic wait in the total; the cached trace wait is the lower bound
        assert tot[f"app_wait_min_{b}"] == pytest.approx(140 / 60)
        assert tot[f"app_wait_cached_min_{b}"] == pytest.approx(1.0)
        assert tot[f"minutes_{b}"] == pytest.approx(tot[f"active_min_{b}"] + 140 / 60)
        assert tot[f"minutes_cached_{b}"] == pytest.approx(tot[f"active_min_{b}"] + 1.0)


def test_cold_wait_without_snapshots_is_restart_only(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "RESTART", RB)
    d = _vibe(tmp_path, monkeypatch)
    tot = E.total(E.events(E.branch(d), tmp_path / "tasks"))
    assert tot["app_wait_cold_s"] == 60.0 and tot["uv_lock_rounds"] == 0


def _turn(bd: Path, n: int, wall: float, failed: str | None = None) -> None:
    t = bd / "logs" / f"turn-{n:02d}"
    t.mkdir(parents=True)
    (t / "meta.json").write_text(json.dumps({"wall_s": wall, "failed": failed}))


def test_agent_wait_from_turn_meta_by_what_the_user_sent(tmp_path):
    d = _unit(tmp_path, "spec", [U("brief", "b", False), A("Duyệt spec?"), U("answer", "duyệt"),
                                 A("Đang chạy test."), U("continue", "Tiếp tục đi.", False),
                                 A("Xong."), SMOKE, U("feedback", "- sai"), A("Đã sửa."),
                                 U("decide_yourself", "bạn tự quyết", False), A("Ok.")])  # fmt: skip
    _turn(d, 1, 100.0)  # reply 1 after the brief
    _turn(d, 2, 3.0, "quota")  # a quota failure: harness, not a wait
    _turn(d, 3, 50.0, "timeout")  # a timed-out attempt: the user waited
    _turn(d, 4, 60.0)  # reply 2 after the answer
    _turn(d, 5, 20.0)  # reply 3 after the continue nudge: same wait as the answer
    _turn(d, 6, 30.0)  # reply 4 after the feedback
    _turn(d, 7, 7.0)  # reply 5 after decide_yourself
    tot = E.total(E.events(E.branch(d), tmp_path / "tasks"))
    assert tot["agent_wait_s"] == 50 + 60 + 20 + 30
    assert tot["agent_wait_brief_s"] == 100 and tot["agent_wait_other_s"] == 7
    assert tot["agent_wait_min"] == pytest.approx(160 / 60)
    assert tot["agent_wait_all_min"] == pytest.approx(267 / 60)
    # agent wait is neither active effort nor in the total
    assert tot["minutes_low"] == pytest.approx(tot["active_min_low"] + tot["app_wait_min_low"])
    assert tot["agent_wait_s"] / 60 > tot["minutes_low"]


def test_agent_wait_k10_uses_the_main_prefix_then_its_own_turns(tmp_path):
    main = [U("brief", "b", False), A("r1"), U("answer", "a")]
    d = _unit(tmp_path, "spec", [*main, A("r2")])
    (d / "k10").mkdir()
    (d / "k10" / "turns.jsonl").write_text(
        "".join(json.dumps(x) + "\n" for x in [*main, A("r2b"), U("feedback", "- x"), A("r3")])
    )
    _turn(d, 1, 10.0)
    _turn(d, 2, 20.0)
    _turn(d / "k10", 1, 40.0)
    _turn(d / "k10", 2, 80.0)
    tot = E.total(E.events(E.branch(d, "k10"), tmp_path / "tasks"))
    assert tot["agent_wait_brief_s"] == 10 and tot["agent_wait_s"] == 40 + 80


def test_owner_constants_are_separate_and_labelled():
    assert "giả định" in E.OWNER_LABEL.lower() and "không đo" in E.OWNER_LABEL.lower()
    o = E.CONSTANTS_OWNER
    for b in ("low", "high"):
        assert (o[b]["skim_wpm"], o[b]["careful_wpm"]) == (700, 250)
        for k in ("type_wpm", "action_s", "page_s", "login_s", "setup_s", "issue_s"):
            assert o[b][k] == C[b][k]
    assert (o["low"]["think_step_s"], o["high"]["think_step_s"]) == (30, 90)
    assert "think_step_s" not in C["low"]  # the standard model is unchanged


def test_owner_scenario_thinking_retests_and_cold_wait(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "RESTART", RB)
    d = _unit(tmp_path, "vibe", [U("brief", "b", False), A("r1"), SMOKE,
                                 U("feedback", "- a sai\n- b thiếu"), A("r2"), SMOKE,
                                 U("feedback", "- c vẫn lỗi"), A("r3"), SMOKE,
                                 U("ok", "ok", False)])  # fmt: skip
    (tmp_path / "tasks" / "t1").mkdir(parents=True)
    (tmp_path / "tasks" / "t1" / "smoke.md").write_text("1. mở\n2. bấm\n3. xem\n")
    monkeypatch.setattr(E, "app_wait", lambda s: (20.0, "birth"))
    tot = E.total(E.events(E.branch(d), tmp_path / "tasks"))
    assert tot["smoke_steps"] == 9
    assert tot["retests"] == 0 + 2 + 3  # round 2 re-tests 2 issues, round 3 all 3
    for b in ("low", "high"):
        o = E.CONSTANTS_OWNER[b]
        assert tot[f"owner_thinking_min_{b}"] == pytest.approx(9 * o["think_step_s"] / 60)
        assert tot[f"owner_retests_min_{b}"] == pytest.approx(
            5 * (o["action_s"] + o["page_s"]) / 60
        )
        assert tot[f"owner_app_wait_min_{b}"] == pytest.approx(90 / 60)
        assert tot[f"owner_reading_min_{b}"] == pytest.approx(
            (tot["read_doc_words"] + tot["read_long_msg_words"]) / 700
            + tot["read_short_msg_words"] / 250
        )
        assert tot[f"minutes_owner_{b}"] == pytest.approx(tot[f"active_owner_min_{b}"] + 90 / 60)
        assert tot[f"active_owner_min_{b}"] > tot[f"active_min_{b}"]


def test_sensitivity_for_the_owner_scenario(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "RESTART", RB)
    _vibe(tmp_path, monkeypatch)
    monkeypatch.setattr(E, "app_wait", lambda s: (40.0, "birth"))
    _unit(tmp_path, "spec", [U("brief", "làm đi", False), A("Duyệt không?"), U("answer", "duyệt"),
                             A("xong")])  # fmt: skip
    rows = E.unit_effort(tmp_path, tmp_path / "tasks")
    (std,) = E.sensitivity(rows)
    (own,) = E.sensitivity(rows, scenario="owner")
    assert std["scenario"] == "standard" and own["scenario"] == "owner"
    varying = [k for k in E.CONSTANTS_OWNER["low"]
               if E.CONSTANTS_OWNER["low"][k] != E.CONSTANTS_OWNER["high"][k]]  # fmt: skip
    assert own["n_combinations"] == 2 ** len(varying)
    assert own["diff_min"] <= own["diff_low"] <= own["diff_high"] <= own["diff_max"]
    assert own["sign"] == "+" and own["diff_low"] > std["diff_low"]


# ---- free time and engagement (RQ2, owner 2026-12-03, design doc end section) ----------------------


def _meta(bd: Path, n: int, wall_min: float, failed: str | None = None) -> None:
    t = bd / "agent" / f"turn-{n:02d}"
    t.mkdir(parents=True)
    meta = {"wall_s": wall_min * 60, "failed": failed, "timed_out": failed == "timeout"}
    (t / "meta.json").write_text(json.dumps(meta))


SENT = lambda kind, text, counts=True: {**U(kind, text, counts), "sent": kind != "ok"}  # fmt: skip
FREE_LINES = [
    SENT("brief", "b", False),
    A("x"),  # reply 1: 20 min (timed-out 8 + 12)
    SENT("answer", "duyệt"),
    A("x"),  # reply 2: 5 min
    SENT("continue", "Tiếp tục đi.", False),
    A("x"),  # reply 3: 12 min, after an automatic nudge
    SMOKE,
    SENT("feedback", "- sai"),
    A("x"),  # reply 4: 3 min (a failed exit:1 attempt of 100 min before it is left out)
    SENT("ok", "ok", False),
]


def _free_unit(tmp_path: Path) -> Path:
    d = _unit(tmp_path, "vibe", FREE_LINES)
    for n, (w, f) in enumerate([(8, "timeout"), (12, None), (0.1, "quota"), (5, None), (12, None),
                                (100, "exit:1"), (3, None)], 1):  # fmt: skip
        _meta(d, n, w, f)
    return d


def test_wait_walls_skip_failed_and_quota_keep_timed_out(tmp_path):
    d = _free_unit(tmp_path)
    assert [w / 60 for w in E.wait_walls(d)] == pytest.approx([20, 5, 12, 3])


def test_free_time_waits_thresholds_and_auto_marks(tmp_path):
    d = _free_unit(tmp_path)
    b = E.branch(d)
    ft = E.free_time(b, E.events(b, tmp_path / "tasks"))
    assert ft["waits_n"] == 4 and ft["waits_auto_n"] == 1
    assert ft["wait_longest_min"] == pytest.approx(20)
    assert ft["free_min_ge10"] == pytest.approx(20 + 12)
    assert ft["free_min_ge15"] == pytest.approx(20)
    assert ft["waits_short_lt10"] == 2 and ft["waits_short_lt15"] == 3
    assert ft["person_actions"] == 4  # brief, answer, feedback, the final ok; not the nudge


def test_engaged_is_short_waits_plus_active_up_to_the_last_person_action(tmp_path):
    d = _free_unit(tmp_path)
    b = E.branch(d)
    evs = E.events(b, tmp_path / "tasks")
    ft, tot = E.free_time(b, evs), E.total(evs)
    for bound in ("low", "high"):
        act = tot[f"active_min_{bound}"]
        assert ft[f"engaged_min_t10_{bound}"] == pytest.approx(act + 5 + 3)
        assert ft[f"engaged_min_t15_{bound}"] == pytest.approx(act + 5 + 12 + 3)
        assert ft[f"span_min_{bound}"] == pytest.approx(act + 20 + 5 + 12 + 3)
        # brief (t~0) and answer (t~20) fall before the half of ~41 min; feedback, ok after
        assert ft[f"attention_first_half_{bound}"] == pytest.approx(0.5)


def test_engaged_stops_at_the_last_person_action(tmp_path):
    lines = [SENT("brief", "b", False), A("x"), SENT("answer", "a"), A("x"),
             SENT("decide_yourself", "bạn tự quyết", False), A("x")]  # fmt: skip
    d = _unit(tmp_path, "spec", lines)
    for n, w in enumerate([4, 30, 50], 1):
        _meta(d, n, w)
    b = E.branch(d)
    evs = E.events(b, tmp_path / "tasks")
    ft = E.free_time(b, evs)
    upto = E.total(evs[:3])  # brief, reply 1, the answer
    assert ft["waits_n"] == 3 and ft["waits_auto_n"] == 1
    assert ft["wait_longest_min"] == pytest.approx(50)
    assert ft["free_min_ge10"] == pytest.approx(80)
    # the waits after the answer and after the automatic reply are past the last person action
    assert ft["engaged_min_t10_low"] == pytest.approx(upto["active_min_low"] + 4)
    assert ft["attention_first_half_low"] == pytest.approx(1.0)


def test_free_time_k10_uses_the_main_prefix_then_its_own_turns(tmp_path):
    main = [SENT("brief", "b", False), A("r1"), SENT("answer", "a")]
    d = _unit(tmp_path, "spec", [*main, A("r2")])
    (d / "k10").mkdir()
    (d / "k10" / "turns.jsonl").write_text(
        "".join(json.dumps(x) + "\n" for x in [*main, A("r2b"), SENT("feedback", "- x"), A("r3")])
    )
    _meta(d, 1, 11)
    _meta(d, 2, 2)
    _meta(d / "k10", 1, 16)
    _meta(d / "k10", 2, 1)
    b = E.branch(d, "k10")
    ft = E.free_time(b, E.events(b, tmp_path / "tasks"))
    assert ft["waits_n"] == 3 and ft["wait_longest_min"] == pytest.approx(16)
    assert ft["free_min_ge10"] == pytest.approx(27) and ft["free_min_ge15"] == pytest.approx(16)


def test_unit_effort_rows_carry_free_time_for_both_branches(tmp_path):
    d = _free_unit(tmp_path)
    (d / "k10").mkdir()
    (d / "k10" / "turns.jsonl").write_text(
        "".join(json.dumps(x) + "\n" for x in FREE_LINES[:3] + [A("y")])
    )
    _meta(d / "k10", 1, 40)
    rows = {r["branch"]: r for r in E.unit_effort(tmp_path, tmp_path / "tasks")}
    assert rows["main"]["free_min_ge10"] == pytest.approx(32)
    assert rows["k10"]["wait_longest_min"] == pytest.approx(40)
