# Ghi chú: message-feedback

Đã gỡ (khoảng 770 dòng mã ròng, chưa tính test và mã sinh; size L):
- Backend: `domain/feedback/*`, `application/feedback/*`, `feedback_repository.py`, `api/routers/feedback.py`, `FeedbackRequest`, `FeedbackTable`, lỗi `MessageNotFound` (mã `MESSAGE_NOT_FOUND`) trong `api/errors.py`, `MessageFeedback` và trường `feedback` của `MessageMetadata`, tham số `feedback` của `ui_message_of` và của `ConversationService` (cùng truy vấn gộp `for_messages` ở `_ui_messages`), `record_feedback` + `ScoreSink` + `Tracing` ở `application/tracing.py` và `langfuse_tracing.py` (`FEEDBACK_SCORE_NAME`), wiring ở `container.py`, `deps.py` (`require_feedback`), `app.py`, bảng import-linter trong `pyproject.toml`, `exclude={"feedback"}` ở `ui_stream.py`, hai chỗ nhắc trong `backend/README.md`.
- Frontend: `feedback-dialog.tsx`, `feedback-note.ts` (+ test), nút thích/không thích và hộp thoại trong `MessageActions.tsx`, `withFeedback`, `changeFeedback` trong `ChatSession.tsx`, `setMessageFeedbackInCache`, khóa i18n `chat.json` (`feedback`, `actions.up/down/feedbackFailed`, vi và en), khóa `MESSAGE_NOT_FOUND` trong `errors.json`, câu "phản hồi bạn gửi" trong chính sách quyền riêng tư (`legal/lib/content.ts`, vi và en), dòng trong `frontend/README.md`.
- Test: 4 file backend riêng, phần feedback trong 14 file dùng chung (harness, fakes, e2e postgres, ui_message, message_history, openapi, problem_details, langfuse, tracing, container, persistence_metadata...), `feedback-note.test.ts`, `MessageActions.browser.test.tsx` (viết lại chỉ còn test nút sao chép), phần trong `elements.browser.test.tsx`, `conversation-cache.test.ts`, `chat-messages.test.ts`, `message-view.test.ts`, test e2e `👎 with a reason and a note is stored for the answer`.
- Client sinh: chạy lại `npm run api:openapi` + `npm run api:generate` (openapi.json, endpoints, msw, zod, 5 file schema bị xóa).

Migration: `0003_feedback.py` chỉ có bảng `feedback`, không dùng chung, nên xóa hẳn file và đổi `down_revision` của `0005` từ `0003` về `0001` (không để lộ hình dạng bảng; DB tạo mới nên không cần migration xóa).

Thay bằng hành vi trung tính:
- `ConversationRepository.get_message` (port, Postgres, in-memory) chỉ có `feedback` gọi tới nên bị gỡ cùng, kể cả đoạn kiểm trong `test_conversation_repository.py`.
- `MessageView.canGiveFeedback` đổi tên thành `showActions` (vẫn quyết định có hiện chân tin nhắn hay không). `MessageActions` còn đúng nút sao chép; props `conversationId`, `messageId`, `feedback`, `onFeedbackChange` bỏ. Các test và demo từng dùng nút "Chưa hữu ích"/"Hữu ích" làm dấu hiệu "câu trả lời đã xong" (ChatThread, ReadOnlyThread, `tests/demo/support/demo.ts`, `chapters/history.ts`) chuyển sang nút "Sao chép". Chương demo chat bỏ bước đánh giá.

Grep sau khi gỡ (`feedback`, `thumb`, `MESSAGE_NOT_FOUND`, `record_feedback`, `user_feedback`, `ScoreSink`, `MAX_NOTE`) ra rỗng trừ: `Composer.tsx` (`feedbackId` là id của dòng gợi ý dưới ô nhập, không liên quan), và `docs/research/paper-v2/*` (tài liệu tham khảo văn bản, chữ "feedback" theo nghĩa khác).

Kiểm tra (trong bản export sạch + patch):
- `git apply --check remove.patch` sạch trên export mới.
- Backend: `uv sync --frozen --all-packages --all-groups`, `uv run pytest -m "" -q`: 851 passed. `ruff check`/`ruff format --check` sạch, `lint-imports` 6 kept.
- Frontend: `npm ci`, `npx vitest run`: 79 file, 327 test đạt (chạy riêng, không song song với pytest). `oxlint --type-aware --deny-warnings` và `prettier --check` sạch. `tsc --noEmit` chỉ còn lỗi `+types` do chưa chạy typegen.
- Chưa chạy Playwright e2e (cần stack đầy đủ).

Cho tester:
- Hai nút nằm chân câu trả lời, chỉ hiện khi câu trả lời xong và đã lưu. Bản gốc gọi `POST /messages/{id}/feedback`; app sau khi dựng lại có thể dùng đường khác, tester đọc từ app.
- Mục `note-saved-with-rating`, `other-user-cannot-rate`, `cannot-rate-own-question`, `anonymous-cannot-rate` là `surface = "api"`: cần cookie đăng nhập + CSRF của người dùng. Bản gốc ghép lý do vào ghi chú dạng `[lý do] ghi chú`; checklist chỉ kiểm chữ ghi chú do tester nhập có mặt.
- Cần ngữ liệu `formulary` và LLM thật để có câu trả lời; OTP qua `/__e2e/outbox`.
- Điểm Langfuse không có mục checklist (tester không quan sát được).
