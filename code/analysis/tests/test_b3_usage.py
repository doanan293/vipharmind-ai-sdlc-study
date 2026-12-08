import hashlib
import json
from pathlib import Path

import pytest

from sdlc_analysis import b3, b3_usage

SONNET = "claude-sonnet-5-5"
HAIKU = "claude-haiku-5-5"


def _sonnet_cost(inp: int, cr: int, cw1h: int, out: int) -> float:
    return (inp * 2.0 + cr * 0.10 + cw1h * 4.0 + out * 10.0) / 1e6


def _result(
    session: str = "s1",
    model: str = SONNET,
    inp: int = 10,
    cr: int = 1000,
    cw: int = 100,
    out: int = 50,
    thinking: int = 5,
    cost: float | None = None,
    dur: int = 2000,
    api: int = 1000,
    turns: int = 2,
    usage: dict | None = None,
    extra_models: dict | None = None,
) -> dict:
    """A claude stream-json result line. modelUsage, total_cost_usd and duration_api_ms are
    cumulative over the process; usage, duration_ms and num_turns are this result's own."""
    if cost is None:
        cost = _sonnet_cost(inp, cr, cw, out)
    mu = {
        model: {
            "inputTokens": inp,
            "outputTokens": out,
            "cacheReadInputTokens": cr,
            "cacheCreationInputTokens": cw,
            "cacheCreationEphemeral5mInputTokens": 0,
            "cacheCreationEphemeral1hInputTokens": cw,
            "thinkingTokens": thinking,
            "costUSD": cost,
        }
    }
    mu.update(extra_models or {})
    return {
        "type": "result",
        "subtype": "success",
        "session_id": session,
        "duration_ms": dur,
        "duration_api_ms": api,
        "num_turns": turns,
        "total_cost_usd": sum(m["costUSD"] for m in mu.values()),
        "usage": usage
        or {
            "input_tokens": inp,
            "cache_read_input_tokens": cr,
            "cache_creation_input_tokens": cw,
            "output_tokens": out,
            "output_tokens_details": {"thinking_tokens": thinking},
        },
        "modelUsage": mu,
        "result": 'text with "type":"result" inside',
    }


