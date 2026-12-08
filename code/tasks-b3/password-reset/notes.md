# Ghi chú: password-reset

Đã gỡ (khoảng 337 dòng mã, chưa tính test và mã sinh):
- Backend: `AccountService.request_password_reset` và `reset_password`; 2 route `/auth/password/forgot`, `/auth/password/reset` và `PasswordResetBody`; `OtpPurpose.RESET_PASSWORD` (enum, bảng kênh gửi, tiêu đề email). Dòng nhắc quên mật khẩu trong `backend/README.md`; vài câu docstring/văn bản nhắc "đặt lại mật khẩu" (docstring `verify_email`, `passwords.py`, email báo đổi địa chỉ nay nói "đổi mật khẩu").
- Frontend: `ForgotPasswordForm.tsx` (+ test), route `forgot-password` và dòng trong `routes.ts`, liên kết "Quên mật khẩu?" trong `login.tsx`, nhóm i18n `forgot` và `login.forgotLink` (vi, en), câu trong `errors.json` `REGISTER_USER_ALREADY_EXISTS` (bỏ nhắc "Quên mật khẩu"), chữ "mã đặt lại mật khẩu" trong chính sách quyền riêng tư (`legal/lib/content.ts`).
- Test: 3 test `test_reset_password_*` và chỉnh 2 test giới hạn tần suất (đổi sang `request_email_verification` / `request_email_change`) trong `test_account_service.py`; `test_forgot_password_answers_the_same_and_reset_works`; hai tên route trong `test_openapi.py`; digest test trong `test_codes.py` dùng `CHANGE_EMAIL`; e2e `forgot password resets with an emailed code`; đoạn quên mật khẩu trong `tests/demo/chapters/auth.ts`.
- Client sinh: chạy lại `npm run api:openapi` và `api:generate` (xóa `passwordResetBody.ts`, hook `useAuthPasswordForgot/Reset`).

Giữ nguyên (cố ý, phần dùng chung): hạ tầng OTP, `SessionStore.delete_all` (dùng bởi đổi mật khẩu/khóa tài khoản), `mark_email_verified`, `set_password`, `_check_password`.

Migration: không (cột `purpose` của `one_time_codes` là chuỗi tự do, không có enum/CHECK trong DB).

Hành vi thay thế: không cần. Sau khi gỡ, `verify_email` vẫn đòi mật khẩu (docstring chỉ bỏ nhắc "password reset").

Grep sau khi gỡ (`password/forgot`, `password/reset`, `PasswordForgot`, `PasswordReset`, `RESET_PASSWORD`, `request_password_reset`, `reset_password`, `forgot`) chỉ còn `reset_password_token_secret` trong `infrastructure/auth/users.py` (thuộc tính bắt buộc của fastapi-users `BaseUserManager`, không phải tính năng) và chữ "forgotten" trong `pharma-lab`.

Cho tester:
- Cần tài khoản thường đã xác minh email (OTP qua `GET /api/v1/__e2e/outbox/code?to=<email>`). Mã đăng ký và mã quên mật khẩu đều nằm trong outbox; chỉ đọc mã quên mật khẩu SAU khi đã xin (outbox trả mã mới nhất).
- Mã gửi lại bị cooldown theo email/IP; test giới hạn tần suất cần bấm xin nhiều lần liên tiếp.
- Mục "locked-account-cannot-reset" (api): cần superadmin (CLI `pharma-agent superadmin grant <email>`) khóa B trong trang quản trị sau khi B đã xin mã; hoặc tester đặt `is_active=false` trong DB.
- Mục "unverified-account-reset-signs-in": đăng ký C nhưng không xác minh; đăng nhập mật khẩu của C bị chặn trước khi đặt lại.
- Không có mục cho hạn 10 phút và số lần sai của mã (hằng số, không quan sát ổn định).

