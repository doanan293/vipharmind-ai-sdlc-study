"""Số liệu của thực nghiệm B3 (spec và vibe, hai cohort), từ các tệp phân tích ở `b3_root`."""

import json
import statistics
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from report_data import fmt
from report_data.build import Numbers, _group, _pending_table, _tabular

# (tên trong khóa, cohort trong dữ liệu, [(tên nhánh trong khóa, nhánh trong dữ liệu)])
COHORTS = [
    ("Sonnet", "claude-sonnet", [("Spec", "spec"), ("Vibe", "vibe"), ("Abl", "ablation")]),
    ("Haiku", "claude-haiku", [("Spec", "spec"), ("Vibe", "vibe")]),
]
CELLS = [(c, cid, a, aid) for c, cid, arms in COHORTS for a, aid in arms]
SENSITIVITY = {
    "EqualWeights": "composite_equal_weights",
    "NoWaitingSmoke": "without_waiting_smoke_units",
    "BeforeWorkerFix": "before_worker_fix",
    "NoWorkerFixTask": "without_worker_fix_task",
}
COST_FIELDS = {
    "CostMainUsd": "main_usd",
    "CostSnapshotUsd": "snapshot_usd",
    "CostPilotUsd": "pilot_usd",
    "CostCalibrationUsd": "calibration_usd",
    "CostSupersededUsd": "superseded_usd",
    "CostTotalUsd": "total_usd",
}
FILES = {
    "analysis": "analysis.json",
    "trajectory": "trajectory.json",
    "usage": "usage.json",
    "regression_classes": "regression-classes.json",
    "cost_total": "cost-total.json",
}


def load(b3_root: Path, tasks_dir: Path) -> dict[str, Any]:
    """Đọc các tệp nguồn; thiếu tệp thì giá trị là None."""
    out: dict[str, Any] = {
        key: json.loads((b3_root / name).read_text()) if (b3_root / name).exists() else None
        for key, name in FILES.items()
    }
    tomls = sorted(tasks_dir.glob("*/task.toml")) if tasks_dir.is_dir() else []
    out["tasks"] = {p.parent.name: tomllib.loads(p.read_text()) for p in tomls} or None
    lists = sorted(tasks_dir.glob("*/checklist.toml")) if tasks_dir.is_dir() else []
    out["checklists"] = {p.parent.name: _checklist(p) for p in lists} or None
    return out


def _checklist(path: Path) -> dict[str, Any]:
    """Mục checklist (loại, hiển thị) và kết quả hiệu chỉnh bộ chấm của một nhiệm vụ."""
    items = [
        {"kind": i.get("kind"), "visibility": i.get("visibility")}
        for i in tomllib.loads(path.read_text())["item"]
        if i.get("label", "intent") == "intent"
    ]
    report = path.parent / "calibration" / "report.json"
    calib = None
    if report.exists():
        doc = json.loads(report.read_text())
        names = list(doc.get("results") or {})
        calib = {
            "ok": bool(doc.get("ok")),
            "mutants": sum(n.startswith("mutant-") for n in names),
            "alternatives": sum(n.startswith("alt-") for n in names),
        }
    return {"items": items, "calibration": calib}


# --- phép so chính, sau 5 lượt, cắt bỏ, H2, độ nhạy ----------------------------------------------


def _test(t: dict[str, Any], prefix: str, lower: bool = True) -> Numbers:
    out = {
        prefix: fmt.signed(t["estimate"]),
        prefix + "Lo": fmt.signed(t["ci95_low"]),
        prefix + "Hi": fmt.signed(t["ci95_high"]),
    }
    if lower:
        out[prefix + "Lower"] = fmt.signed(t["lower_one_sided_95"])
    return out


MEASURES = ("Comp", "Intent")
MAIN_KEYS = [
    f"Main{c}{m}{s}"
    for c in ("Sonnet", "Haiku")
    for m in MEASURES
    for s in ("", "Lo", "Hi", "P", "Lower")
] + ["MainNTasks"]


def _main(a: dict[str, Any]) -> Numbers:
    pp = a["primary_post_prereg"]
    tests = {
        ("Sonnet", "Comp"): pp,
        ("Sonnet", "Intent"): pp["sensitivity"]["composite_intent_only"],
        ("Haiku", "Comp"): pp["haiku"],
        ("Haiku", "Intent"): pp["haiku_sensitivity"]["composite_intent_only"],
    }
    out: Numbers = {"MainNTasks": fmt.number(pp["n_tasks"])}
    for (c, m), t in tests.items():
        out |= _test(t, f"Main{c}{m}")
        out[f"Main{c}{m}P"] = fmt.pvalue(t["p"])
    return out


