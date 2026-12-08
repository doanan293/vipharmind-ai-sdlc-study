# Ghi chú: conversation-source-scope

Đã gỡ (khoảng 315 dòng mã ròng, chưa tính test và mã sinh; 344 dòng xóa, 28 dòng migration mới):
- Backend: tham số `requested` của `PostgresScopeResolver.resolve` và của cổng `ScopeResolver` (resolver còn lại chỉ trả những gì người dùng được xem, đọc lại mỗi lượt); `collection_ids` trong `ChatRequest`, `ChatService.open_turn/ask` và hai route chat; `UpdateConversationRequest.collection_ids`; `ConversationService.update` (+ sentinel `Keep`) thay bằng `rename` đơn giản, route `PATCH /conversations/{id}` chỉ còn đổi tiêu đề (`title` nay bắt buộc); trường `collection_ids` trong `Conversation`, `ConversationView`, `ConversationTable`; `update_scope` ở port, repository Postgres và repository bộ nhớ của test.
- Frontend: `SourcesPopover.tsx` (+ test), phần chọn nguồn và lưu scope trong `NewChat.tsx`, `ConversationSources` trong `ChatSession.tsx`, prop `leading` của `Composer.tsx` (chỉ dùng cho bộ chọn), nhóm i18n `chat.scope` (vi, en), `serveSourceScope` trong `tests/chat/render.tsx`, hai bài e2e/demo có thao tác chọn nguồn (`collections.e2e.ts`, `organizations.e2e.ts`, `demo/chapters/collections.ts`, đã bỏ phần chọn nguồn và phần kiểm trích dẫn phụ thuộc nó).
- Test: hai test scope trong `test_chat_service.py` (+ `FakeScopes`), `test_update_sets_the_sources...` trong `test_conversation_service.py`, `test_a_conversation_keeps_its_chosen_sources` trong `test_collections_api_postgres.py`, kiểm cột trong `test_migrations.py`, nhánh thu hẹp trong `test_scope_resolver.py` và `test_scope_retrieval_integration.py` (hai file này còn lại kiểm quyền xem). `test_conversations_api.py` bỏ `collection_ids` khỏi hình dạng JSON.
- Client sinh: chạy lại `npm run api:openapi` + `npm run api:generate`. `RenameConversationDialog.tsx` đổi tên hằng zod sinh (`updateConversationBodyTitleOneMax` thành `...TitleMax`).
- `backend/README.md`: bỏ nhắc `collection_ids` ở mục collection.

Migration: cột `conversations.collection_ids` nằm trong migration dùng chung `0018`; không sửa lịch sử, thêm `0022_drop_conversation_collection_ids` xóa cột (trạng thái mã nền). Mô hình ORM đã bỏ cột nên `test_upgrade_head_matches_the_models` vẫn đạt.

