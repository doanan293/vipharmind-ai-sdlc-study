# Ghi chú: invitations

Đã gỡ (khoảng 1640 dòng mã bị xóa, 41 thêm, chưa tính test và mã sinh; tính cả 108 dòng JSON i18n):
- Backend: `application/organizations/invitations.py` (service, view, policy, giới hạn tần suất), `messages.py` (thư mời vi/en), `api/routers/invitations.py` (xem trước, chấp nhận, từ chối), 6 route lời mời trong `routers/organizations.py` (+ `InvitationBody`), `invitation_repository.py`, `Invitation`/`InvitationStatus`/token/`INVITATION_TTL`/`OPEN_STATUSES` trong `domain/organizations/models.py`, `InvitationRepository`/`InvitationConflict` trong `ports.py`, 4 hàm quyền trong `policy.py` (`invitable_roles`, `invite_needs_approval`, `can_decide_invitation`, `can_cancel_invitation`), 6 lỗi `INVITATION_*`/`ALREADY_MEMBER` (+ ánh xạ HTTP trong `api/errors.py`), 6 `AuditAction.INVITATION_*`, `OrganizationInvitationTable`, đăng ký router và dịch vụ trong `app.py`/`organizations_factory.py` (tham số `email` của `build_organization_services` không còn dùng nên bỏ, sửa 2 chỗ gọi: `container.py` và `tests/api/postgres_app.py`).
- Frontend: `InvitationsTab.tsx`, `InvitationLanding.tsx` (+ test), `routes/public/invitation.tsx`, dòng route trong `routes.ts`, tab "invitations" trong `OrganizationPage.tsx`, `invitableRoles` trong `lib/roles.ts` (+ test), khóa i18n `organizations.json` (`tabs.invitations`, `invitations`, `landing`), `audit.json` (`invitation`), `errors.json` (6 mã), câu nói về email lời mời trong `legal/lib/content.ts` (en và vi).
- Test: `test_invitation_service.py`, `test_invitation_messages.py`, các đoạn mời trong `test_policy.py`, `test_models.py`, `test_organizations_postgres.py`, `test_migrations.py` (+ tên bảng), `test_persistence_metadata.py`, `test_openapi.py`, `organization_fakes.py` (`InMemoryInvitations`), `test_organizations_api_postgres.py`, `OrganizationPage.browser.test.tsx` (hai test lời mời), `organizations.e2e.ts` (cả file chỉ có hai luồng mời, đã xóa).
- Client sinh: chạy lại `npm run api:openapi` + `api:generate` (openapi.json, endpoints, msw, zod, 4 file schema lời mời, `auditAction.ts`, `schemas/index.ts`).
- Demo (không chạy trong test): `tests/demo/chapters/orgs.ts` chỉ còn tạo tổ chức và xem nhật ký; `collections.ts` bỏ đoạn "thành viên hỏi" vì không còn cách thêm thành viên; bỏ `latestInvitationPath` trong `demo.ts`.

Migration: không sửa `0017`. Thêm `0022_drop_organization_invitations.py` xóa bảng `organization_invitations`; downgrade chỉ tạo lại bảng rỗng một cột `id` để downgrade của `0017` vẫn chạy (test round-trip cần). Hệ quả: `0017` vẫn còn định nghĩa đầy đủ bảng (trạng thái, token_hash, chỉ mục "một lời mời mở cho mỗi email") nên agent đọc được schema cũ; đây là lộ chấp nhận được theo quy ước, nhưng đáng biết.

Phụ thuộc / hành vi trung tính:
- Không còn đường nào thêm thành viên vào tổ chức. Giữ lại `OrganizationRepository.add_member`, `AuditAction.MEMBER_JOINED` và khóa i18n `member.joined` (nguyên thủy dùng chung, trước đây chỉ `accept` gọi); các test hạ tầng vẫn dùng `add_member`.
- `settings.auth.frontend_url` ở lại (đăng nhập Google dùng). `RateLimiter`/`DeliveryFailed`/`RateLimited` ở lại (OTP dùng).
- Test API `test_member_sees_the_organization_but_cannot_manage_it` thay `test_invite_accept_and_roles`: thành viên được thêm bằng INSERT SQL trực tiếp, vẫn kiểm 403 đổi tên/xem nhật ký.

