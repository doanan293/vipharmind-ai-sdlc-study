#!/usr/bin/env python3
"""Build the B3 deck: docs/presentation/2026.1-IT5421_Nhom12_slide.pptx and 2026.1-IT5421_Nhom12_slide.pdf.

Route: ppt-master "Edit Native PPTX" (fill a native template). The team template template-vi.pptx is imported
as a round-trip workspace (b3/workspace/, git-ignored, rebuilt on demand); every output page is a renamed copy
of a template slide whose slide-local content is removed and re-authored as SVG, so masters, layouts, fonts and
colours stay the template's. Slide text and speaker notes live in pages.py. Every result number comes from
docs/report/generated/numbers.json (N[...]) or a b3_*.tex table; check_numbers.py checks the built file.

Usage: python3 docs/presentation/b3/build_deck.py [--reimport]
Needs: LibreOffice (soffice), ffmpeg not required (screenshots are in b3/assets/), the ppt-master skill.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from lxml import etree

HERE = Path(__file__).resolve().parent
PRES = HERE.parent
REPO = PRES.parents[1]
WS = HERE / "workspace"
AUTH = WS / "authoring-svg-flat"
OUT_PPTX = PRES / "2026.1-IT5421_Nhom12_slide.pptx"
OUT_PDF = PRES / "2026.1-IT5421_Nhom12_slide.pdf"
TEMPLATE = PRES / "template-vi.pptx"


def _skill() -> Path:
    env = os.environ.get("PPT_MASTER")
    cands = [Path(env)] if env else []
    cands += [REPO / ".claude/skills/ppt-master", REPO.parents[1] / ".claude/skills/ppt-master"]
    for c in cands:
        if (c / "SKILL.md").exists():
            return c
    sys.exit("ppt-master skill not found; set PPT_MASTER")


SKILL = _skill()
SVGNS = "http://www.w3.org/2000/svg"


def run(*args: str) -> str:
    r = subprocess.run([sys.executable, *args], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-4000:], r.stderr[-4000:])
        sys.exit(f"failed: {' '.join(args[:2])}")
    return r.stdout


def import_template(force: bool) -> None:
    if WS.exists() and not force:
        return
    if WS.exists():
        shutil.rmtree(WS)
    run(str(SKILL / "scripts/pptx_to_svg.py"), str(TEMPLATE), "-o", str(WS), "--inheritance-mode", "both",
        "--roundtrip")


def strip_skeleton(source: int, keep: set[str], cover: bool) -> etree._Element:
    """Template slide `source` with its slide-local objects removed (layout/master decoration stays).

    The cover keeps its slide-local decoration (picture, side line) and loses only the short rule under the
    title, which the course block replaces."""
    tree = etree.parse(str(AUTH / f"slide_{source:02d}.svg"))
    root = tree.getroot()
    for el in list(root):
        ref = el.get("data-pptx-source-ref") or ""
        if not ref.startswith("slide:") or el.get("data-ph-type") in keep:
            continue
        if cover and ref != "slide:1432":
            continue
        root.remove(el)
    return root


def set_placeholder(root, ph_types: tuple[str, ...], frame: tuple[float, float, float, float], text_svg: str):
    """Move a kept placeholder (title/subtitle) to `frame` and replace its text with `text_svg`."""
    for g in root:
        if g.get("data-ph-type") in ph_types:
            x, y, w, h = frame
            g.set("data-pptx-frame", f"{x} {y} {w} {h}")
            for child in list(g):
                tag = etree.QName(child).localname
                if tag == "text":
                    g.remove(child)
                elif tag == "path":
                    child.set("d", f"M {x} {y} L {x + w} {y} L {x + w} {y + h} L {x} {y + h} Z")
            frag = etree.fromstring(f'<g xmlns="{SVGNS}">{text_svg}</g>')
            for c in frag:
                g.append(c)
            return
    raise KeyError(ph_types)


def write_page(stem: str, source: int, page) -> None:
    keep = {"title", "ctrTitle", "subTitle"} if page.cover else {"title"}
    root = strip_skeleton(source, keep, page.cover)
    if page.cover:
        for g in list(root):  # the cover keeps its title and subtitle placeholders only
            if g.get("data-ph-type") == "subTitle" and page.subtitle_svg is None:
                root.remove(g)
    set_placeholder(root, ("title", "ctrTitle"), page.title_frame, page.title_svg)
    if page.cover and page.subtitle_svg is not None:
        set_placeholder(root, ("subTitle",), page.subtitle_frame, page.subtitle_svg)
    frag = etree.fromstring(f'<g xmlns="{SVGNS}">{page.body}</g>')
    for c in frag:
        root.append(c)
    etree.ElementTree(root).write(str(AUTH / f"{stem}.svg"), xml_declaration=True, encoding="utf-8")


def main() -> int:
    sys.path.insert(0, str(HERE))
    import pages  # noqa: E402  (slide content; needs the workspace for image copies)

    import_template("--reimport" in sys.argv)
    pages.prepare_images(WS / "images")
    for old in AUTH.glob("p*_*.svg"):
        old.unlink()
    notes_dir = WS / "notes"
    notes_dir.mkdir(exist_ok=True)
    for old in notes_dir.glob("p*_*.md"):
        old.unlink()
    plan = []
    for i, page in enumerate(pages.PAGES, 1):
        stem = f"p{i:02d}_{page.key}"
        write_page(stem, page.source, page)
        (notes_dir / f"{stem}.md").write_text(page.notes.strip() + "\n", encoding="utf-8")
        plan.append({"source_slide": page.source, "svg": f"{stem}.svg"})
    (WS / "page_plan.json").write_text(json.dumps({"schema": "ppt-master.roundtrip-page-plan.v1", "pages": plan},
                                                  indent=2), encoding="utf-8")
    run(str(SKILL / "scripts/svg_authoring_view.py"), str(AUTH), "--refresh-summary")
    rep = subprocess.run([sys.executable, str(SKILL / "scripts/svg_quality_checker.py"), str(WS), "--roundtrip"],
                         capture_output=True, text=True)
    print(rep.stdout[-3000:])
    out = run(str(SKILL / "scripts/svg_to_pptx.py"), str(WS), "--roundtrip", "--primary-language", "vi-VN")
    m = re.findall(r"(/\S+\.pptx)", out)
    print("\n".join(line for line in out.splitlines() if "summary" in line or "Output" in line or "pptx" in line)[-1500:])
    built = Path(m[-1]) if m else max((WS / "exports").glob("*.pptx"), key=lambda p: p.stat().st_mtime)
    shutil.copy(built, OUT_PPTX)
    pages.postprocess(OUT_PPTX)
    tmp = HERE / "workspace" / "pdf"
    tmp.mkdir(exist_ok=True)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(tmp), str(OUT_PPTX)],
                   check=True, capture_output=True, timeout=600)
    shutil.copy(tmp / "2026.1-IT5421_Nhom12.pdf", OUT_PDF)
    print(f"wrote {OUT_PPTX.relative_to(REPO)} and {OUT_PDF.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
