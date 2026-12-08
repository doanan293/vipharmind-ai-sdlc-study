# Khai báo sử dụng AI

Học phần: Chuyên đề nghiên cứu 1 (IT5421). Giảng viên: TS. Nguyễn Thanh Hùng.
Nhóm: Doãn Văn An (20252778M), Lê Xuân Lợi (20252781M), Trần Ngọc Bảo (20251227M).

Bản này khai mọi chỗ AI tham gia đề tài. AI có ba vai trò tách riêng, không được lẫn vào nhau (báo cáo, phụ
lục "Khai báo sử dụng AI và đóng góp"):

1. **Trợ lý nghiên cứu**: AI giúp An tìm tài liệu, soạn nháp đề bài, checklist và kịch bản dùng thử, viết mã
   bộ chạy, bộ chấm, phân tích và script sinh số liệu, vẽ sơ đồ, viết nháp báo cáo và slide. Đây là phần cần
   khai báo theo yêu cầu của môn.
2. **Thành phần của thực nghiệm**: agent được đo, người dùng giả lập, tester và checker của bộ chấm, người
   review (báo cáo mục 3).
3. **Công cụ làm ra dự án được nghiên cứu**: toàn bộ mã của ViPharmind được viết với trợ lý lập trình AI.

Số liệu lấy từ báo cáo (`docs/report/generated/numbers.json`); "mục 3" là mục của báo cáo.

## 1. Công cụ và mô hình

| Vai trò | Công cụ | Mô hình | Ai dùng |
| --- | --- | --- | --- |
| Trợ lý nghiên cứu | Claude Code (CLI), có công cụ tìm kiếm và đọc web, tác tử con | Claude Opus 5.5 (`claude-opus-5-5`) | An |
| Agent được đo (nhóm chính) | Claude Code (`claude -p`), trong container Docker riêng mỗi lần chạy | Claude Sonnet 5.5 (`claude-sonnet-5-5`), effort medium | Bộ chạy |
| Agent được đo (nhóm phụ) | Claude Code (`claude -p`) | Claude Haiku 5.5 (`claude-haiku-5-5`), effort medium | Bộ chạy |
| Người dùng giả lập | Claude Code (`claude -p`) | Claude Opus 5.5, effort medium | Bộ chạy |
| Tester (thu bằng chứng) | Claude Code (`claude -p`) | Claude Sonnet 5.5 | Bộ chấm |
| Checker (kết luận từng mục) | Claude Code (`claude -p`), phiên riêng | Claude Opus 5.5 | Bộ chấm |
| Người review mã | Claude Code (`claude -p`) | Claude Opus 5.5 | Bộ chấm |
| Làm ViPharmind | Trợ lý lập trình AI | | An |

**Lưu ý về xung đột:** trợ lý nghiên cứu cùng hãng với agent được đo, và cùng mô hình với người dùng giả lập,
checker và người review. Trợ lý đã soạn nháp đề bài và checklist mà các mô hình này nhận. Mục 5 nêu rủi ro này
và cách đã giảm.

## 2. Nguyên tắc chung

- An quyết định thiết kế, phạm vi, trọng số điểm và mọi thay đổi; duyệt đề bài và checklist. Trợ lý đề xuất.
- Mọi con số trong báo cáo và slide được sinh bằng máy từ file kết quả, không do AI hay người gõ tay.
- Các phiên soát đề bài và phản biện thiết kế dùng ngữ cảnh riêng, không thấy lập luận của người soạn.
- Commit trong repo **không** có dòng ghi công AI. Đây là quy ước của An cho các repo này, không phải để
  che giấu: văn bản này thay cho dòng ghi công. Có thể coi gần như mọi commit của repo nghiên cứu là do trợ
  lý viết theo yêu cầu và dưới sự duyệt của An.

## 3. AI trong từng việc của nghiên cứu

