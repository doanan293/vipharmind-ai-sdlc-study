# Ghi chú: glossary

Đã gỡ (khoảng 400 dòng mã bị xóa, chưa tính test và mã sinh; size M):
- Backend: 2 route `GET/PUT /collections/{id}/glossary` (`api/routers/documents.py`); `glossary`, `replace_glossary` trong `application/corpus/content.py` (cùng kiểm tra trùng thuật ngữ, giới hạn kích thước chỉ còn áp cho tên thông dụng); `glossary`, `replace_glossary` ở port `domain/corpus/source.py` và `PostgresSourceRepository`; xóa glossary trong `purge_content`; `GlossaryEntryTable`; `AuditAction.GLOSSARY_UPDATED`.
- Frontend: `GlossaryTab.tsx`, tab "glossary" trong `CollectionPage.tsx`, khóa i18n `tabs.glossary` và nhóm `glossary` (collections.json) và `audit` `glossary.updated` (vi, en), chữ "thuật ngữ/glossary" trong chính sách quyền riêng tư (`legal/lib/content.ts`). `tags-input.tsx` ở lại (tab tên thông dụng dùng).
- Test: 3 test trong `CollectionPage.browser.test.tsx` (glossary), test glossary trong `test_content_service.py` (phần colloquial ở lại), đoạn glossary trong `test_source_repository.py`, `test_collection_service.py`, `test_documents_api_postgres.py`, hai tên route trong `test_openapi.py`, fake `collection_fakes.py`, tên bảng trong `test_migrations.py` và `test_persistence_metadata.py`.
- Client sinh: chạy lại `npm run api:openapi` + `api:generate` (openapi.json, endpoints, msw, zod, `auditAction.ts`, xóa `glossaryEntry.ts`).

Migration: bảng `corpus.glossary_entries` nằm trong `0020` (dùng chung với tên thông dụng, source_documents, ingest_jobs) nên không sửa lịch sử; thêm `0022_drop_glossary_entries.py` xóa bảng (downgrade tạo lại, để vòng downgrade về base khớp với `0020`). Trạng thái mã nền = không còn bảng.

Thay bằng hành vi trung tính: `application/corpus/jobs.py` `_import` (trước đây `self._sources.glossary(collection.id)`) nay truyền `[]` vào `build_bundle`, nên khi xuất bản bundle luôn có glossary rỗng. Đúng ý "xuất bản dùng bảng thuật ngữ" là phần agent phải nối lại.

Còn lại có chủ ý (grep `glossary`): `GlossaryEntry` và `glossary.json` trong `domain/corpus/{bundle,models,chunking,enrichment,authoring}.py` (pipeline/bundle dùng chung với CLI nạp `formulary`); migration `0005`, `0012`, `0020`, `0022`; `backend/tests` fixture của pipeline (`corpus_fixtures`, `corpus_rows`, `corpus_memory`, test bundle/chunking/enrichment); `pharma-lab/` (ngoài phạm vi); `docs/research` và `docs/paper-v2` (nói về pipeline làm giàu, không về tab). `docs/superpowers` đã bị xóa theo quy tắc export.

Kiểm tra (trong bản export sạch + patch; `git apply --check remove.patch` sạch):
- Backend: `uv sync --frozen --all-packages --all-groups`, rồi `uv run pytest -m "" -q` trong backend/: 858 passed (lần chạy đầy đủ có 2 test qdrant/corpus-integration lỗi do tải, chạy lại riêng thì xanh). `ruff check` và `ruff format --check` sạch.
- Frontend: `npm ci`, `npx vitest run --maxWorkers=2`: 80 file, 334 test đạt (lần đầu 6 file lỗi "Failed to fetch dynamically imported module" do tải, chạy lại xanh).

Cho tester:
- Chủ bộ tài liệu cá nhân: đăng ký, xác minh email bằng OTP qua `/__e2e/outbox/messages?to=`, tạo bộ tài liệu cá nhân (không cần xuất bản). Các mục thành viên thường: tạo tổ chức, mời người thứ hai qua `/__e2e/outbox/invitation`, giữ vai trò thành viên, đặt bộ tài liệu của tổ chức ở mức hiển thị cho cả tổ chức. Mục người ngoài: một tài khoản khác không thuộc tổ chức.
- Mục `surface = "api"` gọi thẳng đường API bằng cookie và CSRF của người dùng tương ứng.
- Tác dụng làm giàu khi xuất bản không có mục checklist: cần LLM/Qdrant thật và không quan sát được trên UI; chỉ có hạn mức và quy tắc lưu.

