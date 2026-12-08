# Ghi chú: conversation-history

Đã gỡ (khoảng 470 dòng mã, chưa tính test và mã sinh):
- Frontend: `ConversationSidebar.tsx`, `RenameConversationDialog.tsx`, `DeleteConversationDialog.tsx` (+ test), chỗ gắn `<ConversationSidebar />` trong `AppSidebar.tsx`, hàm `removeConversationFromCache`, nhóm i18n `chat.json.conversations` (vi, en), chương demo `history.ts` (và chỗ gọi trong `chapters.demo.ts`, `walkthrough.demo.ts`, đánh số lại chương).
- Backend: route `DELETE /conversations/{id}`; `ConversationService.rename`, `delete` và nhánh `title` của `update`; `ConversationRepository.delete` (port, Postgres, bản fake trong bộ nhớ); trường `title` của `UpdateConversationRequest`. Test tương ứng bị cắt hoặc sửa (`test_conversations_api`, `test_conversation_service`, `test_conversation_repository`, `test_openapi`).
- Client sinh: chạy lại `npm run api:openapi` + `npx orval` (hook xóa và kiểu `title` biến mất).
- Rò rỉ khác: bỏ cạnh `shell → conversations` ở `architecture.test.ts`, `.oxlintrc.json`, `frontend/README.md`; sửa dòng bảng route trong `backend/README.md`.

Cố ý giữ lại (người dùng không thấy, nhưng chat hoặc mục khác cần): `GET /conversations` cùng `list_conversations`/`list_for_user` (mục admin-user-conversations dùng), `PATCH /conversations/{id}` chỉ còn `collection_ids` (chọn nguồn), `update_title` của repository và `Conversation.rename`/`InvalidTitle` (chat tự đặt tiêu đề, `application/chat/service.py`), `updateConversationTitle`, `replaceConversationInCache`, `invalidateConversations` (ChatSession, SourcesPopover). Vì vậy hook `useListConversationsInfinite` vẫn có trong client sinh; agent phải tự dựng giao diện thanh bên, hộp thoại đổi tên và xóa, cùng đường xóa và nhánh đổi tên ở backend. Test của repository từng gọi `repo.delete` để kiểm tra cascade nay xóa bằng SQL trực tiếp.

Migration: không. Phụ thuộc: không có chỗ nào cần hành vi thay thế.

Grep sau khi gỡ (`DeleteConversation`, `RenameConversation`, `ConversationSidebar`, `removeConversationFromCache`, `delete_conversation`, `conversations.delete`, `Thao tác với`) ra rỗng.

Kiểm tra trên bản export sạch + patch: `git apply --check remove.patch` sạch; backend `uv sync --frozen --all-packages --all-groups` rồi `uv run pytest -m "" -q` trong backend/ : 862 đạt; frontend `npm ci`, `npx vitest run --maxWorkers=2`: 79 file, 332 test đạt; `tsc --noEmit` và `oxlint` sạch. Các test qdrant đôi khi chập chờn khi máy tải nặng (kết nối container); chạy lại riêng thì đạt.

Cho tester:
- Tạo hai người dùng A và B: đăng ký, lấy mã OTP qua `/__e2e/outbox/messages?to=`. LLM theo kịch bản trả cùng một câu trả lời cho mọi câu hỏi; tiêu đề lấy từ câu hỏi đầu nên mỗi cuộc cần một câu hỏi khác nhau.
- Cuộc trò chuyện chỉ vào danh sách sau khi đã hỏi ít nhất một câu.
- Mục `other-user-cannot-delete-my-chat` là `surface = "api"`: tester dùng cookie của B (kèm CSRF) gọi thẳng đường xóa/đổi tên với id cuộc của A.
- Không có mục kiểm "cuộn để tải thêm": cần hơn một trang dữ liệu (>20 cuộc), quá tốn cho tester.

## Mục thêm (2026-11-27)

Checklist từ 10 mục (4 smoke, 6 heldout) lên 15 mục (7 smoke, 8 heldout). Mọi quy tắc mới đã có sẵn trong `prompt.md` (không thêm câu nào). Dòng dưới là ở commit 69634d38.
- `first-question-title-without-reload` (smoke): hỏi câu đầu trong cuộc mới thì cuộc đó hiện trong thanh bên ngay, không cần tải lại. Thanh bên đọc danh sách từ cache `ConversationSidebar.tsx:56-73,115`; chat làm mới cache đó ở `frontend/app/features/chat/components/ChatSession.tsx:114-120,133` (phần chat được giữ, nhưng chỉ thấy được qua thanh bên đã gỡ). Mutant `title-waits-for-reload`.
- `delete-warns-permanent-loss` (smoke): bước hỏi lại nói rõ xóa là mất vĩnh viễn cả tin nhắn. `DeleteConversationDialog.tsx:69-75`, `frontend/app/i18n/resources/vi/chat.json:98`. `value` mô tả ý (prompt.md nêu ý chứ không nêu câu chữ), checker chấp nhận câu chữ khác cùng ý. Mutant `delete-warning-vague`.
- `delete-other-keeps-current-open` (smoke): xóa cuộc khác không đẩy người dùng ra khỏi cuộc đang đọc. `DeleteConversationDialog.tsx:48-50` (chỉ chuyển trang khi id bị xóa trùng cuộc đang mở). Mutant `delete-always-leaves-chat`. Đặt smoke vì `smoke.md` bước 5 vốn đã xóa cuộc khác trong lúc đang mở một cuộc.
- `delete-open-conversation-goes-new` (heldout): xóa chính cuộc đang mở thì về màn hình hỏi mới. `DeleteConversationDialog.tsx:48-50`. Mutant `delete-open-stays`.
- `too-long-rename` (heldout): tên quá dài bị từ chối (không cắt ngắn rồi lưu). `backend/src/pharma_agent/api/schemas.py:20` (`max_length=80`, trường đã gỡ), `application/conversation/service.py:165-169` (nhánh đổi tên đã gỡ, gọi `Conversation.rename` ở `domain/conversation/models.py:148-151`), `RenameConversationDialog.tsx:26`. Kiểm hành vi với tên khoảng 200 ký tự, không kiểm con số 80 (prompt.md không nêu số). Mutant `long-rename-truncated`.

