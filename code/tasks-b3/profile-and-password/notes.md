# Ghi chú: profile-and-password

Đã gỡ (khoảng 456 dòng mã, chưa tính test và mã sinh; hơi trên mức ~370 ước lượng vì tính cả i18n):
- Backend: route `PATCH /users/me` và `PUT /account/password` cùng hai body model trong `api/routers/account.py`; `AccountService.update_profile` và `change_password`; lỗi `CurrentPasswordInvalid`; `update_display_name` khỏi port và repo Postgres. `GET /users/me`, `password_set`, `hashed_password()` (còn dùng ở `verify_email`), `set_password` (còn dùng ở reset mật khẩu), `password_problem`/`PasswordInvalid` (còn dùng ở đăng ký, reset) giữ nguyên.
- Frontend: `ProfileForm.tsx`, `PasswordForm.tsx` (+ test), cả `lib/account-schemas.ts` (+ test, file chỉ chứa hai schema này), hai thẻ trong `SettingsPage.tsx`; khóa i18n `settings.profile`, `settings.password` (vi, en) và `errors.CURRENT_PASSWORD_INVALID`. Dòng README backend nhắc hai route.
- Test: `test_account_view_and_profile_update`, `test_change_password_needs_the_current_one_when_set`, `test_phone_accounts_set_a_first_password_without_the_current_one`; `test_settings_change_email_password_and_profile` đổi thành `test_settings_change_email` (giữ phần đổi email); `test_updates_mark_verified_and_password` bỏ dòng `update_display_name`; `test_openapi.py` bỏ hai tên route; `test_cookie_auth_postgres` dùng `DELETE /account/sessions` thay `PATCH /users/me` làm ví dụ yêu cầu cần CSRF (assertion giữ nguyên ý). `SettingsPage.browser.test` bỏ hai assert ô tên/mật khẩu. Fake `account_fakes.py` bỏ `update_display_name`.
- Demo: `frontend/tests/demo/chapters/account.ts` bỏ hai bước đổi tên và đổi mật khẩu (kịch bản Playwright, không nằm trong vitest).
- Client sinh: chạy lại `npm run api:openapi` + `api:generate`.

Migration: không (tính năng không có bảng/cột riêng). Phụ thuộc: không còn gì gọi vào tính năng. Phần của mục 3 (`password_set` trong `AccountView`, `create_phone_user`, đăng nhập bằng điện thoại) giữ nguyên, nên sau khi gỡ tài khoản chỉ có số điện thoại không còn chỗ nào đặt mật khẩu đầu tiên trong UI.

Grep sau khi gỡ (`update_profile`, `change_password`, `ProfileForm`, `PasswordForm` đứng riêng, `CURRENT_PASSWORD_INVALID`, `account/password`, `patch_current_user`, `PatchCurrentUser`, `PasswordChange`, `ProfileUpdate`, `account-schemas`, `CurrentPasswordInvalid`, `update_display_name`, `password.change`) ra rỗng. Còn cố ý: `ForgotPasswordForm` (tính năng khác), nhãn "Tên hiển thị" ở form đăng ký (`auth.json`), câu chính sách quyền riêng tư nói tài khoản lưu tên hiển thị (dữ liệu, không phải tính năng); `docs/` đã bị xóa theo quy tắc export.

Kiểm tra (bản export sạch + patch):
- `git apply --check remove.patch` sạch.
- Backend: `uv sync --frozen --all-packages --all-groups`, `uv run pytest -m "" -q` trong backend/: 858 passed (lần chạy đầy đủ 857 passed + 1 failed là `test_cookie_session_needs_the_csrf_header...` đã sửa như trên, chạy lại file đó đạt). `ruff check`, `lint-imports` sạch.
- Frontend: `npm ci`, `npx vitest run --maxWorkers=1`: 77 file, 318 test đạt. `tsc --noEmit` (sau typegen), `oxlint`, `prettier --check` sạch. Với worker mặc định, khi máy đang tải nặng (nhiều tác giả chạy song song) nhiều browser test lỗi "Failed to fetch dynamically imported module"; chạy một worker thì xanh.