KFIVE_KEYS = [f"Kfive{m}{s}" for m in MEASURES for s in ("", "Lo", "Hi")]


def _kfive(a: dict[str, Any]) -> Numbers:
    out = _test(a["primary_prereg"], "KfiveComp", lower=False)
    return out | _test(a["sensitivity"]["composite_intent_only"], "KfiveIntent", lower=False)


ABL_KEYS = [
    "AblComp",
    "AblCompLo",
    "AblCompHi",
    "AblCompLower",
    "HtwoComp",
    "HtwoCompLo",
    "HtwoCompHi",
]


def _abl_h2(a: dict[str, Any]) -> Numbers:
    pp = a["primary_post_prereg"]
    out = _test(pp["spec_vs_ablation_one_shot"], "AblComp")
    return out | _test(pp["h2"], "HtwoComp", lower=False)


SENS_KEYS = [
    f"Sens{c}{n}{s}" for c in ("Sonnet", "Haiku") for n in SENSITIVITY for s in ("", "Lower", "N")
]


def _sensitivity(a: dict[str, Any]) -> Numbers:
    pp = a["primary_post_prereg"]
    out: Numbers = {}
    for c, block in (("Sonnet", pp["sensitivity"]), ("Haiku", pp["haiku_sensitivity"])):
        for name, key in SENSITIVITY.items():
            t = block[key]
            out[f"Sens{c}{name}"] = fmt.signed(t["estimate"])
            out[f"Sens{c}{name}Lower"] = fmt.signed(t["lower_one_sided_95"])
            out[f"Sens{c}{name}N"] = fmt.number(t["n_tasks"])
    return out


BLOCKS = (("Sonnet", "sensitivity"), ("Haiku", "haiku_sensitivity"))
ROBUST_KEYS = [
    f"{k}{c}{s}"
    for c, _ in BLOCKS
    for k, s in (
        ("Loo", "MinLower"),
        ("Loo", "MinTask"),
        ("Loo", "MinEstimate"),
        ("Loo", "TopTwo"),
        ("Loo", "TopTwoLower"),
        ("Perm", "CompP"),
        ("Perm", "IntentP"),
    )
]


def _robust(a: dict[str, Any]) -> Numbers:
    """Bỏ từng nhiệm vụ, bỏ hai nhiệm vụ chênh dương lớn nhất, phép hoán vị dấu chính xác."""
    pp = a["primary_post_prereg"]
    out: Numbers = {}
    for c, blk in BLOCKS:
        loo, sf = pp[blk]["leave_one_out"], pp[blk]["sign_flip_exact"]
        out[f"Loo{c}MinLower"] = fmt.signed(loo["min_lower"])
        out[f"Loo{c}MinTask"] = loo["min_task"]
        out[f"Loo{c}MinEstimate"] = fmt.signed(loo["min_estimate"])
        out[f"Loo{c}TopTwo"] = fmt.signed(loo["top_two"]["estimate"])
        out[f"Loo{c}TopTwoLower"] = fmt.signed(loo["top_two"]["lower_one_sided_95"])
        out[f"Perm{c}CompP"] = fmt.pvalue(sf["composite"]["p"])
        out[f"Perm{c}IntentP"] = fmt.pvalue(sf["intent"]["p"])
    return out


# loại mục checklist trong analysis.json -> tên trong khóa, nhãn hàng của bảng b3_items
KINDS = [
    ("kind", "denied", "Denied", "Từ chối đúng quy tắc"),
    ("kind", "allowed", "Allowed", "Cho phép đúng"),
    ("kind", "text_present", "TextPresent", "Hiện đúng nội dung"),
    ("kind", "persists", "Persists", "Còn sau khi tải lại"),
    ("kind", "other", "Other", "Không hiện nội dung cấm và loại khác"),
    ("visibility", "smoke", "Smoke", "Mục dùng thử"),
    ("visibility", "heldout", "Heldout", "Mục giữ kín"),
]
KIND_KEYS = [f"Kind{c}{a}{k}" for c, _, a, _ in CELLS for _, _, k, _ in KINDS]


