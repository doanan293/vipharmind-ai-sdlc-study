import json
from pathlib import Path

from report_data import b3, fmt

FIX = Path(__file__).parent / "fixtures" / "b3"
TASKS = FIX / "tasks"


def _fixture(name: str):
    return json.loads((FIX / name).read_text())


def test_signed_rounding():
    assert fmt.signed(9.398) == "+9,4"
    assert fmt.signed(-1.466) == "−1,5"
    assert fmt.signed(0.04) == "0,0"
    assert fmt.signed(9.45) == "+9,5"


def test_main_keys_from_fixture():
    a = _fixture("analysis.json")
    out = b3.numbers(b3.load(FIX, TASKS))
    pp = a["primary_post_prereg"]
    assert out["MainSonnetComp"] == fmt.signed(pp["estimate"])
    assert out["MainSonnetCompLo"] == fmt.signed(pp["ci95_low"])
    assert out["MainSonnetCompLower"] == fmt.signed(pp["lower_one_sided_95"])
    assert out["MainSonnetIntent"] == fmt.signed(
        pp["sensitivity"]["composite_intent_only"]["estimate"]
    )
    assert out["MainHaikuComp"] == fmt.signed(pp["haiku"]["estimate"])
    hi = pp["haiku_sensitivity"]["composite_intent_only"]
    assert out["MainHaikuIntent"] == fmt.signed(hi["estimate"])
    assert out["MainNTasks"] == str(pp["n_tasks"])
    assert out["KfiveComp"] == fmt.signed(a["primary_prereg"]["estimate"])
    assert out["KfiveIntentHi"] == fmt.signed(
        a["sensitivity"]["composite_intent_only"]["ci95_high"]
    )
    assert out["AblCompLower"] == fmt.signed(pp["spec_vs_ablation_one_shot"]["lower_one_sided_95"])
    assert out["HtwoComp"] == fmt.signed(pp["h2"]["estimate"])
    assert out["SensHaikuBeforeWorkerFixN"] == str(
        pp["haiku_sensitivity"]["before_worker_fix"]["n_tasks"]
    )
    assert out["SensSonnetNoWaitingSmokeLower"] == fmt.signed(
        pp["sensitivity"]["without_waiting_smoke_units"]["lower_one_sided_95"]
    )


def test_score_levels_and_usage_and_regression():
    out = b3.numbers(b3.load(FIX, TASKS))
    rows = {
        (r["cohort"], r["arm"]): r
        for r in _fixture("analysis.json")["code_quality"]["components_post_prereg"]
    }
    sv = rows[("claude-sonnet", "vibe")]
    assert out["ScoreSonnetVibeComp"] == fmt.number(sv["composite"])
    assert out["ScoreSonnetVibeIntent"] == fmt.number(sv["intent_share"] * 100)
    cost = _fixture("usage.json")["summary_cohort_arm_role"]
    sp = next(r for r in cost if (r["cohort"], r["arm"]) == ("claude-sonnet", "spec"))
    assert out["UsdSonnetSpec"] == fmt.number(sp["cost_usd_mean"], 2)
    assert out["UsdTotalSonnetSpec"] == fmt.number(round(sp["cost_usd_sum"]))
    tok = sp["input_mean"] + sp["cache_read_mean"] + sp["cache_write_mean"] + sp["output_mean"]
    assert out["TokensSonnetSpec"] == fmt.number(tok / 1e6)
    assert out["TurnsSonnetSpec"] == "4,9"
    assert out["TurnsHaikuVibe"] == "3,0"
    assert out["TurnsSonnetAbl"] == "5,0"
    assert out["CostTotalUsd"] == "4.209"
    assert out["CostCalibrationUsd"] == "95"
    assert out["CostSupersededUsd"] == "5"
    assert out["RegUnitsSonnetSpec"] == "1"
    assert out["RegBehaviourUnitsSonnetSpec"] is not None
    assert out["Tasks"] == "3"
    assert out["RulesTasks"] == "2"
    assert out["Units"] == str(len(_fixture("trajectory.json")["effort_units"]))


