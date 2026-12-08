# Ghi chú: older-messages

Không có mục riêng trong `docs/features.md`; ranh giới tự xác định từ code.

Đã gỡ (172 dòng mã bị xóa, 33 dòng thêm cho hành vi trung tính; chưa tính test, mã sinh, README):
- Frontend: `OlderMessagesLoader.tsx` (+ `history-prepend.browser.test.tsx`); trong `ChatSession.tsx` các prop
  `pages/hasOlder/loadingOlder/onLoadOlder`, state `userScrolled/contentFits`, ResizeObserver, handler cuộn, effect
  ghép trang cũ; trong `ChatThread.tsx` bỏ `useListMessagesInfinite` (dùng `useListMessages` một trang, `limit: 30`);
  `prependOlder` và `olderMessagesFrom` trong `chat-messages.ts` (+ test "history merge"); khóa i18n
  `chat.thread.loadingOlder` (vi, en); test e2e "scrolling to the top loads older messages..." trong
  `tests/e2e/chat.e2e.ts` (cùng helper `topOf`); dòng "loading older messages" trong `frontend/README.md`.
- Backend: tham số `cursor` của `GET /conversations/{id}/messages`. Route nay trả model mới `MessageHistory`
  (`items` thôi, không có `next_cursor`). Dòng bảng route trong `backend/README.md` sửa theo. Test: phần phân trang
  tin nhắn trong `test_lists_page_with_cursors`, kiểm `INVALID_CURSOR` cho route tin nhắn, `next_cursor is None` trong
  `test_message_history_is_a_page_of_ui_messages`; `test_openapi` nay trỏ tới `MessageHistory`.
- Client sinh: chạy lại `npm run api:openapi` + `npx orval` (hook infinite và `ListMessagesParams.cursor` biến mất,
  thêm `schemas/messageHistory.ts`).

Hành vi trung tính: mở một cuộc trò chuyện hiện đúng 30 tin nhắn mới nhất (15 lượt), không có cách tải thêm. Cuộc ngắn
hơn hiện đủ như cũ.

Cố ý giữ lại (mục admin-user-conversations dùng, không được làm vỡ):
- `ConversationService.list_messages(cursor=...)`, `MessagePage` (`next_cursor`), `ConversationRepository.messages`
  với keyset cursor (Postgres + bản fake trong bộ nhớ) và test của chúng (`test_conversation_service`,
  `test_message_history`, `test_conversation_repository`): route admin
  `GET /admin/users/{uid}/conversations/{cid}/messages` vẫn phân trang bằng cursor, `ReadOnlyThread` vẫn có nút "xem
  thêm". Vì vậy phần backend agent phải làm chỉ là mở cursor ra ở route của người dùng; phần chính là frontend (cuộn
  lên tải thêm, giữ vị trí đọc, ghép không lặp/không sót).
- `ReadOnlyThread.tsx` trước gọi `olderMessagesFrom(pages, 0)`; nay tự đảo trang và map `toPharmaMessage` (cùng kết
  quả). Test của nó trả thêm `next_cursor: null` vì fixture `messagePage` giờ theo `MessageHistory`.
- `setMessageFeedbackInCache` (mục message-feedback) chuyển từ dữ liệu infinite sang một trang `MessageHistory`.
- Primitive `components/ui/message-scroller.tsx` giữ nguyên (nền UI), kể cả chú thích về bù vị trí khi chèn tin lên
  trên và `useMessageScrollerScrollable`: đó là gợi ý, nhưng gỡ primitive thì ngoài phạm vi.
- Grep (`OlderMessages`, `loadingOlder`, `prependOlder`, `olderMessagesFrom`, `history-prepend`, `hasOlder`,
  `ListMessagesInfinite`, `tin nhắn cũ`, `older messages`) ra rỗng, trừ chú thích "older messages remain" trong
  `application/conversation/service.py` (phần dùng chung với admin).
- Không migration. citation-detail và feedback không đọc route tin nhắn ngoài qua `ChatThread`; e2e feedback vẫn đọc
  `items` của route.

