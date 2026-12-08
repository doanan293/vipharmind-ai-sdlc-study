"""Slide content for the B3 deck (see content.md). Coordinates are SVG px on the 960 x 540 template canvas.

Every result number is N[...] (numbers.json, copied as is) or a cell of a b3_*.tex table; the only digits typed
here are the design constants listed in check_numbers.py ALLOW.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import zipfile
from dataclasses import dataclass
from html import escape
from pathlib import Path

from PIL import Image, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
GEN = REPO / "docs/report/generated"
FIG = GEN / "figures"
TABLES = GEN / "tables"
ASSETS = HERE / "assets"
N = json.loads((GEN / "numbers.json").read_text(encoding="utf-8"))
PENDING = "[CHỜ KẾT QUẢ]"


def _video() -> Path:
    env = os.environ.get("B3_DEMO_VIDEO")
    for c in ([Path(env)] if env else []) + [REPO / "docs/demo/vipharmind-demo-1phut.mp4",
                                             REPO.parents[1] / "docs/demo/vipharmind-demo-1phut.mp4"]:
        if c.exists():
            return c
    return REPO / "docs/demo/vipharmind-demo-1phut.mp4"


VIDEO = _video()

# ---------------------------------------------------------------- style (template colours and fonts)

NAVY, INK, GRAY, LINE = "#0C0A9E", "#1D1D1D", "#4B5563", "#D6D2F4"
WHITE, PALE, PALEO, PALEG = "#FFFFFF", "#EEF0FF", "#FDF1E3", "#F1F2F4"
SPEC, VIBE, ABL = "#1F5FBF", "#E07B1A", "#6B7280"  # arm colours of the report figures
ORANGE, GREEN, RED = "#EB9109", "#1E7F4A", "#B42318"
BODY, MONO = "Be Vietnam Pro", "IBM Plex Mono"
FONTDIR = Path.home() / ".local/share/fonts/QA-VN"
_FONTS = {(BODY, False): "BeVietnamPro-Regular.ttf", (BODY, True): "BeVietnamPro-Bold.ttf",
          (MONO, False): "IBMPlexMono-Medium.ttf", (MONO, True): "IBMPlexMono-Bold.ttf"}
_cache: dict = {}


def width(s: str, size: float, family=BODY, bold=False) -> float:
    key = (family, bold, round(size * 4))
    if key not in _cache:
        _cache[key] = ImageFont.truetype(str(FONTDIR / _FONTS[(family, bold)]), round(size * 4))
    return _cache[key].getlength(s) / 4


def wrap(s: str, w: float, size: float, family=BODY, bold=False) -> list[str]:
    lines, cur = [], ""
    for word in s.split(" "):
        t = f"{cur} {word}" if cur else word
        if cur and width(t, size, family, bold) > w:
            lines.append(cur)
            cur = word
        else:
            cur = t
    return lines + [cur]


def text(x, y, w, s, size=19, color=INK, bold=False, family=BODY, anchor="start", lh=1.3, italic=False,
         nowrap=False, ls=0):
    """Wrapped paragraph whose first line's top is y. Returns (svg, bottom)."""
    lines = [s] if nowrap else [ln for part in s.split("\n") for ln in wrap(part, w * 0.92, size, family, bold)]  # headroom: the ppt-master checker measures wider than PIL
    ax = {"start": x, "middle": x + w / 2, "end": x + w}[anchor]
    base = y + size * 0.98
    out = [f'<text x="{ax:.1f}" y="{base:.1f}" font-family="{family}" font-size="{size}" '
           f'font-weight="{"bold" if bold else "normal"}" font-style="{"italic" if italic else "normal"}" '
           f'fill="{color}" text-anchor="{anchor}"{f' letter-spacing="{ls}"' if ls else ""}>{escape(lines[0], quote=False)}']
    for ln in lines[1:]:
        out.append(f'<tspan x="{ax:.1f}" dy="{size * lh:.1f}">{escape(ln, quote=False)}</tspan>')
    out.append("</text>")
    return "".join(out), y + size * 1.0 + (len(lines) - 1) * size * lh + size * 0.3


def rect(x, y, w, h, fill=WHITE, stroke=None, rx=0, sw=1.5):
    st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ' stroke="none"'
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}"{st}/>'


def circle(cx, cy, r, fill):
    return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{fill}"/>'


def tri_right(x, y, size=10, fill=GRAY):
    return f'<path d="M {x:.1f} {y - size / 2:.1f} L {x + size:.1f} {y:.1f} L {x:.1f} {y + size / 2:.1f} Z" fill="{fill}"/>'


def image(name, x, y, w, h=None, border=False):
    iw, ih = Image.open(IMAGES / name).size
    h = h if h is not None else w * ih / iw
    s = (f'<image href="../images/{name}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
         f'preserveAspectRatio="xMidYMid meet"/>')
    if border:
        s = rect(x - 1, y - 1, w + 2, h + 2, WHITE, LINE, 0, 1) + s
    return s, h


def fit(name, x, y, maxw, maxh, gid):
    """Figure scaled to fit the box (x, y, maxw, maxh), centred horizontally; returns (group svg, drawn height).
    The report figures are regenerated now and then, so layouts are boxes, not fixed figure sizes."""
    iw, ih = Image.open(IMAGES / name).size
    w = min(maxw, maxh * iw / ih)
    h = w * ih / iw
    x0 = x + (maxw - w) / 2
    s = (f'<image href="../images/{name}" x="{x0:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
         f'preserveAspectRatio="xMidYMid meet"/>')
    return group(gid, x0, y, w, h, s), h


def _crop(src: Path, box: tuple[float, float, float, float], dest: Path) -> None:
    im = Image.open(src)
    w, h = im.size
    im.crop((round(box[0] * w), round(box[1] * h), round(box[2] * w), round(box[3] * h))).save(dest)


def group(gid, x, y, w, h, *parts):
    return f'<g id="{gid}" data-pptx-bounds="{x:.1f} {y:.1f} {w:.1f} {h:.1f}">{"".join(parts)}</g>'


def bullets(x, y, w, items, size=14, color=INK, gap=8, dot=ORANGE, lh=1.35):
    out, cy = [], y
    for it in items:
        out.append(circle(x + 4, cy + size * 0.6, 3, dot))
        s, b = text(x + 14, cy, w - 14, it, size, color, lh=lh)
        out.append(s)
        cy = b + gap
    return "".join(out), cy


def card(x, y, w, h, head, body_items, accent, size=13.5, fill=WHITE, head_size=15, plain=False):
    """White card, 1 px lavender border, thin accent bar on the left, head in the accent colour."""
    parts = [rect(x, y, w, h, fill, LINE, 8, 1), rect(x, y + 12, 3, h - 24, accent)]
    s, b = text(x + 18, y + 13, w - 34, head, head_size, accent, bold=True)
    parts.append(s)
    if plain:
        for it in body_items:
            s, b = text(x + 18, b + 3, w - 34, it, size, INK, lh=1.35)
            parts.append(s)
    else:
        s, b = bullets(x + 18, b + 5, w - 34, body_items, size)
        parts.append(s)
    return "".join(parts), b


def tex_table(name: str) -> tuple[list[str], list[list[str]]]:
    raw = (TABLES / f"{name}.tex").read_text(encoding="utf-8")
    rows = []
    for line in raw.splitlines():
        line = line.strip()
        if not line.endswith(r"\\"):
            continue
        cells = [c.strip().replace(r"\%", "%").replace("$n$", "n").replace("$p$", "p") for c in line[:-2].split("&")]
        rows.append(cells)
    return rows[0], rows[1:]


def table(x, y, col_w, header, rows, size=13, row_h=28, head_h=None, shade_col=None, aligns=None, head_size=None):
    """Plain table: header row on pale navy, body rows striped."""
    head_size = head_size or size
    head_lines = [wrap(h, cw - 14, head_size, BODY, True) for h, cw in zip(header, col_w)]
    head_h = head_h or (max(len(hl) for hl in head_lines) * head_size * 1.22 + 14)
    total_w = sum(col_w)
    parts = [rect(x, y, total_w, head_h, PALE)]
    if shade_col is not None:
        sx = x + sum(col_w[:shade_col])
        parts.append(rect(sx, y, col_w[shade_col], head_h + row_h * len(rows), PALEO))
    cx = x
    for h, cw, a in zip(header, col_w, aligns or ["start"] * len(header)):
        s, _ = text(cx + 7, y + 7, cw - 14, h, head_size, NAVY, bold=True, anchor=a, lh=1.22)
        parts.append(s)
        cx += cw
    for i, row in enumerate(rows):
        ry = y + head_h + i * row_h
        if i % 2 == 1:
            parts.append(rect(x, ry, total_w, row_h, "#F7F7FB" if shade_col is None else "#F7F7FB"))
            if shade_col is not None:
                sx = x + sum(col_w[:shade_col])
                parts.append(rect(sx, ry, col_w[shade_col], row_h, "#FBE9D3"))
        cx = x
        for c, cw, a in zip(row, col_w, aligns or ["start"] * len(row)):
            col, sz = (GRAY, 11) if c == PENDING else (INK, size)
            s, _ = text(cx + 7, ry + (row_h - sz) / 2 - 1, cw - 14, c, sz, col, anchor=a, nowrap=True)
            parts.append(s)
            cx += cw
    parts.append(f'<path d="M {x} {y + head_h + row_h * len(rows):.1f} L {x + total_w} '
                 f'{y + head_h + row_h * len(rows):.1f}" stroke="{NAVY}" stroke-width="1" fill="none"/>')
    return "".join(parts), y + head_h + row_h * len(rows)


# ---------------------------------------------------------------- images

IMAGES = HERE / "workspace" / "images"


def prepare_images(dest: Path) -> None:
    global IMAGES
    IMAGES = dest
    dest.mkdir(parents=True, exist_ok=True)
    for f in ["diagram_architecture", "main_effects"]:
        shutil.copy(FIG / f"{f}.png", dest / f"b3_{f}.png")
    # slide-only copies of report diagrams (assets/*_slide.drawio): plain labels, "K = 5" left out
    for f in ["arms", "harness"]:
        shutil.copy(ASSETS / f"{f}_slide.png", dest / f"b3_diagram_{f}.png")
    # slide-only copy of the grading diagram (assets/grading_slide.drawio): plain labels, no "mù"
    shutil.copy(ASSETS / "grading_slide.png", dest / "b3_diagram_grading.png")
    _crop(FIG / "effort.png", (0, 0, 0.498, 0.83), dest / "b3_effort_left.png")  # left panel, no legend
    _crop(FIG / "trajectory.png", (0, 0, 1, 0.913), dest / "b3_trajectory.png")  # without the footnote
    for f in ["app_answer_40s", "app_org_50s", "video_poster"]:
        shutil.copy(ASSETS / f"{f}.png", dest / f"b3_{f}.png")
    Image.open(ASSETS / "app_org_50s.png").crop((420, 60, 1280, 275)).save(dest / "b3_app_org_tab.png")


