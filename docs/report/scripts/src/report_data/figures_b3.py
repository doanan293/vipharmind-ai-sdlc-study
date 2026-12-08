"""Hình của thực nghiệm B3, nhãn tiếng Việt. Vẽ từ dict do `b3.load` trả về, dùng lại các hàm của
`b3` để giá trị trên hình bằng giá trị trong bảng. Mỗi hình ghi `.pdf` (báo cáo) và `.png` 200 dpi
(slide). Thiếu nguồn dữ liệu thì hình chỉ có dòng "Chưa có dữ liệu"."""

import statistics
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter

from report_data import b3, fmt

SPEC, VIBE, ABL = "#1f5fbf", "#e07b1a", "#6b7280"
INK, MUTED, GRID = "#111111", "#4b5563", "#e5e7eb"
ARM_COLOR = {"Spec": SPEC, "Vibe": VIBE, "Abl": ABL}
ARM_NAME = {"Spec": "Spec", "Vibe": "Vibe", "Abl": "Cắt bỏ hỏi đáp"}
COHORT_ID = {"Sonnet": "claude-sonnet", "Haiku": "claude-haiku"}
COHORT_MARK = {"Sonnet": "o", "Haiku": "s"}
HATCH = {"Sonnet": "", "Haiku": "///"}
MEASURE_NAME = {"Comp": "Điểm tổng", "Intent": "Ý người dùng"}
DPI = 200
FS = 14

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": FS,
        "axes.unicode_minus": True,
        "pdf.fonttype": 42,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
    }
)


def _num(x: float, decimals: int = 1) -> str:
    return fmt.number(float(x), decimals)


def _comma_axis(axis, decimals: int = 0) -> None:
    axis.set_major_formatter(FuncFormatter(lambda v, _: _num(v, decimals).replace("-", "−")))


def _style(ax, grid: str = "y") -> None:
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=INK, labelsize=FS)
    ax.set_axisbelow(True)
    ax.grid(axis=grid, color=GRID, linewidth=0.8)


def _save(fig, out_dir: Path, name: str) -> list[Path]:
    paths = []
    for ext, kw in (("pdf", {}), ("png", {"dpi": DPI})):
        p = out_dir / f"{name}.{ext}"
        fig.savefig(
            p, bbox_inches="tight", metadata={"CreationDate": None} if ext == "pdf" else None, **kw
        )
        paths.append(p)
    plt.close(fig)
    return paths


def _placeholder(out_dir: Path, name: str) -> list[Path]:
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.axis("off")
    ax.text(0.5, 0.5, "Chưa có dữ liệu", ha="center", va="center", fontsize=FS, color=MUTED)
    return _save(fig, out_dir, name)


# --- dữ liệu cho từng hình ----------------------------------------------------------------------


def main_effect_rows(data: dict[str, Any]) -> list[tuple[str, str, float, float, float]] | None:
    """(cohort, thước đo, ước lượng, KTC thấp, KTC cao) theo thứ tự hiển thị."""
    a = data.get("analysis")
    if not a:
        return None
    pp = a["primary_post_prereg"]
    tests = {
        ("Sonnet", "Comp"): pp,
        ("Sonnet", "Intent"): pp["sensitivity"]["composite_intent_only"],
        ("Haiku", "Comp"): pp["haiku"],
        ("Haiku", "Intent"): pp["haiku_sensitivity"]["composite_intent_only"],
    }
    return [(c, m, t["estimate"], t["ci95_low"], t["ci95_high"]) for (c, m), t in tests.items()]


def per_task_rows(data: dict[str, Any]) -> list[tuple[str, float, float | None]] | None:
    """(nhiệm vụ, hiệu số Sonnet, hiệu số Haiku), spec trừ bản vibe viết đầu,
    sắp giảm dần theo Sonnet.
    Cả hai cohort lấy từ `per_task` của phân tích; Haiku thiếu thì tính từ `summary`."""
    a, traj = data.get("analysis"), data.get("trajectory")
    pp = (a or {}).get("primary_post_prereg", {})
    sonnet = pp.get("per_task")
    if not sonnet:
        return None
    haiku = {r["task"]: r["diff"] for r in pp.get("haiku", {}).get("per_task") or []}
    if not haiku:  # phân tích chưa ghi per_task của Haiku: tính từ summary
        haiku = {
            r["task"]: r["spec_final"] - r["vibe_one_shot"]
            for r in (traj or {}).get("summary", [])
            if r["cohort"] == COHORT_ID["Haiku"]
            and r.get("spec_final") is not None
            and r.get("vibe_one_shot") is not None
        }
    rows = [(r["task"], r["diff"], haiku.get(r["task"])) for r in sonnet]
    return sorted(rows, key=lambda r: -r[1])