def _kinds(a: dict[str, Any]) -> Numbers:
    """Tỉ lệ mục đạt (%) theo loại mục, gộp mọi mục của các cây mã trong phép so chính."""
    ik = a["primary_post_prereg"]["item_kinds"]
    out: Numbers = {}
    for c, cid, arm, aid in CELLS:
        cell = ik.get(cid, {}).get(aid)
        for group, kind, name, _ in KINDS:
            rate = cell[group][kind]["rate"] if cell else None
            out[f"Kind{c}{arm}{name}"] = None if rate is None else fmt.number(rate * 100)
    return out


WROTE_KEYS = [f"WroteTests{c}{a}" for c, _, a, _ in CELLS] + ["AblMinusVibe"]


def _wrote_tests(a: dict[str, Any]) -> Numbers:
    """Tỉ lệ lần chạy có viết test (%), và điểm tổng cắt bỏ trừ bản vibe viết đầu ở Sonnet."""
    d = a["descriptives"]
    out: Numbers = {}
    for c, cid, arm, aid in CELLS:
        rate = (d.get(f"{cid}/{aid}") or {}).get("process", {}).get("wrote_tests_rate")
        out[f"WroteTests{c}{arm}"] = None if rate is None else fmt.number(rate * 100, 0)
    rows = {(r["cohort"], r["arm"]): r for r in a["code_quality"]["components_post_prereg"]}
    abl, vibe = rows.get(("claude-sonnet", "ablation")), rows.get(("claude-sonnet", "vibe"))
    out["AblMinusVibe"] = fmt.signed(abl["composite"] - vibe["composite"]) if abl and vibe else None
    return out


SCORE_KEYS = [f"Score{c}{a}{m}" for c, _, a, _ in CELLS for m in MEASURES]


def _score(a: dict[str, Any]) -> Numbers:
    rows = {(r["cohort"], r["arm"]): r for r in a["code_quality"]["components_post_prereg"]}
    out: Numbers = {}
    for c, cid, arm, aid in CELLS:
        r = rows.get((cid, aid))
        out[f"Score{c}{arm}Comp"] = fmt.number(r["composite"]) if r else None
        out[f"Score{c}{arm}Intent"] = fmt.number(r["intent_share"] * 100) if r else None
    return out


# --- công người ----------------------------------------------------------------------------------

EFFORT_FIELDS = {
    "Effort": ("minutes_low", "minutes_high"),
    "Owner": ("minutes_owner_low", "minutes_owner_high"),
    "Engaged": ("engaged_min_t10_low", "engaged_min_t10_high"),
}
COUNT_FIELDS = {
    "Switches": "context_switches",
    "SmokeRounds": "smoke_rounds",
    "FeedbackRounds": "feedback_rounds",
}


def _cell_rows(rows: list[dict[str, Any]], cid: str, aid: str) -> list[dict[str, Any]]:
    return [r for r in rows if r["cohort"] == cid and r["arm"] == aid and r.get("branch") == "main"]


def _median(values: list[float]) -> str | None:
    return fmt.number(float(statistics.median(values))) if values else None


def _column(rows: list[dict[str, Any]], key: str) -> list[float]:
    return [r[key] for r in rows if r.get(key) is not None]


def _effort_group(name: str) -> tuple[list[str], Callable[[list[dict[str, Any]]], Numbers]]:
    low, high = EFFORT_FIELDS[name]
    keys = [f"{name}{c}{a}{s}" for c, _, a, _ in CELLS for s in ("Mid", "Lo", "Hi")]

    def compute(rows: list[dict[str, Any]]) -> Numbers:
        out: Numbers = {}
        for c, cid, a, aid in CELLS:
            sub = [r for r in _cell_rows(rows, cid, aid) if None not in (r.get(low), r.get(high))]
            # trung vị của điểm giữa từng lần chạy, không phải điểm giữa hai trung vị
            out[f"{name}{c}{a}Mid"] = _median([(r[low] + r[high]) / 2 for r in sub])
            out[f"{name}{c}{a}Lo"] = _median(_column(sub, low))
            out[f"{name}{c}{a}Hi"] = _median(_column(sub, high))
        return out

    return keys, compute


COUNT_KEYS = [f"{n}{c}{a}" for n in COUNT_FIELDS for c, _, a, _ in CELLS]


