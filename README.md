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

Dữ liệu chạy thô của B3 không nằm trong git mà ở Kaggle dataset riêng tư `doanvanan0209/vipharmind-ai-sdlc-b3-evidence` (kiểm bằng `SHA256SUMS`).

Lệnh của từng gói chạy trong thư mục của gói đó (`cd code/harness && uv run pytest`).