def trajectory_series(data: dict[str, Any]) -> dict[str, list[list[float]]] | None:
    """Điểm vibe theo từng lần chạy, mỗi phần tử là điểm sau từng vòng (vòng 0 là lần viết đầu);
    lần chạy đã xong giữ điểm cuối cho đến vòng dài nhất."""
    rows = (data.get("trajectory") or {}).get("trajectory")
    if not rows:
        return None
    out: dict[str, list[list[float]]] = {}
    for cid in COHORT_ID.values():
        units: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for r in rows:
            if r["cohort"] == cid and r["arm"] == "vibe" and r.get("branch") == "main":
                units.setdefault((r["task"], r["rep"]), []).append(r)
        seqs = [
            [x["composite"] for x in sorted(u, key=lambda x: x["reply"])] for u in units.values()
        ]
        longest = max((len(s) for s in seqs), default=0)
        out[cid] = [s + [s[-1]] * (longest - len(s)) for s in seqs]
    return out


def spec_reference(data: dict[str, Any]) -> dict[str, float]:
    rows = (data.get("trajectory") or {}).get("summary", [])
    return {
        cid: statistics.median(r["spec_final"] for r in rows if r["cohort"] == cid)
        for cid in COHORT_ID.values()
        if any(r["cohort"] == cid for r in rows)
    }


def effort_values(
    data: dict[str, Any], name: str
) -> dict[tuple[str, str], tuple[float, float, float]]:
    """(cohort, nhánh) -> (Mid, Lo, Hi) cho `Effort` hoặc `Engaged`, cùng phép tính với bảng."""
    rows = (data.get("trajectory") or {}).get("effort_units")
    if not rows:
        return {}
    low, high = b3.EFFORT_FIELDS[name]
    out = {}
    for c, cid, a, aid in b3.CELLS:
        sub = [r for r in b3._cell_rows(rows, cid, aid) if None not in (r.get(low), r.get(high))]
        if sub:
            out[(c, a)] = (
                float(statistics.median((r[low] + r[high]) / 2 for r in sub)),
                float(statistics.median(r[low] for r in sub)),
                float(statistics.median(r[high] for r in sub)),
            )
    return out


QUALITY = [
    ("composite", "Điểm tổng (0–100)", 1),
    ("intent_share", "Ý người dùng (%)", 100),
    ("regression_share", "Hồi quy (%)", 100),
    ("review_score", "Review (1–5)", 1),
    ("gates_broken", "Cổng hỏng (trung bình mỗi lần chạy)", 1),
    ("static_errors", "Vi phạm tĩnh (trung bình mỗi lần chạy)", 1),
]


def quality_values(data: dict[str, Any]) -> dict[tuple[str, str], dict[str, float]]:
    a = data.get("analysis")
    if not a:
        return {}
    rows = {(r["cohort"], r["arm"]): r for r in a["code_quality"]["components_post_prereg"]}
    return {(c, arm): rows[(cid, aid)] for c, cid, arm, aid in b3.CELLS if (cid, aid) in rows}


# --- hình -----------------------------------------------------------------------------------------


def _main_effects(data: dict[str, Any], out_dir: Path) -> list[Path]:
    rows = main_effect_rows(data)
    if rows is None:
        return _placeholder(out_dir, "main_effects")
    fig, ax = plt.subplots(figsize=(12, 5.2))
    _style(ax, "x")
    ax.axvline(0, color=INK, linewidth=1.2)
    n = len(rows)
    hi_max = max(r[4] for r in rows)
    lo_min = min(0, min(r[3] for r in rows))
    pad = (hi_max - lo_min) * 0.42
    for i, (c, m, est, lo, hi) in enumerate(rows):
        y = n - 1 - i
        ax.plot([lo, hi], [y, y], color=SPEC, linewidth=3, solid_capstyle="round")
        ax.scatter(
            [est], [y], s=170, marker=COHORT_MARK[c], color=SPEC if m == "Comp" else "white",
            edgecolors=SPEC, linewidths=2.5, zorder=3,
        )  # fmt: skip
        ax.text(
            hi + (hi_max - lo_min) * 0.025, y,
            f"{fmt.signed(est)}  [{fmt.signed(lo)}; {fmt.signed(hi)}]",
            va="center", fontsize=FS, color=INK,
        )  # fmt: skip
    ax.set_yticks(range(n))
    ax.set_yticklabels([f"{c}, {MEASURE_NAME[m].lower()}" for c, m, *_ in reversed(rows)])
    ax.set_xlim(lo_min - (hi_max - lo_min) * 0.05, hi_max + pad)
    ax.set_ylim(-0.6, n - 0.4)
    _comma_axis(ax.xaxis)
    ax.set_xlabel("Hiệu số điểm, spec trừ bản vibe viết đầu (điểm), KTC 95%", color=INK)
    return _save(fig, out_dir, "main_effects")