# ---------------------------------------------------------------- pages

@dataclass
class Page:
    key: str
    source: int
    title: str
    body: str
    notes: str
    cover: bool = False
    subtitle: str | None = None
    number: str | None = None
    sub: str | None = None  # one-line gray subtitle under a content title

    @property
    def title_frame(self):
        return (115.15, 70.0, 540.0, 120.0) if self.cover else (56.0, 42.0, 848.0, 36.0)

    @property
    def title_svg(self):
        if self.cover:
            return text(124.0, 80, 530, self.title, 36, NAVY, bold=True, family=MONO, lh=1.18)[0]
        return text(60.0, 45, 840, self.title, 26, NAVY, bold=True, family=MONO, nowrap=True)[0]

    @property
    def subtitle_frame(self):
        return (115.15, 198.0, 580.0, 66.0)

    @property
    def subtitle_svg(self):
        if self.subtitle is None:
            return None
        return text(124.0, 204, 560, self.subtitle, 20, INK, lh=1.3)[0]


FOOTER = "Nhóm 12 · Phát triển theo đặc tả so với vibe coding · 2026.1-IT5421"


def pageno(label: str) -> str:
    s, _ = text(840, 497, 60, label, 11, NAVY, bold=True, family=MONO, anchor="end", nowrap=True)
    return group("pageno", 840, 495, 60, 16, s)


def footer() -> str:
    s, _ = text(60, 498, 600, FOOTER, 10, GRAY, nowrap=True)
    return group("footer", 60, 496, 600, 14, s)


def kicker(label: str) -> str:
    s, _ = text(60, 24, 700, label.upper(), 12, ORANGE, bold=True, family=MONO, nowrap=True, ls=1.5)
    return group("kicker", 60, 22, 700, 16, s)


def subline(s: str, y: float = 84) -> str:
    t, _ = text(60, y, 840, s, 14, GRAY, nowrap=True)
    return group("subtitle", 60, y, 840, 18, t)


def numitem(x, y, w, num, head, line, head_size=15, size=13, gap=50):
    """Reference-style numbered item: 01 in orange mono, bold head, gray line. Returns (svg, bottom)."""
    n, _ = text(x, y - 4, gap, num, 28, ORANGE, bold=True, family=MONO, nowrap=True)
    h, b = text(x + gap, y, w - gap, head, head_size, NAVY, bold=True)
    parts = [n, h]
    if line:
        t, b = text(x + gap, b + 1, w - gap, line, size, GRAY, lh=1.35)
        parts.append(t)
    return "".join(parts), b


def bignum(x, y, w, big, head, line, color=NAVY, size=42):
    """Big-number callout: mono number, bold head and gray caption under it. Returns (svg, bottom)."""
    n, b = text(x, y, w, big, size, color, bold=True, family=MONO, nowrap=True)
    parts = [n]
    b = y + size * 1.22
    if head:
        h, b = text(x, b, w, head, 13.5, INK, bold=True)
        parts.append(h)
    if line:
        t, b = text(x, b + 1, w, line, 13, GRAY, lh=1.35)
        parts.append(t)
    return "".join(parts), b


def hline(x1, y, x2, color=LINE, sw=1):
    return f'<path d="M {x1:.1f} {y:.1f} L {x2:.1f} {y:.1f}" stroke="{color}" stroke-width="{sw}" fill="none"/>'


def S(*parts):
    return "".join(parts)


PARTS = ["Giới thiệu", "Nghiên cứu liên quan", "Phương pháp", "Kết quả", "Kết luận"]
# part (1-5) of every content slide, by Page.key; cover, outline, thank-you and backups have no part
SECTION = {"vipharmind": 1, "problem": 1, "questions": 1, "related": 2, "architecture": 3, "arms": 3, "harness": 3,
           "grading": 3, "main": 4, "feedback": 4, "effort": 4, "quality": 4, "ablation": 4, "example": 4,
           "conclusion": 5, "demo": 5}
# kicker topic above the title (after "PART · "); backups use "Dự phòng"
TOPIC = {"vipharmind": "ViPharmind", "problem": "Vấn đề", "questions": "Câu hỏi nghiên cứu",
         "related": "Khoảng trống", "architecture": "Kiến trúc", "arms": "Ba cách làm",
         "harness": "Người dùng giả lập", "grading": "Bộ chấm", "main": "RQ1", "feedback": "RQ2 · Phản hồi",
         "effort": "RQ2 · Chi phí", "quality": "RQ3", "ablation": "RQ4", "example": "Ví dụ",
         "conclusion": "Trả lời bốn câu hỏi", "demo": "Video demo",
         "d1_tasks_a": "20 nhiệm vụ", "d2_tasks_b": "20 nhiệm vụ", "d3_review": "Review",
         "d4_team": "Phân công"}


def p01():
    t1, b = text(124, 300, 500, "2026.1-IT5421 Chuyên đề nghiên cứu 1", 19, NAVY, bold=True)
    t2, b = text(124, b + 2, 500, "Giảng viên: TS. Nguyễn Thanh Hùng", 19)
    t3, b2 = text(124, b + 14, 560, "Nhóm 12: Doãn Văn An (20252778M, nhóm trưởng)\n"
                                    "Lê Xuân Lợi (20252781M), Trần Ngọc Bảo (20251227M)", 18, lh=1.35)
    t4, _ = text(124, b2 + 10, 500, "Hà Nội, 2026", 19, GRAY)
    body = S(group("accent", 124, 284, 120, 6, rect(124, 284, 120, 5, ORANGE)),
             group("course-team", 120, 296, 580, 200, t1, t2, t3, t4))
    notes = ""  # see _notes()
    return Page("cover", 1, "Phát triển theo đặc tả\nso với vibe coding", body, notes, cover=True,
                subtitle="Nghiên cứu tình huống và thực nghiệm đối chứng\ntrên dự án phần mềm AI cho ngành dược Việt Nam")


def p02():
    # chat mock
    win = [rect(60, 104, 400, 262, WHITE, LINE, 8, 1), rect(61, 105, 398, 30, PALE, None, 7)]
    s, _ = text(74, 112, 300, "Claude Code", 13, NAVY, bold=True, family=MONO)
    win.append(s)
    msg = "Làm chức năng phân quyền giúp tôi."
    mw = width(msg, 14) * 1.12 + 24
    win.append(rect(446 - mw, 148, mw, 30, "#DCE3FA", None, 10))
    s, _ = text(446 - mw + 12, 155, mw, msg, 14, nowrap=True)
    win.append(s)
    s, _ = text(74, 190, 120, "Agent", 11, GRAY)
    win.append(s)
    win.append(rect(74, 208, 360, 142, PALEG, None, 10))
    s, _ = text(88, 218, 330, "Được, tôi viết mã luôn:", 14)
    win.append(s)
    for i, (dx, ln) in enumerate([(0, 230), (20, 280), (20, 190), (40, 250), (20, 150), (0, 90)]):
        win.append(rect(88 + dx, 250 + i * 15, ln * 0.95, 6, "#B8BFCC" if i % 2 else "#9AA3B5", None, 3))
    chat = group("chat", 60, 104, 400, 262, *win)
    # rules the sentence leaves open
    parts = []
    s, b = text(490, 104, 410, "Câu đó không nói:", 15, NAVY, bold=True)
    parts.append(s)
    y = b + 14
    qs = ["Ai được đổi vai trò của thành viên khác?", "Xóa thành viên có phải hỏi xác nhận không?",
          "Chủ sở hữu cuối cùng có được rời tổ chức?", "Đổi vai trò có hiệu lực ngay hay phải đăng nhập lại?"]
    for i, q in enumerate(qs):
        s, _ = text(490, y + 1, 28, f"0{i + 1}", 15, ORANGE, bold=True, family=MONO, nowrap=True)
        parts.append(s)
        s, b = text(522, y + 2, 378, q, 14)
        parts.append(s)
        y = max(b, y + 30) + 12
        if i < len(qs) - 1:
            parts.append(hline(522, y - 7, 900))
    rules = group("rules", 490, 104, 410, y - 104, *parts)
    c1, _ = card(60, 372, 400, 106, "Vibe coding", ["Làm ngay, mở app thử, thấy sai thì nhắn sửa."], VIBE,
                 plain=True)
    c2, _ = card(490, 372, 410, 106, "Phát triển theo đặc tả",
                 ["Hỏi lại, viết thiết kế và kế hoạch, duyệt, rồi TDD. Ví dụ: Superpowers, bộ plugin nổi tiếng cho "
                  "coding agent, hơn 333 nghìn sao GitHub."], SPEC, plain=True)
    body = S(chat, rules, group("two-ways", 60, 372, 840, 106, c1, c2))
    notes = ""  # see _notes()
    return Page("problem", 18, "Người dùng gõ một câu, agent đoán phần còn lại", body, notes)