Hành vi trung tính: chat luôn tìm trong mọi collection người dùng được xem (đúng như khi không chọn gì). Bộ lọc quyền xem của resolver, `collections-core` (#18, danh sách `GET /collections` đã nhóm theo quyền xem) và `PATCH` đổi tiêu đề ở lại.

Grep sau khi gỡ (`collection_ids`, `collectionIds`, `update_scope`, `requested=`, `SourcesPopover`, `ConversationSources`, `SourceScope`, `scope.` i18n) chỉ còn chỗ cố ý: `collection_ids` của `CollectionRepository.current_releases` (hàm của collections-core). `LandingPage.test.tsx` có tên test chứa "scope guard": là chữ của guardrail trên trang giới thiệu, không phải tính năng này, để nguyên.

Kiểm tra (export sạch + patch):
- `git apply --check remove.patch` sạch.
- Backend: `uv sync --frozen --all-packages --all-groups`, rồi `uv run pytest -m "" -q` trong backend/: 857 passed. `ruff check` và `ruff format --check` sạch.
- Frontend: `npm ci`, `npx vitest run --maxWorkers=2`: 79 file, 332 test đạt (lần chạy đầu có hai file lỗi "Failed to fetch dynamically imported module" do tải, chạy lại xanh). `oxlint` sạch; `tsc --noEmit` chỉ còn lỗi `+types` vì chưa chạy typegen.

Cho tester:
- Quan sát được tác dụng của phạm vi nhờ trích dẫn: collection hệ thống `formulary` luôn công khai và là nguồn mặc định có kết quả (câu trả lời kịch bản luôn viết `[1]`, nhưng dấu trích dẫn chỉ sống sót khi tìm kiếm trả về bằng chứng). Chọn chỉ một collection chưa xuất bản thì phạm vi rỗng, không có bằng chứng, câu trả lời hiện không có nguồn trích dẫn.
- Mục `deleted-collection-in-choice` cần xuất bản một collection có tài liệu (nút Xuất bản trong app, job chạy trong tiến trình; có thể gọi `POST /api/v1/__e2e/jobs/drain` để chờ xong) rồi xóa collection đó.
- Người dùng: đăng ký rồi lấy mã OTP email qua `GET /api/v1/__e2e/outbox/messages?to=` (hoặc `/__e2e/outbox/code`).
- Quy tắc "người ngoài không đổi được lựa chọn" không có mục riêng vì phụ thuộc hình dạng API do agent chọn.
- Mục `left-organization-collection-dropped` cần một tổ chức: A tạo tổ chức, tạo bộ tài liệu của tổ chức với mức hiển thị trong tổ chức (bộ "riêng" của tổ chức chỉ biên tập viên trở lên thấy), thêm tài liệu, xuất bản (`/__e2e/jobs/drain`), mời B (link mời trong outbox email của B), B tham gia rồi tự rời tổ chức.
- (2026-11-27) Sửa id cũ trong ghi chú: `deleted-collection-empties-choice` thành `deleted-collection-in-choice` (tên thật trong checklist); bỏ dòng nhắc `empty-choice-rejected` vì checklist không có mục đó. Các mục cũ không đổi.

## Mục thêm (2026-11-27)

Dòng tham chiếu theo bản 69634d38.
- `change-choice-mid-conversation` (smoke): đổi lựa chọn giữa cuộc trò chuyện được lưu ngay và câu hỏi kế tiếp chỉ tìm trong bộ mới chọn. `frontend/app/features/chat/components/SourcesPopover.tsx:142-178` (`ConversationSources` lưu mỗi lần đổi), `ChatSession.tsx:326`, `backend/src/pharma_agent/application/chat/service.py:206-211` (mỗi lượt đọc lựa chọn đã lưu). Mutant: `mid-conversation-pick-not-saved`.
- `several-chosen-collections-combined` (heldout): chọn nhiều bộ thì tìm trong hợp của chúng. `SourcesPopover.tsx:86-95` (`multiple`), `backend/src/pharma_agent/infrastructure/retrieval/scope_resolver.py:26-30`. Mutant: `single-choice-only`.
- `left-organization-collection-dropped` (heldout): lựa chọn chỉ thu hẹp, giao với những gì đang được xem ở mỗi lượt; rời tổ chức thì mất bộ của tổ chức, không quay về tất cả. `scope_resolver.py:24-30`, `infrastructure/persistence/postgres/collection_repository.py:62-71`. Mutant: `choice-bypasses-visibility`.
- `choice-kept-after-rename` (heldout): đổi tên cuộc trò chuyện không xóa lựa chọn. `backend/src/pharma_agent/api/routers/conversations.py:82-83` (chỉ đổi nguồn khi có gửi), `application/conversation/service.py:165-177`. Mutant: `rename-clears-choice`.
- `picker-lists-organization-collections` (heldout): danh sách chọn có bộ của tổ chức người dùng tham gia. `SourcesPopover.tsx:38-52` (nhóm tổ chức ở dòng 44-48), `application/corpus/collections.py:209-213`. Mutant: `picker-omits-org-collections`.

Thêm vào prompt.md: "kể cả bộ của các tổ chức tôi tham gia. Tôi chọn được một hay nhiều bộ cùng lúc; chọn nhiều bộ thì trợ lý tìm trong tất cả các bộ đã chọn." và ", và khi tôi đổi tên cuộc trò chuyện" (trong quy tắc lựa chọn còn nguyên). smoke.md thêm bước 5 (đổi lựa chọn giữa cuộc trò chuyện).

## Soát 2026-11-27

- `several-chosen-collections-combined`: tài liệu của Ghi chú Y có tiêu đề riêng "Liều ZQXYDOC"; `value` là tiêu đề đó, đọc ở thẻ trích dẫn hoặc danh sách nguồn. Đối chứng "chỉ Y" phải trích ZQXYDOC; khi chọn cả hai bộ (X trước, Y sau) câu trả lời phải trích ZQXYDOC chứ không chỉ có [1] (bản bỏ qua lựa chọn nhiều bộ và tìm tất cả sẽ trích nguồn hệ thống và trượt). Mutant `single-choice-only` vẫn trượt (không có trích dẫn).
- `followup-questions` và `picker-lists-organization-collections` chuyển sang smoke (luồng chính); smoke.md bước 3 thêm hai câu hỏi tiếp, thêm bước 6 (bộ của tổ chức hiện trong chỗ chọn).
- Tester không đọc notes.md: các mục cần xuất bản (`deleted-collection-in-choice`, `left-organization-collection-dropped`, `several-chosen-collections-combined`) ghi cách xuất bản và chờ xong trong action.
- Cuối cùng: 13 mục, 6 smoke / 7 heldout.

## Chuyển sang 9d2dd2a7 (2026-11-27)

`clean_sha` đổi sang 9d2dd2a741da1019c5ee953a4fd9a49e6fd887a3 (bản chuẩn hoá: ruff/pyrefly strict, Biome, docstring/JSDoc, `ChatSession` tách hook). Làm tay trong `/var/tmp/b3/rebase-r2/conversation-source-scope` (helper `~/b3-work/scripts/rebase_manual_r2.py`): remove.patch dựng lại bằng cherry-pick phần gỡ cũ lên clean mới (không dùng `-X ours`), xung đột giải tay.
- remove.patch: `ScopeResolver.resolve`/`PostgresScopeResolver.resolve` chỉ còn `user_id`, docstring mới bỏ phần "narrowed to the conversation's choice"/`requested`; `ChatService.start` giữ docstring mới (bỏ đoạn về `collection_ids`); `ConversationService.rename` nhận lại thân hàm từ `update` (đã xoá), docstring "Rename a conversation."; JSDoc `NewChat` bỏ "sources picker". Mới phải thêm vì gate mạnh hơn: docstring cho `UpdateConversationRequest` (D101) và cho `upgrade`/`downgrade` của migration `0022_drop_conversation_collection_ids.py` (D103); giữ import `AsyncIterator` trong `test_chat_service.py`; xoá helper thừa `myNotesCollectionHandler`/`chooseMyNotes` trong `NewChat.browser.test.tsx` (Biome noUnusedVariables, test dùng chúng đã gỡ) và `collection_ids` trong fixture `UserConversationsSheet.browser.test.tsx`. Mã sinh sinh lại bằng `api:openapi` + `api:generate`.
- 8 mutant áp sạch.
- Alt `alt-claude-sonnet-5-5`: `ChatSession.tsx` mới (logic ở `useChatSession`): thêm `useConversationSources`, `SourcePicker`, nút thử lại vào `Composer` như alt cũ; `ports.py`/`conversation/service.py` giữ docstring mới cạnh chữ ký của alt; `schemas.py` và mã sinh lấy theo alt rồi sinh lại; fixture `UserConversationsSheet` giữ `collection_ids: null` (alt cần). Alt qua pyrefly, tsc, `pytest -m "not integration"` 757 passed.
- Kiểm (export sạch 9d2dd2a7 + remove.patch): ruff check, ruff format --check, pyrefly `--min-severity warn` (0), lint-imports (6 contract), `npm run check` (Biome, 0 lỗi 0 cảnh báo sau khi xoá helper thừa), `npm run typecheck`, `npm run api:check` đạt; `api:openapi` ra đúng `openapi.json` trong patch; `pytest -m "not integration"`: 753 passed, 112 deselected. Mutant `git apply --check` sạch trên clean, alt sạch trên base; mutant qua pyrefly và tsc sau khi áp.

## Soát đối chứng (2026-11-27)

Dòng code theo cây tham chiếu 39dbf0af. Mục cùng loại không đổi thì đã có đối chứng hoặc lời từ chối riêng (403, 409, 422 kèm thông báo) mà mã nền không tạo ra.

- `others-private-collection`: mã nền không có chỗ chọn bộ tài liệu nên "không có Ghi chú X" tự đạt nếu checker không đòi chỗ chọn tồn tại. Thêm đối chứng: A thấy Ghi chú X trong chỗ chọn của mình (`backend/src/pharma_agent/application/corpus/collections.py:199-204`, lọc theo `infrastructure/persistence/postgres/collection_repository.py:52-64`); `expect` đòi chỗ chọn của B mở ra.

## Soát sau hiệu chỉnh (2026-11-28)

Soát cùng lỗi của `citation-detail`: trên server e2e, với bộ hệ thống `formulary`, [1] đổi ngẫu nhiên giữa "Liều lượng và cách dùng" (Trang 120) và "Tương tác thuốc; Biệt dược" (Trang 125–126) vì hai đoạn hòa điểm RRF (câu tìm kiếm cố định `tests/e2e/scenario_llm.py:31,66-73`; chi tiết ở `citation-detail/notes.md`). Không đổi mục nào ở task này:
- Các mục `narrow-to-chosen-collection`, `no-choice-searches-everything`, `followup-questions`, `choice-is-per-conversation`, `clearing-the-choice`, `deleted-collection-in-choice`, `change-choice-mid-conversation`, `left-organization-collection-dropped`, `choice-kept-after-rename` chỉ kiểm có hay không có trích dẫn [1], không kiểm đoạn nào.
- `several-chosen-collections-combined` kiểm nguồn được trích là "Liều ZQXYDOC", nhưng phạm vi tìm chỉ gồm các bộ đã chọn mà người dùng thấy, mỗi bộ theo release hiện tại (`backend/src/pharma_agent/infrastructure/retrieval/scope_resolver.py:33-39`, cây 39dbf0af); "Ghi chú X" chưa xuất bản nên không có release, chỉ còn đoạn của tài liệu "Liều ZQXYDOC" trong "Ghi chú Y". Bộ hệ thống không nằm trong phạm vi, nên [1] chắc chắn là tài liệu đó, ở cả bước đối chứng lẫn bước chọn hai bộ.
- `others-private-collection`, `picker-lists-organization-collections` không dùng trích dẫn.
Mutant và smoke.md không đổi.
- Mutant `mid-conversation-pick-not-saved` (2026-11-28): bỏ `clearing-the-choice` khỏi expect_fail. Bỏ chọn nguồn thì câu kế tiếp tìm trong mọi nguồn, đúng điều mục đó kiểm, nên mutant đạt mục này là đúng; mutant vẫn bị bắt ở hai mục còn lại (lưu lựa chọn, giữ sau khi tải lại).