def _per_task_diff(data: dict[str, Any], out_dir: Path) -> list[Path]:
    rows = per_task_rows(data)
    if rows is None:
        return _placeholder(out_dir, "per_task_diff")
    n = len(rows)
    fig, axes = plt.subplots(1, 2, figsize=(13, 0.40 * n + 1.6), sharey=True)
    ys = list(range(n))[::-1]
    for ax, (cohort, idx) in zip(axes, (("Sonnet", 1), ("Haiku", 2)), strict=True):
        _style(ax, "x")
        ax.axvline(0, color=INK, linewidth=1.2)
        vals = [r[idx] for r in rows]
        for y, v in zip(ys, vals, strict=True):
            if v is None:
                ax.text(0.01, y, "không có dữ liệu", transform=ax.get_yaxis_transform(),
                        va="center", fontsize=FS - 2, color=MUTED)  # fmt: skip
            elif abs(v) < 0.05:
                ax.text(0, y, "0", ha="center", va="center", fontsize=FS - 2, color=INK,
                        bbox={"fc": "white", "ec": "none", "pad": 1})  # fmt: skip
            else:
                ax.barh(y, v, color=SPEC if v >= 0 else VIBE, height=0.7)
        ax.set_title(cohort, fontsize=FS + 2, color=INK, loc="left")
        ax.set_xlabel("Spec trừ vibe (điểm)")
        _comma_axis(ax.xaxis)
        ax.set_ylim(-0.6, n - 0.4)
    axes[0].set_yticks(ys)
    axes[0].set_yticklabels([r[0] for r in rows], fontsize=14)
    lo = min(0, *(v for r in rows for v in r[1:] if v is not None))
    hi = max(0, *(v for r in rows for v in r[1:] if v is not None))
    for ax in axes:
        ax.set_xlim(lo * 1.08, hi * 1.08)
    fig.legend(
        handles=[Patch(color=SPEC, label="Spec tốt hơn"), Patch(color=VIBE, label="Vibe tốt hơn")],
        loc="lower center", ncol=2, frameon=False, fontsize=FS, bbox_to_anchor=(0.5, -0.04),
    )  # fmt: skip
    fig.tight_layout()
    fig.suptitle("Sắp theo hiệu số của Sonnet, giảm dần", fontsize=FS, color=MUTED, y=1.0)
    return _save(fig, out_dir, "per_task_diff")


def _trajectory(data: dict[str, Any], out_dir: Path) -> list[Path]:
    series = trajectory_series(data)
    if series is None:
        return _placeholder(out_dir, "trajectory")
    ref = spec_reference(data)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4), sharey=True)
    for ax, (cohort, cid) in zip(axes, COHORT_ID.items(), strict=True):
        _style(ax, "y")
        units = series[cid]
        longest = max((len(u) for u in units), default=0)
        for u in units:
            ax.plot(range(len(u)), u, color=VIBE, alpha=0.2, linewidth=1.4)
        med = [statistics.median(u[k] for u in units) for k in range(longest)]
        ax.plot(range(longest), med, color=VIBE, linewidth=3.5, marker=COHORT_MARK[cohort],
                markersize=9, label="Vibe, trung vị", zorder=4)  # fmt: skip
        if cid in ref:
            ax.axhline(ref[cid], color=SPEC, linewidth=2.5, linestyle="--",
                       label="Spec hoàn tất, trung vị điểm cuối", zorder=2)  # fmt: skip
        ax.set_title(cohort, fontsize=FS + 2, color=INK, loc="left")
        ax.set_xlabel("Vòng phản hồi (0 là lần viết đầu)")
        ax.set_xticks(range(longest))
        _comma_axis(ax.yaxis)
    axes[0].set_ylabel("Điểm tổng (0–100)")
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=2, frameon=False, fontsize=FS,
               bbox_to_anchor=(0.5, -0.06))  # fmt: skip
    fig.text(0.5, -0.12, "Lần chạy đã xong giữ điểm cuối ở các vòng sau", ha="center",
             fontsize=FS - 1, color=MUTED)  # fmt: skip
    fig.tight_layout()
    return _save(fig, out_dir, "trajectory")


