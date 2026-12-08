# Nội dung slide B3 (bản nguồn cho ppt-master)

Quy ước:
- `{Key}` là giá trị `numbers.json` (`docs/report/generated/numbers.json`), chép đúng chuỗi, kể cả dấu `+`, `−`
  và dấu phẩy thập phân. Không gõ số kết quả bằng tay.
- Hằng số thiết kế được gõ thẳng: 60/10/20/5/5, K = 5, 0,25, 20 nhiệm vụ, 100 lần chạy, 95%, 90%, 7 khía cạnh, thời lượng
  video 1:56.
- Hình lấy từ `docs/report/generated/figures/*.png`. Ảnh chụp app lấy từ video `docs/demo/vipharmind-demo.mp4` (ở bản
  checkout chính `/home/andv/personal/HUST/research-topic-1/docs/demo/`): giây 40 (trả lời có trích dẫn, cắt bỏ dòng
  chú thích của video ở đáy) và giây 50 (trang tổ chức, tab Thành viên).
- Tiêu đề mỗi slide là một câu nói lên ý chính. Notes là lời nói, khoảng 40–45 giây mỗi slide, ba người nói (Lợi: slide 1–6,
  An: slide 7–11, Bảo: slide 12–19); dàn ý 5 phần, thanh phần ở góc trên slide 3–18.
- Thuật ngữ: "spec", "vibe", "vibe một phát", "cắt bỏ hỏi đáp", "ý người dùng", "điểm tổng".
- Không ghi: trọng số 55/15/20/5/5; chấm tay; bộ chấm đoán nhánh; việc mốc so sánh hay trọng số được chọn sau khi xem
  kết quả tạm; lịch sử sửa lỗi.

## 1. Bìa
- Tiêu đề: Phát triển theo đặc tả so với vibe coding
- Phụ đề: Nghiên cứu tình huống và thực nghiệm đối chứng trên dự án phần mềm AI cho ngành dược Việt Nam
- IT5421 Chuyên đề nghiên cứu 1, GV TS. Nguyễn Thanh Hùng. Nhóm: Doãn Văn An (20252778M), Lê Xuân Lợi (20252781M),
  Trần Ngọc Bảo (20251227M). Hà Nội, 2026.
- Notes: chào, giới thiệu nhóm và đề tài trong một câu.

## 2. Nội dung trình bày (mục lục)
- Năm phần, mỗi phần một dòng mô tả và người nói: Giới thiệu (Lợi), Nghiên cứu liên quan (Lợi), Phương pháp (An),
  Kết quả (An, Bảo), Kết luận (Bảo).

## 3. ViPharmind: trợ lý hỏi đáp về thuốc bằng tiếng Việt do nhóm xây dựng
- Hình: ảnh chụp app (giây 40, câu trả lời có trích dẫn nguồn) và ảnh nhỏ trang tổ chức (giây 50).
- Chú thích: hỏi đáp có trích dẫn từ Dược thư Quốc gia và tờ hướng dẫn thuốc; tài khoản, tổ chức, bộ tài liệu, xuất
  bản kho tri thức, nhật ký, hạn mức. Đây là ứng dụng nền của mọi nhiệm vụ trong thí nghiệm.
- Notes: vì sao dùng ViPharmind: ứng dụng thật, nhiều quy tắc nghiệp vụ, ra đời sau mốc dữ liệu huấn luyện của mô hình.

## 4. Người dùng chỉ gõ một câu, agent phải đoán phần còn lại
- Hình: khung chat mô phỏng: người dùng "Làm chức năng phân quyền giúp tôi." → agent viết mã ngay. Bên cạnh, danh sách
  những quy tắc câu đó không nói (lấy từ `code/tasks-b3/member-management/prompt.md`): ai được đổi vai trò; xóa phải
  xác nhận; chủ sở hữu cuối cùng không được rời tổ chức; thay đổi có hiệu lực ngay.