Không thêm: thứ tự mới nhất ở trên (nằm ở truy vấn danh sách được giữ, không ở phần gỡ), cuộc chưa hỏi gì không hiện (logic chat được giữ), mở cuộc của người khác bằng đường dẫn (route đọc được giữ), đánh dấu cuộc đang mở (chỉ là kiểu hiển thị).

Lưu ý cho tester: `delete-other-keeps-current-open` và `delete-open-conversation-goes-new` cần mở cuộc bằng thanh bên rồi xóa từ thanh bên trong cùng trang (không tải lại giữa chừng). Mutant `title-waits-for-reload` dựa vào việc danh sách không tự tải lại khi không đổi tiêu điểm cửa sổ; nếu calibration thấy mutant vẫn đạt mục đó thì do react-query tự làm mới, không phải lỗi mục.

## Soát 2026-11-27

Theo bản soát độc lập; vẫn 15 mục (7 smoke, 8 heldout).
- `too-long-rename`: đạt nếu tên quá dài không bao giờ được lưu đủ và không bị lặng lẽ cắt sau khi người dùng đã nhập; ô nhập không nhận quá giới hạn (maxLength) cũng tính là đúng. Mutant `long-rename-truncated` vẫn trượt (form nhận đủ, máy chủ cắt lặng lẽ).
- `delete-other-keeps-current-open`: chuyển sang `allowed`, `value`/`expect` đòi cả hai: tiêu đề Y biến khỏi thanh bên và X vẫn mở.
- `first-question-title-without-reload`: sau khi trả lời xong bấm "cuộc mới" để câu hỏi chỉ còn ở thanh bên. Calibration phải xác nhận mutant `title-waits-for-reload` vẫn trượt (thanh bên nằm ở layout, bấm cuộc mới không tải lại danh sách ở bản tham chiếu; nếu có tải lại thì mục phải đổi cách quan sát).
- `smoke.md` không đổi.

## Chuyển sang 9d2dd2a7 (2026-11-27)

`clean_sha` đổi sang 9d2dd2a741da1019c5ee953a4fd9a49e6fd887a3 (bản chuẩn hoá: ruff/pyrefly strict, Biome thay oxlint/prettier, docstring/JSDoc, tách hook). Làm tay trong `/var/tmp/b3/rebase-r2/conversation-history` (helper `~/b3-work/scripts/rebase_manual_r2.py`): remove.patch dựng lại bằng cherry-pick phần gỡ cũ lên clean mới (không dùng `-X ours`), xung đột giải tay.
- remove.patch: backend (`delete`/rename ở service, port, repo) xoá cùng docstring mới. `frontend/.oxlintrc.json` không còn: quy tắc import tương ứng nay sửa trong `frontend/biome.json` (override `app/features/shell/**` cấm thêm `~/features/conversations`, thông báo "features/shell may only import features/auth"), khớp `architecture.test.ts` và README như bản cũ. `conversation-cache.ts` bỏ `removeConversationFromCache` cùng JSDoc; JSDoc của `AppSidebar` bỏ "and conversations"; demo `chapters.demo.ts` (import `ask` thừa) và `walkthrough.demo.ts` (đánh số lại chương, giữ kiểm `ctx.owner` mới).
- Mutant `long-rename-truncated`: giữ docstring mới của `Conversation.rename`. `title-waits-for-reload`: phần `useChat` đã chuyển từ `ChatSession.tsx` sang `hooks/use-pharma-chat.ts`, sửa ở đó (bỏ `invalidateConversations`, chỉ còn `updateConversationTitle`). 6 mutant còn lại áp sạch.
- Alt `alt-claude-sonnet-5-5`: cherry-pick sạch; mã sinh của alt sinh lại không đổi gì.
- Kiểm (export sạch 9d2dd2a7 + remove.patch): ruff check, ruff format --check, pyrefly `--min-severity warn` (0), lint-imports (6 contract), `npm run check` (Biome), `npm run typecheck`, `npm run api:check` đạt; `api:openapi` ra đúng `openapi.json` trong patch; `pytest -m "not integration"`: 756 passed, 114 deselected. Mutant `git apply --check` sạch trên clean, alt sạch trên base; mutant và alt qua pyrefly và tsc sau khi áp.

## Soát đối chứng (2026-11-27)

Dòng code theo cây tham chiếu 39dbf0af. Mục cùng loại không đổi thì đã có đối chứng hoặc lời từ chối riêng (403, 409, 422 kèm thông báo) mà mã nền không tạo ra.

- `other-user-delete-or-rename`: B nhận 404 `ConversationNotFound` (`backend/src/pharma_agent/application/conversation/service.py:204-216`; route `api/routers/conversations.py:72,87`), giống route không tồn tại trên mã nền. Thêm đối chứng: A đổi tên rồi xóa cuộc C2 của mình qua đúng các đường đó; sau đó B nhắm C1, từ chối hay "không tìm thấy" đều tính. Mutant `delete-ignores-owner` vẫn trượt (C1 bị xóa).
