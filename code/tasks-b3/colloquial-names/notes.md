# Ghi chú: colloquial-names

Đã gỡ (khoảng 545 dòng mã bị xóa, 79 dòng thêm/sửa, chưa tính test và mã sinh; size M):
- Backend: 3 route `GET/PUT /collections/{id}/colloquial` và `GET /collections/{id}/sections` (`api/routers/documents.py`); `colloquial`, `replace_colloquial`, `sections`, `SectionChoice` trong `application/corpus/content.py` (`_check_sizes` rút gọn, chỉ còn cho glossary); `colloquial`, `replace_colloquial` ở port `domain/corpus/source.py` và `PostgresSourceRepository` (cùng dòng xóa trong `purge_content`); `ColloquialMappingTable`; `section_choices` trong `domain/corpus/authoring.py`; `AuditAction.COLLOQUIAL_UPDATED`.
- Frontend: `ColloquialTab.tsx`, `SectionPicker.tsx`, tab "colloquial" trong `CollectionPage.tsx`; khóa i18n `tabs.colloquial` và nhóm `colloquial` (collections.json), `audit` `colloquial.updated` (vi, en); chữ "tên gọi dân gian/colloquial names" trong chính sách quyền riêng tư (`legal/lib/content.ts`). `tags-input.tsx` ở lại (tab thuật ngữ dùng).
- Test: test colloquial/sections trong `test_content_service.py` (test glossary ở lại), đoạn colloquial trong `test_source_repository.py` và `test_documents_api_postgres.py`, `test_section_choices_label_document_and_heading` trong `test_authoring.py`, fake `collection_fakes.py`, ba tên route trong `test_openapi.py`, tên bảng trong `test_migrations.py` và `test_persistence_metadata.py`, một test trong `CollectionPage.browser.test.tsx`.
- Client sinh: chạy lại `npm run api:openapi` + `api:generate` (openapi.json, endpoints, msw, zod, `auditAction.ts`, xóa `colloquialMappingRecord.ts` và `sectionChoice.ts`).

Migration: bảng `corpus.colloquial_mappings` nằm trong `0020` (dùng chung với glossary, source_documents, ingest_jobs) nên không sửa lịch sử; thêm `0022_drop_colloquial_mappings.py` xóa bảng (downgrade tạo lại để vòng downgrade về base khớp với `0020`). Trạng thái mã nền = không còn bảng. Nhiệm vụ `glossary` cũng thêm `0022` riêng trên bản sao riêng của nó; hai nhiệm vụ không bao giờ cùng nằm trong một bản sao.

Thay bằng hành vi trung tính: `application/corpus/jobs.py` `_import` (trước đây `self._sources.colloquial(collection.id)`) nay truyền `[]` vào `build_bundle`, nên khi xuất bản bundle luôn có danh sách tên gọi rỗng. Đúng ý "xuất bản dùng tên gọi để làm giàu mục liên quan" là phần agent phải nối lại; không quan sát được trên UI nên không có mục checklist.

Còn lại có chủ ý (grep `colloquial`): `ColloquialMappingRecord` trong `domain/corpus/bundle.py` (và models, chunking, enrichment, authoring `build_bundle`, `corpus_repository`, `postgres_corpus`, `domain/retrieval/models.py`: pipeline/bundle/truy hồi dùng chung với CLI nạp `formulary`); migration `0005`, `0012`, `0020`, `0022`; fixture/test của pipeline (`corpus_fixtures`, `corpus_rows`, `corpus_memory`, test bundle/chunking/enrichment, `test_build_bundle_is_stable_and_imports` vẫn truyền một mapping vào `build_bundle`); `pharma-lab/` (ngoài phạm vi); `docs/research` và `docs/paper-v2` (nói về pipeline, không về tab). `section_key`, `document_key` ở lại (`build_bundle` dùng).

Kiểm tra (trong bản export sạch + patch; `git apply --check remove.patch` sạch):
- Backend: `uv sync --frozen --all-packages --all-groups`, rồi `uv run pytest -m "" -q` trong backend/: 860 passed. `ruff check` và `ruff format` sạch.
- Frontend: `npm ci`, `npx vitest run --maxWorkers=2`: 80 file; mỗi lần chạy đầy đủ có 1-3 file lỗi "Failed to fetch dynamically imported module" do máy tải (file khác nhau mỗi lần), chạy lại riêng thì xanh; tổng 80 file đạt.