- Hai cách làm: vibe coding (làm ngay, thử app, nhắn sửa) và phát triển theo đặc tả (hỏi lại, viết thiết kế và kế
  hoạch, duyệt, TDD; ví dụ bộ skill Superpowers cho Claude Code).
- Notes: câu hỏi đặt ra: hỏi trước có làm sản phẩm đúng ý hơn không, và tốn gì.

## 5. Bốn câu hỏi nghiên cứu
- Hình: sơ đồ nhỏ một dòng thời gian "yêu cầu → (hỏi đáp) → mã → mở app lần đầu → phản hồi → K = 5", gắn RQ vào chỗ
  tương ứng.
- RQ1: Khi người dùng mở app lần đầu, spec có đúng ý hơn vibe không?
- RQ2: Vibe cần bao nhiêu vòng phản hồi để đuổi kịp, và mỗi cách tốn bao nhiêu công người dùng, tiền máy?
- RQ3: Chất lượng mã, độ phủ test, khả năng bảo trì có khác không?
- RQ4: Spec thắng nhờ hỏi người dùng hay nhờ quy trình? Có lớn hơn ở mô hình yếu (Haiku)?
- Notes: không chuyển lời ở đây; Lợi nói tiếp slide 6.

## 6. Nghiên cứu gần nhất chưa so hai quy trình bằng thí nghiệm có đối chứng
- Bảng bốn nghiên cứu của `tab:closest` (`docs/report/sections/02-related-work.tex`): Hill, FeatBench, Mock và Russo,
  Agarwal và cộng sự; cột cách làm (số từ `Lit*`) và điểm khác của nghiên cứu này. Một dòng khoảng trống.

## 7. Kiến trúc ViPharmind và cách dựng {Tasks} nhiệm vụ
- Hình: `diagram_architecture.png` chiếm gần hết slide.
- Chú thích ngắn: frontend React Router; backend FastAPI với agent LangGraph; RAG qua Qdrant; Postgres; job xuất bản;
  bộ test backend và frontend, ngưỡng độ phủ 90%, các cổng kiểm tra tự động.
- Notes: agent trong thí nghiệm phải sửa mã xuyên các lớp này.
- Thêm: cách dựng nhiệm vụ (gỡ một tính năng; brief một câu và ý định đầy đủ; {ItemsMin}–{ItemsMax} mục chấm, tổng
  {ItemsTotal}).

## 8. Ba cách làm, cùng một câu yêu cầu và năm lượt người dùng
- Hình: `diagram_arms.png`.
- Chú thích: spec = Claude Code + plugin Superpowers; vibe = Claude Code trơn; cắt bỏ hỏi đáp = quy trình spec nhưng người
  dùng chỉ đáp "tùy bạn", "ok, làm đi". So sánh chính: spec khi làm xong so với vibe một phát (mã trước lần thử app đầu
  tiên).
- Notes: vì sao mốc một phát: mỗi vòng dùng thử cho vibe xem trước nửa đề chấm; mốc này hỏi đúng "khi người dùng mở app
  lần đầu".

## 9. Người dùng giả lập và bộ chạy
- Hình: `diagram_harness.png`.
- Chú thích: người dùng giả lập (Claude Opus 5.5) nắm ý định đầy đủ, chỉ trả lời điều được hỏi, câu hỏi cài đặt thì
  "tùy bạn"; sau khi agent báo xong, tester dùng thử app và người dùng phàn nàn một lỗi dễ thấy nhất. {Tasks} nhiệm vụ
  ({RulesTasks} nặng quy tắc), Sonnet và Haiku, {Units} lần chạy, mỗi lần chạy trong Docker riêng.
- Ví dụ brief: "Làm chức năng chia sẻ bộ tài liệu cho cả tổ chức hoặc công khai cho mọi người giúp tôi."
- Notes: người dùng giả lập, tester, hai mô hình, số lần chạy.
- Bỏ chi tiết snapshot và ngân sách lượt trên slide.

