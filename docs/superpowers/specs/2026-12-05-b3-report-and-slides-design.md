# Báo cáo và slide B3: thiết kế (2026-12-05)

## Mục đích

Bộ sản phẩm cuối kỳ môn Chuyên đề nghiên cứu 1 (IT5421, TS. Nguyễn Thanh Hùng) cho đề tài B3 "Phát triển theo đặc tả
so với vibe coding", viết từ thực nghiệm B3 đã chạy xong (100 lượt, thiết kế `2026-11-25-realistic-spec-vs-vibe-design.md`).
Đề bài và tiêu chí chấm nằm ở `2026-11-15-course-brief.md`. Phần kết quả và phân tích phản biện chiếm 25% điểm, với yêu
cầu số liệu thật, nêu hạn chế, không thổi phồng. Chủ dự án ưu tiên chất lượng hơn tốc độ (2026-12-05).

## Mục tiêu, không làm, phản mục tiêu

- Mục tiêu: báo cáo LaTeX tiếng Việt, thân bài khoảng 18 trang (giới hạn 15–20 trang của thầy không tính bìa, tóm tắt,
  mục lục, tài liệu tham khảo, khai báo AI và phụ lục; chủ dự án 2026-12-05). Thuyết trình 15 phút, khoảng 15 slide chính
  và vài slide dự phòng, chia ba người nói, rồi chiếu video demo ViPharmind khoảng 2 phút.
- Không làm: kể lịch sử sửa lỗi; dùng nghiên cứu bản v1 làm kết quả; báo bản trọng số
  55/15/20/5/5; ghi rằng trọng số được chốt sau khi xem kết quả tạm (chủ dự án: không cần); coi việc mỗi nhiệm vụ chạy
  một lần là điểm cần lo.
- Phản mục tiêu: một con số trên báo cáo hay slide lệch dữ liệu; giấu kết quả không có lợi cho spec (hòa ở K = 5, trọng
  số đều không đạt ở Haiku); slide nhiều chữ hoặc quá giờ (bộ cũ có 22 slide, nói mất 17 phút).

## Ràng buộc (chủ dự án quyết)

- Chỉ ghi số liệu cuối. Phần phương pháp mô tả quy trình cuối cùng, ví dụ "kiểm lại hồi quy khi máy yên", "app chấm
  khởi động tiến trình nền mà agent thêm". Lịch sử sửa chỉ nằm ở design §13–14.
- Kết quả chính luôn có hai dòng cho cả Sonnet và Haiku: điểm tổng (60/10/20/5/5) và điểm chỉ tính phần ý người dùng
  (×100), cùng phép so spec làm xong (K = 5) với vibe một phát.
- Khoảng thời gian luôn kèm trung bình: lấy trung bình mức thấp và mức cao của từng lượt, rồi lấy trung vị qua các nhiệm
  vụ, ví dụ "17,1 phút (12–22)".
- Thứ tự kết quả theo design §14: RQ1 chính, RQ2 mở rộng (vòng phản hồi, công người, K = 5), RQ3 chất lượng code, RQ4
  spec thắng nhờ đâu.
- Đề B3 nêu đích danh chất lượng mã, độ phủ test và khả năng bảo trì. RQ3 có bảng chất lượng đầy đủ và một bảng coverage
  riêng; khả năng bảo trì được gọi tên, đo bằng review mù 7 khía cạnh, vi phạm công cụ tĩnh và cổng chất lượng.
- Báo cáo và slide đều mô tả ngắn bài toán và ViPharmind (ứng dụng hỏi đáp tài liệu dược tiếng Việt mà nhóm xây, dùng
  làm ứng dụng nền cho mọi nhiệm vụ), để thầy hiểu agent làm việc trên cái gì.
- Báo cáo có đúng 5 phần lớn, viết theo kiểu bài báo: đoạn văn liền mạch, ít mục con (tối đa khoảng 4 mục con mỗi phần,
  không có mục cấp ba).
- Văn bản viết theo skill humanizer: không câu tương phản kiểu "không phải X mà là Y", không câu chốt thừa, không chữ
  đậm trang trí, không gạch dài nối câu.
- Không sửa hay commit thay đổi chưa commit của chủ dự án trong `docs/report`, `docs/presentation`, `docs/team` ở bản
  checkout chính.

## Cách làm

| Hướng | Được | Mất |
|---|---|---|
| A. Dùng lại bộ sinh số cũ cho cả báo cáo và slide | Không lệch số, cập nhật bằng một lệnh | Slide giữ kiểu cũ, kém đẹp |
| B. Gõ số tay | Nhanh | Dễ lệch số, phải tắt bước kiểm |
| C. Báo cáo theo A; slide dựng bằng ppt-master trên `template-vi.pptx`, vẫn qua bước kiểm số | Số đúng và slide đẹp | Phải gắn bước kiểm số vào quy trình ppt-master |