def p03():
    shot, h = image("b3_app_answer_40s.png", 60, 112, 400, border=True)
    org, h2 = image("b3_app_org_tab.png", 60, 112 + h + 16, 290, border=True)
    cap1, _ = text(364, 112 + h + 18, 100, "Trang tổ chức, tab Thành viên", 12, GRAY)
    left = group("screens", 59, 111, 404, h + h2 + 20, shot, org, cap1)
    # Example from the team's SoICT 2026 talk (slide 3), styled like its left box: a real golden-set question.
    x, w, top = 490, 410, 112
    ex = []
    s, b = text(x + 16, top + 12, w - 32, "Ví dụ câu hỏi thật", 12.5, INK, bold=True)
    ex.append(s)
    qx, qw = x + 40, w - 56
    qt, qb = text(qx + 12, b + 14, qw - 24, "«Đang cho con bú dùng metformin có sao không?»", 13, NAVY, bold=True)
    qs, qb2 = text(qx + 12, qb + 1, qw - 24, "metformin: một loại thuốc trị đái tháo đường type 2", 11, GRAY)
    ex += [rect(qx, b + 6, qw, qb2 - b + 4, "#ECEBFB", None, 6), qt, qs]
    y = qb2 + 22
    for head, quote, verdict, col in [
            ("✗ Gemini 3.8 Flash tự trả lời",
             "«Phụ nữ đang cho con bú CÓ THỂ DÙNG ĐƯỢC Metformin, … đánh giá là an toàn và tương thích với việc "
             "nuôi con bằng sữa mẹ…»", "→ nói là an toàn: trái với Dược thư", RED),
            ("✓ Cùng mô hình, trong ViPharmind",
             "«Metformin có bài tiết vào sữa mẹ [2, 3]… vẫn có nguy cơ tiềm ẩn gây hạ đường huyết… ở trẻ nhỏ [3]. "
             "Cần cân nhắc… ngừng cho con bú hoặc ngừng dùng thuốc Metformin…»",
             "→ khớp Dược thư, có trích dẫn", GREEN)]:
        h1, hb = text(x + 28, y + 9, w - 56, head, 12.5, col, bold=True)
        q, qb = text(x + 28, hb + 3, w - 56, quote, 12, INK, lh=1.35)
        v, vb = text(x + 28, qb + 3, w - 56, verdict, 11.5, col, italic=True)
        ex += [rect(x + 16, y, w - 32, vb - y + 8, WHITE, col, 8, 1.2), h1, q, v]
        y = vb + 18
    ex.insert(0, rect(x, top, w, y - top, WHITE, LINE, 10, 1))
    right = group("metformin", x, top, w, y - top, *ex)
    notes = ""  # see _notes()
    return Page("vipharmind", 17, "ViPharmind: trợ lý hỏi đáp về thuốc tiếng Việt", S(left, right), notes,
                sub="Ứng dụng do nhóm xây dựng")


def p04():
    fig, fh = fit("b3_diagram_architecture.png", 60, 104, 560, 380, "architecture")
    c1, _ = card(650, 104, 250, 250, "Ứng dụng và kiểm tra",
                 ["React Router, FastAPI, agent LangGraph, RAG qua Qdrant, Postgres.",
                  "Test backend và frontend, độ phủ tối thiểu 90%, cổng kiểm tra tự động."], SPEC)
    side = group("arch-notes", 650, 104, 250, 250, c1)
    notes = ""  # see _notes()
    return Page("architecture", 18, "Kiến trúc ViPharmind", S(fig, side), notes,
                sub=f"{N['Tasks']} nhiệm vụ đều lấy từ chính ứng dụng này")