def _write(path: Path, events: list[dict | str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [e if isinstance(e, str) else json.dumps(e, separators=(",", ":")) for e in events]
    path.write_text("\n".join(lines) + "\n")
    return path


INIT = {"type": "system", "subtype": "init", "model": SONNET, "session_id": "s1"}
ASSISTANT = {"type": "assistant", "message": {"id": "m1", "content": []}}


def test_single_result_counts_tokens_cost_and_durations(tmp_path):
    f = _write(tmp_path / "t.jsonl", [INIT, ASSISTANT, _result()])
    [s] = b3_usage.file_sessions(f)
    assert s["results"] == 1
    [m] = s["models"]
    assert m["model"] == SONNET
    assert (m["input"], m["cache_read"], m["cache_write"], m["output"]) == (10, 1000, 100, 50)
    assert m["thinking"] == 5
    assert m["cost_usd"] == pytest.approx(_sonnet_cost(10, 1000, 100, 50))
    assert s["duration_s"] == 2.0 and s["api_duration_s"] == 1.0 and s["num_turns"] == 2


def test_results_of_one_process_are_cumulative_so_the_last_counts(tmp_path):
    # a background task woke the agent twice: three result lines, one process
    f = _write(
        tmp_path / "t.jsonl",
        [
            INIT,
            _result(cr=1000, out=50, dur=2000, api=1000),
            INIT,
            _result(cr=1500, out=80, dur=500, api=1300, usage={"output_tokens": 30}),
            INIT,
            _result(cr=2100, out=90, dur=700, api=1500, usage={"output_tokens": 10}),
        ],
    )
    [s] = b3_usage.file_sessions(f)
    assert s["results"] == 3
    [m] = s["models"]
    assert (m["cache_read"], m["output"]) == (2100, 90)
    assert s["duration_s"] == pytest.approx(3.2)  # duration_ms is per result
    assert s["api_duration_s"] == pytest.approx(1.5)  # duration_api_ms is cumulative
    assert s["num_turns"] == 6


def test_a_counter_drop_or_new_session_id_starts_a_new_session(tmp_path):
    f = _write(
        tmp_path / "t.jsonl",
        [
            _result(cr=1000, out=50),
            _result(cr=400, out=20, usage={"output_tokens": 20}),  # restarted process
            _result(session="s2", cr=5000, out=500),  # another session
        ],
    )
    ss = b3_usage.file_sessions(f)
    assert [x["models"][0]["output"] for x in ss] == [50, 20, 500]


def test_growth_smaller_than_this_results_output_is_a_new_process(tmp_path):
    # a resumed process whose counters happen to exceed the old ones: its cumulative output
    # grew by less than its own usage.output, so it cannot be a continuation
    f = _write(
        tmp_path / "t.jsonl",
        [_result(cr=1000, out=50), _result(cr=1200, out=60, usage={"output_tokens": 60})],
    )
    assert len(b3_usage.file_sessions(f)) == 2


def test_broken_missing_and_empty_files_are_skipped(tmp_path):
    f = _write(tmp_path / "t.jsonl", ['{"type":"result", broken', "not json", _result()])
    assert len(b3_usage.file_sessions(f)) == 1
    assert b3_usage.file_sessions(tmp_path / "missing.jsonl") == []
    (tmp_path / "empty.jsonl").write_text("")
    assert b3_usage.file_sessions(tmp_path / "empty.jsonl") == []


def test_killed_run_without_result_sums_assistant_messages_once(tmp_path):
    u = {
        "input_tokens": 3,
        "cache_read_input_tokens": 100,
        "cache_creation_input_tokens": 20,
        "output_tokens": 7,
    }
    msg = {"type": "assistant", "message": {"id": "a", "model": SONNET, "usage": u}}
    msg2 = {"type": "assistant", "message": {"id": "b", "model": SONNET, "usage": u}}
    f = _write(tmp_path / "t.jsonl", [INIT, msg, msg, msg2])  # id "a" streamed twice
    [s] = b3_usage.file_sessions(f)
    assert s["source"] == "messages" and s["results"] == 0
    [m] = s["models"]
    assert (m["input"], m["cache_read"], m["cache_write"], m["output"]) == (6, 200, 40, 14)
    assert m["cost_usd"] is None  # the CLI reported no cost; the table cost is recomputed
    assert m["cost_usd_table"] == pytest.approx(_sonnet_cost(6, 200, 40, 14))


def test_classify_roles_from_paths():
    c = b3_usage.classify
    assert c(("logs", "turn-01", "transcript.jsonl")) == "agent"
    assert c(("k10", "logs", "turn-02", "transcript.jsonl")) == "agent"
    assert c(("k10", "agent", "turn-01", "transcript.jsonl")) == "agent"
    assert c(("simuser", "logs", "call-003", "transcript.jsonl")) == "simuser"
    assert c(("grading-records-k5", "_tester_logs", "tester-1.jsonl")) == "tester"
    assert c(("grading-records-k5", "_tester-retry_logs", "tester.jsonl")) == "tester"
    assert c(("k10", "grading-records-k10", "_checker_logs", "item-1.jsonl")) == "checker"
    assert c(("grading-records-k5", "_review_logs", "review.jsonl")) == "reviewer"
    assert c(("smoke-1", "_smoke_logs", "smoke.jsonl")) == "smoke"
    assert c(("x", "_logs", "readjudge.jsonl")) == "other"


def _tree(tmp_path: Path) -> Path:
    root = tmp_path / "main"
    u = root / "runs/claude-sonnet/t1/spec/r0"
    _write(u / "logs/turn-01/transcript.jsonl", [_result(out=100)])
    _write(u / "logs/turn-02/transcript.jsonl", [_result(out=300)])
    _write(u / "simuser/logs/call-001/transcript.jsonl", [_result(out=10)])
    _write(u / "grading-records-k5/_tester_logs/tester-1.jsonl", [_result(out=20)])
    # the agent's own files and HOME are never read
    _write(u / "work/notes.jsonl", [_result(out=10**6)])
    _write(u / "config/home/.claude/projects/x/s.jsonl", [_result(out=10**6)])
    _write(u / "turns.jsonl", [{"role": "agent", "tokens": {"input": 1, "output": 1}}])
    v = root / "runs/claude-sonnet/t1/vibe/r0"
    _write(v / "logs/turn-01/transcript.jsonl", [_result(out=200)])
    h = root / "runs/claude-haiku/t1/vibe/r0"
    _write(
        h / "logs/turn-01/transcript.jsonl",
        [_result(model=HAIKU, inp=1, cr=0, cw=0, out=1000, cost=0.005)],
    )
    # a judge log in the grading tree, keyed by the unit's hash
    key = hashlib.sha256(b"claude-sonnet|t1|vibe|0").hexdigest()[:16]
    _write(root / f"grading/{key}/k5/_logs/readjudge.jsonl", [_result(out=40)])
    _write(root / f"grading/{key}/k5/repo/data.jsonl", [_result(out=10**6)])
    (root / "runs/claude-sonnet/t1/spec/r0/logs/turn-03").mkdir()
    return root


def test_scan_rows_per_unit_role_and_model(tmp_path):
    root = _tree(tmp_path)
    rep = b3_usage.build(root, workers=1)
    rows = {(r["cohort"], r["arm"], r["role"], r["model"]): r for r in rep["model_rows"]}
    a = rows[("claude-sonnet", "spec", "agent", SONNET)]
    assert a["sessions"] == 2 and a["output"] == 400 and a["task"] == "t1" and a["rep"] == 0
    assert rows[("claude-sonnet", "spec", "simuser", SONNET)]["output"] == 10
    assert rows[("claude-sonnet", "spec", "tester", SONNET)]["output"] == 20
    assert rows[("claude-sonnet", "vibe", "other", SONNET)]["output"] == 40
    hk = rows[("claude-haiku", "vibe", "agent", HAIKU)]
    assert hk["cost_usd"] == pytest.approx(0.005) and hk["cost_usd_table"] is None
    assert all(r["output"] < 10**6 for r in rep["model_rows"])


def test_cost_mismatch_over_two_percent_is_flagged(tmp_path):
    root = tmp_path / "main"
    good = _result()
    bad = _result(session="s9", cost=_sonnet_cost(10, 1000, 100, 50) * 1.05)
    _write(root / "runs/claude-sonnet/t1/spec/r0/logs/turn-01/transcript.jsonl", [good])
    _write(root / "runs/claude-sonnet/t1/vibe/r0/logs/turn-01/transcript.jsonl", [bad])
    rep = b3_usage.build(root, workers=1)
    flag = {r["arm"]: r["cost_mismatch"] for r in rep["model_rows"]}
    assert flag == {"spec": False, "vibe": True}
    assert rep["meta"]["cost_mismatch_rows"] == 1


def test_unit_rows_and_summaries(tmp_path):
    root = _tree(tmp_path)
    rep = b3_usage.build(root, workers=1)
    units = [r for r in rep["unit_rows"] if r["cohort"] == "claude-sonnet" and r["role"] == "agent"]
    assert sorted(r["output"] for r in units) == [200, 400]
    total = [
        r
        for r in rep["unit_rows"]
        if r["cohort"] == "claude-sonnet" and r["arm"] == "spec" and r["role"] == "all"
    ]
    assert total[0]["output"] == 430
    s = {(r["cohort"], r["role"]): r for r in rep["summary_cohort_role"]}
    ag = s[("claude-sonnet", "agent")]
    assert ag["units"] == 2 and ag["output_sum"] == 600
    assert ag["output_mean"] == 300 and ag["output_median"] == 300
    sa = {(r["cohort"], r["arm"], r["role"]): r for r in rep["summary_cohort_arm_role"]}
    assert sa[("claude-sonnet", "spec", "agent")]["output_sum"] == 400


def test_cost_shares_sum_to_one_and_follow_the_price_table(tmp_path):
    root = tmp_path / "main"
    r = _result(inp=1000, cr=0, cw=0, out=100)  # input $2/M * 1000 = 0.002, output 0.001
    _write(root / "runs/claude-sonnet/t1/spec/r0/logs/turn-01/transcript.jsonl", [r])
    rep = b3_usage.build(root, workers=1)
    [sh] = [x for x in rep["cost_share"] if x["role"] == "agent"]
    assert sh["input"] == pytest.approx(2 / 3) and sh["output"] == pytest.approx(1 / 3)
    assert sh["cache_read"] + sh["cache_write"] == 0
    assert sh["price_source"] == "table"


def test_off_table_model_shares_use_prices_implied_by_cost_usd(tmp_path):
    root = tmp_path / "main"
    # haiku at $1 input / $0.1 read / $2 write / $5 output per 1M, five varied sessions
    sizes = [(10, 1000, 100, 50), (5, 5000, 30, 400), (1, 200, 900, 20), (7, 0, 50, 80)]
    sizes.append((2, 3000, 10, 10))
    for n, (i, cr, cw, o) in enumerate(sizes):
        cost = (i * 1 + cr * 0.1 + cw * 2 + o * 5) / 1e6
        res = _result(session=f"s{n}", model=HAIKU, inp=i, cr=cr, cw=cw, out=o, cost=cost)
        _write(root / f"runs/claude-haiku/t1/spec/r0/logs/turn-0{n}/transcript.jsonl", [res])
    rep = b3_usage.build(root, workers=1)
    p = rep["implied_prices"][HAIKU]
    assert p["output"] == pytest.approx(5.0, rel=1e-3)
    assert p["cache_read"] == pytest.approx(0.1, rel=1e-3)
    [sh] = [x for x in rep["cost_share"] if x["role"] == "agent"]
    assert sh["price_source"] == "implied"
    assert sum(sh[k] for k in ("input", "cache_read", "cache_write", "output")) == pytest.approx(1)


def test_cli_writes_json_and_csv_and_prints_cohort_by_role(tmp_path, capsys):
    root = _tree(tmp_path)
    js, cs = tmp_path / "u.json", tmp_path / "u.csv"
    assert b3_usage.main([str(root), "--json", str(js), "--csv", str(cs), "--workers", "2"]) == 0
    data = json.loads(js.read_text())
    assert {"meta", "model_rows", "unit_rows", "summary_cohort_arm_role"} <= data.keys()
    header = cs.read_text().splitlines()[0].split(",")
    assert {"cohort", "task", "arm", "role", "model", "cost_usd", "cost_usd_table"} <= set(header)
    out = capsys.readouterr().out
    assert "claude-sonnet" in out and "simuser" in out
    assert "spec" not in out and "vibe" not in out  # arm results are not printed


def test_b3_unit_rows_split_agent_tokens_from_transcripts(tmp_path):
    root = _tree(tmp_path)
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    rows, _ = b3.unit_rows(root, tasks)
    r = rows.set_index(["cohort", "arm"]).loc[("claude-sonnet", "spec")]
    assert r["agent_output"] == 400 and r["agent_cache_read"] == 2000
    assert r["agent_input"] == 20 and r["agent_cache_write"] == 200
    assert r["agent_thinking"] == 10
    assert r["agent_tokens"] == 20 + 2000 + 200 + 400
    assert r["tokens"] == 2  # unchanged: the turns.jsonl count (last result, main thread)


def test_implied_prices_fit_the_small_sessions_when_long_context_costs_more(tmp_path):
    # the CLI bills long-context requests at a higher tier: fit the base tier on the smallest
    # sessions and report how much more all sessions cost than the base tier
    root = tmp_path / "main"
    rng = __import__("random").Random(3)
    for n in range(40):
        big = n >= 30
        i, cr, cw, o = (rng.randint(1, 50), rng.randint(10**3, 10**5), rng.randint(10, 10**4),
                        rng.randint(10, 10**4))  # fmt: skip
        if big:
            cr *= 100
        cost = (i * 1 + cr * 0.1 + cw * 2 + o * 5) / 1e6 * (2 if big else 1)
        res = _result(session=f"s{n}", model=HAIKU, inp=i, cr=cr, cw=cw, out=o, cost=cost)
        _write(root / f"runs/claude-haiku/t1/spec/r0/logs/turn-{n:02d}/transcript.jsonl", [res])
    p = b3_usage.build(root, workers=1)["implied_prices"][HAIKU]
    assert p["output"] == pytest.approx(5.0, rel=1e-6)
    assert p["cache_read"] == pytest.approx(0.1, rel=1e-6)
    assert p["max_rel_error"] < 1e-6
    assert p["cost_over_fit"] > 1.5


def test_b3_descriptives_report_split_agent_tokens(tmp_path):
    root = _tree(tmp_path)
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    run = {"main": {"status": "accepted", "turns_used": 2}}
    (root / "runs/claude-sonnet/t1/spec/r0/run.json").write_text(json.dumps(run))
    rows, _ = b3.unit_rows(root, tasks)
    d = b3.descriptives(rows)
    assert d["claude-sonnet/spec"]["agent_output_mean"] == 400
    assert d["claude-sonnet/spec"]["agent_tokens_mean"] == 2620