def _counts(rows: list[dict[str, Any]]) -> Numbers:
    return {
        f"{name}{c}{a}": _median(_column(_cell_rows(rows, cid, aid), field))
        for name, field in COUNT_FIELDS.items()
        for c, cid, a, aid in CELLS
    }


TURNS_KEYS = [f"Turns{c}{a}" for c, _, a, _ in CELLS]


def _turns(a: dict[str, Any]) -> Numbers:
    """Số lượt người (trung bình, bản sau 5 lượt hoàn tất) từ `descriptives`."""
    d = a["descriptives"]
    return {
        f"Turns{c}{arm}": fmt.number(d[f"{cid}/{aid}"]["human_turns_mean"])
        if f"{cid}/{aid}" in d
        else None
        for c, cid, arm, aid in CELLS
    }


# --- chi phí coding agent ------------------------------------------------------------------------

USAGE_KEYS = [f"{n}{c}{a}" for n in ("Tokens", "Usd", "UsdTotal") for c, _, a, _ in CELLS]
# input + cache đọc + cache ghi + output (suy nghĩ đã nằm trong output)
TOKEN_FIELDS = ("input_mean", "cache_read_mean", "cache_write_mean", "output_mean")


def _usage(rows: list[dict[str, Any]]) -> Numbers:
    by = {(r["cohort"], r["arm"]): r for r in rows if r["role"] == "all"}
    out: Numbers = {}
    for c, cid, a, aid in CELLS:
        r = by.get((cid, aid))
        out[f"Tokens{c}{a}"] = fmt.number(sum(r[k] for k in TOKEN_FIELDS) / 1e6) if r else None
        out[f"Usd{c}{a}"] = fmt.number(r["cost_usd_mean"], 2) if r else None
        out[f"UsdTotal{c}{a}"] = fmt.number(round(r["cost_usd_sum"])) if r else None
    return out


def _cost_total(d: dict[str, Any]) -> Numbers:
    return {key: fmt.number(round(d[field])) for key, field in COST_FIELDS.items()}


# vai trò trong usage.json: tiền coding agent của cách làm và chi phí chấm của thí nghiệm
SPLIT_ROLES = {
    "Workflow": ("agent", "simuser", "smoke"),
    "Grading": ("tester", "checker", "reviewer"),
}
SPLIT_KEYS = [
    f"Usd{w}{c}{a}{s}" for w in SPLIT_ROLES for c, _, a, _ in CELLS for s in ("Mean", "Median")
]


def _cost_split(rows: list[dict[str, Any]]) -> Numbers:
    """USD mỗi lần chạy, cộng theo nhóm vai trò rồi lấy trung bình và trung vị theo ô."""
    out: Numbers = {}
    for w, roles in SPLIT_ROLES.items():
        for c, cid, a, aid in CELLS:
            runs: dict[tuple[str, Any], float] = {}
            for r in rows:
                if (r["cohort"], r["arm"]) != (cid, aid) or r["role"] == "all":
                    continue
                key = (r["task"], r.get("rep", 0))
                runs.setdefault(key, 0.0)
                if r["role"] in roles:
                    runs[key] += r["cost_usd"] or 0.0
            vals = list(runs.values())
            out[f"Usd{w}{c}{a}Mean"] = fmt.number(statistics.mean(vals), 2) if vals else None
            out[f"Usd{w}{c}{a}Median"] = fmt.number(statistics.median(vals), 2) if vals else None
    return out


ITEMS_KEYS = ["ItemsTotal", "ItemsSmoke", "ItemsHeldout", "ItemsMin", "ItemsMax"]
CALIB_KEYS = ["CalibTasks", "CalibMutants", "CalibAlternatives"]


def _items(lists: dict[str, Any]) -> Numbers:
    per = [len(v["items"]) for v in lists.values()]
    vis = [i["visibility"] for v in lists.values() for i in v["items"]]
    return {
        "ItemsTotal": fmt.number(sum(per)),
        "ItemsSmoke": fmt.number(vis.count("smoke")),
        "ItemsHeldout": fmt.number(vis.count("heldout")),
        "ItemsMin": fmt.number(min(per)),
        "ItemsMax": fmt.number(max(per)),
    }


def _calibration(lists: dict[str, Any]) -> Numbers:
    cal = [v["calibration"] for v in lists.values() if v["calibration"]]
    return {
        "CalibTasks": fmt.number(sum(c["ok"] for c in cal)),
        "CalibMutants": fmt.number(sum(c["mutants"] for c in cal)),
        "CalibAlternatives": fmt.number(sum(c["alternatives"] for c in cal)),
    }