def _effort(low, high, **extra):
    row = {
        "cohort": "claude-sonnet",
        "arm": "spec",
        "branch": "main",
        "minutes_low": low,
        "minutes_high": high,
    }
    return row | extra


def test_effort_midpoint():
    data = {"trajectory": {"effort_units": [_effort(10, 20), _effort(12, 30)]}}
    out = b3.numbers(data)
    # trung vị của điểm giữa từng lần chạy (15 và 21), của cận dưới (10, 12) và cận trên (20, 30)
    assert out["EffortSonnetSpecMid"] == "18,0"
    assert out["EffortSonnetSpecLo"] == "11,0"
    assert out["EffortSonnetSpecHi"] == "25,0"


def test_effort_ignores_other_branches():
    rows = [_effort(10, 20), _effort(100, 200, branch="vibe-k10")]
    assert b3.numbers({"trajectory": {"effort_units": rows}})["EffortSonnetSpecMid"] == "15,0"


def test_missing_source_gives_none(tmp_path):
    data = b3.load(tmp_path, tmp_path / "none")
    assert set(data) == {
        "analysis",
        "trajectory",
        "usage",
        "regression_classes",
        "tasks",
        "checklists",
        "cost_total",
    }
    assert all(v is None for v in data.values())
    out = b3.numbers(data)
    assert set(out) == set(b3.KEYS)
    assert all(v is None for v in out.values())


TABLE_FILES = [
    "b3_items",
    "b3_cost",
    "b3_main",
    "b3_k5",
    "b3_effort",
    "b3_quality",
    "b3_coverage",
    "b3_regression",
    "b3_sensitivity",
    "b3_tasks",
]


def _tables(data, tmp_path):
    b3.write_tables(data, tmp_path)
    return {n: (tmp_path / "tables" / f"{n}.tex").read_text(encoding="utf-8") for n in TABLE_FILES}


def test_tables_render(tmp_path):
    data = b3.load(FIX, TASKS)
    out = b3.numbers(data)
    tables = _tables(data, tmp_path)
    assert all("\\pending" not in t for t in tables.values())
    assert out["MainSonnetComp"] in tables["b3_main"]
    assert out["MainHaikuIntent"] in tables["b3_main"]
    mid, lo, hi = (out[f"EffortSonnetSpec{s}"] for s in ("Mid", "Lo", "Hi"))
    assert f"{mid} ({lo}–{hi})" in tables["b3_effort"]
    assert out["UsdSonnetSpec"] in tables["b3_effort"]
    assert out["KfiveCompLo"] in tables["b3_k5"]
    assert out["SensSonnetEqualWeights"] in tables["b3_sensitivity"]
    assert "active-sessions" in tables["b3_tasks"]
    assert "Haiku" in tables["b3_quality"]


def test_arms_without_haiku_ablation(tmp_path):
    tables = _tables(b3.load(FIX, TASKS), tmp_path)
    for name in ("b3_effort", "b3_quality", "b3_coverage", "b3_regression"):
        body = tables[name].count("\\\\") - 1  # trừ dòng tiêu đề
        assert body == 5, name


def test_coverage_uses_measured_n(tmp_path):
    rows = _tables(b3.load(FIX, TASKS), tmp_path)["b3_coverage"].splitlines()
    abl = next(r for r in rows if "Cắt bỏ hỏi đáp" in r)
    assert abl.split("&")[-1].strip().rstrip("\\ ").strip() == "2"
    sonnet_spec = next(r for r in rows if "Sonnet" in r and "Spec" in r)
    assert sonnet_spec.split("&")[-1].strip().rstrip("\\ ").strip() == "20"
    haiku_vibe = next(r for r in rows if "Haiku" in r and "Vibe" in r)
    assert haiku_vibe.split("&")[-1].strip().rstrip("\\ ").strip() == "0"
    assert "–" in haiku_vibe


def test_regression_table_counts(tmp_path):
    data = b3.load(FIX, TASKS)
    out = b3.numbers(data)
    rows = _tables(data, tmp_path)["b3_regression"].splitlines()
    row = next(r for r in rows if "Sonnet" in r and "Spec" in r)
    cells = [c.strip().rstrip("\\ ").strip() for c in row.split("&")]
    assert cells[2] == out["RegUnitsSonnetSpec"]
    assert cells[3] == out["RegBehaviourUnitsSonnetSpec"]


