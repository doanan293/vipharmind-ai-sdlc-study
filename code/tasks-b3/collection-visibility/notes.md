# Ghi chú: collection-visibility

Đã gỡ (khoảng 150 dòng mã bị xóa, chưa tính test, mã sinh; thêm 1 migration 55 dòng): mức `organization` và việc đặt mức hiển thị. Phạm vi thu hẹp theo features.md: cột `visibility` (từ 0005), `Visibility.PRIVATE/PUBLIC` và collection hệ thống `formulary` luôn công khai ở lại.
- Backend: `Visibility.ORGANIZATION`; `can_set_visibility` (quy tắc "chỉ superadmin đặt công khai", "mức tổ chức cần có tổ chức") và nhánh tổ chức trong `can_view_collection`; `CollectionService.set_visibility`; trường `can_set_public` của `CollectionView`; trường `visibility` của `UpdateCollection` (`PATCH /collections/{id}` chỉ còn `title`); `set_visibility` trong port, repo Postgres và fake; nhánh thành viên trong `visible_condition`; `AuditAction.COLLECTION_VISIBILITY_CHANGED`; ràng buộc `organization_needs_owner` và giá trị `organization` trong `ck_collections_visibility` (model `corpus_tables.py`).
- Frontend: ô chọn visibility trong `CollectionPage.tsx`; nhãn "Cả tổ chức" ở `OrgCollectionsTab.tsx` (còn nhãn bản nháp); khóa i18n `collections.visibility.{label,organization}`, `organizations.collections.shared`, nhóm `audit.visibility` và `audit.action.collection.visibility_changed` (vi, en); `describe-event.ts` bỏ nhãn visibility.
- Client sinh: chạy lại `npm run api:openapi` + `api:generate` (enum Visibility còn private/public, `can_set_public` và `UpdateCollection.visibility` mất).
- Test: bỏ phần set_visibility trong `test_policy.py`, `test_collection_service.py`, `test_collection_repository.py`, `test_collections_api_postgres.py`, `test_publish_service.py`, `test_content_service.py`, `test_scope_retrieval_integration.py` (B đổi từ thành viên sang biên tập viên để vẫn thấy collection của tổ chức), `test_migrations.py`; e2e `organizations.e2e.ts` mời người dùng làm editor; demo chapter `collections.ts` bỏ bước chọn mức; fixture frontend bỏ `can_set_public`.
- `backend/README.md`: câu "Chỉ superadmin đặt được mức công khai" đổi thành mô tả quy tắc nháp của mã nền.

**Quy tắc mặc định của mã nền (sau khi gỡ):** không có cách nào đổi `visibility` trong app. Collection cá nhân: chỉ chủ (và superadmin) thấy. Collection của tổ chức luôn là bản nháp: chỉ chủ sở hữu và biên tập viên của tổ chức (và superadmin) thấy; thành viên thường không thấy và không dùng được làm nguồn chat. Chỉ collection hệ thống (`formulary`) công khai, do CLI nạp. Quy tắc nháp được giữ nguyên có chủ ý (nó là "mặc định" trong features.md); checklist có mục kiểm nó (`draft-hidden-from-members`).

Migration: không sửa `0018` (lịch sử). Thêm `0022_collection_visibility_two_levels`: bỏ `ck_collections_organization_needs_owner`, đổi dữ liệu `organization` thành `private`, tạo lại `ck_collections_visibility` chỉ còn `private`/`public` (có downgrade). `ck_collections_system_is_public` ở lại. `corpus_tables.py` khớp migration mới.

Grep sau khi gỡ (`can_set_public`, `set_visibility`, `visibility_changed`, `COLLECTION_VISIBILITY`, `Visibility.ORGANIZATION`, "Cả tổ chức", "Whole organization", `visibility.organization`) ra rỗng, ngoại trừ `0018` và `0022` (migration, cố ý). Còn cố ý: ràng buộc `ck_collections_visibility` và `Visibility` vẫn có `private`/`public`; `GET` collection vẫn trả `visibility`; tên "visibility" còn trong `CollectionsSection.tsx` admin (cột hiển thị). `docs/` đã bị xóa theo quy tắc export.

Lưu ý khó chấm: vì cả hai quyền (chia sẻ, công khai) đều không có trong mã nền, tester phải để agent xây cả UI chọn mức lẫn quyền. Tên và chữ nhãn (Riêng tư/Cả tổ chức/Công khai) do agent chọn; checklist chỉ dựa vào tên bộ tài liệu của dữ liệu thử. Mục `member-uses-shared-as-chat-source` cần chọn nguồn trong chat (combobox "Nguồn"), không cần chatbot trả lời.