# --- hồi quy, chung ------------------------------------------------------------------------------

REG_KEYS = (
    [f"RegUnits{c}{a}" for c, _, a, _ in CELLS]
    + [f"RegBehaviourUnits{c}{a}" for c, _, a, _ in CELLS]
    + ["RegInterfacePct"]
)


def _unit_cell(u: dict[str, Any]) -> tuple[str, str]:
    parts = Path(u["unit"]).parts
    return parts[-4], parts[-2]  # .../runs/<cohort>/<task>/<arm>/r<rep>


def _regression(units: list[dict[str, Any]]) -> Numbers:
    cell = _unit_cell
    out: Numbers = {}
    for c, cid, a, aid in CELLS:
        mine = [u for u in units if cell(u) == (cid, aid)]
        out[f"RegUnits{c}{a}"] = fmt.number(sum(bool(u["failing"]) for u in mine))
        behaviour = sum(any(t["class"] == "behaviour" for t in u["tests"].values()) for u in mine)
        out[f"RegBehaviourUnits{c}{a}"] = fmt.number(behaviour)
    classes = [t["class"] for u in units for t in u["tests"].values()]
    out["RegInterfacePct"] = fmt.percent(classes.count("interface"), len(classes))
    return out


def _used_tasks(tasks: dict[str, Any], rows: list[dict[str, Any]] | None) -> dict[str, Any]:
    used = {r["task"] for r in rows or [] if r.get("branch") == "main" and "task" in r}
    return {k: v for k, v in tasks.items() if k in used} if used else tasks


def _tasks(tasks: dict[str, Any], rows: list[dict[str, Any]] | None) -> Numbers:
    """Chỉ tính nhiệm vụ có lần chạy (thư mục nhiệm vụ còn chứa nhiệm vụ hiệu chỉnh và thử)."""
    tasks = _used_tasks(tasks, rows)
    return {
        "Tasks": fmt.number(len(tasks)),
        "RulesTasks": fmt.number(sum(bool(t.get("rule_heavy")) for t in tasks.values())),
    }


def _units(rows: list[dict[str, Any]]) -> Numbers:
    return {"Units": fmt.number(sum(r.get("branch") == "main" for r in rows))}


DESIGN_KEYS = ["PowerMde", "BootReps", "CovThreshold", "ReviewDims"]


def _design(a: dict[str, Any]) -> Numbers:
    """Hằng số thiết kế (design §3.6, §14) và độ mạnh của phép thử chính."""
    pp = a["primary_post_prereg"]
    return {
        "PowerMde": fmt.number(pp["power"]["mde"] * 100),
        "BootReps": fmt.number(pp["B"], 0),
        "CovThreshold": "90",
        "ReviewDims": "7",
    }


def numbers(data: dict[str, Any]) -> Numbers:
    traj = (data.get("trajectory") or {}).get("effort_units")
    usage = (data.get("usage") or {}).get("summary_cohort_arm_role")
    a = data.get("analysis")
    out: Numbers = {}
    out |= _group(MAIN_KEYS, a, _main)
    out |= _group(SCORE_KEYS, a, _score)
    out |= _group(KFIVE_KEYS, a, _kfive)
    out |= _group(ABL_KEYS, a, _abl_h2)
    out |= _group(SENS_KEYS, a, _sensitivity)
    for name in EFFORT_FIELDS:
        keys, compute = _effort_group(name)
        out |= _group(keys, traj, compute)
    out |= _group(COUNT_KEYS, traj, _counts)
    out |= _group(TURNS_KEYS, a, _turns)
    out |= _group(["Units"], traj, _units)
    out |= _group(USAGE_KEYS, usage, _usage)
    out |= _group(list(COST_FIELDS), data.get("cost_total"), _cost_total)
    out |= _group(REG_KEYS, data.get("regression_classes"), _regression)
    out |= _group(["Tasks", "RulesTasks"], data.get("tasks"), lambda t: _tasks(t, traj))
    out |= _group(DESIGN_KEYS, a, _design)
    out |= _group(ROBUST_KEYS, a, _robust)
    out |= _group(KIND_KEYS, a, _kinds)
    out |= _group(WROTE_KEYS, a, _wrote_tests)
    out |= _group(SPLIT_KEYS, (data.get("usage") or {}).get("unit_rows"), _cost_split)
    lists = data.get("checklists")
    lists = _used_tasks(lists, traj) if lists else None
    out |= _group(ITEMS_KEYS, lists, _items)
    out |= _group(CALIB_KEYS, lists, _calibration)
    return out


