# Dàn ý thuyết trình B3: kế hoạch triển khai

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bộ slide `docs/presentation/2026.1-IT5421_Nhom12.pptx` đi theo dàn ý 5 phần trong bản thiết kế, có mục lục, thanh phần, kết luận theo RQ và slide cảm ơn.

**Architecture:** Sửa `docs/presentation/b3/pages.py` (mỗi slide là một hàm `pNN()` trả `Page`; `_build()` xếp thứ tự; `_notes()` giữ lời nói theo `Page.key`), rồi dựng lại bằng `python3 docs/presentation/b3/build_deck.py`.

**Tech Stack:** Python, ppt-master round-trip (đã có), LibreOffice cho PDF.

**Spec:** `docs/superpowers/specs/2026-12-05-b3-talk-outline-design.md`

## Global Constraints

- Thứ tự, phần và người nói đúng bảng "Dàn ý" của bản thiết kế: 19 slide (bìa, mục lục, 3–17 nội dung, video, cảm ơn) rồi D1–D5.
- Mọi con số lấy từ `N[...]` (numbers.json) hoặc bảng `b3_*.tex`; `python3 docs/presentation/check_numbers.py docs/presentation/2026.1-IT5421_Nhom12.pptx --final` phải in `OK`.
- Hạn chế đúng 3 ý: người dùng và bộ chấm là mô hình; công người là ước lượng, thời gian đo bị kéo dài vì chạy song song; một ứng dụng, một agent, một bản Superpowers. Không nói: trọng số 55/15/20/5/5, chấm tay, bộ chấm đoán nhánh, mốc so sánh chọn sau khi xem kết quả tạm, lịch sử sửa lỗi.
- Hướng phát triển: chạy lặp nhiều lần mỗi tổ hợp khi đủ quota (một lượt thực nghiệm tốn khoảng `N['CostTotalUsd']` USD quy đổi); người dùng thật; ứng dụng và agent khác.
- Tiếng Việt, không gạch ngang dài (—) trong chữ trên slide; thuật ngữ "spec", "vibe", "vibe một phát", "cắt bỏ hỏi đáp", "lần chạy" (không dùng "lượt" cho lần chạy).
- Slide video phải còn là slide có liên kết video (`postprocess` tìm slide video theo `key`, không theo chỉ số cứng).

## Review Focus

- Thanh phần chồng lên tiêu đề hai dòng: kiểm mọi slide có tiêu đề dài (slide 4, 11–15) trong PDF.
- `postprocess` và nhãn số trang dùng chỉ số cứng (`prs.slides[15]`, `i > 16`): sau khi đổi số slide, video và nhãn D1–D5 vẫn đúng.
- Lời nói dài làm lố giờ: tổng lời nói ước theo 150 từ/phút cộng 1:56 video phải ≤ 15:00.
- Slide nghiên cứu liên quan dùng đúng 4 nghiên cứu và trích dẫn trong bảng `tab:closest` của `docs/report/sections/02-related-work.tex`, không tự thêm nguồn.
- Dải hạn chế ở slide kết luận đủ to để đọc (chữ ≥ 14 pt) dù "siêu bé".

---

### Task 1: Dựng lại bộ slide theo dàn ý

**Files:**
- Modify: `docs/presentation/b3/pages.py`
- Modify: `docs/presentation/b3/speakers.md`
- Modify: `docs/presentation/b3/content.md` (đồng bộ dàn ý, chỉ phần đầu mục từng slide)
- Output: `docs/presentation/2026.1-IT5421_Nhom12.pptx`, `.pdf`

**Interfaces:**
- Consumes: các hàm vẽ sẵn có (`text`, `card`, `table`, `bullets`, `group`, `image`, `tex_table`, `N`), `Page(key, source, title, body, notes, ...)`.
- Produces: `section_bar(active: int) -> str` (SVG thanh 5 phần, phần `active` 1–5 tô đậm) chèn vào body mọi slide nội dung; các hàm mới `p_outline()`, `p_related()`, `p_thanks()`, `d5()`.

- [ ] **Step 1:** Thêm `section_bar(active)` và gắn vào slide 3–18 theo cột "Phần" của bản thiết kế (bìa, mục lục, cảm ơn, D1–D5 không có thanh).
- [ ] **Step 2:** Thêm `p_outline()` (5 phần, mỗi phần một dòng mô tả và người nói), `p_related()` (4 nghiên cứu của `tab:closest` + một câu khoảng trống), `p_thanks()` ("Cảm ơn thầy và các bạn", mời hỏi đáp, tên nhóm 12), `d5()` (hình hiệu số theo nhiệm vụ đang ở slide RQ4).
- [ ] **Step 3:** Sắp lại `_build()` đúng thứ tự bản thiết kế; ViPharmind (ảnh app) lên slide 3, slide vấn đề thành slide 4, kiến trúc ở slide 7 kèm cách dựng 20 nhiệm vụ.
- [ ] **Step 4:** Cắt ý: slide 9 bỏ chi tiết snapshot và ngân sách lượt; slide 14 bỏ phân loại hồi quy chi tiết và cột frontend; slide 15 bỏ hình theo nhiệm vụ (sang D5). Slide 11 thêm dòng mức tuyệt đối. Slide 13 giữ đủ.
- [ ] **Step 5:** Slide kết luận: phần chính trả lời RQ1–RQ4 (mỗi RQ một dòng kết quả có số), dải nhỏ ở đáy hai cột "Hạn chế" (3 ý) và "Hướng phát triển" (3 ý của Global Constraints).
- [ ] **Step 6:** Sửa `postprocess` và nhãn số trang để không dùng chỉ số cứng (tìm slide video theo `key`; nhãn `D1`–`D5` cho slide dự phòng). Viết lại lời nói trong `_notes()` cho slide mới và slide bị cắt, người nói ghi ở slide 1, 7, 12; cập nhật `speakers.md`.
- [ ] **Step 7:** Dựng và kiểm:

Run: `python3 docs/presentation/b3/build_deck.py && python3 docs/presentation/check_numbers.py docs/presentation/2026.1-IT5421_Nhom12.pptx --final`
Expected: `wrote ...` rồi `OK: every number ...`. Xem mọi trang PDF (`pdftoppm -r 55`), không chữ tràn, không chồng lấn, video slide còn liên kết.

- [ ] **Step 8: Commit**

```bash
git add docs/presentation/b3 docs/presentation/check_numbers.py docs/presentation/2026.1-IT5421_Nhom12.pptx docs/presentation/2026.1-IT5421_Nhom12.pdf
git commit -m "slides: five-part outline, section bar, conclusion by RQ, related work, thank-you"
```