def test_table_pending_when_missing(tmp_path):
    tables = _tables(b3.load(tmp_path, tmp_path / "none"), tmp_path / "out")
    assert all("\\pending" in t for t in tables.values())
    only_tasks = b3.load(FIX, TASKS)
    only_tasks["analysis"] = None
    partial = _tables(only_tasks, tmp_path / "out2")
    assert "\\pending{b3_main}" in partial["b3_main"]
    assert "\\pending" not in partial["b3_tasks"]


def test_quality_headers_and_ci_format(tmp_path):
    data = b3.load(FIX, TASKS)
    out = b3.numbers(data)
    tables = _tables(data, tmp_path)
    header = tables["b3_quality"].splitlines()[2]
    assert header == (
        "Mô hình & Nhánh & Ý người dùng (\\%) & Hồi quy (\\%) & Review (1–5) & Cổng hỏng"
        " & Vi phạm mới & Điểm tổng \\\\"
    )
    assert "USD/lần chạy" in tables["b3_effort"]
    assert f"[{out['MainSonnetCompLo']}; {out['MainSonnetCompHi']}]" in tables["b3_main"]
    assert f"[{out['KfiveCompLo']}; {out['KfiveCompHi']}]" in tables["b3_k5"]


def test_quality_pending_when_static_errors_missing(tmp_path):
    data = b3.load(FIX, TASKS)
    for r in data["analysis"]["code_quality"]["components_post_prereg"]:
        del r["static_errors"]
    tables = _tables(data, tmp_path)
    assert "\\pending{b3_quality}" in tables["b3_quality"]
    assert "\\pending{b3_coverage}" in tables["b3_coverage"]


def test_task_names_escape_underscore(tmp_path):
    data = b3.load(FIX, TASKS)
    data["tasks"] = {"a_b": {"size": "M"}}
    data["trajectory"] = None
    assert "a\\_b" in _tables(data, tmp_path)["b3_tasks"]


def test_design_keys():
    a = {"primary_post_prereg": {"power": {"mde": 0.10591}, "B": 10000}}
    assert b3._design(a) == {
        "PowerMde": "10,6",
        "BootReps": "10.000",
        "CovThreshold": "90",
        "ReviewDims": "7",
    }


def _pp():
    return _fixture("analysis.json")["primary_post_prereg"]


def test_robustness_keys():
    out = b3.numbers(b3.load(FIX, TASKS))
    pp = _pp()
    for c, blk in (("Sonnet", "sensitivity"), ("Haiku", "haiku_sensitivity")):
        loo = pp[blk]["leave_one_out"]
        assert out[f"Loo{c}MinLower"] == fmt.signed(loo["min_lower"])
        assert out[f"Loo{c}MinTask"] == loo["min_task"]
        assert out[f"Loo{c}TopTwo"] == fmt.signed(loo["top_two"]["estimate"])
        assert out[f"Loo{c}TopTwoLower"] == fmt.signed(loo["top_two"]["lower_one_sided_95"])
        sf = pp[blk]["sign_flip_exact"]
        assert out[f"Perm{c}CompP"] == fmt.number(sf["composite"]["p"], 3)
        assert out[f"Perm{c}IntentP"] == fmt.number(sf["intent"]["p"], 3)
    assert out["LooSonnetMinTask"] == "content-quotas"


def test_items_and_calibration_from_task_files():
    out = b3.numbers(b3.load(FIX, TASKS))
    assert (out["ItemsTotal"], out["ItemsSmoke"], out["ItemsHeldout"]) == ("12", "4", "8")
    assert (out["ItemsMin"], out["ItemsMax"]) == ("3", "5")
    assert (out["CalibTasks"], out["CalibMutants"], out["CalibAlternatives"]) == ("2", "6", "4")


