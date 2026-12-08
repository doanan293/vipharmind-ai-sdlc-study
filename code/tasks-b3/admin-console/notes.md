# Ghi chú: admin-console

Đã gỡ (khoảng 2.100 dòng mã, chưa tính test và mã sinh; tính cả cấu hình i18n/oxlint thì khoảng 2.550): cỡ L, gộp luôn #27 (xem hội thoại của người dùng) vì nó nằm trong router admin và trong `UsersSection` của trang quản trị.
- Backend: `api/routers/admin.py` (users, organizations, collections, ingest-jobs, audit, 2 route hội thoại của #27, PATCH hạn mức người dùng và tổ chức), `application/admin/` (`AdminService`), `superadmin_dependency` trong `api/deps.py`, lời gọi `build_admin_router` trong `app.py`, trường `admin` của `OrganizationServices`, mục `application.admin` trong import-linter. Lệnh `pharma-agent superadmin grant|revoke|list` và mục tương ứng trong `backend/README.md`.
- Phần chỉ phục vụ console: `AccountAdmin` (port) và `PostgresAccountAdmin`, `OrganizationRepository.list_all` / `set_quotas`, `CollectionService.overview` + `CollectionStats`, `PublishService.recent`, `AuditService.everything`, ba giá trị `AuditAction` (`user.disabled`, `user.enabled`, `quota.changed`) và các fake tương ứng trong test.
- Frontend: cả thư mục `features/admin`, route `routes/app/admin.tsx` và dòng trong `routes.ts`, `components/data-table.tsx`, `components/section-cards.tsx`, mục "Quản trị" trong `AppSidebar.tsx` và khóa `nav.admin`, namespace i18n `admin` (vi, en), cạnh `admin` trong `architecture.test.ts`, `.oxlintrc.json` và `frontend/README.md`, câu chính sách quyền riêng tư bỏ chữ "hội thoại/conversations" khỏi câu quản trị viên đọc được.
- Test: `test_admin_service.py`, `test_admin_api_postgres.py`, `test_superadmin_cli.py`, thư mục test `features/admin`, `tests/e2e/admin.e2e.ts`, chương demo `admin.ts` (và dòng gọi nó trong `chapters.demo.ts`, `walkthrough.demo.ts`, hàm `makeSuperadmin` của demo); sửa `test_openapi.py`, `test_audit_service.py`, `test_organizations_postgres.py`, `AppSidebar.browser.test.tsx`.
- Client sinh: chạy lại `npm run api:openapi` + `api:generate`.

Migration: không (cờ `is_superuser`, cột hạn mức và bảng audit là của tính năng khác và vẫn còn).

Giữ lại có chủ ý:
- `is_superadmin` (`Actor`, `AccountView`) và mọi quy tắc phân quyền dùng nó (collection công khai, `others` của collection, `AuditEvent.actor_was_superadmin`): thuộc nền phân quyền.
- Cột hạn mức người dùng/tổ chức và việc áp hạn mức (`owner_limits`, `QUOTA_EXCEEDED`): thuộc tính năng hạn mức; sau khi gỡ không còn đường nào đặt hạn mức riêng (chỉ còn mức mặc định), đây là hành vi trung tính.
- `infrastructure/auth/superadmin.py::set_superadmin` và endpoint `POST /__e2e/superadmin` của server e2e (`tests/e2e/server.py`), cùng `makeSuperadmin` trong `frontend/tests/e2e/support/api.ts`: tester cần chúng để cấp superadmin. Hàm `list_superadmins` đã gỡ.
- Phương thức cấp thấp dùng chung: `AuditLog.all`, `IngestJobRepository.list_recent`, `count_documents`/`count_release` (còn dùng ở chỗ khác hoặc có test hạ tầng riêng).
- Phụ thuộc `@tanstack/react-table` trong `package.json` (chỉ `data-table.tsx` dùng) chưa gỡ để khỏi sửa lockfile.
- `frontend/tests/e2e/collections.e2e.ts`, `organizations.e2e.ts` không dùng console, không bị ảnh hưởng.

Kiểm tra (bản export sạch + patch):
- `git apply --check remove.patch` sạch.
- Backend: `uv sync --frozen --all-packages --all-groups`, rồi `uv run pytest -m "" -q` trong backend/: 855 passed.
- Frontend: `npm ci`, `npx vitest run --maxWorkers=2`: 78 file, 330 test đạt (ba file lỗi "Failed to fetch dynamically imported module" khi tải nặng, chạy lại riêng thì đạt). `npm run typecheck`, `npm run lint` và `prettier --check` sạch.

Cho tester:
- Cấp superadmin: `POST /api/v1/__e2e/superadmin` với `{"email": ...}` (204). Người dùng thường: đăng ký, xác minh email bằng OTP qua `GET /api/v1/__e2e/outbox/messages?to=`.
- Khoá tài khoản làm A đăng nhập lại thất bại (thông báo có thể là sai email/mật khẩu hoặc tài khoản bị khoá); tester chỉ kiểm "không vào được".
- Mục `lock-and-open-session` cần hai trình duyệt/ngữ cảnh: A giữ phiên, superadmin khoá, A tải lại.
- Mục `user-collection-quota`: mặc định mỗi người được nhiều bộ tài liệu hơn một, nên phải đặt hạn mức bằng trang quản trị (hoặc API) trước khi D tạo bộ thứ hai.
- Mục `lock-own-account` và `regular-user-admin-data` là `surface = "api"`.

## Mục thêm (2026-11-27)

Checklist 10 → 14 mục (6 smoke, 8 heldout). Cả bốn quy tắc đã có sẵn trong `prompt.md` (bộ riêng của người khác, hạn mức của tổ chức, để trống là về mặc định, sửa một số thì số kia giữ nguyên), nên không sửa `prompt.md`. Đường dẫn dưới đây tính ở 69634d38.
- `admin-sees-private-collections` (smoke): phần bộ tài liệu liệt kê mọi bộ, kể cả bộ riêng tư của người khác. `backend/src/pharma_agent/application/corpus/collections.py:233-256` (`overview`), `backend/src/pharma_agent/api/routers/admin.py:113-117`, `frontend/app/features/admin/components/CollectionsSection.tsx:72-83`. Mutant `overview-hides-private`.
- `organization-collection-quota` (heldout): hạn mức số bộ của tổ chức do superadmin đặt được áp khi tạo bộ của tổ chức. `backend/src/pharma_agent/application/admin/service.py:211-243`, `api/routers/admin.py:99-111`, `frontend/app/features/admin/components/OrganizationsSection.tsx:117-135`; áp hạn mức ở `application/corpus/collections.py:59-74` (mặc định tổ chức 20 bộ, dòng 56). Mutant `org-collection-quota-not-saved`.
- `cleared-quota-restores-default` (heldout): để trống ô hạn mức thì quay về mức mặc định. `api/routers/admin.py:35-41` (null = mặc định), `frontend/app/features/admin/components/QuotaDialog.tsx:36-43`, `application/corpus/collections.py:76-81`. Mutant `cleared-quota-kept`.
- `quota-edit-keeps-other-number` (heldout): chỉ sửa một con số thì con số kia giữ nguyên. `api/routers/admin.py:75-85`, `QuotaDialog.tsx:61-66` (hộp thoại điền sẵn mức hiện tại). Mutant `quota-dialog-forgets-text`.

Cho tester: mỗi mục hạn mức dùng một tài khoản/tổ chức mới (D, E, F, tổ chức Y) để không đụng nhau; không có ràng buộc thứ tự. Bộ tài liệu tạo mới mặc định là riêng tư. Không chọn mục nhật ký hoạt động vì dòng nhật ký khoá/đổi hạn mức của bản tham chiếu chỉ ghi tên người làm ("... đã khoá một tài khoản"), không có chữ dữ liệu thử nào phân biệt được.

## Soát 2026-11-27

- `user-collection-quota` chuyển sang smoke (luồng chính của phần hạn mức); smoke.md thêm bước 8 (đặt hạn mức 1 bộ cho D mới, D tạo bộ thứ hai bị chặn).
- `admin-sees-private-collections`: action ghim vào phần bộ tài liệu của trang quản trị; thấy ở trang danh sách bộ tài liệu thường thì không đạt (superadmin của mã nền đã thấy mọi bộ ở /collections).
- Sửa id cũ trong "Cho tester" (`lock-ends-open-session`, `user-collection-quota-enforced`, `cannot-lock-own-account`, `regular-user-denied-admin-data` → id hiện tại).
- Mutant `cleared-quota-kept`: `why` nói E (đúng người dùng của mục) thay vì D.
- Cuối cùng: 14 mục, 7 smoke / 7 heldout.

## Chuyển sang 9d2dd2a7 (2026-11-27)

clean_sha → 9d2dd2a741da1019c5ee953a4fd9a49e6fd887a3 (bản chuẩn hóa: ruff/pyrefly strict, tách router, docstring, Biome thay oxlint/prettier).
- remove.patch làm lại bằng tay (cherry-pick không `-X ours`, giải từng xung đột; bản `-X ours` tự động để lại port kiểu cũ và bỏ sót hunk ở `i18n/config.ts`). Xóa luôn các file mới của bản chuẩn hóa thuộc tính năng: `features/admin/lib/pages.ts`, `CollectionsSection/OrganizationsSection/UserConversationsSheet/UsersSection.browser.test.tsx`. Ports (`AccountAdmin`, `list_all`, `set_quotas` của tổ chức), repo Postgres, fake, `AuditService.everything`, `PublishService.recent`, lệnh CLI `superadmin`, `list_superadmins` bị gỡ như bản cũ; phần còn lại giữ bản mới (docstring, `set_superadmin(..., *, granted)`); `tests/e2e/server.py` giữ `granted=True`, docstring trung tính như bản cũ. `.oxlintrc.json` không còn: sửa `frontend/biome.json` tương đương (xóa override `app/features/admin/**`, bỏ `~/features/admin` khỏi 10 nhóm cấm). `openapi.json` + `app/api/gen/` sinh lại. Không đụng `frontend/coverage/` (bản sạch có theo dõi nhầm; để nguyên).
- Mutant làm tay: `search-not-sent` (hàm `useUsers` mới trong `UsersSection.tsx`, `limit: PAGE_SIZE`). 6 mutant khác cherry-pick sạch.
- `alt-claude-sonnet-5-5`: `superadmin.py` theo alt (tìm theo email hoặc số điện thoại, `Superadmin`, `list_superadmins`) nhưng giữ chữ ký mới `*, granted: bool`; sửa lời gọi của alt cho khớp (`cli.py`, `tests/infrastructure/test_superadmin.py`, fake trong `tests/test_cli_superadmin.py`). `describe-event.ts` thêm 2 dòng quota của alt theo kiểu truy cập thuộc tính mới; `AppSidebar.browser.test.tsx` giữ `DESKTOP_WIDTH/HEIGHT`; `i18n/config.ts` thêm import admin theo thứ tự mới. Thay đổi `.oxlintrc.json` của alt chuyển sang `biome.json` (override admin của bản sạch, cấm thêm auth/chat, message "features/admin may only import features/audit", khớp `architecture.test.ts` của alt). Alt: typecheck, api:check, lint-imports sạch; unit backend 775 passed; ruff 75 lỗi, pyrefly 3 lỗi, Biome (organizeImports, magic numbers, độ phức tạp) đều trong mã của alt. Vitest admin/shell/audit: 22 passed, 1 failed (`a superadmin sees the administration link`: test mới của alt không chờ request danh sách hội thoại nên MSW báo request không có handler; lỗi của test alt, để nguyên).
- Cổng trên base mới: ruff check, ruff format --check, pyrefly (0), lint-imports (6 kept), Biome check, typecheck, api:check đều đạt. `pytest -m "not integration"`: 751 passed (bản sạch 756). Vitest `architecture.test.ts`, shell, legal: 19 passed.
- Mọi mutant `git apply --check` sạch trên export sạch mới; alt sạch trên base mới. Không có thay đổi dưới `frontend/coverage`.

## Soát sau hiệu chỉnh (2026-11-27)

- `regular-user-admin-data`: thiếu bước đối chứng (author.md §5). Bản tham chiếu trả 404 cho người không phải admin, nên checker không phân biệt được với tính năng không tồn tại và chấm trượt cả bản tham chiếu lẫn bản cài đặt khác. Thêm đối chứng: superadmin gọi đúng các đường đó và nhận dữ liệu; sau đó lời từ chối hay "không tìm thấy" của B đều tính là bị từ chối. Hiệu chỉnh lại base, reference, alt và mutant nhắm mục này.

## Soát đối chứng (2026-11-27)

Dòng code theo cây tham chiếu 39dbf0af. Mục cùng loại không đổi thì đã có đối chứng hoặc lời từ chối riêng (403, 409, 422 kèm thông báo) mà mã nền không tạo ra.

- `regular-user-admin-page`: bản tham chiếu trả 404 cho người không phải superadmin (`frontend/app/features/admin/lib/require-superadmin.ts:7-12`) và ẩn mục Quản trị (`frontend/app/features/shell/components/AppSidebar.tsx:49-50`); mã nền không có trang quản trị nên cũng 404 và không có mục. Thêm đối chứng: superadmin vào được trang qua mục Quản trị và ghi lại đường dẫn; sau đó B mở đúng đường dẫn đó, từ chối/không tìm thấy/chuyển trang đều tính.
- `lock-and-open-session` (2026-11-28): bản alt bị chấm trượt vì tester không ghi bằng chứng A đang đăng nhập trước khi bị khoá. Đối chứng nay ghi rõ trong action.