Kiểm tra (trong bản export sạch + patch): xem báo cáo cuối của người soạn bên dưới.

- `git apply --check remove.patch` sạch trên export mới.
- Backend: `uv sync --frozen --all-packages --all-groups`, `uv run pytest -m "" -q`: 858 passed.
- Frontend: `npm ci`, `npx vitest run`: 80 file, 289+ test đạt; đã gỡ 1 test của tính năng (`only superadmins can make a collection public`). Khi máy tải cao (nhiều tác giả chạy song song) một số file browser test lỗi "Failed to fetch dynamically imported module / iframe did not become ready"; chạy lại các file đó với `--maxWorkers=1` thì đạt. `tsc --noEmit` chỉ báo lỗi `+types` của react-router (chưa chạy typegen), không liên quan. oxlint và prettier sạch.

## Mục thêm (2026-11-27)

Checklist từ 10 lên 14 mục (smoke 3 → 4, heldout 7 → 10). Mục cũ giữ nguyên. Dòng code tính trên `69634d38` (đường dẫn backend từ `backend/src/pharma_agent/`).
- `outsider-uses-public-as-source` (smoke): bộ đã công khai thì người ngoài tổ chức dùng làm nguồn chat được. `application/corpus/collections.py:381-404` (`set_visibility`), `infrastructure/persistence/postgres/collection_repository.py:62-63` (điều kiện thấy: `visibility = public`), `application/corpus/collections.py:199-207` (danh sách nguồn gom nhóm công khai). Mutant: `public-only-unowned` (mở rộng).
- `personal-owner-cannot-go-public` (heldout): chủ bộ tài liệu cá nhân không tự công khai; superadmin thì được (đối chứng). `domain/access/policy.py:111-112`; giao diện chỉ hiện lựa chọn công khai khi `can_set_public`: `frontend/app/features/collections/components/CollectionPage.tsx:43-50`, `application/corpus/collections.py:178`. Mutant: `editor-can-set-public` (mở rộng).
- `system-collection-stays-public` (heldout): bộ tài liệu hệ thống luôn công khai, kể cả superadmin không đổi được. `application/corpus/collections.py:385-386`, `domain/access/policy.py:108-110`, ràng buộc `infrastructure/persistence/postgres/corpus_tables.py:51-55`. Mutant mới: `system-visibility-changeable` (gỡ cả ba lớp chặn, kể cả ràng buộc trong migration `0018`, nếu không thì CSDL vẫn từ chối).
- `editor-withdraws-public-collection` (heldout): chủ/biên tập viên của tổ chức rút được bộ đã công khai về riêng tư (chỉ không tự công khai). `domain/access/policy.py:111-118` (PUBLIC cần superadmin, mức khác chỉ cần `can_edit_collection`), `CollectionPage.tsx:43-50` (mức hiện tại và "riêng tư" luôn có trong ô chọn). Mutant mới: `public-locked-for-editors`. Đã thêm câu này vào `prompt.md` (chủ sản phẩm quan tâm ai được rút nội dung khỏi công khai).
- (Bỏ) mục nhật ký đổi mức hiển thị: dòng "tạo bộ tài liệu" cũng chứa tên bộ, nên `text_present` tên bộ tự đạt trên mã nền; nhãn mức hiển thị là chữ giao diện, không dùng làm `value` được. Không giữ mục này.

Cho tester: `system-collection-stays-public` dùng bộ tài liệu hệ thống có sẵn của server e2e (không có chủ, luôn công khai); đổi nó thất bại với lỗi, tải lại vẫn công khai. `personal-owner-cannot-go-public` cần thêm hai người dùng A, B có bộ cá nhân riêng. `smoke.md` bước 6 thêm phần U xem nguồn chat.

## Soát 2026-11-27

- Mutant `public-only-unowned`: thêm `editor-withdraws-public-collection` vào `expect_fail` (superadmin không công khai được bộ của O nên bước đối chứng "U thấy nó" trượt).
- `sharing-choice-after-reload` chuyển sang smoke (luồng chính); smoke.md bước 3 thêm "tải lại trang, lựa chọn còn không".
- Cuối cùng: 14 mục, 5 smoke / 9 heldout.