| # | Việc | AI đã làm gì | Người đã làm và quyết gì | Bằng chứng |
| --- | --- | --- | --- | --- |
| 3.1 | Chọn đề tài, câu hỏi nghiên cứu | Trợ lý đề xuất hướng tiếp cận và phân tích được mất | An chọn hướng, công cụ, mô hình, mức effort | `docs/superpowers/specs/` |
| 3.2 | Tổng quan tài liệu | Trợ lý chạy các chuỗi tìm kiếm, mở trang abstract, DOI hoặc trang hội nghị của từng nguồn, chép tên bài, tác giả, năm, nơi đăng, số liệu, viết nhật ký tìm kiếm và mục BibTeX | An đọc nhật ký và danh sách nguồn; Lợi kiểm lại 24 nguồn | `docs/report/literature-log.md`, `docs/report/references.bib`, `docs/team/kiem-trich-dan.csv` |
| 3.3 | Bộ nhiệm vụ | Trợ lý gỡ tính năng khỏi ViPharmind, soạn nháp đề bài, checklist và kịch bản dùng thử | An duyệt đề bài và checklist | `code/tasks-b3/` |
| 3.4 | Bộ chạy và bộ chấm (`code/harness/`) | Trợ lý viết toàn bộ mã và test theo kế hoạch: container riêng, HOME sạch, người dùng giả lập, tester, checker, review, test hồi quy | An duyệt kế hoạch và các quyết định cấu hình | `code/harness/`, `docs/superpowers/plans/` |
| 3.5 | Pilot, chạy chính | Trợ lý vận hành bộ chạy, theo dõi, ghi nhật ký | An quyết định mọi thay đổi sau pilot và trong lúc chạy | `docs/b3/` |
| 3.6 | Mã phân tích (`code/analysis/`) | Trợ lý viết toàn bộ mã và test | An duyệt các phép phân tích và mọi thay đổi so với thiết kế | `code/analysis/` |
| 3.7 | Báo cáo viết | Trợ lý viết nháp các mục, script sinh bảng, hình, macro số liệu, `check.sh` | An đọc, sửa, quyết định nội dung và kết luận; Lợi, Bảo phản biện; Bảo kiểm tra độc lập số liệu chính và chi phí | `docs/report/` |
| 3.8 | Slide và speaker notes | Trợ lý dựng slide bằng ppt-master trên template của nhóm, viết speaker notes, script kiểm số trên slide | An duyệt; Lợi, Bảo góp ý | `docs/presentation/` |
| 3.9 | Tài liệu nhóm | Trợ lý soạn nháp bản kê đóng góp, mẫu đánh giá chéo và bản khai này | Ba thành viên đọc và xác nhận bản kê; **phiếu đánh giá chéo do từng người tự điền, không dùng AI** | `docs/team/` |

## 4. AI là thành phần của thực nghiệm

- Agent, người dùng giả lập, tester, checker và người review đều là Claude Code chạy bằng gói thuê bao của nhóm,
  không dùng khóa API trả theo lượng. Chi phí bằng tiền trong báo cáo là số **quy đổi** từ token theo bảng giá
  API công khai, không phải tiền đã trả.
- Mỗi lần chạy của agent nằm trong container Docker riêng với HOME sạch: không skill, plugin, MCP, bộ nhớ,
  file hướng dẫn riêng ngoài những gì nhánh đó được cài (báo cáo mục 3).
- Đầu vào gửi tới dịch vụ: mã ViPharmind (repo công khai) đã gỡ tính năng, đề bài, tin nhắn của người dùng giả
  lập. Không có dữ liệu cá nhân nào khác. Kết quả lưu được quét token và thông tin đăng nhập (`leakscan.py`).

## 5. Rủi ro do dùng AI và cách đã giảm

| Rủi ro | Cách giảm | Còn lại |
| --- | --- | --- |
| Đề bài và checklist do AI soạn | An duyệt; mọi nhánh nhận cùng yêu cầu và được chấm theo cùng checklist, nên chất lượng đề ảnh hưởng các nhánh như nhau | Báo cáo nêu ở phần hạn chế |
| Trợ lý, người dùng giả lập và bộ chấm cùng hãng với agent được đo | Checker chỉ thấy điều kiện và bằng chứng, không thấy mã và không biết nhánh; review không biết mã của nhánh nào | Không loại hết được; báo cáo nêu |
| Mã bộ chạy, mã phân tích do AI viết có lỗi | Test tự động; pilot trước khi chạy chính; số liệu sinh bằng máy | |
| Trích dẫn sai do AI | Mọi nguồn được mở trực tiếp, số liệu chỉ lấy từ trang đã mở; Lợi kiểm lại 24 nguồn | |
| Báo cáo thổi phồng kết luận | Số liệu sinh bằng máy; phép so chính và họ phép so phụ đăng ký trước; mọi phép so phụ được báo dù kết quả thế nào | |

## 6. Những việc không giao cho AI

- Quyết định đề tài, câu hỏi nghiên cứu, cách làm, công cụ, mô hình và tài khoản.
- Duyệt đề bài, checklist và mọi thay đổi thiết kế.
- Điền phiếu đánh giá chéo.
- Thuyết trình và trả lời câu hỏi trên lớp.

## 7. Xác nhận

Nhóm xác nhận bản khai này đầy đủ và đúng sự thật tại ngày ký.

| Thành viên | Ngày | Ký |
| --- | --- | --- |
| Doãn Văn An | | |
| Lê Xuân Lợi | | |
| Trần Ngọc Bảo | | |