## 10. Bộ chấm dùng app thật như người dùng
- Hình: `diagram_grading.png`, kèm thanh trọng số 60/10/20/5/5 (ý người dùng, hồi quy, review mù, cổng chất lượng, vi
  phạm mới).
- Ví dụ một mục: "Chủ sở hữu A đổi vai trò của B sang biên tập viên rồi tải lại trang → B vẫn là biên tập viên."
- Notes: tester (Sonnet) thao tác bằng Playwright và HTTP, checker (Opus) chỉ đọc bằng chứng; mã được làm mù trước khi
  chấm.

## 11. Khi mở app lần đầu, spec đúng ý người dùng hơn ở cả hai mô hình
- Hình: `main_effects.png`.
- Chú thích: Sonnet: điểm tổng {MainSonnetComp} [{MainSonnetCompLo}; {MainSonnetCompHi}], ý người dùng
  {MainSonnetIntent}. Haiku: điểm tổng {MainHaikuComp} [{MainHaikuCompLo}; {MainHaikuCompHi}], ý người dùng
  {MainHaikuIntent}. Mức tuyệt đối (Sonnet): spec {ScoreSonnetSpecIntent}% mục ý người dùng, vibe
  {ScoreSonnetVibeIntent}%.
- Notes: khoảng tin cậy 95% bootstrap theo nhiệm vụ, cả bốn đều nằm trên 0.

## 12. Có dùng thử và phản hồi, vibe thu hẹp khoảng cách
- Hình: `trajectory.png`.
- Chú thích: ở K = 5 (Sonnet), spec − vibe = {KfiveComp} [{KfiveCompLo}; {KfiveCompHi}]: không còn khác biệt có ý
  nghĩa thống kê. Vibe chỉ dùng trung bình {TurnsSonnetVibe} lượt; trung vị {FeedbackRoundsSonnetVibe} vòng phản hồi.
- Notes: cái giá là công thử app của người dùng (slide trước).

## 13. Vibe tốn công người dùng hơn, spec tốn tiền máy hơn
- Hình: `effort.png`.
- Chú thích: Sonnet: spec {EffortSonnetSpecMid} phút ({EffortSonnetSpecLo}–{EffortSonnetSpecHi}), vibe
  {EffortSonnetVibeMid} phút ({EffortSonnetVibeLo}–{EffortSonnetVibeHi}); kịch bản chủ dự án {OwnerSonnetSpecMid} so với
  {OwnerSonnetVibeMid} phút. Chuyển ngữ cảnh: {SwitchesSonnetSpec} so với {SwitchesSonnetVibe} lần. Tiền máy mỗi lần chạy
  (giá API, gồm cả chi phí chấm): spec {UsdSonnetSpec} USD, vibe {UsdSonnetVibe} USD. Cả thực nghiệm: {CostTotalUsd} USD theo giá API.
- Notes: công người là ước lượng theo mô hình thời gian; nhấn mạnh thực nghiệm tốn kém (khoảng {CostTotalUsd} USD quy đổi).

## 14. Chất lượng mã gần nhau ở Sonnet; ở Haiku review mù nghiêng về vibe
- Hình: `quality.png` (hoặc bảng gọn) kèm một dòng coverage từ `b3_coverage.tex` (đạt ngưỡng 90% ở mọi cây đo được).
- Chú thích: Haiku review mù: vibe 4,51, spec 4,04 (từ b3_quality); coverage Sonnet đang cập nhật; test hồi quy còn đạt gần như trọn vẹn; {RegInterfacePct}% test trượt là do
  vỡ giao diện nội bộ.
- Notes: khác biệt nằm ở đúng ý người dùng, không ở chất lượng mã.
- Bản dựng: bảng gọn (ý người dùng, hồi quy, review mù, độ phủ phần mã mới); bỏ phân loại hồi quy chi tiết và cột frontend.

