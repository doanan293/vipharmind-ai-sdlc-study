"""Từ dữ liệu đã đọc, sinh macro số liệu và bảng LaTeX.

Số liệu B3 do `b3.py` tính, hình do `figures_b3.py` vẽ; module này giữ các hàm dùng chung
(`_group`, `_tabular`, `_pending_table`), nhóm số liệu tài liệu tham khảo và hàm `write`.
Thiếu nguồn thì mọi khóa của nhóm vẫn được sinh, giá trị None, và macro thành \\pending{<Tên>}.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from report_data import fmt

Numbers = dict[str, str | None]

LIT_STEPS = [
    ("queries", "Queries"),
    ("found", "Found"),
    ("dropped_by_title", "DroppedByTitle"),
    ("screened", "Screened"),
    ("dropped_by_abstract", "DroppedByAbstract"),
    ("kept_new", "KeptNew"),
    ("prior", "Prior"),
    ("total", "Total"),
]
LIT_GROUPS = [
    ("benchmarks", "Benchmarks", "Bộ đo cho coding agent và hạn chế"),
    ("productivity", "Productivity", "Năng suất và chất lượng khi dùng AI"),
    ("spec", "Spec", "Đặc tả, lập kế hoạch, vibe coding"),
    ("method", "Method", "Phương pháp nghiên cứu"),
]
# Con số chép từ abstract các nguồn (literature-log.md, cột phát hiện). Khai báo ở đây để tập khóa
# không phụ thuộc file; literature.toml mục [findings] cho giá trị.
LIT_FINDINGS = [
    "JimenezTasks",
    "AleithanLeakPct",
    "AleithanWeakPct",
    "WangDiffPct",
    "LiangPathPct",
    "LiangPathOtherPct",
    "ChenTasks",
    "ChenRepos",
    "ChenBestPct",
    "PengFasterPct",
    "BeckerSlowerPct",
    "WatanabePRs",
    "WatanabeMergedPct",
    "WatanabeReworkPct",
    "HillPRs",
    "HillRepos",
    "JiangGainPct",
    "TaghaviGain",
    "TaghaviFeatures",
    "AgarwalInterviews",
    "AgarwalRepos",
]


def _group(keys: list[str], source: Any, compute: Callable[[Any], Numbers]) -> Numbers:
    if source is None:
        return dict.fromkeys(keys)
    values = compute(source)
    assert set(values) == set(keys), set(values) ^ set(keys)
    return values


def _literature(lit: dict[str, Any]) -> Numbers:
    out: Numbers = {f"Lit{name}": fmt.number(int(lit[key])) for key, name in LIT_STEPS}
    for key, name, _ in LIT_GROUPS:
        out[f"LitGroup{name}"] = fmt.number(int(lit["groups"][key]))
    findings = lit.get("findings", {})
    for name in LIT_FINDINGS:
        out[f"Lit{name}"] = fmt.as_written(findings[name]) if name in findings else None
    return out


LIT_KEYS = (
    [f"Lit{name}" for _, name in LIT_STEPS]
    + [f"LitGroup{name}" for _, name, _ in LIT_GROUPS]
    + [f"Lit{name}" for name in LIT_FINDINGS]
)


def numbers(data: dict[str, Any]) -> Numbers:
    """Số liệu B3 cộng số liệu tài liệu tham khảo; khóa trùng giữa hai nhóm là lỗi."""
    from report_data import b3

    out: Numbers = dict(b3.numbers(data))
    lit = _group(LIT_KEYS, data.get("literature"), _literature)
    dup = sorted(set(out) & set(lit))
    if dup:
        raise ValueError(f"khóa số liệu trùng giữa các nhóm: {dup}")
    return out | lit


def _tabular(
    spec: str, header: list[str], rows: list[list[str]], total: list[str] | None = None
) -> str:
    lines = [
        f"\\begin{{tabular}}{{{spec}}}",
        "\\toprule",
        " & ".join(header) + " \\\\",
        "\\midrule",
    ]
    lines += [" & ".join(r) + " \\\\" for r in rows]
    if total:
        lines += ["\\midrule", " & ".join(total) + " \\\\"]
    lines += ["\\bottomrule", "\\end{tabular}", ""]
    return "\n".join(lines)


def _pending_table(name: str, ncols: int) -> str:
    cell = f"\\multicolumn{{{ncols}}}{{c}}{{\\pending{{{name}}}}}"
    return _tabular("l" * ncols, [""] * ncols, [[cell]])


def _literature_table(lit: dict[str, Any]) -> str:
    labels = {
        "queries": "Truy vấn đã chạy",
        "found": "Mục riêng biệt tìm thấy (không kể nguồn đã có)",
        "dropped_by_title": "Loại ở bước đọc tiêu đề (blog, trang nhà cung cấp, bài phổ thông)",
        "screened": "Bài học thuật sàng lọc qua abstract",
        "dropped_by_abstract": "Loại sau sàng lọc",
        "kept_new": "Giữ lại, đã mở trang gốc và kiểm tra",
        "prior": "Nguồn đã kiểm tra từ đề cương",
        "total": "Tổng nguồn nghiên cứu được trích dẫn",
    }
    body = [[labels[k], fmt.number(int(lit[k]))] for k, _ in LIT_STEPS]
    body += [["\\midrule\\multicolumn{2}{l}{\\textit{Theo nhóm}}"]]
    body += [[label, fmt.number(int(lit["groups"][k]))] for k, _, label in LIT_GROUPS]
    return _tabular("p{0.75\\linewidth}r", ["Bước", "Số mục"], body)


def write(data: dict[str, Any], out: Path) -> None:
    from report_data import b3, figures_b3

    out = Path(out)
    (out / "tables").mkdir(parents=True, exist_ok=True)
    (out / "figures").mkdir(parents=True, exist_ok=True)

    nums = numbers(data)
    tex = ["% Sinh bởi report-data build. Không sửa tay.", ""]
    for key, value in nums.items():
        shown = value if value is not None else f"\\pending{{{key}}}"
        tex.append(f"\\newcommand{{\\Num{key}}}{{{shown}}}")
    (out / "numbers.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")
    (out / "numbers.json").write_text(
        json.dumps(nums, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )

    b3.write_tables(data, out)
    lit = data.get("literature")
    text = _literature_table(lit) if lit is not None else _pending_table("literature", 2)
    (out / "tables" / "literature.tex").write_text(text, encoding="utf-8")
    figures_b3.draw(data, out / "figures")
