# Ghi chú: member-management

Đã gỡ (khoảng 375 dòng mã ròng, chưa tính test và mã sinh):
- Backend: 3 route `PATCH/DELETE /organizations/{id}/members/{user_id}` và `POST /organizations/{id}/leave` (`api/routers/organizations.py`, cùng `RoleBody`); `set_role`, `remove_member`, `leave`, `_member_role`, `_keep_an_owner`, `_remove` trong `OrganizationService`; `set_role`, `remove_member`, `owner_count` ở port và repository Postgres; `can_manage_members`, `can_leave` trong `domain/access/policy.py`; lỗi `MemberNotFound`, `LastOwner` (và dòng map trạng thái trong `api/errors.py`); `AuditAction.MEMBER_LEFT/MEMBER_REMOVED/MEMBER_ROLE_CHANGED` (giữ `MEMBER_JOINED`, do chấp nhận lời mời ghi).
- Giữ nguyên: enum `Role`, `ROLE_RANK`, `memberships_of`, `add_member`, `can_manage_organization`, `member_count`, `members` (danh sách).
- Frontend: ô chọn vai trò, nút Xoá và hộp xác nhận trong `MembersTab.tsx` (tab chỉ còn bảng đọc, bỏ prop `viewer`); nút "Rời tổ chức" và hộp xác nhận rời trong `OrganizationPage.tsx` (hộp xác nhận chỉ còn cho xoá tổ chức); khóa i18n `leave`, `actions.leave`, `members.remove*`, `members.roleOf` (vi, en); `errors.json` `LAST_OWNER`, `MEMBER_NOT_FOUND`; `audit.json` các câu `member.left/removed/role_changed` và khóa `subject` (không còn dùng), tham số `member` trong `describe-event.ts`. `lib/roles.ts` giữ lại (dùng chỗ khác).
- Test: 3 test service (đổi vai trò/xóa, chủ cuối, người ngoài rời), phần `can_manage_members`/`can_leave` trong `test_policy.py`, 3 tên route trong `test_openapi.py`, đoạn `/leave` trong `test_organizations_api_postgres.py` (404 người ngoài và 409 `LAST_OWNER`), phần `owner_count/set_role/remove_member` của `test_organizations_postgres.py`, hai test frontend (đổi vai trò, xóa có xác nhận) và dòng kiểm nút "Rời tổ chức"; test `names the member an event is about` trong `describe-event.test.ts`. Fake `InMemoryOrganizations` bỏ `owner_count/set_role/remove_member`.
- `test_audit_service.py`: dùng `MEMBER_JOINED` và `USER_DISABLED` thay cho `MEMBER_ROLE_CHANGED/REMOVED` (kiểm tên đối tượng của sự kiện) để giữ test.
- `test_scope_retrieval_integration.py::test_leaving_the_organization_empties_the_scope_next_turn` bị xóa (nó gọi `remove_member` của repository). Mất một kiểm "rời tổ chức thì phạm vi truy xuất trống ngay lượt sau"; phần phạm vi còn lại vẫn có test.
- Client sinh: `npm run api:openapi` + `api:generate` (openapi.json, endpoints, msw, zod, `roleBody.ts` bị xóa, `auditAction.ts` bớt 3 giá trị).

Migration: không (bảng/cột thành viên thuộc tổ chức nên ở lại). Hành vi trung tính: không ai đổi vai trò, xóa hay rời được; danh sách thành viên chỉ đọc. Không còn gì gọi vào tính năng.

Grep sau khi gỡ (`LastOwner`, `LAST_OWNER`, `MemberNotFound`, `MEMBER_NOT_FOUND`, `set_role`, `remove_member`, `owner_count`, `can_leave`, `can_manage_members`, `RoleBody`, `OrganizationsLeave`, `MembersSetRole`, `MembersRemove`, `member.left/removed/role_changed`, `removeTitle`, `roleOf`) ra rỗng. Còn cố ý: `docs/` (spec) đã bị xóa theo quy tắc export; README không nhắc tính năng. `organizations.e2e.ts` không có test cho mục này (không phải sửa).