KEYS: list[str] = (
    MAIN_KEYS
    + SCORE_KEYS
    + KFIVE_KEYS
    + ABL_KEYS
    + SENS_KEYS
    + [k for n in EFFORT_FIELDS for k in _effort_group(n)[0]]
    + COUNT_KEYS
    + TURNS_KEYS
    + ["Units"]
    + USAGE_KEYS
    + list(COST_FIELDS)
    + REG_KEYS
    + ["Tasks", "RulesTasks"]
    + DESIGN_KEYS
    + ROBUST_KEYS
    + KIND_KEYS
    + WROTE_KEYS
    + SPLIT_KEYS
    + ITEMS_KEYS
    + CALIB_KEYS
)


# --- bảng LaTeX ----------------------------------------------------------------------------------

DASH = "–"
ARM_LABEL = {"Spec": "Spec", "Vibe": "Vibe", "Abl": "Cắt bỏ hỏi đáp"}


class _Missing(Exception):
    """Một số liệu cần cho bảng chưa có; bảng thành bảng chờ."""


def _need(n: Numbers, key: str) -> str:
    value = n.get(key)
    if value is None:
        raise _Missing(key)
    return value


def _range(n: Numbers, prefix: str) -> str:
    return f"{_need(n, prefix + 'Lo')}{DASH}{_need(n, prefix + 'Hi')}"


def _ci(n: Numbers, prefix: str) -> str:
    return f"[{_need(n, prefix + 'Lo')}; {_need(n, prefix + 'Hi')}]"


def _cell_label(c: str, a: str) -> list[str]:
    return [c, ARM_LABEL[a]]


def _main_table(n: Numbers, data: dict[str, Any]) -> str:
    rows = []
    for c in ("Sonnet", "Haiku"):
        for m, label in (("Comp", "Điểm tổng"), ("Intent", "Ý người dùng")):
            k = f"Main{c}{m}"
            rows.append(
                [c, label, _need(n, k), _ci(n, k), _need(n, k + "P")],
            )
    header = ["Mô hình", "Thước đo", "Ước lượng", "KTC 95\\%", "$p$"]
    return _tabular("llrrr", header, rows)


def _k5_table(n: Numbers, data: dict[str, Any]) -> str:
    rows = [
        [label, _need(n, f"Kfive{m}"), _ci(n, f"Kfive{m}")]
        for m, label in (("Comp", "Điểm tổng"), ("Intent", "Ý người dùng"))
    ]
    return _tabular("lrr", ["Thước đo", "Ước lượng", "KTC 95\\%"], rows)


def _effort_table(n: Numbers, data: dict[str, Any]) -> str:
    rows = []
    for c, _, a, _ in CELLS:
        k = f"{c}{a}"
        rows.append(
            _cell_label(c, a)
            + [
                f"{_need(n, f'Effort{k}Mid')} ({_range(n, f'Effort{k}')})",
                f"{_need(n, f'Engaged{k}Mid')} ({_range(n, f'Engaged{k}')})",
                _need(n, f"Turns{k}"),
                _need(n, f"Usd{k}"),
            ]
        )
    header = [
        "Mô hình",
        "Nhánh",
        "Công người (phút)",
        "Phút bám máy",
        "Số lượt người",
        "USD/lần chạy",
    ]
    return _tabular("llrrrr", header, rows)


def _quality_table(n: Numbers, data: dict[str, Any]) -> str:
    comp = _quality_rows(data)
    rows = []
    for c, cid, a, aid in CELLS:
        r = comp[(cid, aid)]
        rows.append(
            _cell_label(c, a)
            + [
                fmt.number(r["intent_share"] * 100),
                fmt.number(r["regression_share"] * 100),
                fmt.number(r["review_score"], 2),
                fmt.number(r["gates_broken"], 2),
                fmt.number(r["static_errors"], 2),
                fmt.number(r["composite"]),
            ]
        )
    header = ["Mô hình", "Nhánh", "Ý người dùng (\\%)", "Hồi quy (\\%)", "Review (1–5)"]
    header += ["Cổng hỏng", "Vi phạm mới", "Điểm tổng"]
    return _tabular("llrrrrrr", header, rows)