Kiểm tra (bản export sạch + patch):
- `git apply --check remove.patch` sạch.
- Backend: `uv sync --frozen --all-packages --all-groups`, `uv run pytest -m "" -q` trong backend/: 855 passed.
- Frontend: `npm ci`, `npx vitest run` (chạy riêng): 78 file/333 test đạt ở lần chạy đầy đủ cuối; file còn lại (`RegisterForm.browser.test.tsx`, câu mong đợi của khóa `REGISTER_USER_ALREADY_EXISTS` đổi chữ) đã sửa và chạy lại riêng thư mục `features/auth` (10 file, 36 test đạt), tổng 79 file/334 test. Lần chạy đầu khi máy đang tải nặng có 25 file lỗi do Vite tối ưu lại deps, chạy lại thì xanh.

## Mục thêm (2026-11-27)

Checklist từ 10 lên 13 mục (3 smoke, 10 heldout); mục cũ giữ nguyên. Căn cứ (dòng ở 69634d38):
- `used-reset-code-again`: `reset_password` tiêu mã qua `_consume` (`backend/src/pharma_agent/application/account/service.py:351`), `_consume` đánh dấu mã đã dùng ở `service.py:276`; mã đã dùng không còn được `find_active` trả về.
- `too-many-wrong-reset-codes`: `_consume` giành một lượt đoán trước khi so mã (`service.py:270-273`), tối đa `MAX_ATTEMPTS = 5` (`backend/src/pharma_agent/domain/account/codes.py:12`), `find_active` bỏ mã đã hết lượt (`infrastructure/persistence/postgres/one_time_codes.py:66`). Mục nhập sai 6 lần (xem Soát 2026-11-27) và chỉ kiểm hành vi "sai quá nhiều thì mã đúng cũng hết dùng được", không kiểm con số. Ghi chú cũ nói không có mục cho số lần sai; mục này kiểm được ổn định vì không phụ thuộc thời gian.
- `new-password-entries-must-match`: form so hai ô mật khẩu mới, `frontend/app/features/auth/components/ForgotPasswordForm.tsx:52-55` (thông báo `forgot.mismatch` ở `frontend/app/i18n/resources/vi/auth.json:46`). Prompt thêm dòng "Hai lần nhập mật khẩu mới phải khớp nhau; không khớp thì báo lỗi và chưa đổi gì."

Cho tester: `too-many-wrong-reset-codes` phải chờ thời gian gửi lại của mã nền (khoảng một phút) trước khi xin mã mới cho cùng email; action bảo chờ đúng thời gian app báo. Không mục mới nào nhập sai mật khẩu đăng nhập quá một lần, nên không đụng khóa đăng nhập theo IP khi ba phiên tester chạy song song.

Mutant: thêm `reset-ignores-attempt-cap`, `reset-confirm-not-compared`; `reset-skips-code-check` thêm `used-reset-code-again` (mã không bị tiêu nên dùng lại được).

## Soát 2026-11-27

Theo bản soát độc lập; vẫn 13 mục (4 smoke, 9 heldout).
- `too-many-wrong-reset-codes`: 6 mã sai thay cho 10 (vẫn vượt `MAX_ATTEMPTS = 5`, `backend/src/pharma_agent/domain/account/codes.py:12`; ít lần sai hơn để không đụng giới hạn đăng nhập sai theo máy); thay "chờ khoảng 70 giây" bằng "chờ đúng thời gian app báo". Mô tả mutant `reset-ignores-attempt-cap` sửa theo (sáu lần sai).
- `old-password-after-reset` chuyển sang smoke (luồng chính); `smoke.md` thêm bước 5 thử mật khẩu cũ.

## Chuyển sang 9d2dd2a7 (2026-11-27)

`clean_sha` đổi từ 69634d38 sang 9d2dd2a7. Sửa tay `remove.patch`:
- `domain/account/models.py`: `OtpPurpose` theo bản mới (docstring, giá trị `auto()`), chỉ bỏ `RESET_PASSWORD` (bản `-X ours` để lại chuỗi cũ, thiếu docstring D101).
- `tests/demo/chapters/auth.ts`, `tests/e2e/account.e2e.ts`: giữ hằng `PHONE_SUFFIX_DIGITS` mới (bản `-X ours` xoá cùng đoạn quên mật khẩu, typecheck lỗi).
- `tests/application/test_account_service.py`: bỏ import không dùng (`replace`, `AccountDisabled`, `PasswordInvalid`); `routes/auth/login.tsx`: định dạng Biome.
- `routes/auth/login.browser.test.tsx` (test mới của bản chuẩn hoá): bỏ kiểm tra link "Quên mật khẩu?".
- Mutant (5) áp thẳng. Alt: lấy lại từ alt gốc; `OtpPurpose.RESET_PASSWORD = auto()` (cùng giá trị `reset_password`).