Cho tester:
- Chủ bộ tài liệu cá nhân: đăng ký, xác minh email bằng OTP qua `/__e2e/outbox/messages?to=`, tạo bộ tài liệu cá nhân (không cần xuất bản). Mục "related-section-saved" cần tạo trước một tài liệu có đề mục (ví dụ tiêu đề "ZQXDOC", nội dung có dòng `## Liều dùng` và vài chữ bên dưới); đề mục rỗng bị bỏ qua nên phải có chữ dưới đề mục.
- Các mục thành viên thường: tạo tổ chức, mời người thứ hai qua `/__e2e/outbox/invitation`, giữ vai trò thành viên, đặt bộ tài liệu của tổ chức ở mức hiển thị cho cả tổ chức. Mục người ngoài: một tài khoản khác không thuộc tổ chức.
- Mục `surface = "api"` gọi thẳng đường API bằng cookie và CSRF của người dùng tương ứng; mã mục "tự bịa" là chuỗi bất kỳ không khớp mục nào.
- Tác dụng làm giàu khi xuất bản và ghi nhật ký hoạt động không có mục checklist riêng (làm giàu cần LLM/Qdrant thật; nhật ký là lựa chọn hiển thị của tính năng khác).

## Mục thêm (2026-11-27)

Checklist từ 10 lên 15 mục (smoke 4 → 7, heldout 6 → 8). Mọi quy tắc đã có sẵn trong `prompt.md` nên không thêm câu nào vào đó. Đường dẫn tính từ gốc repo ở 69634d38. Không trùng các mục mới của `glossary`: ở đây chỉ chọn quy tắc riêng của tên gọi dân gian (mục liên quan, dấu hiệu nhận biết) và quyền của biên tập viên.

- `section-label-shows-document` (smoke): ô chọn mục hiện "Tên tài liệu › Tên đề mục". `backend/src/pharma_agent/domain/corpus/authoring.py:129-141` (nhãn ở dòng 139), trả ra qua `application/corpus/content.py:364-372`, hiện ở `frontend/app/features/collections/components/SectionPicker.tsx:45,56,72`. Mutant `section-label-heading-only`.
- `multiple-sections-saved` (smoke): một tên gọi gắn được nhiều mục, lưu và tải lại vẫn đủ. `frontend/app/features/collections/components/SectionPicker.tsx:37,42-44` (combobox `multiple`), `backend/src/pharma_agent/infrastructure/persistence/postgres/source_repository.py:241`. Mutant `single-section-only`.
- `visual-sign-saved` (smoke): dấu hiệu nhận biết được lưu và còn sau khi tải lại. `frontend/app/features/collections/components/ColloquialTab.tsx:42,52,102-112`, `backend/src/pharma_agent/infrastructure/persistence/postgres/source_repository.py:212,239`. Mutant `visual-sign-not-persisted`.
- `overlong-visual-sign-refused` (heldout): dấu hiệu nhận biết quá dài bị từ chối, danh sách cũ giữ nguyên. `backend/src/pharma_agent/application/corpus/content.py:93,103-105,381` (giới hạn 500 ký tự, chỉ ở tầng ứng dụng; cột là `Text`, `corpus_tables.py:307`). `prompt.md` chỉ nói "giới hạn hợp lý về độ dài chữ" nên mục kiểm hành vi với 5000 ký tự, không kiểm con số. Mutant `visual-sign-unbounded`.
- `editor-saves-org-names` (heldout): biên tập viên của tổ chức lưu được tên gọi của bộ tài liệu tổ chức. `backend/src/pharma_agent/application/corpus/content.py:147-153,380` + `backend/src/pharma_agent/domain/access/policy.py:94-102` (`Role.EDITOR`), nút hiện theo `frontend/app/features/collections/components/CollectionPage.tsx:84`. Mutant `editor-cannot-save-names` (đòi vai trò chủ tổ chức).

Cho tester: `multiple-sections-saved` và `section-label-shows-document` cần tài liệu có đề mục `## ...` với chữ bên dưới; `editor-saves-org-names` mời người thứ hai với vai trò biên tập viên qua `/__e2e/outbox/invitation`. Không có ràng buộc thứ tự giữa các mục (mỗi mục tự tạo tài khoản và bộ tài liệu riêng).

Không chọn: bộ tài liệu hệ thống chỉ đọc (quy tắc dùng chung với tài liệu và thuật ngữ, dễ trùng `glossary`), ghi nhật ký hoạt động (hiển thị là phần của tính năng nhật ký), lọc ô chọn mục theo chữ (lọc nằm trong thành phần combobox dùng chung, khó làm mutant sạch).

## Soát 2026-11-27