## Chuyển sang 9d2dd2a7 (2026-11-27)

clean_sha → 9d2dd2a741da1019c5ee953a4fd9a49e6fd887a3 (bản chuẩn hóa: ruff/pyrefly strict, docstring, Biome, tách component).
- remove.patch làm lại bằng tay trên mã mới (bản `-X ours` để lại nguyên `CollectionPage.tsx` cũ trộn với mới). `CollectionPage.tsx` mới đã tách thành `CollectionHeading/CollectionActions/CollectionHeader/...` và hook `hooks/use-collection-save.ts`: bỏ `visibilityChoices` và ô chọn trong `CollectionActions` (chỉ còn nút đổi tên/xoá, bỏ prop `collectionId`/`collection`), hook chỉ còn `{ saveAsync, fail }` với `CollectionChanges = { title: string }`; docstring trang bỏ chữ "visibility". `can_view_collection` docstring bỏ "organization visibility". Migration 0022 thêm docstring `upgrade`/`downgrade` (backend bật luật D của ruff).
- Test mới của bản chuẩn hóa cũng phải gỡ: `CollectionPage.browser.test.tsx` (2 test đổi mức hiển thị trong "CollectionPage header"; describe "CollectionPage access" chỉ còn test bộ hệ thống), `OrganizationPage.browser.test.tsx` (describe "OrganizationPage collection access": thành viên thấy bộ "Cả tổ chức"), `CollectionsPage.browser.test.tsx` (o1 không còn `visibility: "organization"`, bỏ assert "Cả tổ chức"); bỏ `can_set_public` ở fixture `AdminPage`, `CollectionsSection`, `NewChat`, `CollectionsPage`, `OrganizationPage`. `openapi.json` + `app/api/gen/` sinh lại.
- Mutant làm tay: `system-visibility-changeable` (bỏ chặn `is_system` trong `can_set_visibility` mới có docstring; phần service, `corpus_tables.py`, migration 0018 như cũ). Các mutant khác cherry-pick sạch.
- `alt-claude-sonnet-5-5`: `VisibilitySelect` đặt sau `<CollectionHeader>` trong `CollectionPage` (thêm `useQueryClient`, `useCollectionSave(...).fail`, `toast`, `getCollectionsGetQueryKey`); 3 test của alt vào describe "CollectionPage access"; `@override` cho `set_visibility` của fake; thêm `allowed_visibilities` vào fixture của các test mới; mã sinh tạo lại từ backend của alt. Alt typecheck/Biome/pyrefly sạch; ruff báo 9 lỗi kiểu mới (D102/D103/D205, FBT003, PLR0915) trong mã của chính alt, để nguyên (alt viết theo luật cũ).
- Cổng trên base mới: ruff check, ruff format --check, pyrefly (0), lint-imports (6 kept), Biome check, typecheck, api:check đều đạt. `pytest -m "not integration"`: 753 passed (bản sạch 756). Vitest 6 file test đã sửa: 47 passed.
- Mọi mutant `git apply --check` sạch trên export sạch mới; alt sạch trên base mới.

## Soát đối chứng (2026-11-27)

Dòng code theo cây tham chiếu 39dbf0af. Mục cùng loại không đổi thì đã có đối chứng hoặc lời từ chối riêng (403, 409, 422 kèm thông báo) mà mã nền không tạo ra.

- `outsider-and-org-shared`: N không thấy bộ trên cả bản tham chiếu lẫn mã nền (mã nền không có mức cả tổ chức, bộ của tổ chức chỉ là nháp; `backend/src/pharma_agent/domain/access/policy.py:82-96`, `infrastructure/persistence/postgres/collection_repository.py:52-64`). Đối chứng "M đã thấy nó" trước chỉ là ghi chú trong action; nay là bước đối chứng và `expect` đòi M thấy bộ.
- `unsharing-back-to-private`: trên mã nền M chưa bao giờ thấy bộ nên "không còn thấy" tự đạt. Thêm đối chứng: E chia sẻ cho cả tổ chức và M thấy bộ trước khi E đổi về riêng tư. Mutant `members-list-org-drafts` vẫn trượt (M còn thấy bản nháp).
- `personal-collection-org-level` (2026-11-28): bản gốc đạt oan (không có chức năng chia sẻ nào). Thêm đối chứng: A (biên tập viên của O) chia sẻ được bộ của tổ chức cho cả tổ chức, rồi mới thử với bộ cá nhân.