def _effort(data: dict[str, Any], out_dir: Path) -> list[Path]:
    panels = [("Effort", "Công người (phút)"), ("Engaged", "Phút bám máy")]
    vals = [effort_values(data, k) for k, _ in panels]
    if not vals[0]:
        return _placeholder(out_dir, "effort")
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4))
    for ax, v, (_, title) in zip(axes, vals, panels, strict=True):
        _style(ax, "y")
        x, centers = 0.0, {}
        ymax = max(t[2] for t in v.values())
        for c, _, a, _ in b3.CELLS:
            if (c, a) not in v:
                continue
            if c not in centers:
                centers[c] = []
                if len(centers) > 1:
                    x += 0.6
            mid, lo, hi = v[(c, a)]
            ax.bar(
                x,
                mid,
                width=0.8,
                color=ARM_COLOR[a],
                hatch=HATCH[c],
                edgecolor="white",
                linewidth=0,
            )
            ax.plot([x, x], [lo, hi], color=INK, linewidth=2.5, solid_capstyle="butt")
            ax.plot([x - 0.15, x + 0.15], [lo, lo], color=INK, linewidth=2.5)
            ax.plot([x - 0.15, x + 0.15], [hi, hi], color=INK, linewidth=2.5)
            ax.text(
                x,
                hi + ymax * 0.015,
                _num(mid),
                ha="center",
                va="bottom",
                fontsize=FS - 1,
                color=INK,
            )
            centers[c].append(x)
            x += 1.0
        ax.set_xticks([sum(p) / len(p) for p in centers.values()])
        ax.set_xticklabels(list(centers))
        ax.set_title(title, fontsize=FS + 2, color=INK, loc="left")
        ax.set_ylim(0, max(t[2] for t in v.values()) * 1.12)
        _comma_axis(ax.yaxis)
    fig.legend(
        handles=[Patch(color=ARM_COLOR[k], label=ARM_NAME[k]) for k in ("Spec", "Vibe", "Abl")]
        + [Patch(facecolor="white", edgecolor=ABL, hatch="///", label="Haiku (gạch chéo)")],
        loc="lower center", ncol=4, frameon=False, fontsize=FS, bbox_to_anchor=(0.5, -0.17),
    )  # fmt: skip
    note = "Thanh: trung vị điểm giữa của từng lần chạy; vạch: trung vị cận thấp và cao"
    fig.text(0.5, -0.06, note, ha="center", fontsize=FS - 1, color=MUTED)
    fig.tight_layout()
    return _save(fig, out_dir, "effort")


def _quality(data: dict[str, Any], out_dir: Path) -> list[Path]:
    vals = quality_values(data)
    if not vals:
        return _placeholder(out_dir, "quality")
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.6))
    for ax, (key, title, scale) in zip(axes.flat, QUALITY, strict=True):
        _style(ax, "y")
        x, centers = 0.0, {}
        top = max(r[key] * scale for r in vals.values())
        for c, _, a, _ in b3.CELLS:
            if (c, a) not in vals:
                continue
            if c not in centers:
                centers[c] = []
                if len(centers) > 1:
                    x += 0.6
            v = vals[(c, a)][key] * scale
            ax.bar(
                x, v, width=0.8, color=ARM_COLOR[a], hatch=HATCH[c], edgecolor="white", linewidth=0
            )
            ax.text(x, v + top * 0.02, _num(v, 1 if top > 6 else 2), ha="center", va="bottom",
                    fontsize=FS - 2, color=INK)  # fmt: skip
            centers[c].append(x)
            x += 1.0
        ax.set_xticks([sum(p) / len(p) for p in centers.values()])
        ax.set_xticklabels(list(centers))
        ax.set_title(title, fontsize=FS, color=INK, loc="left")
        ax.set_ylim(0, top * 1.18)
        _comma_axis(ax.yaxis, 0 if top > 6 else 1 if top > 1 else 2)
    fig.legend(
        handles=[Patch(color=ARM_COLOR[k], label=ARM_NAME[k]) for k in ("Spec", "Vibe", "Abl")],
        loc="lower center", ncol=3, frameon=False, fontsize=FS, bbox_to_anchor=(0.5, -0.06),
    )  # fmt: skip
    fig.tight_layout()
    return _save(fig, out_dir, "quality")


def draw(data: dict[str, Any], out_dir: Path) -> list[Path]:
    """Vẽ năm hình B3 vào `out_dir`, mỗi hình một `.pdf` và một `.png`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for fn in (_main_effects, _per_task_diff, _trajectory, _effort, _quality):
        paths += fn(data, out_dir)
    return paths