Kiểm tra trên bản export sạch + patch: `git apply --check remove.patch` sạch; `tsc --noEmit` (sau `react-router
typegen`), `npm run lint`, `prettier --check`, `ruff check`, `ruff format --check` sạch. Backend `uv sync --frozen
--all-packages --all-groups`, `uv run pytest -m "" -q` trong backend/: 862 đạt (5 phút 47 giây). Frontend `npm ci`,
`npx vitest run`: 79 file, 333 test đạt (`--maxWorkers=1`: 73 file / 307 test đạt, 6 file lỗi import do máy tải nặng, chạy lại riêng 6 file đó thì đạt 26/26). Ba mutant `git apply --check` sạch trên cây tham chiếu (export sạch, đã xóa các
đường dẫn của author.md, tính năng còn nguyên).

Cho tester:
- Một trang của bản tham chiếu là 30 tin nhắn (15 lượt); mỗi lượt = 2 tin nhắn. Checklist dùng 60 lượt (120 tin
  nhắn, 4 trang) để vượt xa một trang kể cả khi bản dựng chọn trang lớn hơn (route nền giới hạn 100), và để có nhiều
  chỗ nối giữa các trang.
- Tạo nhanh bằng API trên server e2e (LLM theo kịch bản trả lời mọi câu, không giới hạn tần suất chat): đăng ký và
  đăng nhập A (OTP qua `/api/v1/__e2e/outbox/messages?to=`), `POST /api/v1/conversations` (kèm header `x-csrftoken`
  lấy từ cookie `csrftoken`), rồi lặp 60 lần `POST /api/v1/chat/stream` với
  `{"conversation_id": <id>, "message": "ZQX-OLD-01"}` ... `"ZQX-OLD-60"` (đánh số hai chữ số), đọc hết luồng tới
  `data: [DONE]` trước khi gửi câu tiếp (như `askOverApi` trong `frontend/tests/e2e/support/api.ts`). Gửi tuần tự để
  thứ tự thời gian đúng.
- Sau 60 lượt, đổi tên cuộc: `PATCH /api/v1/conversations/<id>` với `{"title": "Cuộc dài ZQXLONG"}` (kèm
  `x-csrftoken`; route đổi tên có sẵn ở mã nền). Nếu không, tiêu đề tự lấy từ câu hỏi đầu `ZQX-OLD-01` và thanh bên
  luôn có chuỗi đó, làm mục `scroll-up-reaches-first-question` dễ đạt oan trên mã nền. Dù vậy vẫn chỉ tính chữ trong
  khung hội thoại.
- Mở ở cuối cuộc (mã nền đã làm được) không còn là mục riêng: gộp vào `scroll-up-reaches-first-question` (lúc mở
  phải thấy ZQX-OLD-60 ở cuối, rồi cuộn hết phải tới ZQX-OLD-01), để chống hồi quy kiểu "tải cả cuộc và mở ở đầu"
  mà không có mục nào mã nền đạt sẵn. `ask-after-loading-older` phần "hỏi tiếp" mã nền làm được, nhưng phần "đã tải
  tới câu đầu, ZQX-OLD-01 vẫn ở trên" thì không, nên cả mục không đạt trên mã nền.
- `reading-position-after-load`: ghi lại câu hỏi cũ nhất đang có trong trang trước khi tải, cuộn lên đầu một lần
  (không cuộn thêm), chờ câu hỏi ngay trước nó xuất hiện trong DOM, rồi so `getBoundingClientRect()` của câu đã ghi
  với khung cuộn của hội thoại. Bản dựng giữ vị trí đọc: câu đó vẫn ở trong khung nhìn. Bản dựng không giữ vị trí:
  vị trí cuộn đứng ở 0 nên phần mới tải (vài màn hình) đẩy câu đó xuống khỏi khung nhìn.
- `other-user-older-messages` (api): tester bắt yêu cầu tải tin cũ trong trình duyệt của A, gửi lại bằng cookie của
  A (đối chứng) rồi của B. Mã nền không có yêu cầu tải tin cũ nên đối chứng thất bại và mục không đạt.
- Mutant: `skip-boundary-message` (cursor lấy hàng dư nên mất một tin ở mỗi chỗ nối; với 60 lượt mất ZQX-OLD-30),
  `duplicate-boundary-message` (truy vấn gồm cả tin ở cursor và client bỏ lọc trùng; ZQX-OLD-46, ZQX-OLD-17 hiện hai
  lần), `older-appended-below` (trang cũ bị nối xuống dưới). Mutant 1 và 2 ở tầng dùng chung nên cũng làm hỏng xem
  hội thoại của admin; không ảnh hưởng chấm vì checklist không có mục admin.
