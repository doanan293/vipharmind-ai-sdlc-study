# Ghi chú: admin-user-conversations

Đã gỡ (khoảng 290 dòng mã, chưa tính test và mã sinh):
- Backend: 2 route `GET /admin/users/{id}/conversations` và `.../conversations/{cid}/messages` trong `api/routers/admin.py` (cùng import không còn dùng). `ConversationService` giữ nguyên (người dùng thường vẫn dùng).
- Frontend: `UserConversationsSheet.tsx`, `ReadOnlyThread.tsx` (+ test), nút "Conversations" và state dialog trong `UsersSection.tsx`; khóa i18n `users.conversations` và nhóm `conversations` (vi, en).
- Test: `ReadOnlyThread.browser.test.tsx`; đoạn kiểm hai route và "không ghi audit" trong `test_admin_api_postgres.py`; hai tên route trong `test_openapi.py`.
- Client sinh: chạy lại `npm run api:openapi` + `api:generate` (openapi.json, endpoints, msw, zod, hai file schema params).
- Rò rỉ khác đã sửa: câu chính sách quyền riêng tư (`legal/lib/content.ts`, en và vi) bỏ chữ "conversations/hội thoại" khỏi câu quản trị viên đọc được; `architecture.test.ts`, `.oxlintrc.json` và `frontend/README.md` bỏ cạnh `admin → chat` (admin không còn import chat).

Migration: không (tính năng không có bảng/cột riêng). Phụ thuộc: không còn gì gọi vào tính năng, không cần hành vi thay thế.

Grep sau khi gỡ (`admin:users.conversations`, `admin:conversations.messages`, `UserConversationsSheet`, `ReadOnlyThread`, `AdminUsersConversations`, `AdminConversationsMessages`) ra rỗng. Còn cố ý: `docs/` (spec thiết kế) đã bị xóa theo quy tắc export; `backend/README.md` không nhắc tính năng.

Kiểm tra (trong bản export sạch + patch):
- `git apply --check remove.patch` sạch.
- Backend: `uv sync --frozen --all-packages --all-groups`, rồi `uv run pytest -m "" -q` trong backend/: 861 passed.
- Frontend: `npm ci`, `npx vitest run`: 79 file, 335 test đạt. (Chạy song song với pytest thì một số browser test chập chờn do Vite tối ưu lại deps; chạy riêng thì xanh.) `tsc --noEmit` báo lỗi `+types` vì chưa chạy typegen của react-router, không liên quan.

Cho tester:
- Cần superadmin: cấp bằng CLI `pharma-agent superadmin grant <email>` (hoặc cờ `is_superuser` trong DB). Người dùng thường: đăng ký, xác minh email bằng OTP qua `/__e2e/outbox`.
- Hội thoại của A/B: server e2e dùng LLM theo kịch bản, câu nào (không có marker `[e2e:...]`) cũng nhận một câu trả lời có trích dẫn. Tiêu đề lấy từ câu hỏi đầu (tối đa 80 ký tự), nên checklist dùng câu ngắn có mã ZQX. Hội thoại tạo xong mà chưa hỏi sẽ không hiện trong danh sách (đúng quy tắc).
- Mục `regular-user-viewing-others` là `surface = "api"`: tester gọi thẳng đường quản trị, trước bằng phiên superadmin (đối chứng), rồi bằng cookie của người dùng thường.
- Quy tắc "không ghi nhật ký" không có mục checklist riêng vì tester không có cách quan sát ổn định trên UI.

Re-pin 2026-11-27: `clean_sha` đổi sang `1b42402…` (thêm endpoint `/__e2e/outbox/messages` và test e2e của nó, script demo). `remove.patch` áp nguyên vẹn (`git apply --check` sạch trên export mới), không phải sinh lại; tên test trong `regression.txt` không đổi.

## Chuyển sang 9d2dd2a7 (2026-11-27)