def p05():
    nodes = ["Yêu cầu một câu", "(Hỏi đáp)", "Mã", "Mở app lần đầu", "Phản hồi", "Kết thúc"]
    nw, gap, x0, y0 = 124, 19.2, 60, 104
    parts = []
    for i, n in enumerate(nodes):
        x = x0 + i * (nw + gap)
        hl = n == "Mở app lần đầu"
        parts.append(rect(x, y0, nw, 38, NAVY if hl else WHITE, NAVY if hl else LINE, 8, 1))
        s, _ = text(x + 4, y0 + 11, nw - 8, n, 13, WHITE if hl else NAVY, bold=True, anchor="middle", nowrap=True)
        parts.append(s)
        if i < len(nodes) - 1:
            parts.append(tri_right(x + nw + 6, y0 + 19, 8, GRAY))
    tags = [("RQ4", 1, 1, ABL), ("RQ3", 2, 2, SPEC), ("RQ1", 3, 3, ORANGE), ("RQ2", 4, 5, VIBE)]
    for label, a, b, col in tags:
        xa = x0 + a * (nw + gap)
        xb = x0 + b * (nw + gap) + nw
        parts.append(rect(xa + 20, y0 + 46, xb - xa - 40, 3, col))
        s, _ = text(xa, y0 + 54, xb - xa, label, 12, col, bold=True, family=MONO, anchor="middle", nowrap=True)
        parts.append(s)
    timeline = group("timeline", 60, 104, 840, 70, *parts)
    qs = [("RQ1", "Khi người dùng mở app lần đầu, spec có đúng ý hơn vibe không?", ORANGE),
          ("RQ2", "Vibe cần bao nhiêu vòng phản hồi để đuổi kịp, và mỗi cách tốn bao nhiêu công người dùng, tiền "
                  "coding agent?", VIBE),
          ("RQ3", "Chất lượng mã, độ phủ test, khả năng bảo trì có khác không?", SPEC),
          ("RQ4", "Spec thắng nhờ hỏi người dùng hay nhờ quy trình? Đổi sang mô hình nhỏ, rẻ hơn (Haiku), spec có còn thắng?", ABL)]
    cards = []
    for i, (lab, q, col) in enumerate(qs):
        x = 60 + (i % 2) * 430
        y = 204 + (i // 2) * 136
        c, _ = card(x, y, 410, 120, lab, [q], col, size=14, plain=True)
        cards.append(group(f"rq{i + 1}", x, y, 410, 120, c))
    notes = ""  # see _notes()
    return Page("questions", 23, "Bốn câu hỏi theo một lần giao việc cho agent", S(timeline, *cards), notes)


def p06():
    fig, _ = fit("b3_diagram_arms.png", 60, 100, 840, 296, "arms")
    y = 414
    items = [("Spec", "Claude Code + plugin Superpowers", SPEC),
             ("Vibe", "Claude Code trơn, làm ngay", VIBE),
             ("Cắt bỏ hỏi đáp", "Quy trình spec, người dùng chỉ đáp «tùy bạn»", ABL)]
    cards = []
    for i, (hd, tx, col) in enumerate(items):
        c, _ = card(60 + i * 286, y, 268, 72, hd, [tx], col, plain=True)
        cards.append(c)
    notes = ""  # see _notes()
    return Page("arms", 17, "Ba cách làm, cùng một câu yêu cầu",
                S(fig, group("arm-notes", 60, y, 840, 72, *cards)), notes)


def p07():
    fig, h = fit("b3_diagram_harness.png", 60, 100, 500, 250, "harness")
    s, b = bullets(596, 112, 304, [
        "Người dùng giả lập (Claude Opus 5.5) nắm ý định đầy đủ, chỉ trả lời điều được hỏi; câu hỏi cài đặt thì "
        "«tùy bạn».",
        "Agent báo xong thì tester dùng thử app; người dùng phàn nàn một lỗi dễ thấy nhất."], 14, gap=14)
    side = group("user-sim", 596, 112, 304, b - 112, s)
    y = 364
    kp = [hline(60, y - 4, 900)]
    s, _ = bignum(60, y + 6, 260, N["Tasks"], None, f"nhiệm vụ, {N['RulesTasks']} nặng quy tắc", size=40)
    kp.append(s)
    s, _ = bignum(340, y + 20, 260, "Sonnet · Haiku", None, "hai mô hình agent", size=26)
    kp.append(s)
    s, _ = bignum(620, y + 6, 280, N["Units"], None, "lần chạy, mỗi lần một Docker riêng", size=40)
    kp.append(s)
    kpi = group("scale", 60, y - 4, 840, 80, *kp)
    y2 = 448
    ex, eb = text(76, y2 + 9, 808, "Ví dụ brief: «Làm chức năng chia sẻ bộ tài liệu cho cả tổ chức hoặc công khai "
                                    "cho mọi người giúp tôi.»", 13.5, INK, italic=True)
    brief = group("brief", 60, y2, 840, eb - y2 + 8, rect(60, y2, 840, eb - y2 + 8, PALE, None, 8), ex)
    notes = ""  # see _notes()
    return Page("harness", 18, "Người dùng giả lập trả lời, phàn nàn như người thật",
                S(fig, side, kpi, brief), notes)


def p08():
    fig, _ = fit("b3_diagram_grading.png", 60, 100, 840, 262, "grading")
    y = 378
    segs = [("60", "Ý người dùng", NAVY), ("10", "Hồi quy", SPEC), ("20", "Review", ORANGE),
            ("5", "Cổng chất lượng", ABL), ("5", "Vi phạm mới", "#9CA3AF")]
    parts, x = [], 60.0
    for v, _, col in segs:
        w = 840 * int(v) / 100
        parts.append(rect(x, y, w - 2, 24, col))
        s, _ = text(x, y + 5, w - 2, v, 13, WHITE, bold=True, family=MONO, anchor="middle", nowrap=True)
        parts.append(s)
        x += w
    ly, lx = y + 34, 60.0
    for _, name, col in segs:
        parts.append(rect(lx, ly + 3, 10, 10, col, None, 2))
        s, _ = text(lx + 16, ly, 200, name, 13, nowrap=True)
        parts.append(s)
        lx += 16 + width(name, 13) + 28
    bar = group("weights", 60, y, 840, 52, *parts)
    y2 = 446
    ex, eb = text(76, y2 + 9, 808, "Ví dụ một mục: «Chủ sở hữu A đổi vai trò của B sang biên tập viên rồi tải lại "
                                   "trang → B vẫn là biên tập viên.»", 13.5, INK, italic=True)
    example = group("item", 60, y2, 840, eb - y2 + 8, rect(60, y2, 840, eb - y2 + 8, PALE, None, 8), ex)
    notes = ""  # see _notes()
    return Page("grading", 23, "Bộ chấm dùng app thật, cộng năm phần thành điểm",
                S(fig, bar, example), notes)


def p09():
    """RQ1 as plain labelled bars: spec vs vibe at first launch, per model, plus the difference."""
    def num(v):
        return float(str(v).replace(",", "."))
    panels = [("Sonnet", "Sonnet", N["MainSonnetComp"], N["MainSonnetCompLo"], N["MainSonnetCompHi"]),
              ("Haiku", "Haiku", N["MainHaikuComp"], N["MainHaikuCompLo"], N["MainHaikuCompHi"])]
    parts = []
    for k, (name, key, diff, lo, hi) in enumerate(panels):
        x0 = 60 + k * 440
        s, _ = text(x0, 104, 400, name, 18, NAVY, bold=True, family=MONO)
        parts.append(s)
        y = 136
        for metric, suffix, unit in [("Điểm tổng (0–100)", "Comp", ""), ("Ý người dùng (% mục đạt)", "Intent", "%")]:
            s, _ = text(x0, y, 400, metric, 13.5, GRAY, bold=True)
            parts.append(s)
            y += 22
            for arm, armkey, col in [("Spec", "Spec", SPEC), ("Vibe", "Vibe", VIBE)]:
                v = N[f"Score{key}{armkey}{suffix}"]
                s, _ = text(x0, y + 3, 60, arm, 14, INK, nowrap=True)
                parts.append(s)
                bw = 270 * num(v) / 100
                parts.append(rect(x0 + 60, y, bw, 24, col, None, 3))
                s, _ = text(x0 + 66 + bw, y + 3, 80, f"{v}{unit}", 15, col, bold=True, family=MONO, nowrap=True)
                parts.append(s)
                y += 30
            y += 14
        parts.append(hline(x0, y, x0 + 400))
        s, _ = text(x0, y + 12, 400, f"{diff} điểm", 34, NAVY, bold=True, family=MONO, nowrap=True)
        parts.append(s)
        s, _ = text(x0, y + 58, 400, f"spec hơn vibe ở điểm tổng (KTC 95%: {lo} đến {hi})", 13.5, GRAY)
        parts.append(s)
    notes = ""  # see _notes()
    return Page("main", 17, "Spec cho kết quả tốt hơn ở cả hai mô hình",
                S(group("main-bars", 60, 100, 840, 390, *parts)), notes,
                sub="Vibe ở đây là bản viết xong lần đầu, trước khi người dùng thử app")


def p10():
    iw, ih = Image.open(IMAGES / "b3_effort_left.png").size
    h = 320
    w = h * iw / ih
    img = (f'<image href="../images/b3_effort_left.png" x="60" y="104" width="{w:.1f}" height="{h}" '
           'preserveAspectRatio="xMidYMid meet"/>')
    leg, lx, ly = [], 64.0, 104 + h + 12
    for name, col in [("Spec", SPEC), ("Vibe", VIBE), ("Cắt bỏ hỏi đáp", ABL)]:
        leg.append(rect(lx, ly + 3, 10, 10, col, None, 2))
        s, _ = text(lx + 15, ly, 200, name, 12, INK, nowrap=True)
        leg.append(s)
        lx += 15 + width(name, 12) + 18
    s, _ = text(64, ly + 20, w, "Gạch chéo: Haiku; vạch: mức thấp–cao", 12, GRAY)
    leg.append(s)
    fig = group("effort-chart", 60, 104, w, h + 50, img, *leg)
    x0 = 60 + w + 40
    cw = 900 - x0
    rows = [("Công người, Sonnet",
             [f"spec {N['EffortSonnetSpecMid']} phút ({N['EffortSonnetSpecLo']}–{N['EffortSonnetSpecHi']})",
              f"vibe {N['EffortSonnetVibeMid']} phút ({N['EffortSonnetVibeLo']}–{N['EffortSonnetVibeHi']})"]),
            ("Kịch bản giả sử: người dùng thử app kỹ hơn", [f"spec {N['OwnerSonnetSpecMid']}, vibe {N['OwnerSonnetVibeMid']} phút"]),
            ("Số lần rời chat để thử app (trung vị)",
             [f"spec {N['SwitchesSonnetSpec']}, vibe {N['SwitchesSonnetVibe']} lần"]),
            ("Tiền coding agent mỗi lần chạy (giá API, gồm cả chi phí chấm)",
             [f"spec {N['UsdSonnetSpec']} USD, vibe {N['UsdSonnetVibe']} USD"])]
    parts, y = [], 108.0
    for lab, vals in rows:
        s, b = text(x0, y, cw, lab, 12.5, GRAY)
        parts.append(s)
        for v in vals:
            s, b = text(x0, b + 1, cw, v, 17, NAVY, bold=True)
            parts.append(s)
        parts.append(hline(x0, b + 8, 900))
        y = b + 18
    stats = group("effort-numbers", x0, 108, cw, y - 108, *parts)
    t, tb = text(x0 + 16, y + 10, cw - 32, f"Cả thực nghiệm: {N['CostTotalUsd']} USD theo giá API.", 14, NAVY,
                 bold=True)
    total = group("total-cost", x0, y, cw, tb - y + 12, rect(x0, y, cw, tb - y + 12, PALE, None, 8), t)
    notes = ""  # see _notes()
    return Page("effort", 18, "Vibe tốn công người, spec tốn tiền coding agent", S(fig, stats, total), notes)


def p11():
    fig, _ = fit("b3_trajectory.png", 60, 100, 840, 246, "trajectory")
    y = 362
    parts = [hline(60, y - 6, 900)]
    s, _ = bignum(60, y + 2, 400, N["KfiveComp"], "Sau 5 lượt phản hồi (chỉ đo ở Sonnet)",
                  f"Spec − vibe = {N['KfiveComp']} [{N['KfiveCompLo']}; {N['KfiveCompHi']}]: không còn khác biệt "
                  "có ý nghĩa thống kê", NAVY)
    parts.append(s)
    s, _ = bignum(500, y + 2, 400, N["SmokeRoundsSonnetVibe"], "Số vòng dùng thử của vibe",
                  f"Khoảng hai vòng ({N['SmokeRoundsSonnetVibe']} vòng, trung vị)", ORANGE)
    parts.append(s)
    notes = ""  # see _notes()
    return Page("feedback", 23, "Có phản hồi, vibe thu hẹp khoảng cách sau hai vòng",
                S(fig, group("k5", 60, y - 6, 840, 120, *parts)), notes)


def p12():
    _, qrows = tex_table("b3_quality")
    _, crows = tex_table("b3_coverage")
    rows = []
    for q, c in zip(qrows, crows):
        rows.append([q[0], q[1], q[2], q[3], q[4], c[6]])
    header = ["Mô hình", "Nhánh", "Ý người dùng (%)", "Hồi quy (% test đạt)", "Review (1–5)",
              "Độ phủ phần mã mới (%)"]
    tb, bottom = table(60, 112, [100, 190, 130, 140, 130, 150], header, rows, size=13.5, row_h=31,
                       shade_col=4, aligns=["start", "start", "end", "end", "end", "end"], head_size=12.5)
    tab = group("quality-table", 60, 112, 840, bottom - 112, tb)
    y = bottom + 28
    rv = {(r[0], r[1]): r[4] for r in qrows}
    items = [("Review (chất lượng mã)", f"Opus chấm mã 1–5. Sonnet: spec {rv[('Sonnet', 'Spec')]}, "
              f"vibe {rv[('Sonnet', 'Vibe')]}. Haiku: vibe {rv[('Haiku', 'Vibe')]} cao hơn spec "
              f"{rv[('Haiku', 'Spec')]}.", ORANGE),
             ("Test hồi quy", "Test sẵn có vẫn đạt gần như trọn vẹn ở mọi nhánh.", SPEC),
             ("Độ phủ test", "Phần mã mới được phủ trên ngưỡng 90% ở mọi nhánh.", ABL)]
    cards = []
    for i, (hd, tx, col) in enumerate(items):
        c, _ = card(60 + i * 286, y, 268, 118, hd, [tx], col, plain=True)
        cards.append(c)
    notes = ""  # see _notes()
    return Page("quality", 17, "Chất lượng mã gần nhau ở Sonnet",
                S(tab, group("quality-notes", 60, y, 840, 118, *cards)), notes,
                sub="Ở Haiku, review nghiêng về vibe")


def p13():
    """RQ4 (Sonnet: spec / ablation / vibe) next to the cheaper-model check (spec vs vibe, Sonnet and Haiku)."""
    def bars(x0, w, head, rows, gid):
        parts = []
        s, b = text(x0, 118, w, head, 14.5, NAVY, bold=True)
        parts.append(s)
        y = b + 12
        for lab, val, col in rows:
            v = float(val.replace(",", "."))
            s, _ = text(x0, y + 6, 120, lab, 13.5, INK, nowrap=True)
            parts.append(s)
            bw = (w - 190) * v / 100
            parts.append(rect(x0 + 120, y, bw, 28, col, None, 3))
            s, _ = text(x0 + 128 + bw, y + 5, 70, val, 15, col, bold=True, family=MONO, nowrap=True)
            parts.append(s)
            y += 38
        return group(gid, x0, 118, w, y - 118, *parts), y

    left, ly = bars(60, 450, "RQ4 · Sonnet: điểm tổng (0–100)",
                    [("Spec", N["ScoreSonnetSpecComp"], SPEC), ("Cắt bỏ hỏi đáp", N["ScoreSonnetAblComp"], ABL),
                     ("Vibe", N["ScoreSonnetVibeComp"], VIBE)], "rq4-bars")
    right, ry = bars(550, 350, "Đổi sang mô hình nhỏ, rẻ hơn: điểm tổng",
                     [("Sonnet · spec", N["ScoreSonnetSpecComp"], SPEC), ("Sonnet · vibe", N["ScoreSonnetVibeComp"], VIBE),
                      ("Haiku · spec", N["ScoreHaikuSpecComp"], SPEC), ("Haiku · vibe", N["ScoreHaikuVibeComp"], VIBE)],
                     "h2-bars")
    y = max(ly, ry) + 16
    c1, _ = card(60, y, 450, 118, "Lợi thế đến từ việc hỏi người dùng",
                 [f"Bỏ bước hỏi, giữ quy trình: điểm giảm {N['AblComp'].lstrip('+')} (spec − cắt bỏ hỏi đáp).",
                  f"Quy trình không hỏi chỉ hơn vibe {N['AblMinusVibe']} điểm."], SPEC, size=13.5)
    c2, _ = card(550, y, 350, 118, "Mô hình nhỏ: spec vẫn thắng",
                 [f"Với Haiku, spec hơn vibe {N['MainHaikuComp']} điểm (KTC 95%: {N['MainHaikuCompLo']} đến "
                  f"{N['MainHaikuCompHi']}), gần mức Sonnet {N['MainSonnetComp']}."], ABL, size=13.5, plain=True)
    cap = group("ablation-notes", 60, y, 840, 118, c1, c2)
    notes = ""  # see _notes()
    return Page("ablation", 17, "Lợi thế của spec chủ yếu nhờ hỏi người dùng", S(left, right, cap), notes,
                sub="Nhánh cắt bỏ hỏi đáp chỉ chạy với Sonnet")


def p14():
    top, bh = 112, 322
    # left: spec asks
    L = [rect(60, top, 410, bh, WHITE, SPEC, 8, 1.2)]
    s, b = text(78, top + 12, 374, "Spec hỏi", 15, SPEC, bold=True)
    L.append(s)
    s, b = text(78, b + 2, 374, "Agent đọc mã, đưa bảng quy tắc kèm mặc định tự đề xuất, xin xác nhận:", 13, INK,
                lh=1.35)
    L.append(s)
    tb, tbb = table(78, b + 6, [92, 152, 130], ["Mức", "Ai thấy", "Ai đặt được"],
                    [["Riêng tư", "chủ, biên tập viên", "người sửa được"],
                     ["Cả tổ chức", "mọi thành viên", "người sửa được"],
                     ["Công khai", "mọi người dùng", "chỉ superadmin"]], size=12, row_h=23, head_h=24, head_size=12)
    L.append(tb)
    s, b = text(78, tbb + 10, 374, "Người dùng sửa một quy tắc: «Bộ của tổ chức đã được admin công khai thì chủ sở "
                                   "hữu hay biên tập viên vẫn rút về được... Họ chỉ không tự công khai được thôi.»", 12.5,
                INK, italic=True, lh=1.35)
    L.append(s)
    py = top + bh - 42
    L.append(rect(78, py, 374, 28, "#E9F5EE", None, 14))
    s, _ = text(78, py + 6, 374, "✓ Spec đạt cả mười bốn mục", 13.5, GREEN, bold=True, anchor="middle", nowrap=True)
    L.append(s)
    left = group("spec-asks", 60, top, 410, bh, *L)
    R = [rect(490, top, 410, bh, WHITE, VIBE, 8, 1.2)]
    s, b = text(508, top + 12, 374, "Vibe đoán", 15, VIBE, bold=True)
    R.append(s)
    s, b = text(508, b + 2, 374, "Bản vibe viết đầu tiên trượt tám trên mười bốn mục, ví dụ:", 13)
    R.append(s)
    s, b = bullets(508, b + 8, 374, ["Biên tập viên không chia sẻ được cho cả tổ chức",
                                     "Lựa chọn chia sẻ mất sau khi tải lại trang",
                                     "Không rút về riêng tư được",
                                     "Sai năm quy tắc đề không nói, ví dụ biên tập viên tự công khai được"],
                   13, gap=6)
    R.append(s)
    R.append(rect(508, py, 374, 28, "#FDECEC", None, 14))
    s, _ = text(508, py + 6, 374, "✗ Trượt tám trên mười bốn mục", 13.5, RED, bold=True, anchor="middle", nowrap=True)
    R.append(s)
    right = group("vibe-guesses", 490, top, 410, bh, *R)
    ty = top + bh + 14
    t, tb2 = text(76, ty + 9, 808, "Quy tắc người dùng sửa không có trong câu yêu cầu; chỉ hỏi mới lấy được.", 14, NAVY,
                  bold=True)
    take = group("takeaway", 60, ty, 840, tb2 - ty + 8, rect(60, ty, 840, tb2 - ty + 8, PALE, None, 8), t)
    notes = ""  # see _notes()
    return Page("example", 18, "Ví dụ chia sẻ bộ tài liệu: spec hỏi, vibe đoán",
                S(left, right, take), notes, sub="Spec bày quy tắc ra để người dùng duyệt; vibe phải tự đoán")


def p15():
    _, q = tex_table("b3_quality")
    rev = {(r[0], r[1]): r[4] for r in q}
    ss, sv, hs, hv = (rev[("Sonnet", "Spec")], rev[("Sonnet", "Vibe")], rev[("Haiku", "Spec")],
                      rev[("Haiku", "Vibe")])
    ans = [("RQ1", "Ở bản agent viết ra đầu tiên, cách nào cho kết quả tốt hơn?",
            f"Spec. Với Sonnet, spec làm đúng {N['ScoreSonnetSpecIntent']}% số yêu cầu người dùng muốn, vibe chỉ "
            f"{N['ScoreSonnetVibeIntent']}%; điểm tổng spec hơn vibe {N['MainSonnetComp']} điểm (Haiku: "
            f"{N['MainHaikuComp']} điểm).", ORANGE),
           ("RQ2", "Nếu người dùng thử app và báo lỗi, vibe có đuổi kịp không? Mỗi cách tốn bao nhiêu?",
            f"Có. Sau khoảng hai vòng phản hồi vibe gần bằng spec; sau 5 lượt chỉ còn chênh {N['KfiveComp']} điểm, "
            f"không còn khác biệt. Nhưng người dùng mất {N['EffortSonnetVibeMid']} phút với vibe so với "
            f"{N['EffortSonnetSpecMid']} phút với spec; ngược lại spec tốn tiền coding agent hơn "
            f"({N['UsdSonnetSpec']} so với {N['UsdSonnetVibe']} USD mỗi lần chạy).", VIBE),
           ("RQ3", "Mã viết ra có chất lượng khác nhau không?",
            f"Với Sonnet thì không: test cũ vẫn chạy đạt, độ phủ test trên 90% ở cả hai cách, điểm review chất "
            f"lượng mã {ss} (spec) và {sv} (vibe) trên 5. Với Haiku, review chấm mã vibe cao hơn ({hv} so với {hs}).",
            SPEC),
           ("RQ4", "Spec thắng nhờ hỏi lại người dùng hay nhờ quy trình? Đổi sang mô hình nhỏ hơn thì sao?",
            f"Chủ yếu nhờ hỏi: bỏ bước hỏi mà giữ quy trình thì điểm giảm {N['AblComp'].lstrip('+')}; quy trình "
            f"không hỏi chỉ hơn vibe {N['AblMinusVibe']} điểm. Đổi sang mô hình nhỏ, rẻ hơn (Haiku), spec vẫn thắng "
            f"{N['MainHaikuComp']} điểm.", ABL)]
    parts, y = [], 112.0
    for i, (lab, q, a, col) in enumerate(ans):
        s, _ = text(60, y, 56, lab, 20, col, bold=True, family=MONO, nowrap=True)
        parts.append(s)
        s, tb = text(126, y + 1, 774, q, 14, NAVY, bold=True, lh=1.3)
        parts.append(s)
        s, tb = text(126, tb + 2, 774, a, 13.5, INK, lh=1.35)
        parts.append(s)
        y = tb + 7
        if i < len(ans) - 1:
            parts.append(hline(60, y, 900))
        y += 8
    answers = group("answers", 60, 112, 840, y - 112, *parts)
    # SoICT-style strip: two small rows, label in mono, two items joined by " · "
    rows = [("Hạn chế", "Người dùng, bộ chấm là mô hình; công người là ước lượng · Một ứng dụng, một agent, "
                        "một bản Superpowers"),
            ("Hướng phát triển", f"Chạy lặp nhiều lần khi đủ quota (một lượt khoảng {N['CostTotalUsd']} USD) · "
                                 "Người dùng thật, ứng dụng và agent khác")]
    sy = max(y + 6, 410.0)
    strip, ry = [], sy + 11
    for lab, line in rows:
        s, _ = text(76, ry, 130, lab, 12, NAVY, bold=True, family=MONO, nowrap=True)
        strip.append(s)
        s, rb = text(210, ry, 680, line, 12, GRAY, lh=1.25)
        strip.append(s)
        ry = rb + 9
    sh = ry - sy + 2
    bottom = group("limits-future", 60, sy, 840, sh, rect(60, sy, 840, sh, PALE, None, 8), *strip)
    notes = ""  # see _notes()
    return Page("conclusion", 23, "Spec cho kết quả tốt hơn vibe", S(answers, bottom), notes,
                sub="Vibe chỉ bắt kịp khi người dùng thử app và báo lỗi nhiều vòng")


def p16():
    iw, ih = Image.open(IMAGES / "b3_video_poster.png").size
    h = 340
    w = h * iw / ih
    x = (960 - w) / 2
    pic = (f'<image href="../images/b3_video_poster.png" x="{x:.1f}" y="116" width="{w:.1f}" height="{h}" '
           'preserveAspectRatio="xMidYMid meet"/>')
    poster = group("video", x, 116, w, h, rect(x - 1, 115, w + 2, h + 2, WHITE, LINE, 0, 1), pic)
    notes = ""  # see _notes()
    return Page("demo", 17, "Video demo ViPharmind", S(poster), notes,
                sub="Hỏi đáp có trích dẫn; tổ chức, phân quyền và xuất bản bộ tài liệu")


TASK_DESC = {
    "active-sessions": "Xem và đăng xuất phiên đăng nhập trên thiết bị khác",
    "admin-console": "Trang quản trị hệ thống cho người vận hành",
    "audit-log": "Nhật ký hoạt động: ai làm gì, lúc nào",
    "citation-detail": "Bấm trích dẫn để đọc nguyên văn đoạn tài liệu gốc",
    "collection-visibility": "Chia sẻ bộ tài liệu cho cả tổ chức hoặc công khai",
    "colloquial-names": "Khai báo tên gọi dân gian của thuốc",
    "contact-change": "Đổi email và số điện thoại, có mã xác nhận",
    "content-quotas": "Giới hạn dung lượng và số bộ tài liệu",
    "conversation-history": "Lịch sử hội thoại: xem lại, đổi tên, xóa",
    "conversation-source-scope": "Chọn bộ tài liệu để hỏi trong từng cuộc chat",
    "document-upload": "Tải tệp Markdown hoặc .txt lên thành tài liệu",
    "glossary": "Bảng thuật ngữ, chữ viết tắt cho bộ tài liệu",
    "invitations": "Mời người vào tổ chức qua email",
    "language-switch": "Chuyển ngôn ngữ giữa tiếng Việt và tiếng Anh",
    "member-management": "Phân quyền thành viên trong tổ chức",
    "password-reset": "Quên mật khẩu, đặt lại bằng mã gửi qua email",
    "phone-sign-in": "Đăng nhập bằng số điện thoại và mã SMS",
    "profile-and-password": "Đổi tên hiển thị và mật khẩu",
    "publish-and-releases": "Xuất bản bộ tài liệu để chatbot tìm và trích dẫn",
    "rate-limiting": "Giới hạn số lần gửi mã và đăng nhập sai",
}


def _task_page(key: str, label: str, part: int):
    """Backup: 10 of the 20 tasks, a one-line description and the composite score per model and arm."""
    _, rows = tex_table("b3_per_task")
    rows = rows[(part - 1) * 10: part * 10]
    body = []
    for r in rows:
        name = r[0].replace("\\_", "_")
        body.append([name, TASK_DESC[name], r[1], r[2], r[3], r[4]])
    header = ["Nhiệm vụ", "Yêu cầu", "Sonnet spec", "Sonnet vibe", "Haiku spec", "Haiku vibe"]
    tb, bottom = table(60, 104, [200, 320, 80, 80, 80, 80], header, body, size=12.5, row_h=31,
                       aligns=["start", "start", "end", "end", "end", "end"], head_size=12)
    cap, _ = text(60, bottom + 10, 840, "Điểm tổng 0–100. Spec: khi hoàn tất; vibe: bản viết xong lần đầu.", 12, GRAY)
    return Page(key, 17, f"{label}. 20 nhiệm vụ và điểm ({part}/2)", S(group(f"tasks{part}", 60, 104, 840,
                bottom - 104, tb), cap), "")


def d1():
    return _task_page("d1_tasks_a", "D1", 1)


def d2():
    return _task_page("d2_tasks_b", "D2", 2)


def d3():
    dims = [("Hợp kiến trúc", "Đặt mã đúng tầng theo hướng dẫn của dự án (backend Clean Architecture, frontend theo "
                              "tính năng); dùng lại dịch vụ, component sẵn có."),
            ("Theo quy ước", "Async khi mã async, kiểu lỗi và mã HTTP, i18n cho chữ hiện ra, dùng API client sinh sẵn, "
                             "đặt tên, khai báo kiểu."),
            ("Xử lý lỗi", "Dữ liệu sai, bản ghi không có, thiếu quyền, tranh chấp được xử lý như phần mã còn lại; "
                          "không lỗi im lặng."),
            ("Test", "Có test cho hành vi mới ở đúng các tầng dự án dùng; kiểm hành vi, không kiểm chi tiết cài đặt. "
                     "Không có test thì 1 điểm."),
            ("Dễ đọc", "Tên và cấu trúc rõ, không mã chết hay lặp, có chú thích khi cần."),
            ("Tái sử dụng", "Dùng cái đã có trước khi tự viết: dịch vụ của dự án, rồi framework, rồi thư viện phổ biến."),
            ("Bảo mật", "Kiểm quyền ở mọi điểm vào mới, không lộ dữ liệu giữa người dùng hay tổ chức, không injection, "
                        "không mặc định nguy hiểm.")]
    parts, y = [], 104.0
    for i, (hd, tx) in enumerate(dims):
        s, _ = text(60, y, 30, f"0{i + 1}", 15, ORANGE, bold=True, family=MONO, nowrap=True)
        parts.append(s)
        s, _ = text(100, y + 1, 170, hd, 14, NAVY, bold=True, nowrap=True)
        parts.append(s)
        s, b = text(270, y + 1, 630, tx, 13, INK, lh=1.3)
        parts.append(s)
        y = max(b, y + 20) + 8
        if i < len(dims) - 1:
            parts.append(hline(60, y - 4, 900))
        y += 6
    cap, _ = text(60, y + 4, 840, "Mỗi khía cạnh chấm 1–5 (5: gộp được ngay; 3: gộp sau khi sửa nhỏ; 1: từ chối). "
                                  "Opus không biết mã thuộc nhánh nào; điểm review là trung bình 7 khía cạnh.", 12, GRAY)
    return Page("d3_review", 17, "D3. Bảy khía cạnh review chất lượng mã", S(group("review-dims", 60, 104, 840,
                y - 104, *parts), cap), "")


def p_outline():
    rows = [("Giới thiệu", "ViPharmind, vấn đề, bốn câu hỏi nghiên cứu"),
            ("Nghiên cứu liên quan", "Bốn nghiên cứu gần nhất và khoảng trống"),
            ("Phương pháp", "Nhiệm vụ, ba cách làm, người dùng giả lập, bộ chấm"),
            ("Kết quả", "RQ1 đến RQ4 và một ví dụ"),
            ("Kết luận", "Trả lời bốn câu hỏi, hạn chế, hướng phát triển, video demo")]
    parts, y = [], 112.0
    for i, (name, desc) in enumerate(rows, 1):
        s, _ = numitem(80, y, 700, f"0{i}", name, desc, head_size=17, size=13.5, gap=64)
        parts.append(s)
        if i < len(rows):
            parts.append(hline(144, y + 61, 820))
        y += 76
    notes = ""  # see _notes()
    return Page("outline", 17, "Nội dung trình bày", group("outline", 80, 108, 740, y - 120, *parts), notes)


def p_related():
    rows = [("Hill (2026)", "Quan sát pull request mã nguồn mở: có đặc tả không giảm lỗi.",
             "Công cụ đặc tả chưa được kiểm chứng.", "Thí nghiệm có đối chứng, cùng nhiệm vụ."),
            ("FeatBench (2025)", "Nhiệm vụ thêm tính năng, chấm bằng test.",
             "Cách dựng nhiệm vụ và chấm tự động.", "Giữ nguyên agent, chỉ đổi quy trình; chấm cả ý người dùng."),
            ("Ambig-SWE (2026)", "Đề bài thiếu; agent hỏi người dùng giả lập.",
             "Dùng người dùng giả lập để trả lời.", "Đo cả quy trình đặc tả; người dùng còn thử app và phản hồi."),
            ("Agarwal và cộng sự (2026)", "Phỏng vấn người làm nghề: đặc tả đáng tin hơn nhưng tốn công.",
             "Đánh đổi giữa độ tin cậy và công sức.", "Đo đánh đổi đó bằng số: công người và tiền coding agent.")]
    cw = [170, 240, 200, 230]
    parts = [rect(60, 104, 840, 30, PALE)]
    x = 60
    for w, h in zip(cw, ["Nghiên cứu", "Họ làm gì", "Nhóm học được", "Nhóm làm thêm"]):
        s, _ = text(x + 10, 111, w - 20, h, 12.5, NAVY if h != "Nhóm làm thêm" else GREEN, bold=True, nowrap=True)
        parts.append(s)
        x += w
    y = 134.0
    for i, row in enumerate(rows):
        hs = [text(0, 0, w - 20, c, 13.5, lh=1.35)[1] for c, w in zip(row, cw)]
        rh = max(hs) + 14
        x = 60
        for j, (c, w) in enumerate(zip(row, cw)):
            col = NAVY if j == 0 else (GREEN if j == 3 else INK)
            s, _ = text(x + 10, y + 7, w - 20, c, 13.5, col, bold=j in (0, 3), lh=1.35)
            parts.append(s)
            x += w
        y += rh
        parts.append(hline(60, y, 900, NAVY if i == len(rows) - 1 else LINE))
    tab = group("closest", 60, 104, 840, y - 104, *parts)
    gy = y + 14
    t, tb = text(76, gy + 10, 808, "Khoảng trống: các nghiên cứu trên chưa cho cùng một agent làm cùng nhiệm vụ theo hai cách rồi đo cả "
                                   "độ đúng ý, công người dùng và tiền coding agent.", 14, NAVY,
                 bold=True, lh=1.35)
    gap = group("gap", 60, gy, 840, tb - gy + 10, rect(60, gy, 840, tb - gy + 10, PALE, None, 8), t)
    notes = ""  # see _notes()
    return Page("related", 18, "Chưa có thí nghiệm đối chứng so hai quy trình", S(tab, gap), notes,
                sub="Bốn nghiên cứu gần nhất: họ làm gì, nhóm học được gì, nhóm làm thêm gì")


def p_team():
    cols = [("Doãn Văn An (nhóm trưởng)", NAVY,
             ["Điều phối nhóm, giao việc, duyệt cuối",
              "Thiết kế nghiên cứu: câu hỏi, giả thuyết, ba cách làm",
              "Dựng 20 nhiệm vụ, người dùng giả lập, bộ chạy, bộ chấm",
              "Chạy thực nghiệm, phân tích số liệu",
              "Viết báo cáo, làm slide, thuyết trình"]),
            ("Lê Xuân Lợi", SPEC,
             ["Cùng chọn đề tài, góp ý thiết kế",
              "Tổng quan tài liệu: mở lại và kiểm tra các nguồn trích dẫn",
              "Phản biện phần giới thiệu và phương pháp của báo cáo, slide"]),
            ("Trần Ngọc Bảo", VIBE,
             ["Cùng chọn đề tài, góp ý thiết kế",
              "Kiểm tra độc lập số liệu chính và chi phí",
              "Phản biện phần kết quả và kết luận của báo cáo, slide"])]
    parts, x = [], 60.0
    for (head, accent, items), w in zip(cols, [330, 245, 245]):
        c, _ = card(x, 104, w, 318, head, items, accent, size=13.5)
        parts.append(c)
        x += w + 10
    t, tb = text(76, 448, 808, "Phần lớn khối lượng do nhóm trưởng làm; chi tiết trong bản kê đóng góp cá nhân "
                               "và phiếu đánh giá chéo nộp kèm báo cáo.", 13.5, NAVY)
    foot = group("team-note", 60, 438, 840, tb - 438 + 10, rect(60, 438, 840, tb - 438 + 10, PALE, None, 8), t)
    return Page("d4_team", 17, "D4. Phân công công việc trong nhóm", S(group("team-cols", 60, 104, 840, 318, *parts), foot),
                "")


def p_thanks():
    t1, b = text(124, 300, 560, "Nhóm 12 · 2026.1-IT5421 Chuyên đề nghiên cứu 1", 19, NAVY, bold=True)
    t2, b = text(124, b + 6, 560, "Doãn Văn An, Lê Xuân Lợi, Trần Ngọc Bảo", 19)
    body = S(group("accent", 124, 284, 120, 6, rect(124, 284, 120, 5, ORANGE)),
             group("team", 120, 296, 580, b - 296, t1, t2))
    return Page("thanks", 1, "Cảm ơn thầy và các bạn\nđã lắng nghe", body, "", cover=True,
                subtitle="Mời thầy và các bạn đặt câu hỏi.")


def _label(i: int, p: Page) -> str:
    return p.key[:2].upper() if re.match(r"d\d_", p.key) else str(i)


def _build() -> list[Page]:
    pages = [p01(), p_outline(), p03(), p02(), p05(), p_related(), p04(), p06(), p07(), p08(), p09(), p11(), p10(),
             p12(), p13(), p14(), p15(), p16(), p_thanks(), d1(), d2(), d3(), p_team()]
    notes = _notes()
    for i, p in enumerate(pages, 1):
        p.notes = notes.get(p.key, p.notes)
        backup = re.match(r"d\d_", p.key)
        if p.key in SECTION or backup:
            part = "Dự phòng" if backup else PARTS[SECTION[p.key] - 1]
            p.body = kicker(f"{part} · {TOPIC[p.key]}") + p.body
        if p.sub:
            p.body = subline(p.sub) + p.body
        if not p.cover:
            p.body += footer() + pageno(_label(i, p))
    return pages


class _Lazy(list):
    def __iter__(self):
        if not len(self):
            self.extend(_build())
        return super().__iter__()


PAGES = _Lazy()


# ---------------------------------------------------------------- video (post-processing of the exported pptx)

def postprocess(pptx: Path) -> None:
    """The video slide (key "demo"): replace the poster picture by a movie that plays the demo video.

    The video (about 4 MB) is embedded, so the deck is one self-contained file to hand in: it plays without
    docs/demo/ next to it. The poster frame stays as the movie's
    preview image, so the slide still shows the frame when the file is missing. Slides are found by Page.key,
    never by a fixed index.
    """
    from pptx import Presentation
    keys = [p.key for p in PAGES]
    prs = Presentation(str(pptx))
    assert len(prs.slides) == len(keys), (len(prs.slides), len(keys))
    for i, sl in enumerate(prs.slides, 1):
        for shp in _all_shapes(sl.shapes):
            _fix_textbox(shp)
    for p, sl in zip(PAGES, prs.slides):
        if not p.cover:
            continue
        for shp in sl.placeholders:  # cover-style subtitle: the template's hanging indent shifts line 2
            if shp.has_text_frame:
                for para in shp.text_frame.paragraphs:
                    pPr = para._p.get_or_add_pPr()
                    pPr.set("marL", "0")
                    pPr.set("indent", "0")
    slide = prs.slides[keys.index("demo")]
    pics = [s for s in _all_shapes(slide.shapes) if s.shape_type == 13]
    if not pics:
        prs.save(str(pptx))
        return
    pic = max(pics, key=lambda s: s.width * s.height)
    left, top, w, h = pic.left, pic.top, pic.width, pic.height
    pic._element.getparent().remove(pic._element)
    src = VIDEO if VIDEO.exists() else None
    if src is None:  # no video on this machine: keep a plain poster picture
        slide.shapes.add_picture(str(ASSETS / "video_poster.png"), left, top, w, h)
        prs.save(str(pptx))
        return
    movie = slide.shapes.add_movie(str(src), left, top, w, h, poster_frame_image=str(ASSETS / "video_poster.png"),
                                   mime_type="video/mp4")
    movie.name = "demo-video"
    prs.save(str(pptx))


def _all_shapes(shapes):
    for s in shapes:
        if s.shape_type == 6:
            yield from _all_shapes(s.shapes)
        else:
            yield s


def _fix_textbox(shp) -> None:
    """Exported single-line text boxes are wrap="none" + spAutoFit with an estimated width. LibreOffice shrinks such
    a box around its centre, which shifts left-aligned text sideways; a fixed, slightly wider box keeps every line
    on its authored x in LibreOffice and PowerPoint alike."""
    if not getattr(shp, "has_text_frame", False) or not shp.has_text_frame or shp.is_placeholder:
        return
    from pptx.oxml.ns import qn
    body = shp.text_frame._txBody.find(qn("a:bodyPr"))
    if body is None or body.get("wrap") != "none":
        return
    for fit in body.findall(qn("a:spAutoFit")):
        body.remove(fit)
    body.set("wrap", "square")
    algn = shp.text_frame.paragraphs[0]._p.find(qn("a:pPr"))
    algn = algn.get("algn", "l") if algn is not None else "l"
    extra = int(shp.width * 0.08) + 9525 * 4
    if algn == "ctr":
        shp.left -= extra // 2
    elif algn == "r":
        shp.left -= extra
    shp.width += extra


# ---------------------------------------------------------------- speaker notes (about 40-45 s per content slide)
# One speaker (An, nhóm trưởng) presents the whole talk; backup D4 shows the work split.

def _notes() -> dict[str, str]:
    n = N
    _, q = tex_table("b3_quality")
    rev = {(r[0], r[1]): r[4] for r in q}
    return {
        "cover": (
            "Em chào thầy và các bạn. Em là Doãn Văn An, nhóm trưởng nhóm 12, cùng Lê Xuân Lợi và Trần Ngọc Bảo. "
            "Đề tài của nhóm so sánh hai cách giao việc cho coding agent: phát triển theo đặc tả, tức agent hỏi lại, "
            "viết thiết kế và kế hoạch rồi mới viết mã, và vibe coding, tức người dùng gõ một câu rồi agent làm ngay. "
            "Nhóm làm thực nghiệm có đối chứng trên ViPharmind, trợ lý hỏi đáp về thuốc do nhóm xây dựng."),
        "outline": (
            "Bài trình bày có năm phần: giới thiệu ứng dụng, vấn đề và bốn câu hỏi nghiên cứu; các nghiên cứu liên "
            "quan; phương pháp; kết quả; và kết luận kèm video demo. Dòng chữ cam nhỏ trên tiêu đề mỗi slide cho biết đang ở "
            "phần nào."),
        "vipharmind": (
            "Ứng dụng nền là ViPharmind, trợ lý hỏi đáp về thuốc bằng tiếng Việt do nhóm xây dựng. Ảnh lớn là câu trả "
            "lời về liều paracetamol, mỗi ý có trích dẫn tới Dược thư Quốc gia hoặc tờ hướng dẫn thuốc. Ảnh nhỏ là "
            "trang tổ chức, tab Thành viên. Ứng dụng còn có tài khoản, bộ tài liệu có phân quyền, xuất bản kho tri "
            "thức, nhật ký và hạn mức. Bên phải là một câu hỏi thật: đang cho con bú dùng metformin có sao không. "
            "Gemini 3.8 Flash tự trả lời thì nói là an toàn, trái với Dược thư. Cùng mô hình đó đặt trong ViPharmind "
            "thì nói đúng: metformin bài tiết vào sữa mẹ, có nguy cơ hạ đường huyết ở trẻ, và có trích dẫn nguồn. "
            "Nhóm chọn nó vì đây là ứng dụng thật, nhiều quy tắc nghiệp vụ, và ra đời sau "
            "mốc dữ liệu huấn luyện của mô hình, nên agent không thể nhớ sẵn lời giải."),
        "problem": (
            "Trên ứng dụng như vậy, người dùng thường chỉ gõ cho agent một câu: làm chức năng phân quyền giúp tôi. "
            "Câu đó bỏ ngỏ nhiều quy tắc: ai được đổi vai trò người khác, xóa thành viên có phải xác nhận không, chủ "
            "sở hữu cuối cùng có được rời tổ chức không. Agent phải đoán. Có hai cách làm. Vibe coding: agent làm "
            "ngay, người dùng mở app thử, thấy sai thì nhắn sửa. Phát triển theo đặc tả: agent hỏi lại, viết thiết "
            "kế và kế hoạch cho người dùng duyệt, rồi viết mã theo TDD, ví dụ Superpowers, bộ plugin nổi tiếng cho "
            "coding agent với hơn 333 nghìn sao trên GitHub. Vậy hỏi trước có "
            "đúng ý hơn không, và tốn thêm gì?"),
        "questions": (
            "Nhóm đặt bốn câu hỏi, gắn vào dòng thời gian của một lần giao việc. RQ1: lúc người dùng mở app lần đầu, "
            "spec có đúng ý hơn vibe không. RQ2: vibe cần bao nhiêu vòng phản hồi để đuổi kịp, và mỗi cách tốn bao "
            "nhiêu công người dùng, bao nhiêu tiền coding agent. RQ3: chất lượng mã, độ phủ test và khả năng bảo trì có khác "
            "không. RQ4: spec thắng nhờ hỏi người dùng hay nhờ quy trình, và khi đổi sang mô hình nhỏ, rẻ hơn là "
            "Haiku thì spec có còn thắng không."),
        "related": (
            "Bốn nghiên cứu gần nhất, mỗi dòng đọc từ trái sang phải: họ làm gì, nhóm học được gì, nhóm làm thêm gì. "
            "Hill quan sát pull request mã nguồn mở và thấy đặc tả không giảm lỗi, và nói các công cụ đặc tả chưa được kiểm "
            "chứng; nhóm làm thí nghiệm có đối chứng. Từ FeatBench, nhóm học cách dựng nhiệm vụ và chấm tự động, "
            "nhưng giữ nguyên agent, chỉ đổi quy trình. Từ Ambig-SWE, nhóm học cách dùng người dùng giả lập, và mở "
            "rộng ra cả quy trình đặc tả, người dùng còn thử app và phản hồi. Agarwal và cộng sự nói đặc tả đáng tin "
            "hơn nhưng tốn công; nhóm đo đánh đổi đó bằng số. Khoảng trống: các nghiên cứu này chưa cho cùng một agent làm cùng "
            "nhiệm vụ theo hai cách rồi đo cả độ đúng ý, công người dùng và tiền coding agent."),
        "architecture": (
            "Tiếp theo là phương pháp. Bên trái là kiến trúc ViPharmind: frontend React Router, "
            "backend FastAPI có agent LangGraph, RAG qua Qdrant, Postgres và job xuất bản. Dự án có test, ngưỡng độ "
            f"phủ 90% và các cổng kiểm tra tự động. Cả {n['Tasks']} nhiệm vụ của thí nghiệm đều lấy từ chính ứng dụng này."),
        "arms": (
            "Thí nghiệm có ba cách làm, cùng một câu yêu cầu và cùng tối đa năm lượt người dùng. Spec là Claude Code "
            "cài plugin Superpowers: hỏi làm rõ, viết thiết kế, kế hoạch, rồi viết mã theo TDD. Vibe là Claude Code "
            "trơn, nhận yêu cầu là viết mã. Cắt bỏ hỏi đáp giữ quy trình spec, nhưng người dùng chỉ đáp tùy bạn. So "
            "sánh chính là spec khi làm xong với bản vibe viết đầu tiên, tức mã vibe viết trước lần dùng thử đầu tiên. Mốc này "
            "trả lời câu hỏi: khi người dùng mở app lần đầu, sản phẩm đã đúng ý chưa."),
        "harness": (
            "Người dùng trong thí nghiệm là người dùng giả lập chạy bằng Claude Opus 5.5. Nó nắm đầy đủ ý định của "
            "nhiệm vụ nhưng chỉ trả lời điều được hỏi; câu hỏi về cài đặt kỹ thuật thì đáp tùy bạn. Khi agent báo "
            "xong, tester dùng thử app theo kịch bản, và người dùng phàn nàn một lỗi dễ thấy nhất, giống người dùng "
            f"thật. Agent chạy với hai mô hình Sonnet và Haiku, tổng cộng {n['Units']} lần chạy, mỗi lần trong một "
            "Docker riêng. Brief luôn ngắn như ví dụ ở dưới: một câu, không nêu quy tắc nào."),
        "grading": (
            "Bộ chấm dùng app thật như người dùng. Trước khi chấm, mã được chuẩn bị để bộ chấm không biết lần chạy "
            "thuộc nhánh nào. Phần lớn nhất, 60 điểm, là ý người dùng: tester thao tác app qua trình duyệt và HTTP "
            "rồi thu bằng chứng, checker đọc bằng chứng và kết luận từng mục đạt hay trượt. Ví dụ một mục: chủ sở "
            "hữu đổi vai trò của B sang biên tập viên, tải lại trang, B vẫn phải là biên tập viên. Phần còn lại gồm "
            "test hồi quy, review, cổng chất lượng và lỗi lint mới, cộng thành điểm tổng trên thang 100."),
        "main": (
            "Kết quả RQ1, lúc người dùng mở app lần đầu. Bên trái là Sonnet: điểm tổng spec "
            f"{n['ScoreSonnetSpecComp']}, vibe {n['ScoreSonnetVibeComp']}; spec làm đúng {n['ScoreSonnetSpecIntent']}% "
            f"số mục người dùng muốn, vibe chỉ {n['ScoreSonnetVibeIntent']}%, tức thiếu khoảng một phần ba. Bên phải "
            f"là Haiku: điểm tổng {n['ScoreHaikuSpecComp']} so với {n['ScoreHaikuVibeComp']}, ý người dùng "
            f"{n['ScoreHaikuSpecIntent']}% so với {n['ScoreHaikuVibeIntent']}%. Vậy spec hơn vibe "
            f"{n['MainSonnetComp']} điểm với Sonnet và {n['MainHaikuComp']} điểm với Haiku; khoảng tin cậy 95% đều "
            "nằm trên 0, nên khác biệt này không phải do ngẫu nhiên."),
        "feedback": (
            "RQ2 trước hết hỏi: nếu vibe nhận phản hồi thì sao? Đường cam là điểm trung vị của vibe "
            "qua từng vòng phản hồi, đường xanh nét đứt là điểm cuối của spec. Vibe đi lên nhanh ở hai vòng đầu rồi "
            f"đi ngang, sát đường spec; trung vị số vòng dùng thử là {n['SmokeRoundsSonnetVibe']}. Sau năm lượt phản hồi, "
            f"chỉ đo ở Sonnet, spec trừ vibe còn {n['KfiveComp']} điểm, khoảng tin cậy từ {n['KfiveCompLo']} tới "
            f"{n['KfiveCompHi']}, không còn khác biệt có ý nghĩa thống kê. Vậy nếu người dùng chịu thử app và báo "
            "lỗi, vibe thu hẹp được khoảng cách. Còn cái giá thì sao?"),
        "effort": (
            "Công người dùng được ước lượng bằng mô hình thời gian: gõ, đọc, thử app, mô tả lỗi, mỗi hằng số có mức "
            f"thấp và cao. Với Sonnet, spec tốn khoảng {n['EffortSonnetSpecMid']} phút công người, vibe "
            f"{n['EffortSonnetVibeMid']} phút, vì vibe bắt người dùng thử app và báo lỗi qua nhiều vòng. Trong một kịch "
            f"bản giả sử, người dùng thử app kỹ hơn, con số là {n['OwnerSonnetSpecMid']} so với {n['OwnerSonnetVibeMid']} phút. Vibe bắt người dùng "
            f"rời cuộc chat để mở app thử rồi quay lại chat {n['SwitchesSonnetVibe']} lần, spec "
            f"{n['SwitchesSonnetSpec']} lần. Đổi lại, spec tốn "
            f"tiền coding agent hơn: {n['UsdSonnetSpec']} USD mỗi lần chạy theo giá API, vibe {n['UsdSonnetVibe']} USD, đã gồm "
            f"chi phí chấm. Cả thực nghiệm tốn khoảng {n['CostTotalUsd']} USD quy đổi."),
        "quality": (
            "RQ3 hỏi về chất lượng mã. Ở Sonnet, ba nhánh gần nhau ở mọi thước đo trừ ý người dùng; review bảy "
            f"khía cạnh cho {rev[('Sonnet', 'Spec')]} và {rev[('Sonnet', 'Vibe')]} trên 5. Ở Haiku, review chấm "
            "bản vibe cao hơn bản spec, nên nhóm không nói chất lượng mã ngang nhau ở Haiku. Test hồi quy sẵn có vẫn "
            "đạt gần như trọn vẹn ở mọi nhánh. Phần mã mới agent viết được test phủ trên ngưỡng 90% ở mọi nhánh. "
            "Khác biệt rõ nhất giữa hai cách vẫn là mức đúng ý người dùng."),
        "ablation": (
            "RQ4 hỏi spec thắng nhờ đâu. Nhánh cắt bỏ hỏi đáp giữ quy trình spec nhưng người dùng không cho thêm "
            f"thông tin. Với Sonnet, điểm tổng của spec là {n['ScoreSonnetSpecComp']}, cắt bỏ hỏi đáp "
            f"{n['ScoreSonnetAblComp']}, vibe {n['ScoreSonnetVibeComp']}. Quy trình một mình chỉ nhích lên "
            f"{n['AblMinusVibe']} điểm; phần lớn khoảng cách nằm ở bước từ cắt bỏ lên spec, tức thông tin người dùng "
            f"trả lời: {n['AblComp']} điểm, cận dưới {n['AblCompLower']}, trên 0. Bên phải: nếu đổi sang mô hình "
            f"nhỏ, rẻ hơn là Haiku thì sao? Spec vẫn thắng: {n['ScoreHaikuSpecComp']} so với "
            f"{n['ScoreHaikuVibeComp']}, tức hơn {n['MainHaikuComp']} điểm, khoảng tin cậy từ {n['MainHaikuCompLo']} "
            f"đến {n['MainHaikuCompHi']}, nằm trên 0. Mức này gần với Sonnet là {n['MainSonnetComp']} điểm, nên kết "
            "quả giữ nguyên khi đổi mô hình."),
        "example": (
            "Một ví dụ: nhiệm vụ chia sẻ bộ tài liệu. Bên trái, agent spec đọc mã rồi đưa bảng quy tắc với mặc định "
            "tự đề xuất: riêng tư, cả tổ chức hay công khai, rồi xin xác nhận. Người dùng sửa "
            "đúng một quy tắc: bộ đã được admin công khai thì chủ sở hữu vẫn rút về được. Spec đạt cả mười bốn mục. "
            "Bên phải, vibe phải đoán, và bản viết đầu tiên trượt tám trên mười bốn mục, ví dụ lựa chọn chia sẻ mất sau khi tải "
            "lại trang. Quy tắc người dùng sửa không có "
            "trong câu yêu cầu; chỉ hỏi mới lấy được."),
        "conclusion": (
            "Trả lời bốn câu hỏi. RQ1: lần đầu mở app, bản nào làm đúng ý người dùng hơn? Spec: với Sonnet, spec "
            f"làm đúng {n['ScoreSonnetSpecIntent']}% số yêu cầu người dùng muốn, vibe chỉ {n['ScoreSonnetVibeIntent']}%. "
            "RQ2: nếu người dùng thử app và báo lỗi thì vibe đuổi kịp sau khoảng hai vòng, nhưng người dùng mất "
            f"{n['EffortSonnetVibeMid']} phút thay vì {n['EffortSonnetSpecMid']} phút, còn spec tốn tiền coding agent "
            "hơn. RQ3: với Sonnet, chất lượng mã của hai cách gần như nhau: test cũ vẫn đạt, độ phủ test cao, điểm "
            "review ngang nhau; với Haiku, review chấm mã vibe cao hơn. RQ4: lợi thế của spec chủ yếu đến từ việc "
            "hỏi lại người dùng, không phải từ quy trình; đổi sang mô hình nhỏ, rẻ hơn, spec vẫn thắng. "
            "Hạn chế: người dùng và bộ chấm là mô hình, công người là ước lượng; và mới chỉ một ứng dụng, một "
            "agent, một bản Superpowers. Hướng phát triển: chạy lặp nhiều lần khi đủ quota, và thử với người dùng "
            "thật, ứng dụng và agent khác."),
        "demo": (
            "Cuối cùng là video demo khoảng một phút, gồm hai phần chính: hỏi đáp về thuốc có trích dẫn nguồn, và "
            "tổ chức của khoa dược với phân quyền thành viên, xuất bản bộ tài liệu riêng để chatbot trích đúng phác đồ "
            "của khoa. Em xin phép bật video."),
        "d4_team": (
            "Về phân công: em là nhóm trưởng, điều phối và làm phần lớn khối lượng, từ thiết kế, dựng nhiệm vụ, bộ "
            "chạy, bộ chấm tới chạy thực nghiệm, phân tích, báo cáo và slide. Lợi phụ trách tổng quan tài liệu, "
            "kiểm tra lại các nguồn trích dẫn và phản biện phần giới thiệu, phương pháp. Bảo kiểm tra độc lập số "
            "liệu chính và chi phí, phản biện phần kết quả và kết luận. Cả ba cùng chọn đề tài và góp ý thiết kế."),
        "thanks": (
            "Nhóm em xin cảm ơn thầy và các bạn đã lắng nghe, và rất mong nhận câu hỏi và góp ý."),
    }


def talk_estimate(wpm: float = 150, video_s: float = 62) -> tuple[int, float]:
    """Words in the spoken notes (backups excluded) and the talk length in seconds, video included."""
    words = sum(len(p.notes.split()) for p in PAGES if not re.match(r"d\d_", p.key))
    return words, words / wpm * 60 + video_s
