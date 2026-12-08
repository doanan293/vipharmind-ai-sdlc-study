"""Check that every number on the B3 slides comes from docs/report/generated/numbers.json (or the B3 tables).

Usage: python3 check_numbers.py 2026.1-IT5421_Nhom12_slide.pptx [--final]

Reads the text of every slide (not the notes) and reports each number that is neither a value in
numbers.json, nor a number in the generated b3_*.tex tables, nor a fixed design constant listed in ALLOW.
Also counts the [CHỜ KẾT QUẢ] placeholders per slide; with --final any placeholder is an error (deck ready to
present only when this passes).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from pptx import Presentation

HERE = Path(__file__).resolve().parent
NUMBERS = json.loads((HERE.parent / "report" / "generated" / "numbers.json").read_text(encoding="utf-8"))
PENDING = "[CHỜ KẾT QUẢ]"

# B3 design constants and labels, not results. Each needs a reason.
ALLOW = {
    "333": "GitHub stars of obra/superpowers, 333,138 on 2026-12-05 (slide 4)",
    "3.8": "Gemini 3.8 Flash model name (slide 3, SoICT 2026 example)",
    "2026.1": "class code 2026.1-IT5421 (cover)",
    "12": "group number, Nhóm 12 (cover)",
    "60": "composite weight: user intent (design); also login/role switch up to 60 s (effort model, slide D4)",
    "10": "composite weight: regression tests (design)",
    "20": "composite weight: blind review (design); also typing 20 words/min, page understanding 20 s (D4)",
    "5": "composite weights quality gates / new violations, K = 5 user turns (design)",
    "0,25": "penalty per new lint/type error (design)",
    "100": "composite score scale 0–100 and 100 runs (design)",
    "95": "95% confidence interval (design)",
    "90": "coverage threshold 90% (project rule); owner scenario thinking 30–90 s (D4)",
    "7": "seven blind-review aspects (design)",
    "1": "review scale 1–5, RQ1, answer numbering, D1, video length 1:56",
    "2": "RQ2, answer numbering, D2",
    "3": "RQ3, answer numbering, D3",
    "4": "RQ4, D4, review score 'quanh 4/5'",
    "5.5": "model version Claude Opus/Sonnet 5.5",
    "5421": "course code IT5421",
    "20252778": "student ID", "20252781": "student ID", "20251227": "student ID",
    "56": "demo video length 1:56",
    "2026": "year",
    "2025": "publication year, FeatBench (related-work slide)",
    # effort-model constants (slide D4, fixed before the final data)
    "40": "typing 20–40 words/min", "400": "skimming 400–700 words/min", "700": "skimming 400–700 words/min",
    "150": "careful reading 150–250 words/min", "250": "careful reading 150–250 words/min",
    "6": "one trial action 6–15 s", "15": "trial action 6–15 s, test data 15–45 s",
    "45": "page understanding 20–45 s, test data 15–45 s", "30": "bug description 30–120 s",
    "120": "bug description 30–120 s", "7,2": "app restart, measured 7,2 s",
    "01": "outline and step numbering 01–05", "02": "numbering", "03": "numbering", "04": "numbering",
    "05": "numbering",
    "06": "numbering (backup D3 review aspects)",
    "07": "numbering (backup D3 review aspects)",
}
TOKEN = re.compile(r"\d+(?:[.,]\d+)*")
# Numbers in the report's generated B3 tables (built from the same analysis as numbers.json).
TABLES = HERE.parent / "report" / "generated" / "tables"
# numbers.json strings carry signs (+9,4, −0,9); the slide tokens are compared without the sign.
VALUES = {t for v in NUMBERS.values() if v is not None for t in TOKEN.findall(v)} | {
    t for f in TABLES.glob("b3_*.tex") for t in TOKEN.findall(f.read_text("utf-8"))}


def slide_text(slide) -> str:
    parts = []
    for shape in slide.shapes:
        parts.extend(_shape_text(shape))
    return "\n".join(parts)


def _shape_text(shape):
    if shape.name == "pageno":  # slide number, not a result
        return
    if shape.shape_type == 6:  # group
        for s in shape.shapes:
            yield from _shape_text(s)
    if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
        yield shape.text_frame.text
    if getattr(shape, "has_table", False) and shape.has_table:
        for row in shape.table.rows:
            for cell in row.cells:
                yield cell.text


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    final = "--final" in sys.argv
    prs = Presentation(args[0] if args else str(HERE / "2026.1-IT5421_Nhom12_slide.pptx"))
    bad, pending = [], {}
    for i, slide in enumerate(prs.slides, 1):
        text = slide_text(slide)
        if PENDING in text:
            pending[i] = text.count(PENDING)
        for tok in TOKEN.findall(text):
            if tok in VALUES or tok in ALLOW:
                continue
            bad.append((i, tok))
    for i, tok in bad:
        print(f"slide {i}: number {tok!r} not in numbers.json, b3_*.tex or ALLOW")
    total = sum(pending.values())
    print(f"placeholders {PENDING}: {total} on slides {sorted(pending)}")
    if bad:
        print(f"FAIL: {len(bad)} unsourced number(s)")
        return 1
    if final and total:
        print("FAIL: placeholders remain (--final)")
        return 1
    print("OK: every number on the slides is in numbers.json, b3_*.tex or ALLOW")
    return 0


if __name__ == "__main__":
    sys.exit(main())