Chủ dự án chọn C ("quan trọng là chất lượng") và giữ mẫu `template-vi.pptx` của nhóm.

## Thiết kế

### Nguồn số liệu

Script trong `docs/report/scripts` (viết lại cho B3) đọc `/var/tmp/b3/main/analysis.json`, số công người
(`sdlc_analysis.b3_effort`), `usage.json`, `trajectory.json` và `regression-classes.json`, rồi sinh
`generated/numbers.json`, `numbers.tex` (macro), `generated/tables/*.tex` và `generated/figures/*` (pdf cho báo cáo, png
cho slide). Báo cáo chỉ dùng macro và bảng sinh ra; `check.sh` bắt số gõ tay. Slide lấy số từ `numbers.json`, và
`check_numbers.py` kiểm mọi con số trên slide sau mỗi lần dựng. Khi dữ liệu đổi: chạy lại phân tích, sinh số, build lại
cả hai. Dữ liệu thô ở `/var/tmp/b3` không vào repo; script nhận đường dẫn qua tham số.

### Báo cáo (thân bài khoảng 18 trang, 5 phần)

| Phần | Trang | Nội dung |
|---|---|---|
| Tóm tắt (ngoài thân bài) | | Khoảng 200 từ, có hai số chính |
| 1. Giới thiệu | 2 | Yêu cầu cộc lốc kiểu "Làm chức năng phân quyền giúp tôi" và câu hỏi spec có giúp không; ViPharmind một đoạn; RQ1–RQ4; đóng góp. Không mục con |
| 2. Nghiên cứu liên quan | 2,5 | Đánh giá trợ lý lập trình; phát triển theo đặc tả và vibe coding. Hai mục con, dùng lại phần cũ và cập nhật nguồn |
| 3. Phương pháp | 5,5 | 3.1 ViPharmind và 20 nhiệm vụ (kiến trúc, cách chọn nhiệm vụ phân tầng); 3.2 Ba cách làm và người dùng giả lập (spec, vibe, cắt bỏ; mốc một phát, K = 5; ngân sách lượt); 3.3 Chấm điểm và phân tích (mục ý người dùng, hồi quy, review mù, cổng chất lượng, vi phạm, điểm tổng 60/10/20/5/5, mô hình công người, bootstrap cặp theo nhiệm vụ, một phía, Holm) |
| 4. Kết quả và thảo luận | 7,5 | 4.1 Độ đúng khi mở app lần đầu (RQ1, bảng chính Sonnet và Haiku); 4.2 Vòng phản hồi và công sức (RQ2: hòa ở K = 5, quỹ đạo vibe, công người kèm trung bình, chi phí máy); 4.3 Chất lượng code, độ phủ test, khả năng bảo trì (RQ3, kèm phân loại test hồi quy); 4.4 Spec thắng nhờ đâu, và hạn chế (RQ4: spec so với cắt bỏ, H2, nặng quy tắc; tình huống phân quyền; độ nhạy và hạn chế) |
| 5. Kết luận | 0,5 | Trả lời từng RQ, mỗi RQ một câu |
| Khai báo AI, tài liệu tham khảo, phụ lục | | Phụ lục: danh sách nhiệm vụ, prompt các nhánh, bảng độ nhạy đầy đủ, chi tiết mô hình công người |

Hạn chế cần nêu: mốc một phát được chọn sau khi xem kết quả tạm; công người là ước lượng theo mô hình; một phần điểm do
giám khảo LLM chấm; vài test hồi quy trượt ở mọi nhánh vì tính năng buộc phải đổi giao diện; thời gian đo khi các lượt
chạy song song trên cùng máy.

Hình dự kiến (5–6): diagram kiến trúc ViPharmind; diagram luồng ba nhánh và harness; hiệu số spec − vibe theo nhiệm vụ (Sonnet, Haiku); điểm vibe
qua các vòng so với mức spec; công người theo nhánh (trung bình và khoảng). Khung LaTeX (`main.tex`, `references.bib`,
`check.sh`) dùng lại.

### Slide (15 phút nói, rồi video demo)

Chủ dự án (2026-12-05): mỗi slide đủ nội dung để người nói nhìn vào nói được và người nghe theo dõi được; ưu tiên
diagram, chart, hình chụp và ví dụ hơn chữ; chỗ khó hiểu kèm hình hoặc ví dụ. Diagram phương pháp và kiến trúc là phần
quan trọng nhất của phần đầu.