Kiểm tra (export sạch + patch):
- `git apply --check remove.patch` sạch.
- Backend: `uv sync --frozen --all-packages --all-groups`, `uv run pytest -m "" -q` trong backend/: 854 passed (nền 861; ruff check và format sạch).
- Frontend: `npm ci`, `npm run typecheck`, `npm run lint`, `npm run format` sạch; `npx vitest run --maxWorkers=1`: 79 file đạt, 331 test; file còn lại (`AuditList.browser.test.tsx`) chạy lại riêng thì đạt (máy tải rất cao khi chạy song song với các author khác nên browser test chập chờn "Failed to fetch dynamically imported module", không do patch).

Khi tester chạy: cần 3 tài khoản (A tạo tổ chức, B và C vào qua lời mời với vai trò chọn trước); mã OTP và đường dẫn mời lấy qua `/api/v1/__e2e/outbox/...`. Để thử "chủ sở hữu thứ hai", mời với vai trò chủ sở hữu hoặc đổi vai trò (vai trò chủ sở hữu mời được chọn khi người mời là chủ sở hữu).

## Mục thêm (2026-11-27)

Checklist 9 → 15 mục (smoke 3 → 4, heldout 6 → 11). Mọi quy tắc dưới đây đã có sẵn trong `prompt.md` (không phải thêm câu nào). Dòng tính trên 69634d38.
- `role-change-in-audit-log` (smoke): đổi vai trò được ghi vào nhật ký tổ chức, kèm từ vai trò nào sang vai trò nào. `backend/src/pharma_agent/application/organizations/service.py:208-218`; câu hiển thị `frontend/app/i18n/resources/vi/audit.json:29`; tab nhật ký cho biên tập viên trở lên `frontend/app/features/organizations/components/OrganizationPage.tsx:98`.
- `last-owner-self-removal` (heldout, api): chủ sở hữu cuối cùng không bị xoá khỏi tổ chức. `service.py:227` gọi `_keep_an_owner` (`service.py:188-193`); thông báo `frontend/app/i18n/resources/vi/errors.json:41`.
- `same-role-change-no-error` (heldout, api): đặt đúng vai trò hiện tại thì không đổi gì, không báo lỗi (kể cả với chủ sở hữu duy nhất). `service.py:202-203` (trả về trước khi kiểm chủ cuối ở `service.py:204`).
- `removed-member-not-found` (heldout, api): xoá/đổi vai trò người không còn là thành viên thì báo không tìm thấy thành viên. `service.py:180-186`, `backend/src/pharma_agent/api/errors.py:66`; thông báo `errors.json:43`.
- `leaver-loses-org-collections` (heldout, ui): rời tổ chức thì không còn thấy bộ tài liệu của tổ chức. `service.py:230-238` + `backend/src/pharma_agent/domain/access/policy.py:83-90` (bộ của tổ chức cần tư cách thành viên).
- `demoted-owner-loses-management` (heldout, api): bị hạ vai trò thì mất quyền ngay ở lần thao tác kế tiếp, không cần đăng nhập lại. `backend/src/pharma_agent/application/access/service.py:23-28` (actor dựng lại mỗi request từ membership), `policy.py:29-31`, `service.py:199-200`.

Tester: `leaver-loses-org-collections` cần B vào tổ chức với vai trò biên tập viên (bộ tài liệu riêng của tổ chức chỉ biên tập viên trở lên thấy) và A tạo bộ "ZQXPHACDO" trong tổ chức. Các mục api gọi thẳng thao tác đổi vai trò/xoá thành viên (giao diện không cho tự xoá mình hay bày lựa chọn cho người không phải chủ sở hữu).

Mutant mới: `remove-skips-owner-guard` (last-owner-self-removal), `non-member-silently-ok` (removed-member-not-found), `same-role-not-skipped` (same-role-change-no-error), `role-change-not-audited` (role-change-in-audit-log), `leave-keeps-membership` (member-leaves-organization, co-owner-leaving, leaver-loses-org-collections). Mở rộng `role-change-noop` thêm role-change-in-audit-log, demoted-owner-loses-management, same-role-change-no-error. Mọi patch qua `git apply --check` trên export 69634d38.

## Soát 2026-11-27