Kiểm tra trên mã nền mới (export 9d2dd2a7 + `remove.patch`): `ruff check`, `ruff format --check`, `pyrefly check --min-severity warn`, `lint-imports`, `npm run check` (Biome), `npm run typecheck`, `npm run api:check` đều sạch; `pytest -m "not integration"` 751 passed; `vitest run` 98 file đạt sau khi sửa test login (452 test).

## Soát trước hiệu chỉnh (2026-11-28)

Dòng code theo 39dbf0af. Mọi expect đã sửa ghi rõ chỉ tính chức năng quên mật khẩu (đổi mật khẩu trong trang cá nhân là tính năng khác của mã nền, cũng đăng xuất các phiên và làm mật khẩu cũ hết dùng).
- `reset-with-emailed-code` (B): expect nêu chỉ tính quên mật khẩu từ trang đăng nhập; đổi mật khẩu trong trang cá nhân không tính.
- `new-password-signs-in` (B): mật khẩu mới phải là mật khẩu đặt qua quên mật khẩu; không đặt lại được thì trượt.
- `wrong-code-rejected` (A): thêm đối chứng: nhập đúng mã sau mã sai thì đặt lại được (mã sai chỉ tốn một lượt, `application/account/service.py:386` qua `_consume`).
- `old-password-after-reset` (A, B): thêm đối chứng: việc đặt lại bằng quên mật khẩu phải thành công trước; mã nền không đặt lại được thì mật khẩu cũ vẫn vào và mục không tự đạt bằng đổi mật khẩu trong trang cá nhân.
- `other-devices-after-reset` (A, B): đối chứng hai trình duyệt đang vào được và việc đặt lại (chưa đăng nhập, bằng quên mật khẩu) thành công; đổi mật khẩu trong trang cá nhân cũng đăng xuất các phiên nên không tính.
- `unregistered-email-request` (A, D): đối chứng A nhận được mã; hai trang lỗi giống nhau không tính; cho phép màn hình nhắc lại chính email vừa nhập, vì tham chiếu hiện "Nếu {{email}} có tài khoản, ..." (`frontend/app/i18n/resources/vi/auth.json:41`).
- `repeated-code-requests` (A, B): đối chứng lần đầu gửi được; chặn gửi lại mã đăng ký/xác minh email không tính; nút gửi lại bị khóa kèm thời gian chờ ("Gửi lại sau {{seconds}} giây", `frontend/app/components/resend-code-button.tsx`, `vi/common.json:36`) hay "Bạn thao tác quá nhanh. Vui lòng thử lại sau." (`vi/errors.json:25`) đều tính là báo phải chờ.
- `locked-account-reset` (A): thêm đối chứng: tài khoản E không bị khóa đặt lại được qua đúng đường đó trước (`service.py:390-391` từ chối tài khoản bị khóa).
- `unverified-account-reset` (A, B): đối chứng: trước khi đặt lại, C bị chặn đăng nhập vì chưa xác minh; cấm dùng bước xác minh email (cách đó cũng cho C đăng nhập mà không cần tính năng).
- Không đổi: `invalid-new-password-retry` (mật khẩu ngắn bị chặn ngay trên form, `ForgotPasswordForm.tsx` `passwordSchema`, mã chưa bị tiêu; mã nền không có bước nhập mã nên trượt), `used-reset-code-again`, `too-many-wrong-reset-codes`, `new-password-entries-must-match` (đã có đối chứng; "Hai mật khẩu không khớp." ở `vi/auth.json:46`). Giới hạn gửi mã theo IP (20/giờ, `service.py:153`) được harness nâng lên 1000 (`E2E_CODE_SENDS_PER_IP_PER_HOUR`), nên không phụ thuộc may rủi. Mutant không cần đổi.