`clean_sha` đổi sang `9d2dd2a741da1019c5ee953a4fd9a49e6fd887a3` (bản chuẩn hoá: ruff strict + pyrefly strict, tách hàm route, docstring, Biome thay oxlint, JSDoc). Mọi patch được làm lại bằng tay (`~/b3-work/scripts/rebase_manual_r5.py` với bản giải quyết thủ công), không giữ mã cũ chưa chuẩn hoá.

- `remove.patch`: cherry-pick tự động (`-X ours`) xoá nhầm phần đầu `_add_audit_routes` (route `/audit` dính vào `_add_corpus_routes`) nên bỏ, làm lại: xoá `_add_conversation_routes` và lời gọi, import `CONVERSATION_ID_PATTERN`/`ConversationPage`/`MessagePage`, alias `ConversationId`. Thêm phần mới so với bản cũ: xoá `UserConversationsSheet.browser.test.tsx` và test "opens a user's conversations from the row" trong `UsersSection.browser.test.tsx` (hai test mới có ở bản chuẩn hoá); cạnh `admin → chat` gỡ trong `biome.json` (nhóm `noRestrictedImports` của admin thêm `~/features/chat` và sửa message, thay cho `.oxlintrc.json` cũ), `docs/engineering-guide.md`, `frontend/README.md`, `architecture.test.ts`; sửa docstring/JSDoc còn nhắc tính năng (`build_admin_router`, `application/admin/service.py`, hai JSDoc trong `UsersSection.tsx`). Client sinh khớp `npm run api:openapi` + orval.
- Mutant `admin-routes-no-auth`: mã mới chặn quyền bằng `dependencies=superadmin_only` chứ không qua tham số `actor`, nên mutant bỏ `superadmin_only` khỏi hai route và bỏ luôn tham số `current_superadmin` của `_add_conversation_routes` (để vẫn sạch ruff ARG001). `locked-user-list-empty`: thêm tham số `actor` cho `user_conversations` rồi gọi `admin.get_user`, trả trang rỗng nếu tài khoản bị khoá (sạch ruff). `sheet-keeps-first-user`: áp nguyên, chỉ lệch dòng.
- `alt-claude-sonnet-5-5.patch`: gộp tay xung đột ở `admin.py` (các route của alt đưa vào hàm mới `_add_conversation_routes` có docstring), `CitationSheet.tsx` (giữ annotation `UseQueryResult` mới + `ownerUserId`), `UsersSection.tsx` (cấu trúc tách hàm mới + prop `renderTranscript`), `AdminPage.browser.test.tsx`. Sửa để qua cổng chuẩn mới mà không đổi hành vi: `UserConversations.tsx` dùng `loadedPages` và `Button` thay `<button>`; test route chuyển stub/route component ra mức module và tách helper (giới hạn 60 dòng/hàm); `UsersSection.browser.test.tsx` truyền `renderTranscript`; test postgres tách `user_ids`/`assert_no_writes` (PLR0915); sinh lại client.
- Kiểm tra trên export mới + patch: backend ruff check/format, pyrefly (0 diagnostics), lint-imports (6 kept), `pytest -m "not integration"` 756 passed; frontend `npm ci`, `check`, `typecheck`, `api:check` đều qua; `api:openapi` không đổi `openapi.json`; vitest `architecture.test.ts` + `features/admin`: 29 passed. Với alt: cùng các cổng đều qua, `pytest` 756 passed, `test_admin_api_postgres.py` + `test_openapi.py` (Postgres thật) 9 passed, vitest admin/chat/route 137 passed. `git apply --check` sạch cho 3 mutant trên clean mới và alt trên base mới.
- Còn rò rỉ ngoài tầm patch: clean mới có `frontend/coverage/` (228 file báo cáo coverage, commit nhầm) chứa mã nguồn `UserConversationsSheet.tsx`, `ReadOnlyThread.tsx` và nút trong `UsersSection.tsx`. `remove.patch` cố ý không động vào (sẽ làm bẩn reference diff và needle); cần thêm `frontend/coverage` vào `LEAK_PATHS` của harness (ảnh hưởng mọi task).