def test_cost_split_workflow_and_grading():
    out = b3.numbers(b3.load(FIX, TASKS))
    # agent 10b + simuser b + smoke 0.5b (no smoke row on admin-console spec), b = 1, 3, 8
    assert out["UsdWorkflowSonnetSpecMean"] == "45,50"
    assert out["UsdWorkflowSonnetSpecMedian"] == "33,00"
    assert out["UsdWorkflowSonnetVibeMean"] == "46,00"
    # tester 2b + checker b + reviewer 0.25b; the "all" row is never added
    assert out["UsdGradingSonnetSpecMean"] == "13,00"
    assert out["UsdGradingSonnetSpecMedian"] == "9,75"
    assert out["UsdGradingHaikuVibeMedian"] == "9,75"


def test_wrote_tests_and_ablation_minus_vibe():
    a = _fixture("analysis.json")
    out = b3.numbers(b3.load(FIX, TASKS))
    rate = a["descriptives"]["claude-sonnet/spec"]["process"]["wrote_tests_rate"]
    assert out["WroteTestsSonnetSpec"] == fmt.number(rate * 100, 0)
    rows = {(r["cohort"], r["arm"]): r for r in a["code_quality"]["components_post_prereg"]}
    diff = (
        rows[("claude-sonnet", "ablation")]["composite"]
        - rows[("claude-sonnet", "vibe")]["composite"]
    )
    assert out["AblMinusVibe"] == fmt.signed(diff)


def test_item_kind_keys_and_table(tmp_path):
    data = b3.load(FIX, TASKS)
    out = b3.numbers(data)
    ik = _pp()["item_kinds"]
    assert out["KindSonnetSpecDenied"] == fmt.number(
        ik["claude-sonnet"]["spec"]["kind"]["denied"]["rate"] * 100
    )
    assert out["KindHaikuVibeHeldout"] == fmt.number(
        ik["claude-haiku"]["vibe"]["visibility"]["heldout"]["rate"] * 100
    )
    t = _tables(data, tmp_path)["b3_items"]
    assert "\\pending" not in t
    row = next(r for r in t.splitlines() if r.startswith("Từ chối đúng quy tắc"))
    cells = [c.strip().rstrip("\\ ").strip() for c in row.split("&")]
    cols = ("SonnetSpec", "SonnetVibe", "SonnetAbl", "HaikuSpec", "HaikuVibe")
    assert cells[1:] == [out[f"Kind{k}Denied"] for k in cols]
    assert t.count("\\\\") == 2 + 7  # two header lines, five kinds and two visibilities


def test_cost_table_and_sensitivity_labels(tmp_path):
    data = b3.load(FIX, TASKS)
    out = b3.numbers(data)
    tables = _tables(data, tmp_path)
    cost = tables["b3_cost"]
    row = next(r for r in cost.splitlines() if r.startswith("Sonnet & Spec"))
    cells = [c.strip().rstrip("\\ ").strip() for c in row.split("&")]
    assert cells[2:] == [out[f"Usd{w}SonnetSpec{s}"] for w in ("Workflow", "Grading")
                         for s in ("Mean", "Median")]  # fmt: skip
    sens = tables["b3_sensitivity"]
    for label in ("Trọng số bằng nhau", "Bỏ lần chạy bị dùng thử khi agent còn chờ việc nền",
                  "Chấm khi không chạy tiến trình nền agent thêm",
                  "Bỏ nhiệm vụ có tiến trình nền"):  # fmt: skip
        assert label in sens, label
    assert "ghi chồng" not in sens and "SensSonnetNoDisrupted" not in out


def test_headers_use_model_and_run_terms(tmp_path):
    tables = _tables(b3.load(FIX, TASKS), tmp_path)
    assert not any("Cohort" in t for t in tables.values())
    assert all("Mô hình" in tables[n] for n in ("b3_main", "b3_effort", "b3_quality",
                                                "b3_coverage", "b3_regression", "b3_sensitivity",
                                                "b3_cost"))  # fmt: skip
    assert "Độ phủ phần mã mới" in tables["b3_coverage"]
    assert "Diff coverage" not in tables["b3_coverage"]
    reg = tables["b3_regression"]
    assert "Lần chạy có test trượt" in reg and "Lần chạy có loại (b)" in reg
    assert not any("lượt chạy" in t.lower() for t in tables.values())