Cố ý còn sót (grep `invit|ALREADY_MEMBER` trên mã nền): chỉ còn migration `0017` (và tài liệu nghiên cứu `docs/research` không liên quan). Điểm nối bắt buộc: endpoint test-only `GET /api/v1/__e2e/outbox/invitation` trong `backend/tests/e2e/server.py` và `latestInvitationPath` trong `frontend/tests/e2e/support/api.ts` ĐƯỢC GIỮ NGUYÊN, vì harness copy `tests/e2e` của bản nền vào bản làm việc và tester đọc liên kết mời qua endpoint này (xem `prompts/b3/tester.md`). Endpoint dùng regex `https?://\S+/invitations/[\w-]+` trong nội dung thư, nên thư mời của agent PHẢI chứa liên kết dạng `<origin>/invitations/<token>` và frontend phải phục vụ đường dẫn đó; câu một dòng và prompt không nói điều này. Người điều phối cần cân nhắc báo cho agent (ví dụ trong chỉ dẫn chung) hoặc chấp nhận rủi ro tester không thấy liên kết.

Kiểm tra (bản export sạch + patch, thư mục tạm):
- `git apply --check remove.patch` sạch trên export mới.
- Backend: `uv sync --frozen --all-packages --all-groups`, `uv run pytest -m "" -q` trong backend/: 838 passed. `ruff check`, `lint-imports` sạch.
- Frontend: `npm ci`, `npx vitest run`: 79 file, 329 test đạt. Máy đang tải nặng (load ~30, nhiều tác giả song song) nên mỗi lần chạy có 2 đến 30 file "Failed to fetch dynamically imported module" ở lúc import (khác nhau mỗi lần, không có test nào fail); chạy lại các file đó riêng với `--maxWorkers=1` thì đạt. `npm run typecheck`, `npm run lint`, `prettier --check .` sạch.

Cho tester:
- Ba vai trò cần ba tài khoản trong cùng một tổ chức (O tạo tổ chức, rồi mời M làm thành viên, mời P làm biên tập viên, mỗi người phải chấp nhận qua liên kết). Mọi thao tác đều qua lời mời nên một kịch bản đầy đủ cần nhiều tài khoản; đọc liên kết bằng `/__e2e/outbox/invitation?to=<email>`, OTP đăng ký qua `/__e2e/outbox/code`.
- Thư mời của chủ sở hữu/biên tập viên gửi ngay; của thành viên chờ duyệt thì endpoint trả 404 cho tới khi được duyệt (đúng quy tắc).
- Người nhận phải có tài khoản đã xác minh đúng email được mời trước khi chấp nhận.
- Mục `outsider-invitation-list` là `surface = "api"`: dùng cookie của người dùng ngoài tổ chức và tiêu đề `x-csrftoken` cho request ghi.
- Không có mục kiểm hết hạn (cần chờ cả tuần) và giới hạn tần suất (hằng số không nói trong prompt).

## Mục thêm (2026-11-27)

Checklist mở rộng từ 10 lên 15 mục (4 smoke/6 heldout → 5 smoke/10 heldout). Mọi quy tắc đã có sẵn trong `prompt.md`,
không sửa `prompt.md`. Dòng tham chiếu theo bản 69634d38.

- `declined-invitation-link-closed` (smoke): từ chối thì lời mời đóng, mở lại liên kết hiện "Lời mời không còn hiệu lực".
  `backend/src/pharma_agent/application/organizations/invitations.py:509-523` (decline đặt DECLINED),
  `:432-433` (chỉ SENT mới mở được), `frontend/app/features/organizations/components/InvitationLanding.tsx:46-51`,
  `frontend/app/i18n/resources/vi/organizations.json:98`. Đã thêm bước 7 vào `smoke.md`.
- `resend-replaces-old-link` (heldout): gửi lại tạo liên kết mới, liên kết cũ thôi dùng.
  `invitations.py:357-379` (resend), `:238-245` (token mới, hạn mới), `:423-434`.
- `preview-hides-full-email` (heldout): trang xem trước chỉ hiện email che bớt. `invitations.py:84-87` (`email_hint`), `:449`.
- `member-revokes-others-invitation` (heldout, api: thành viên không thấy lời mời của người khác trên giao diện, tester
  lấy id lời mời từ danh sách của O): `backend/src/pharma_agent/domain/access/policy.py:62-68`, `invitations.py:349-352`.
- `rejected-pending-invite-no-email` (heldout): từ chối duyệt thì đóng lời mời, không gửi thư. `invitations.py:320-336`
  (reject chỉ `_close`, không `_send`), `:201`, `:219-222` (thư chỉ đi khi không cần duyệt), `policy.py:52-59`.

Mutant mới (mỗi cái một mục): `decline-keeps-link-open`, `resend-keeps-old-link`, `preview-shows-full-email`,
`member-revokes-any-invitation`, `reject-still-sends-email`; đều `git apply --check` sạch trên export 69634d38.