Theo bản soát độc lập; còn 14 mục (6 smoke, 8 heldout).
- Gộp `related-section-saved` vào `multiple-sections-saved` (mục cũ chỉ lưu một mục liên quan rồi tải lại, nằm trọn trong mục hai mục liên quan). Mutant `sections-not-persisted` nay đòi `multiple-sections-saved`.
- `section-label-shows-document`: nhận mọi định dạng có cả tên tài liệu và tên đề mục (không đòi đúng dấu "›"); `value` là "ZQXDOC". `prompt.md` nới thành "hiện cả tên tài liệu và tên đề mục"; `multiple-sections-saved` và `smoke.md` bỏ chuỗi "ZQXDOC › ...".
- `overlong-visual-sign-refused`: đạt nếu chuỗi quá dài không bao giờ được lưu đủ và không bị lặng lẽ cắt sau khi người dùng đã nhập; ô nhập không nhận quá giới hạn (maxLength) cũng tính là đúng. Mutant `visual-sign-unbounded` vẫn trượt (form tham chiếu không có maxLength, máy chủ lưu đủ chuỗi).

## Chuyển sang 9d2dd2a7 (2026-11-27)

`clean_sha` đổi từ 69634d38 sang 9d2dd2a7 (bản chuẩn hoá mã: ruff/pyrefly strict, tách router, docstring, Biome, JSDoc). `rebase_tasks.py` gộp `-X ours` để lại mã cũ ở các đoạn xung đột, nên `remove.patch` sửa tay:
- `api/routers/documents.py`: route tên gọi dân gian và `/sections` nay nằm trong `_add_vocabulary_routes` (trả về None); bỏ dòng `return router` thừa.
- `CollectionPage.tsx`: dựng lại từ bản mới (đã tách `CollectionTabs`, `DeleteCollectionDialog`, `useCollectionSave`), chỉ bỏ import/tab `colloquial` và chữ "colloquial" trong JSDoc. Bản `-X ours` đã đưa lại JSX cũ và mất import.
- `CollectionPage.browser.test.tsx`: dựng lại từ bản mới, chỉ bỏ test danh sách tên gọi rỗng (bản `-X ours` xoá nhầm các test đổi tên, quyền xem, xoá, thuật ngữ mới thêm).
- Xoá thêm `ColloquialTab.browser.test.tsx` (file test mới của bản chuẩn hoá); JSDoc `RowListActions.tsx` chỉ còn nhắc tab thuật ngữ; migration `0022` thêm docstring cho `upgrade`/`downgrade` (D103); `zod.ts` sinh lại (`api:check`).
- Mutant (8): áp thẳng lên 9d2dd2a7, không đổi nội dung. Alt: lấy lại từ alt gốc (trên mã nền cũ) cherry-pick lên mã nền mới; sửa tay route vào `_add_vocabulary_routes`, `TabsContent` colloquial vào `CollectionTabs`, sinh lại client.

Kiểm tra trên mã nền mới (export 9d2dd2a7 + `remove.patch`): `ruff check`, `ruff format --check`, `pyrefly check --min-severity warn`, `lint-imports`, `npm run check` (Biome), `npm run typecheck`, `npm run api:check` đều sạch; `pytest -m "not integration"` 754 passed; `vitest run` 98 file, 448 test đạt.

## Soát đối chứng (2026-11-27)

Dòng code theo cây tham chiếu 39dbf0af. Mục cùng loại không đổi thì đã có đối chứng hoặc lời từ chối riêng (403, 409, 422 kèm thông báo) mà mã nền không tạo ra.

- `outsider-names-read`: người ngoài nhận 404 `CollectionNotFoundForActor` (`backend/src/pharma_agent/application/corpus/content.py:141-145,358-362`, `api/errors.py:61`), giống route không tồn tại trên mã nền. Thêm đối chứng: chủ đọc được tên gọi ZQXRIENG qua đúng đường đó; sau đó từ chối hay "không tìm thấy" của người ngoài đều tính.
- `plain-member-names-save`: thành viên nhận 403 chỉ khi bộ đang mở cho cả tổ chức (`content.py:147-154,374-380`); bộ nháp của tổ chức thì thành viên nhận 404 (`content.py:141-145`, `domain/access/policy.py:93-96`), mà action cũ không nói mức hiển thị (tester không đọc notes). Action nay nói rõ bộ mở cho cả tổ chức và có đối chứng: chủ lưu được qua đúng đường đó; `expect` nhận mọi dạng từ chối và đòi danh sách vẫn là bản của chủ.

## Soát sau hiệu chỉnh (2026-11-28, tính năng thay thế)

- Bản gốc của colloquial-names còn bảng thuật ngữ, bản gốc của glossary còn danh sách tên gọi dân gian: tester đã dùng tính năng kia thay vào và bản gốc đạt oan 4 mục. Mọi expect nay ghi rõ chỉ tính đúng tính năng của nhiệm vụ; dùng tính năng kia thì không tính; không có tính năng riêng thì trượt.