def _quality_rows(data: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    a = data.get("analysis")
    if a is None:
        raise _Missing("analysis")
    try:
        rows = {(r["cohort"], r["arm"]): r for r in a["code_quality"]["components_post_prereg"]}
        for _, cid, _, aid in CELLS:
            r = rows[(cid, aid)]
            for k in (
                "intent_share",
                "regression_share",
                "review_score",
                "gates_broken",
                "static_errors",
            ):
                r[k]  # noqa: B018
    except KeyError as e:
        raise _Missing(str(e)) from e
    return rows


def _cov(r: dict[str, Any], key: str, scale: float = 1.0) -> str:
    return DASH if r.get(key) is None else fmt.number(r[key] * scale)


def _coverage_table(n: Numbers, data: dict[str, Any]) -> str:
    comp = _quality_rows(data)
    rows = []
    for c, cid, a, aid in CELLS:
        r = comp[(cid, aid)]
        rows.append(
            _cell_label(c, a)
            + [
                _cov(r, "cov_backend"),
                _cov(r, "cov_frontend_lines"),
                _cov(r, "cov_frontend_statements"),
                _cov(r, "cov_pass_rate", 100),
                _cov(r, "diff_cov"),
                fmt.number(r.get("n_cov") or 0),
            ]
        )
    header = ["Mô hình", "Nhánh", "Backend", "Frontend (dòng)", "Frontend (câu lệnh)"]
    header += ["Đạt 90\\%", "Độ phủ phần mã mới", "$n$"]
    return _tabular("llrrrrrr", header, rows)


def _regression_table(n: Numbers, data: dict[str, Any]) -> str:
    units = data.get("regression_classes")
    if units is None:
        raise _Missing("regression_classes")
    rows = []
    for c, cid, a, aid in CELLS:
        k = f"{c}{a}"
        classes = [
            t["class"] for u in units if _unit_cell(u) == (cid, aid) for t in u["tests"].values()
        ]
        rows.append(
            _cell_label(c, a)
            + [_need(n, f"RegUnits{k}"), _need(n, f"RegBehaviourUnits{k}")]
            + [fmt.number(classes.count(x)) for x in ("interface", "behaviour", "other")]
        )
    header = ["Mô hình", "Nhánh", "Lần chạy có test trượt", "Lần chạy có loại (b)"]
    header += ["Test loại (a)", "Test loại (b)", "Test loại (c)"]
    return _tabular("llrrrrr", header, rows)


SENS_LABEL = {
    "EqualWeights": "Trọng số bằng nhau",
    "NoWaitingSmoke": "Bỏ lần chạy bị dùng thử khi agent còn chờ việc nền",
    "BeforeWorkerFix": "Chấm khi không chạy tiến trình nền agent thêm",
    "NoWorkerFixTask": "Bỏ nhiệm vụ có tiến trình nền",
}


def _sensitivity_table(n: Numbers, data: dict[str, Any]) -> str:
    rows = []
    for c in ("Sonnet", "Haiku"):
        for name, label in SENS_LABEL.items():
            k = f"Sens{c}{name}"
            rows.append([c, label, _need(n, k), _need(n, k + "Lower"), _need(n, k + "N")])
    header = ["Mô hình", "Phân tích độ nhạy", "Ước lượng", "Cận dưới 95\\%", "$n$ nhiệm vụ"]
    return _tabular("llrrr", header, rows)


ITEM_COLUMNS = [("Sonnet", "Spec"), ("Sonnet", "Vibe"), ("Sonnet", "Abl")]
ITEM_COLUMNS += [("Haiku", "Spec"), ("Haiku", "Vibe")]


def _items_table(n: Numbers, data: dict[str, Any]) -> str:
    """Tỉ lệ mục đạt (%) theo loại mục; cột là các ô của phép so chính."""
    rows = [
        [label] + [_need(n, f"Kind{c}{a}{name}") for c, a in ITEM_COLUMNS]
        for _, _, name, label in KINDS
    ]
    top = "& \\multicolumn{3}{c}{Sonnet} & \\multicolumn{2}{c}{Haiku} \\\\"
    rule = "\\cmidrule(lr){2-4}\\cmidrule(lr){5-6}"
    header = ["Loại mục", "Spec", "Vibe bản đầu", "Cắt bỏ hỏi đáp", "Spec", "Vibe bản đầu"]
    lines = ["\\begin{tabular}{lrrrrr}", "\\toprule", top, rule, " & ".join(header) + " \\\\"]
    lines += ["\\midrule"]
    lines += [" & ".join(r) + " \\\\" for r in rows[:5]]
    lines += ["\\midrule"]
    lines += [" & ".join(r) + " \\\\" for r in rows[5:]]
    lines += ["\\bottomrule", "\\end{tabular}", ""]
    return "\n".join(lines)


def _cost_table(n: Numbers, data: dict[str, Any]) -> str:
    """USD mỗi lần chạy: tiền coding agent của cách làm (agent, người dùng giả lập, dùng thử)
    và chi phí chấm (tester, checker, reviewer), trung bình và trung vị."""
    rows = []
    for c, _, a, _ in CELLS:
        k = f"{c}{a}"
        rows.append(
            _cell_label(c, a)
            + [_need(n, f"Usd{w}{k}{s}") for w in SPLIT_ROLES for s in ("Mean", "Median")]
        )
    header = ["Mô hình", "Nhánh", "Cách làm, TB", "Cách làm, trung vị", "Chấm, TB"]
    header += ["Chấm, trung vị"]
    return _tabular("llrrrr", header, rows)


def _tasks_table(n: Numbers, data: dict[str, Any]) -> str:
    tasks = data.get("tasks")
    if tasks is None:
        raise _Missing("tasks")
    traj = (data.get("trajectory") or {}).get("effort_units")
    rows = [
        [
            name.replace("_", "\\_"),
            str(t.get("size", DASH)),
            "có" if t.get("rule_heavy") else "không",
        ]
        for name, t in sorted(_used_tasks(tasks, traj).items())
    ]
    return _tabular("lcc", ["Nhiệm vụ", "Cỡ", "Nặng quy tắc"], rows)


def _per_task_table(n: Numbers, data: dict[str, Any]) -> str:
    """Điểm tổng từng nhiệm vụ (0–100): spec hoàn tất và bản vibe viết đầu, ở Sonnet và Haiku.
    Dùng cho slide dự phòng; báo cáo không in bảng này."""
    pp = (data.get("analysis") or {}).get("primary_post_prereg") or {}
    sonnet = {r["task"]: r for r in pp.get("per_task") or []}
    haiku = {r["task"]: r for r in (pp.get("haiku") or {}).get("per_task") or []}
    if not sonnet:
        raise _Missing("per_task")

    def cell(r: dict[str, Any] | None, arm: str) -> str:
        return DASH if r is None or r.get(arm) is None else fmt.number(r[arm], 1)

    rows = [
        [t.replace("_", "\\_"), cell(sonnet[t], "spec"), cell(sonnet[t], "vibe"),
         cell(haiku.get(t), "spec"), cell(haiku.get(t), "vibe")]
        for t in sorted(sonnet)
    ]  # fmt: skip
    header = ["Nhiệm vụ", "Sonnet spec", "Sonnet vibe", "Haiku spec", "Haiku vibe"]
    return _tabular("lrrrr", header, rows)


TABLES: dict[str, tuple[int, Callable[[Numbers, dict[str, Any]], str]]] = {
    "b3_main": (5, _main_table),
    "b3_k5": (3, _k5_table),
    "b3_effort": (6, _effort_table),
    "b3_quality": (8, _quality_table),
    "b3_coverage": (8, _coverage_table),
    "b3_regression": (7, _regression_table),
    "b3_sensitivity": (5, _sensitivity_table),
    "b3_tasks": (3, _tasks_table),
    "b3_items": (6, _items_table),
    "b3_cost": (6, _cost_table),
    "b3_per_task": (5, _per_task_table),
}


def write_tables(data: dict[str, Any], out: Path) -> None:
    """Ghi các bảng B3 vào `out/tables`; thiếu nguồn thì bảng chờ `\\pending`."""
    n = numbers(data)
    (out / "tables").mkdir(parents=True, exist_ok=True)
    for name, (ncols, render) in TABLES.items():
        try:
            text = render(n, data)
        except _Missing:
            text = _pending_table(name, ncols)
        (out / "tables" / f"{name}.tex").write_text(text, encoding="utf-8")