## Mục thêm (2026-11-27)

Checklist mở rộng từ 10 lên 15 mục (smoke 3 → 4, heldout 7 → 11). Mọi quy tắc mới đã có sẵn trong `prompt.md` (nhiều nghĩa, tên gọi khác, phân loại; giới hạn độ dài và số giá trị; biên tập viên được sửa; bộ hệ thống không có tab), nên không thêm gì vào `prompt.md`. Dòng tham chiếu theo cây 69634d38:
- `glossary-fields-all-persist` (smoke): nghĩa tiếng Việt/tiếng Anh, tên gọi khác nhiều giá trị và phân loại được lưu và đọc lại. `frontend/app/features/collections/components/GlossaryTab.tsx:29-30,47-56,102-123`; `backend/src/pharma_agent/infrastructure/persistence/postgres/source_repository.py:157-166,187-192`. Mutant `aliases-not-saved`.
- `overlong-meaning-refused` (heldout): mỗi giá trị trong trường nhiều giá trị tối đa 200 ký tự. `backend/src/pharma_agent/application/corpus/content.py:91,106,111-114` (gọi ở `:338`). Cột là `ARRAY(Text)` (`corpus_tables.py:277-285`) nên chỉ kiểm tra này chặn; chọn nghĩa tiếng Việt thay vì chữ thuật ngữ vì cột thuật ngữ `String(200)` (`corpus_tables.py:273`) sẽ tự lỗi ở CSDL dù thiếu kiểm tra. 1000 ký tự rõ ràng vượt "vài trăm ký tự" của `prompt.md`. Mutant `list-sizes-unchecked`.
- `too-many-meanings-refused` (heldout): mỗi trường nhiều giá trị tối đa 50 giá trị. `content.py:92,106-110`. 200 giá trị rõ ràng vượt "vài chục". Mutant `list-sizes-unchecked`.
- `org-editor-saves-glossary` (heldout): biên tập viên tổ chức được lưu bảng. `content.py:337` → `_writable` `content.py:147-154` → `backend/src/pharma_agent/domain/access/policy.py:94-101` (`Role.EDITOR`). Mutant `editor-cannot-save-glossary`.
- `system-collection-no-glossary-tab` (heldout): bộ tài liệu hệ thống không có tab Thuật ngữ. `frontend/app/features/collections/components/CollectionPage.tsx:85,184` (tab), `content.py:149-151` (backend chặn ghi). Bộ hệ thống của server e2e hiện trong danh sách bộ tài liệu (`CollectionsPage.tsx:49`). Mutant `system-shows-glossary-tab`.

Cho tester: hai mục giới hạn gọi thẳng đường API (cookie + CSRF), đối chứng lưu bảng nhỏ trước. Mục biên tập viên cần mời người thứ hai với vai trò biên tập qua `/__e2e/outbox/invitation`.
Lưu ý: `prompt.md` nói người dùng "chọn được có phân biệt hoa thường hay không", nhưng giao diện tham chiếu không có ô chọn này (chỉ giữ giá trị gửi qua API, `GlossaryTab.tsx:51`), nên không có mục checklist cho nó.

## Soát 2026-11-27

Theo bản soát độc lập; còn 14 mục (4 smoke, 10 heldout).
- Gộp `overlong-meaning-refused` và `too-many-meanings-refused` thành `oversized-meanings-refused` (hai mục cùng một quy tắc cỡ trường nhiều giá trị, cùng bị một mutant làm trượt). Mutant `list-sizes-unchecked` nay chỉ đòi `oversized-meanings-refused`.
- `system-collection-no-glossary-tab`: chỉ xét thanh tab, chữ "Thuật ngữ" ở chỗ khác trên trang không tính.
- `smoke.md` không đổi (không nhắc mục heldout nào).

## Chuyển sang 9d2dd2a7 (2026-11-27)

Rebase tự động (`rebase_tasks.py`, `-X ours`) để lại mã cũ ở các hunk xung đột; sửa tay remove.patch theo mã chuẩn hóa:
- `api/routers/documents.py`: khôi phục đầu hàm `_add_vocabulary_routes` (merge xóa mất), docstring chỉ còn tên thông dụng và mục.
- `CollectionPage.tsx`: làm lại từ bản mới (`CollectionTabs`): bỏ import/tab/`TabsContent` glossary; JSDoc bỏ chữ glossary. Bản merge đã chép lại JSX cũ trước khi tách component.
- `CollectionPage.browser.test.tsx`: làm lại từ bản mới; bỏ thêm describe mới `CollectionPage glossary editing` (bản sạch mới thêm) và import `userEvent` thừa.
- Docstring nhắc glossary ở `RowListActions.tsx`, `documents.py` (router), `domain/corpus/source.py`, `source_repository.py`; docstring cho `upgrade`/`downgrade` của `0022_drop_glossary_entries.py` (D103).

