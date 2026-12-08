# Dàn ý thuyết trình B3 (thiết kế ngắn)

Chủ dự án duyệt hướng 2026-12-05. Sửa bộ slide `docs/presentation/2026.1-IT5421_Nhom12.pptx` (mã dựng `docs/presentation/b3/pages.py`) để bài nói đi theo dàn ý rõ ràng.

**Vì sao.** Bộ slide hiện tại không có mục lục hay mốc phần, nên người nghe không biết đang ở đâu. Dàn ý mới bám bảng chấm của thầy (`docs/superpowers/specs/2026-11-15-course-brief.md`): hiểu vấn đề và tổng quan 20%, phương pháp 20%, kết quả và phản biện 25%, thuyết trình 15% (đúng 15 phút, mạch lạc).

**Mục tiêu.** 5 phần có mục lục. Mỗi slide nội dung có thanh phần ở góc trên. Kết luận trả lời từng RQ. Thêm slide cảm ơn. Bỏ các ý phụ.
**Không làm.** Không đổi số liệu, không đổi kết luận, không đổi slide dự phòng D1–D4 ngoài việc thêm D5.
**Tránh.** Lố 15 phút. Hạn chế khác 3 ý đã chốt. Nói trọng số 55/15/20/5/5, chấm tay, bộ chấm đoán nhánh, hay việc mốc so sánh được chọn sau khi xem kết quả tạm.

**Cách làm.** Có hai hướng: sửa trên `pages.py` hiện có (thêm slide, sắp lại thứ tự, chèn thanh phần, cắt ý), hoặc dựng lại từ đầu. Chọn sửa trên `pages.py`, vì giữ được số liệu đã kiểm (`check_numbers.py`) và nhanh hơn.

## Dàn ý (19 slide nói + video + cảm ơn)

| # | Phần | Slide | Người nói |
|---|---|---|---|
| 1 | | Bìa | Lợi |
| 2 | | Mục lục 5 phần | Lợi |
| 3 | 1 Giới thiệu | ViPharmind: trợ lý tra cứu thuốc nhóm xây dựng | Lợi |
| 4 | 1 | Vấn đề: người dùng chỉ gõ một câu; vibe coding và phát triển theo đặc tả | Lợi |
| 5 | 1 | Bốn câu hỏi nghiên cứu | Lợi |
| 6 | 2 Nghiên cứu liên quan | Một slide: 3–4 nghiên cứu gần nhất (theo bảng `tab:closest` của báo cáo) và khoảng trống | Lợi |
| 7 | 3 Phương pháp | Kiến trúc ViPharmind và cách dựng 20 nhiệm vụ | An |
| 8 | 3 | Ba cách làm (đối chứng) | An |
| 9 | 3 | Người dùng giả lập và bộ chạy (bỏ chi tiết snapshot, ngân sách lượt) | An |
| 10 | 3 | Bộ chấm và điểm tổng | An |
| 11 | 4 Kết quả | RQ1: biểu đồ hiệu số + 1 dòng mức tuyệt đối | An |
| 12 | 4 | RQ2: có phản hồi, vibe thu hẹp khoảng cách | Bảo |
| 13 | 4 | RQ2: công người và chi phí, giữ đủ (công người, kịch bản chủ dự án, chuyển ngữ cảnh, tiền máy mỗi lần chạy, tổng chi phí) | Bảo |
| 14 | 4 | RQ3: bảng gọn hồi quy, review mù, độ phủ phần mã mới (bỏ phân loại hồi quy chi tiết, cột frontend) | Bảo |
| 15 | 4 | RQ4: điểm spec, cắt bỏ hỏi đáp, vibe; 1 dòng H2 (biểu đồ theo nhiệm vụ chuyển sang D5) | Bảo |
| 16 | 4 | Ví dụ chia sẻ bộ tài liệu | Bảo |
| 17 | 5 Kết luận | Trả lời RQ1–RQ4 (phần chính). Một dải nhỏ ở đáy: hạn chế (đúng 3 ý) và hướng phát triển (chạy lặp nhiều lần khi đủ quota, vì một lượt thực nghiệm tốn khoảng 4.224 USD quy đổi; người dùng thật; ứng dụng và agent khác) | Bảo |
| 18 | 5 | Video demo 1:56 | Bảo |
| 19 | | Cảm ơn, mời hỏi đáp | Bảo |
| D1–D5 | | Dự phòng (D5: hiệu số theo từng nhiệm vụ) | An giữ |

Thời gian dự kiến: Giới thiệu khoảng 2:15, Nghiên cứu liên quan 0:45, Phương pháp 3:30, Kết quả 4:45, Kết luận và video 3:00. Tổng khoảng 14:15–15:00. Lời nói mỗi slide nội dung khoảng 40–45 giây.

## Phần để người làm tự quyết

- Kiểu thanh phần: chữ nhỏ ở góc trên, tô đậm phần đang nói, đồng bộ với màu của mẫu.
- Lời nói (notes) viết lại cho khớp các ý đã cắt; người nói ghi ở slide đầu mỗi lượt (1, 7, 12).
- Cập nhật `docs/presentation/b3/speakers.md` theo bảng trên.
- Sau khi dựng: `check_numbers.py --final` phải đạt, xem lại mọi trang PDF.

## Sửa sau (2026-12-05 tối)

Chủ dự án (An) trình bày toàn bộ; cột "Người nói" ở trên không còn dùng. Bỏ tên người nói khỏi slide mục lục và lời nói. Thêm slide 19 "Phân công công việc" (theo `docs/team/contributions.md`) trước slide cảm ơn, để thầy thấy việc của từng người.
