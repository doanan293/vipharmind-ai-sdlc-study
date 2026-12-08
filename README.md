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

Dữ liệu chạy thô của B3 không nằm trong git mà ở Kaggle dataset riêng tư `doanvanan0209/vipharmind-ai-sdlc-b3-evidence` (kiểm bằng `SHA256SUMS`).

Lệnh của từng gói chạy trong thư mục của gói đó (`cd code/harness && uv run pytest`).