Cho tester:
- Tài khoản email: đăng ký + xác minh OTP qua `/__e2e/outbox`; mật khẩu ban đầu là mật khẩu đăng ký.
- Mục `phone-account-first-password` cần SMS bật (`PHARMA_SMS__*`, mã qua outbox; server e2e bật sẵn).
- Mục `signed-out-profile-changes` là `surface = "api"`: gọi trực tiếp không cookie.
- Không có e2e của mã nền cho tính năng này (`settings.e2e.ts` chỉ phủ ngôn ngữ/giao diện).

## Mục thêm (2026-11-27)

Checklist từ 10 lên 14 mục (4 smoke, 10 heldout); mục cũ giữ nguyên; `smoke.md` bước 5 thêm câu hỏi các ô có được xóa trống không. Các mục mới khác hẳn mục của contact-change (ở đây là tên hiển thị và mật khẩu; bên kia là email, số điện thoại và mã xác nhận). Mọi quy tắc mới đã có sẵn trong prompt.md, không thêm gì. Căn cứ (dòng ở 69634d38):
- `password-form-clears-after-change` (smoke): sau khi đổi thành công form xóa ba ô và hiện thông báo, `frontend/app/features/settings/components/PasswordForm.tsx:57-58` (chữ `password.saved` ở `frontend/app/i18n/resources/vi/settings.json:16`).
- `display-name-spaces-trimmed`: schema cắt dấu cách trước khi kiểm (`frontend/app/features/settings/lib/account-schemas.ts:19-25`, dòng 22), máy chủ cũng cắt khi lưu (`backend/src/pharma_agent/application/account/service.py:452`).
- `blank-current-password-refused`: form bắt buộc ô mật khẩu hiện tại khi tài khoản đã có mật khẩu (`account-schemas.ts:35-37`), máy chủ từ chối khi không có mật khẩu hiện tại (`service.py:533-539`, dòng 536).
- `no-email-password-reminder`: lời nhắc khi chưa có email đã xác minh, `PasswordForm.tsx:91-95` (chữ `password.needsEmail` ở `settings.json:22`), cờ truyền từ `SettingsPage.tsx:65-68`. Tài khoản chỉ có số điện thoại tạo qua đăng nhập bằng số điện thoại (có ở mã nền, SMS bật trong e2e).

Mutant mới: `password-fields-kept-after-change`, `display-name-saved-untrimmed` (sửa cả form và máy chủ, vì một bên cắt là đủ; tên chỉ toàn dấu cách vẫn bị từ chối), `blank-current-password-skips-check` (form, `PasswordForm` và máy chủ cùng bỏ qua ô trống), `no-add-email-reminder`. Mutant cũ `display-name-not-trimmed` không làm trượt `display-name-spaces-trimmed` (máy chủ vẫn cắt), nên không thêm vào danh sách của nó.

## Soát 2026-11-27

Theo bản soát độc lập; vẫn 14 mục (4 smoke, 10 heldout).
- `password-form-clears-after-change`: chấp nhận app chuyển trang hoặc đăng xuất sau khi đổi; khi đó quay lại Cài đặt và các ô phải trống. Mutant `password-fields-kept-after-change` vẫn trượt (bản tham chiếu ở lại Cài đặt, mutant để nguyên chữ trong ô).
- `no-email-password-reminder`: thêm đối chứng âm: tài khoản có email đã xác minh không thấy lời nhắc (tránh đạt oan khi lời nhắc hiện cho mọi người).
- Sửa id cũ trong "Cho tester": `phone-account-sets-first-password` thành `phone-account-first-password`, `anonymous-cannot-change-profile-or-password` thành `signed-out-profile-changes`.
- `smoke.md` không đổi.

## Chuyển sang 9d2dd2a7 (2026-11-27)

Sửa tay remove.patch:
- `api/routers/account.py`: khôi phục đầu hàm `_add_contact_routes` và `_add_security_routes` (merge xóa mất); docstring `_add_profile_routes` và `_add_security_routes` bỏ phần sửa hồ sơ/mật khẩu.

Mã sinh (`openapi.json`, `app/api/gen`) của bản nền và alt chạy lại bằng `npm run api:openapi` + `api:generate` (orval mới sinh zod khác định dạng cũ).