## 15. Lợi thế đến chủ yếu từ việc hỏi người dùng
- Hình: thanh điểm tổng Sonnet: spec {ScoreSonnetSpecComp}, cắt bỏ hỏi đáp {ScoreSonnetAblComp}, vibe
  {ScoreSonnetVibeComp}; bên cạnh `per_task_diff.png` thu nhỏ.
- Chú thích: spec − cắt bỏ {AblComp} (cận dưới {AblCompLower}, khoảng tin cậy còn chứa 0); Haiku so với Sonnet (H2)
  {HtwoComp} [{HtwoCompLo}; {HtwoCompHi}]: không có bằng chứng spec giúp Haiku nhiều hơn.
- Notes: nói rõ khoảng tin cậy của spec − cắt bỏ còn chứa 0.
- Bản dựng: bỏ hình theo nhiệm vụ (sang D5); một dòng H2.

## 16. Ví dụ: chia sẻ bộ tài liệu
- Hình: hai cột. Trái "Spec hỏi lại": agent đọc mã, trình bày bảng chế độ (riêng tư / cả tổ chức / công khai; ai thấy;
  ai được đặt) kèm điểm tự đề xuất và xin xác nhận; người dùng kể tình huống khoa Dược chia sẻ "Phác đồ khoa X" và sửa
  một điểm: "Bộ của tổ chức đã được admin công khai thì chủ sở hữu hay biên tập viên vẫn rút về được... Họ chỉ không tự
  công khai được thôi." Mã spec đạt cả mười bốn mục. Phải "Vibe đoán": mã một phát trượt tám trên mười bốn mục: biên tập
  viên không chia sẻ được, lựa chọn mất sau khi tải lại, không rút về riêng tư được, cùng năm quy tắc không ai nói ra.
- Notes: thông tin người dùng đưa vào khi được hỏi là phần quyết định.

## 17. Kết luận: trả lời RQ1–RQ4
- Mỗi RQ một dòng kết quả có số. Dải nhỏ ở đáy, hai cột: hạn chế (đúng ba: người dùng và bộ chấm là mô hình; công
  người là ước lượng, thời gian đo bị kéo dài vì chạy song song; một ứng dụng, một agent, một bản Superpowers) và hướng
  phát triển (chạy lặp mỗi tổ hợp khi đủ quota, một lượt thực nghiệm khoảng {CostTotalUsd} USD; người dùng thật; ứng
  dụng và agent khác).

## 18. Demo ViPharmind
- Nhúng video `vipharmind-demo.mp4` (1:56) kèm ảnh bìa; nếu không nhúng được thì ảnh bìa và đường dẫn file.

## 19. Cảm ơn
- "Cảm ơn thầy và các bạn đã lắng nghe", mời hỏi đáp, nhóm 12.

## Dự phòng
- D1 Độ nhạy: bảng `b3_sensitivity.tex` (trọng số bằng nhau: Sonnet {SensSonnetEqualWeights}, Haiku
  {SensHaikuEqualWeights}).
- D2 Phân loại test hồi quy: bảng `b3_regression.tex`.
- D3 Chi phí API: mỗi lần chạy theo nhánh, tách tiền máy của cách làm và chi phí chấm (bảng b3_cost) (Usd*), tổng theo nhánh (UsdTotal*), chính {CostMainUsd}, kiểm chính bộ chấm
  {CostCalibrationUsd}, chạy thử {CostPilotUsd}, thay thế {CostSupersededUsd}, tổng {CostTotalUsd} USD.
- D4 Mô hình công người: các hằng số (gõ 20–40 chữ/phút, đọc lướt 400–700, đọc kỹ 150–250, thao tác 6–15 giây, hiểu
  trang 20–45 giây, đăng nhập 20–60 giây, dữ liệu thử 15–45 giây, mô tả lỗi 30–120 giây, khởi động lại app 7,2 giây).
- D5 Hiệu số spec − vibe theo từng nhiệm vụ: `per_task_diff.png` (cả hai mô hình).