| # | Slide | Hình chính | Người nói |
|---|---|---|---|
| 1 | Bìa | | 1 |
| 2 | Vấn đề: "Làm chức năng phân quyền giúp tôi" | Ví dụ thật: câu yêu cầu một dòng và kết quả vibe đoán sai | 1 |
| 3 | ViPharmind: bài toán, người dùng | Ảnh chụp màn hình app hỏi đáp có trích dẫn | 1 |
| 4 | Kiến trúc ViPharmind | Diagram kiến trúc (frontend, backend, RAG, Postgres, Qdrant, worker) | 1 |
| 5 | Câu hỏi nghiên cứu | Bốn RQ gắn với một sơ đồ nhỏ | 1 |
| 6 | Ba nhánh so sánh | Diagram luồng của spec, vibe, cắt bỏ (brief, hỏi đáp, spec, plan, code, smoke, phản hồi) | 2 |
| 7 | Nhiệm vụ và người dùng giả lập | Diagram harness: người dùng giả lập, agent, snapshot, mốc một phát và K = 5; ví dụ một brief | 2 |
| 8 | Cách chấm | Diagram pipeline chấm; thanh trọng số 60/10/20/5/5; ví dụ một mục ý người dùng | 2 |
| 9 | Kết quả chính | Chart hiệu số kèm khoảng tin cậy: điểm tổng và chỉ ý người dùng, Sonnet và Haiku | 2 |
| 10 | Công sức người dùng | Chart công người theo nhánh (trung bình và khoảng); dòng thời gian một lượt spec và một lượt vibe | 2 |
| 11 | Vibe đuổi kịp sau phản hồi | Chart điểm vibe qua các vòng so với mức spec | 3 |
| 12 | Chất lượng code và độ phủ test | Chart hoặc bảng gọn theo thành phần; coverage | 3 |
| 13 | Spec thắng nhờ đâu | Chart spec, cắt bỏ, vibe; Haiku so với Sonnet | 3 |
| 14 | Tình huống phân quyền | Ví dụ đặt cạnh nhau: câu hỏi spec đặt ra và chỗ vibe đoán sai | 3 |
| 15 | Hạn chế và kết luận | Ba câu trả lời RQ; danh sách hạn chế ngắn | 3 |
| 16 | Demo ViPharmind (video `docs/demo/vipharmind-demo.mp4`, 1 phút 56 giây, chiếu sau 15 phút nói) | Video | 3 |
| D1–D4 | Dự phòng: độ nhạy; phân loại test hồi quy; chi phí token; chi tiết mô hình công người | Bảng, chart | |

Mỗi slide có tiêu đề là một câu nói lên ý chính, hình chiếm phần lớn, vài dòng chú thích đủ để đọc theo; notes ghi lời
nói và nhắc giờ, khoảng 55 giây mỗi slide. Diagram vẽ bằng một công cụ cho ra SVG hoặc PNG nét (draw.io hoặc vẽ trực
tiếp trong ppt-master), dùng chung cho báo cáo.

### Nơi làm và thứ tự

Làm trên nhánh `b3-harness` (worktree `.worktrees/b3-harness`), không đụng bản checkout chính. Thứ tự: script sinh số,
báo cáo (khung, phương pháp, kết quả, phần còn lại), slide, kiểm số và build sạch, review độc lập (Opus), chủ dự án
duyệt. Báo cáo trước, slide sau.

## Quyết định của người làm (chủ dự án kiểm khi đọc)

- Thay đổi chưa commit của chủ dự án (bản checkout chính, nền cũ `fa60973`): đọc diff và mang sang bản mới những gì còn
  đúng (câu chữ tổng quan, khai báo AI, đóng góp). Các file đó ở bản checkout chính giữ nguyên.
- Số công người chính (slide 9, mục 4.2) lấy theo mô hình chuẩn, chờ app đo bằng thời gian khởi động lại trên máy; dòng
  kịch bản thực tế của chủ dự án đặt ngay dưới. Các biến thể khác vào slide D4 và phụ lục.
- Coverage đang chạy và sẽ xong trước khi viết RQ3; không dùng số tạm.
- Chi phí API (chủ dự án 2026-12-05): báo cáo (mục 4.2 và phần phương pháp) và slide 10 ghi chi phí mỗi lượt theo nhánh và tổng chi phí API của thực nghiệm; slide D3 có phần tách theo vai trò.
- Video demo: nhúng vào slide 16 nếu mẫu pptx phát được, nếu không thì mở file riêng; video không đưa vào repo nếu chưa
  có trong repo.

## Để người làm tự quyết

Cách chia file LaTeX, tên macro, kiểu và màu hình (theo mẫu slide), câu chữ, và chọn lượt nào làm tình huống phân quyền
(một nhiệm vụ nặng quy tắc có chênh lệch rõ, lấy từ dữ liệu thật).