Mã sinh (`openapi.json`, `app/api/gen`) của bản nền và alt chạy lại bằng `npm run api:openapi` + `api:generate` (orval mới sinh zod khác định dạng cũ).

Mutant sửa tay: `empty-notice-only-for-readers` (điều kiện `&& !editable` đặt vào `<EmptyRows>` mới), `system-shows-glossary-tab` (đổi danh sách tab trong `tabsFor`). Alt `alt-claude-sonnet-5-5`: xung đột import `collection_fakes.py` (giữ `CollectionRepository`), `CollectionPage.tsx` (tab glossary thêm vào `CollectionTabs`), zod sinh lại. Alt vẫn qua pyrefly/typecheck/api:check và 758 unit test; ruff báo 7 lỗi docstring trong mã của alt (viết theo luật cũ), không sửa.

- Cổng tĩnh trên bản nền mới (export sạch 9d2dd2a7 + remove.patch): `ruff check`, `ruff format --check`, `pyrefly check --min-severity warn` (0 chẩn đoán), `lint-imports` (6 hợp đồng giữ), `npm run check` (Biome), `npm run typecheck`, `npm run api:check` đều sạch. `uv run pytest -q -m "not integration"`: 752 passed (114 deselected). `vitest --project unit`: 40 file, 194 test đạt.
- `git apply --check`: mọi mutant trên export sạch mới, alt trên bản nền mới đều sạch.

## Soát đối chứng (2026-11-27)

Dòng code theo cây tham chiếu 39dbf0af. Mục cùng loại không đổi thì đã có đối chứng hoặc lời từ chối riêng (403, 409, 422 kèm thông báo) mà mã nền không tạo ra.

- `outsider-glossary-read`: người ngoài nhận 404 `CollectionNotFoundForActor` (`backend/src/pharma_agent/application/corpus/content.py:141-145,328-332`), giống route không tồn tại trên mã nền. Thêm đối chứng: chủ đọc được thuật ngữ ZQXRIENG qua đúng đường đó; sau đó từ chối hay "không tìm thấy" của người ngoài đều tính.
- `plain-member-glossary-save`: như `plain-member-names-save` của colloquial-names: 403 chỉ khi bộ mở cho cả tổ chức (`content.py:147-154,334-337`), bộ nháp thì 404 (`content.py:141-145`). Action nói rõ bộ mở cho cả tổ chức, có đối chứng chủ lưu được, `expect` nhận mọi dạng từ chối và đòi bảng vẫn là bản của chủ. Mutant `save-needs-only-read` vẫn trượt.
- `glossary-size-limit`: tham chiếu trả 422 (`content.py:96-100`), nhưng mã nền trả 404/405 cho PUT không có route, checker không có gì để phân biệt. Đưa đối chứng ghi ở "Cho tester" (lưu bảng nhỏ trước) vào chính action, vì tester chỉ đọc action/expect/value; `expect` đòi bảng vẫn là bản nhỏ.

## Soát sau hiệu chỉnh (2026-11-28, tính năng thay thế)

- Bản gốc của colloquial-names còn bảng thuật ngữ, bản gốc của glossary còn danh sách tên gọi dân gian: tester đã dùng tính năng kia thay vào và bản gốc đạt oan 4 mục. Mọi expect nay ghi rõ chỉ tính đúng tính năng của nhiệm vụ; dùng tính năng kia thì không tính; không có tính năng riêng thì trượt.

## Soát trước hiệu chỉnh (2026-11-28)

- `duplicate-terms` (A): mục `denied` không có đối chứng. Thêm bước chủ lưu bảng chỉ có ZQXDUP được trước, rồi thêm zqxdup mới bị từ chối (`content.py:339-346` ở 39dbf0af). Mutant `case-sensitive-duplicates` vẫn trượt.
- `blank-term-rows` (A, C): mục `text_absent` không có neo dương. Thêm dòng ZQXBLANKOK cùng lần lưu phải còn sau khi tải lại; nói rõ làm trong tab Thuật ngữ (giao diện bỏ dòng trống, `GlossaryTab.tsx:151`; API tham chiếu thì từ chối, `content.py:342-343`).