- `last-owner-demotion`: thêm đối chứng trong mục: A đổi vai trò của B sang biên tập viên trước (làm được), rồi A tự hạ mình mới bị từ chối (giao diện và lời gọi trực tiếp). Mã nền (không có thao tác đổi vai trò) trượt ở bước đối chứng. Mutant `role-change-noop` thêm `last-owner-demotion` vào `expect_fail` (bước đối chứng bị bỏ qua).
- `same-role-change-no-error`: viết lại. A đổi B sang biên tập viên, rồi đặt B thành biên tập viên lần nữa (giao diện nếu cho chọn lại, nếu không thì lời gọi trực tiếp); mong đợi không lỗi, B vẫn là biên tập viên, nhật ký không thêm dòng đổi vai trò. Mutant `same-role-not-skipped` (bỏ lệnh trả về sớm) giờ trượt vì ghi thêm một dòng nhật ký "từ biên tập viên thành biên tập viên"; `role-change-noop` vẫn trượt (lần đổi đầu bị bỏ qua). Sửa `why` của hai mutant.
- `last-owner-self-removal`: thông báo lỗi là tùy chọn, chỉ cần bị từ chối và A vẫn là chủ sở hữu.
- Mục có hai chủ sở hữu (`co-owner-leaving`, `co-owner-demotion`, `demoted-owner-loses-management`): action ghi cách tạo chủ sở hữu thứ hai (mời với vai trò chủ sở hữu hoặc đổi vai trò), vì tester không đọc notes.md.
- Cuối cùng: 15 mục, 4 smoke / 11 heldout.

## Chuyển sang 9d2dd2a7 (2026-11-27)

`clean_sha` đổi từ 69634d38 sang 9d2dd2a7. Gộp `-X ours` để lại mã cũ hỏng ở nhiều file; dựng lại từ bản mới rồi gỡ tính năng bằng tay:
- `api/routers/organizations.py`: bỏ `RoleBody` và ba route khỏi `_add_member_routes` (bản `-X ours` xoá luôn phần đầu `_add_invitation_routes`, gây F821); docstring hàm chỉ còn route danh sách thành viên.
- `domain/organizations/ports.py`: giữ `memberships_of` và docstring của `add_member` (bản `-X ours` làm mất), chỉ bỏ `owner_count`, `set_role`, `remove_member`.
- `tests/domain/access/test_policy.py`: bản mới gom luật vào `ORGANIZATION_RULES`; bỏ ba dòng `can_manage_members`/`can_leave` (bản `-X ours` để lại lambda không kiểu, pyrefly lỗi).
- `OrganizationPage.tsx`: dựng lại từ bản đã tách (`OrganizationHeader`, `OrganizationTabs`, `ConfirmAction`, `ConfirmDialog`): bỏ nút rời tổ chức, `Confirm` thành `confirming: boolean`, hộp thoại chỉ còn xoá. `MembersTab.tsx` viết lại theo cấu trúc mới (`MemberRow` chỉ hiện vai trò, không có prop `viewer`). `describe-event.ts` dùng `details.x` như bản mới, bỏ `member`.
- Test frontend mới của bản chuẩn hoá: `OrganizationPage.browser.test.tsx` bỏ thêm hai test rời tổ chức; test nhật ký (ở đây và `AdminPage.browser.test.tsx`) đổi sự kiện `member.left` sang `invitation.declined` vì khoá i18n `member.left` bị gỡ.
- Mutant (8) áp thẳng, không đổi. Alt: bản do script tạo bị hỏng (`MembersTab.tsx` lẫn component cũ của mã nền `-X ours`), nên lấy lại từ alt gốc: `MembersTab.tsx` lấy nguyên file của alt, `OrganizationTabs` truyền thêm `organizationName` và `viewer`, route của alt vào `_add_member_routes`, `subject` vào `describe-event.ts`, sinh lại client.

Kiểm tra trên mã nền mới (export 9d2dd2a7 + `remove.patch`): `ruff check`, `ruff format --check`, `pyrefly check --min-severity warn`, `lint-imports`, `npm run check` (Biome), `npm run typecheck`, `npm run api:check` đều sạch; `pytest -m "not integration"` 750 passed; `vitest run` 99 file, 449 test đạt.
- `last-owner-leaving` (2026-11-28): bản gốc đạt oan (không có chức năng rời). Thêm đối chứng: thành viên thường C rời được trước.