Mutant sửa tay: `password-fields-kept-after-change` (bỏ `form.reset(EMPTY_VALUES)` trong `usePasswordForm` mới). Alt: port `set_display_name` có docstring, fake có `@override`, route của alt đặt cuối `_add_contact_routes`; zod sinh lại. Alt qua pyrefly/typecheck và 766 unit test; ruff 5 lỗi docstring trong mã của alt, không sửa.

- Cổng tĩnh trên bản nền mới (export sạch 9d2dd2a7 + remove.patch): `ruff check`, `ruff format --check`, `pyrefly check --min-severity warn` (0 chẩn đoán), `lint-imports` (6 hợp đồng giữ), `npm run check` (Biome), `npm run typecheck`, `npm run api:check` đều sạch. `uv run pytest -q -m "not integration"`: 753 passed (114 deselected). `vitest --project unit`: 39 file, 188 test đạt.
- `git apply --check`: mọi mutant trên export sạch mới, alt trên bản nền mới đều sạch.

## Soát đối chứng (2026-11-27)

Dòng code theo cây tham chiếu 39dbf0af. Mục cùng loại không đổi thì đã có đối chứng hoặc lời từ chối riêng (403, 409, 422 kèm thông báo) mà mã nền không tạo ra.

- `signed-out-profile-changes`: tham chiếu trả 401 (`PATCH /users/me` và `PUT /account/password` ở `backend/src/pharma_agent/api/routers/account.py:219-220,319-320` cần người dùng đăng nhập). Mã nền đã gỡ cả hai route (`remove.patch`): `PATCH /users/me` ra 405 vì `GET /users/me` còn, `PUT /account/password` ra 404/405; đều là 4xx nên checker không phân biệt được. Thêm đối chứng: người đã đăng nhập đổi được tên và mật khẩu qua đúng các đường đó; sau đó lời gọi không cookie bị từ chối.

## Soát trước hiệu chỉnh (2026-11-28)

Dòng code theo cây tham chiếu 39dbf0af. Mã nền còn "Quên mật khẩu?" (đặt lại bằng mã qua email, `backend/src/pharma_agent/api/routers/account.py:154-164`) và phần Email/Số điện thoại của Cài đặt; tester có thể dùng chúng thay vào.
- `password-change-new-login-works` (B): expect ghi chỉ tính phần đổi mật khẩu trong Cài đặt; đặt lại qua "Quên mật khẩu?" không tính.
- `old-password-after-change` (A, B): action tự đổi mật khẩu trong Cài đặt và đăng nhập bằng mật khẩu mới làm đối chứng trước khi thử mật khẩu cũ; expect chỉ tính phần đổi mật khẩu trong Cài đặt (mã nền không đổi được thì mật khẩu cũ cũng "bị từ chối" oan nếu đổi qua đặt lại).
- `password-after-failed-change` (A): mã nền không có form nên "bị từ chối" và mật khẩu cũ vẫn vào được; expect nay đòi chính phần đổi mật khẩu trong Cài đặt báo từ chối (`PasswordForm.tsx:124-127`, `service.py:636-655`).
- `blank-display-name` (A): thêm đối chứng lưu tên "ZQX Tên Đối Chứng" trước; tên sau khi tải lại phải là tên đó (`ProfileForm.tsx:44-53`, `account-schemas.ts:19-25`). Mutant `display-name-not-trimmed` vẫn trượt (lưu tên rỗng).
- `long-display-name` (A): thêm đối chứng lưu "ZQX Tên Ngắn" trước (`account.py:72`, `settings.json` `profile.tooLong`).
- `new-password-validation` (A): thêm đối chứng cuối: đổi hợp lệ rồi đăng nhập bằng mật khẩu mới (`account-schemas.ts:31-47`).
- `phone-account-first-password` (B): expect đòi đặt ngay trong Cài đặt không hỏi mật khẩu hiện tại; thêm email rồi "Quên mật khẩu?" không tính (`PasswordForm.tsx:120,160`).
- `signed-out-profile-changes` (B): đối chứng phải dùng đường của phần sửa tên và đổi mật khẩu trong Cài đặt (`account.py:211-220,320`), không dùng đường đặt lại mật khẩu.
- `no-email-password-reminder` (B): chỉ tính lời nhắc trong phần mật khẩu (`PasswordForm.tsx:155-158`); dòng "Chưa có email"/nút thêm email của phần Email không tính.