Cho tester: các mục mới dùng thêm tài khoản H, R, B2, J1, J2, K, L (mỗi mục người mới, không dùng chung). Giới hạn tần
suất (20 lời mời/giờ mỗi người mời, 5/giờ mỗi email) có thể chạm nếu một O gửi mọi lời mời của mọi mục: mỗi mục nên tạo
tổ chức và O riêng.

## Soát 2026-11-27

- `preview-hides-full-email`: bước đối chứng (trang xem trước hiện tên tổ chức X) chuyển từ `expect` sang `action`; `expect` chỉ còn "không thấy email đầy đủ của B2".
- Tester không đọc notes.md, nên các chỉ dẫn cần thiết chuyển vào `action`: mọi mục ghi "tổ chức X và O tạo mới riêng cho mục, email người được mời mới", vì giới hạn lời mời mỗi giờ theo người mời và theo email; `member-revokes-others-invitation` ghi cách lấy mã lời mời J2 và tiêu đề chống CSRF; `invitee-previews-before-joining` và `accept-joins-with-invited-role` tự tạo lời mời của mình (không dựa vào mục khác).
- Sửa id cũ `outsider-cannot-list-invitations` → `outsider-invitation-list` trong "Cho tester".
- Cuối cùng: 15 mục, 5 smoke / 10 heldout (không đổi).

## Chuyển sang 9d2dd2a7 (2026-11-27)

Sửa tay remove.patch:
- `api/routers/organizations.py`: làm lại từ bản mới (merge xóa mất đầu `_add_audit_routes`): bỏ `InvitationBody`, `_add_invitation_routes`, import `EmailStr`/`RequestLocale`/`InvitationView`, docstring.
- `domain/organizations/ports.py`: giữ docstring của `remove_member`; docstring `delete` (ports và `organization_repository.py`) bỏ "invitations"; `organizations_factory.py` bỏ câu docstring về `email`.
- `tests/domain/access/test_policy.py`: làm lại trên `ORGANIZATION_RULES` mới (merge để lại decorator cũ, pyrefly báo lambda không kiểu).
- `OrganizationPage.tsx`: làm lại từ bản mới (`OrganizationTabs`); test giữ tên describe mới; `tests/demo/chapters/orgs.ts` viết lại theo bản mới (import đã sắp, `PAUSE_MS`).
- Xóa `InvitationsTab.browser.test.tsx` (file mới của bản sạch, test tính năng đã gỡ; trước đây gây xung đột add/add với alt).
- Docstring `upgrade`/`downgrade` cho `0022_drop_organization_invitations.py`.

Mã sinh (`openapi.json`, `app/api/gen`) của bản nền và alt chạy lại bằng `npm run api:openapi` + `api:generate` (orval mới sinh zod khác định dạng cũ).

Mutant: không cần sửa tay. Alt: `ports.py` (giữ docstring `remove_member`, thêm port của alt), `OrganizationPage.tsx` (tab lời mời thêm vào `OrganizationTabs`), zod sinh lại. Alt qua typecheck/api:check và 759 unit test; ruff 48 lỗi, pyrefly 1 lỗi trong test của alt (luật cũ), không sửa.

- Cổng tĩnh trên bản nền mới (export sạch 9d2dd2a7 + remove.patch): `ruff check`, `ruff format --check`, `pyrefly check --min-severity warn` (0 chẩn đoán), `lint-imports` (6 hợp đồng giữ), `npm run check` (Biome), `npm run typecheck`, `npm run api:check` đều sạch. `uv run pytest -q -m "not integration"`: 735 passed (112 deselected). `vitest --project unit`: 40 file, 193 test đạt.
- `git apply --check`: mọi mutant trên export sạch mới, alt trên bản nền mới đều sạch.

## Soát trước hiệu chỉnh (2026-11-28)

- `revoked-link-stops-working` (A): mục `denied` không có đối chứng; bản nền không có lời mời nên "D không vào X" cũng đúng. Thêm đối chứng: trước khi thu hồi, lời mời hiện trong danh sách và D có thư kèm liên kết (tham chiếu gửi ngay khi chủ mời, `application/organizations/invitations.py:225-290`).
- `wrong-account-acceptance` (A): thêm đối chứng sau lần từ chối: B đúng email chấp nhận được cùng liên kết (từ chối sai email không đóng lời mời, `invitations.py:504-509,519-520`). Mutant `accept-ignores-email` vẫn trượt.
- `inviting-existing-member` (A): bản nền không mời được ai nên "bị từ chối, không thư" cũng đúng. Thêm đối chứng: O mời N, N chấp nhận và thành thành viên; rồi mời lại N mới bị từ chối (`invitations.py:204-207`). Mutant `invites-existing-member` vẫn trượt.
