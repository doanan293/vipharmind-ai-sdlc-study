# Phát triển theo đặc tả so với vibe coding

Nghiên cứu tình huống và thực nghiệm đối chứng trên ViPharmind, một dự án phần mềm AI cho ngành dược Việt
Nam. Chuyên đề nghiên cứu 1 (IT5421), TS. Nguyễn Thanh Hùng. Nhóm: Doãn Văn An (nhóm trưởng), Lê Xuân Lợi,
Trần Ngọc Bảo.

## Bố cục

| Thư mục | Nội dung |
| --- | --- |
| `code/` | Mã thực nghiệm B3: `harness/` (bộ chạy và bộ chấm), `analysis/` (phân tích thống kê), `tasks-b3/` (nhiệm vụ, đề bài, danh sách hành vi; 20 nhiệm vụ chính trong `MAIN.txt`), `prompts/b3/` (lời dặn người dùng mô phỏng, tester, checker, người review) |
| `docs/` | Tài liệu: `report/` (báo cáo cuối, LaTeX), `presentation/` (slide bảo vệ), `proposal/` (đề cương), `b3/` (pilot, đóng băng, lưu trữ, bàn giao), `demo/` (video demo), `team/` (bản kê đóng góp, đánh giá chéo, khai báo AI, hỏi đáp), `superpowers/` (thiết kế và kế hoạch) |

Sản phẩm nộp: `docs/report/2026.1-IT5421_Nhom12_report.pdf` và `docs/presentation/2026.1-IT5421_Nhom12_slide.pdf`.

Mã nguồn ViPharmind làm gốc cho B3 (commit `39dbf0af`, trường `clean_sha` trong `code/tasks-b3/*/task.toml`) nằm ở
Release `b3-base` của repo này, dạng git bundle, để repo tự chạy lại được mà không phụ thuộc lịch sử repo ViPharmind:

```bash
gh release download b3-base -R doanan293/vipharmind-ai-sdlc-study
sha256sum -c SHA256SUMS-b3-base
git clone -b b3-base vipharmind-39dbf0af.bundle vipharmind-b3-base
# lệnh b3 của harness: thêm --vipharmind <đường dẫn tới vipharmind-b3-base> (mặc định là ~/personal/vipharmind)
```

Dữ liệu chạy thô của B3 không nằm trong git mà ở Kaggle dataset riêng tư `doanvanan0209/vipharmind-ai-sdlc-b3-evidence`,
chia thành các phần `b3-evidence.tar.gz.part-*` để Kaggle không tự giải nén. Khôi phục:

```bash
kaggle datasets download doanvanan0209/vipharmind-ai-sdlc-b3-evidence --unzip
sha256sum -c SHA256SUMS-parts && cat b3-evidence.tar.gz.part-* > b3-evidence.tar.gz && sha256sum -c SHA256SUMS
tar -xzf b3-evidence.tar.gz   # ra thư mục b3/ (bản /var/tmp/b3 lúc chạy, không gồm bản sao app)
```

## Chạy lại

Ba gói Python dùng uv: `code/harness`, `code/analysis`, `docs/report/scripts`. Lệnh của từng gói chạy trong thư
mục của gói đó, giống CI:

```bash
cd code/harness && uv sync --locked && uv run ruff check . && uv run ruff format --check . && uv run pytest -q
```

Báo cáo (cần TeX Live có XeLaTeX, latexmk, poppler-utils): `bash docs/report/check.sh`, build và kiểm bản nộp;
chi tiết ở `docs/report/README.md`.

Slide (cần LibreOffice, Python có `lxml`): cài skill theo `skills-lock.json` (ppt-master và các skill khác,
vào `.claude/skills/`, bị git bỏ qua) rồi build và kiểm số liệu:

```bash
npx skills install -a claude-code -y   # mạng chậm: đặt SKILLS_CLONE_TIMEOUT_MS cao
python3 docs/presentation/b3/build_deck.py
python3 docs/presentation/check_numbers.py docs/presentation/2026.1-IT5421_Nhom12_slide.pptx --final
```
