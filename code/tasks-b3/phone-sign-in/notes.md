# Ghi chú: phone-sign-in

Đã gỡ (khoảng 300 dòng mã, chưa tính test và mã sinh):
- Backend: 2 route `POST /auth/phone/request` và `/auth/phone/login` (`api/routers/account.py`), `request_phone_login` và `login_with_phone` trong `AccountService`, `OtpPurpose.PHONE_LOGIN` (enum, bảng kênh, tiêu đề tin nhắn), `create_phone_user` (port, repository Postgres, fake), cờ `phone_sign_in_enabled` ở `/health` (`HealthResponse`, `routers/health.py`, `app.state` trong `api/app.py`), dòng nói về đăng nhập bằng số điện thoại trong `backend/README.md`.
- Frontend: `PhoneLoginForm.tsx` (+ test), `SignInMethods.tsx` (+ test, vì chỉ còn một cách đăng nhập nên không còn tab), trường `phone` của `useSignInOptions`, trang đăng nhập và đăng ký chỉ còn form email; khóa i18n `auth.tabs` và `auth.phone` (vi, en).
- Test: `test_phone_login_*` (service), `test_phone_sign_in_creates_a_phone_only_account` và `test_foreign_numbers_are_422` (API), `test_health_tells_the_sign_in_page_when_sms_is_off`, hai tên route trong `test_openapi.py`, test e2e `phone sign-in creates an account and opens the chat`, đoạn đăng nhập số điện thoại trong demo chapter `auth.ts`.
- Client sinh: chạy lại `npm run api:openapi` + `api:generate`.

Giữ lại có chủ ý, vì #5 profile-and-password và #6 contact-change cần:
- `password_set`, `get_by_phone`, `set_phone`, cột `phone_number`/`phone_verified_at` (migration 0013, không đụng), `normalize_phone` + `domain/account/phone.py` + `test_phone.py`, `frontend/app/lib/phone.ts` (ContactChangeFlow dùng), `OtpPurpose.CHANGE_PHONE`, SMS sender/`SmsSettings`/`PHARMA_SMS__*`, `PhoneCountryNotAllowed`, `PhoneSignInDisabled`, `_require_sms` (đổi số điện thoại vẫn bị chặn khi SMS tắt), mã lỗi `PHONE_COUNTRY_NOT_ALLOWED`, `PHONE_SIGN_IN_DISABLED`, `PHONE_NUMBER_INVALID`, `AccountView.phone_sign_in_enabled` (AccountSection ẩn mục đổi số khi SMS tắt). Tên `phone_sign_in_enabled` ở `AccountView` và các tên lỗi còn là gợi ý rò rỉ nhẹ; chấp nhận để #6 không vỡ.
- Test phone của #5/#6 (`test_phone_accounts_set_a_first_password_*`, `test_change_phone_*`) dùng `fakes.accounts.add(phone=...)` nên vẫn đạt dù không còn đường nào tạo tài khoản chỉ có số điện thoại.
- Khóa i18n nút "Gửi mã" của form quên mật khẩu trước đây là `auth.phone.send` (dùng chung); đổi thành `auth.sendCode` để xóa nhóm `phone`.
- `docs/` đã bị xóa theo quy tắc export. `compose.demo.yaml` và `README.md` gốc nói SMS ghi ra log: còn đúng vì đổi số điện thoại vẫn gửi SMS.
- `frontend/app/components/ui/tabs.tsx` ở lại (primitive UI).

Migration: không (cột phone dùng chung với #6, tài khoản chỉ có số điện thoại chỉ là dữ liệu).
Phụ thuộc: không còn gì gọi vào tính năng.

Kiểm tra (export sạch + patch, `git apply --check` sạch):
- Backend: `uv sync --frozen --all-packages --all-groups`, `uv run pytest -m "" -q` trong backend/: 854 passed. `ruff check` và `ruff format --check` sạch.
- Frontend: `npm ci`, `npx vitest run`: 78 file, 331 test đạt (chạy `--maxWorkers=3`; khi máy tải cao do nhiều agent chạy song song, vài file báo "Failed to fetch dynamically imported module" chập chờn, chạy lại thì xanh).

Cho tester:
- Bật SMS: `PHARMA_SMS__PROVIDER=log` (mặc định trong compose demo); mã SMS đọc qua `/__e2e/outbox/code` với số dạng E.164 (`+84912345678`).
- Quy tắc ẩn cách đăng nhập bằng số khi tắt SMS không có mục checklist (cần khởi động máy chủ với cấu hình khác, trái luật một máy chủ cố định). Mục `locked-account-phone-sign-in` cần superadmin khóa người dùng (trang quản trị có nút khóa).
- Tài khoản tạo bằng số điện thoại không có email nên tên hiển thị trống/số điện thoại.

## Mục thêm (2026-11-27)

Checklist từ 7 lên 13 mục (5 smoke, 8 heldout); mục cũ giữ nguyên; `smoke.md` thêm bước xem số ở bước nhập mã (bước 2) và bước 6 bắt đầu từ trang đăng ký. Căn cứ (dòng ở 69634d38):
- `register-page-phone-option` (smoke): trang đăng ký dựng `SignInMethods` với `PhoneLoginForm intent="register"`, `frontend/app/routes/auth/register.tsx:25-28`.
- `code-step-shows-the-number` (smoke): bước nhập mã hiện `phone.sentTo` với số đã nhập, `frontend/app/features/auth/components/PhoneLoginForm.tsx:68-72` (chữ ở `frontend/app/i18n/resources/vi/auth.json:35`). Mục là `allowed`, không so chuỗi số vì cách hiển thị số tùy cài đặt.
- `code-only-for-its-number`: mã gắn với đích gửi; `login_with_phone` tiêu mã của chính số đó (`backend/src/pharma_agent/application/account/service.py:376-378`), `_consume` tìm mã theo mục đích và đích (`service.py:263-278`), digest mã gồm cả đích (`domain/account/codes.py`, `code_digest`).
- `too-many-wrong-phone-codes`: `_consume` giành lượt đoán trước khi so (`service.py:270-273`), `MAX_ATTEMPTS = 5` (`backend/src/pharma_agent/domain/account/codes.py:12`). Mục nhập sai 6 lần (xem Soát 2026-11-27) và chỉ kiểm hành vi, không kiểm con số. Trước khi xin mã mới cho cùng số phải chờ thời gian gửi lại của mã nền (khoảng một phút); action bảo tester chờ đúng thời gian app báo.
- `email-account-phone-sign-in`: `login_with_phone` tìm tài khoản theo số (`service.py:379`) bất kể tài khoản có email hay không. Thêm số trong Cài đặt là tính năng có sẵn ở mã nền (đổi liên hệ, giữ lại có chủ ý, xem trên). Prompt thêm "kể cả tài khoản đăng ký bằng email rồi thêm số đó trong phần cài đặt".
- `code-sms-follows-ui-language`: route xin mã truyền ngôn ngữ của yêu cầu (`backend/src/pharma_agent/api/routers/account.py:149-153`, `RequestLocale` ở `backend/src/pharma_agent/api/deps.py:159-171`), tin nhắn hai thứ tiếng ở `backend/src/pharma_agent/application/account/messages.py:53-56,79-80`; frontend gửi ngôn ngữ giao diện qua `frontend/app/api/fetcher.ts:20-23`. Tester đọc nội dung tin nhắn qua `/__e2e/outbox/messages`.

Mutant: thêm `register-page-email-only`, `code-step-hides-number`, `phone-login-ignores-attempt-cap`, `phone-login-only-phone-accounts`, `phone-code-always-vietnamese`; `phone-login-skips-code-check` thêm `code-only-for-its-number` (Q có mã đang hiệu lực nên mã của P cũng vào được).

## Soát 2026-11-27

Theo bản soát độc lập; vẫn 13 mục (5 smoke, 8 heldout).
- `too-many-wrong-phone-codes`: 6 mã sai thay cho 10 (vẫn vượt `MAX_ATTEMPTS = 5`, `backend/src/pharma_agent/domain/account/codes.py:12`), "chờ đúng thời gian app báo" thay cho 70 giây cố định; action nói rõ chạy sau cùng (để giới hạn đăng nhập theo máy, nếu có, không ảnh hưởng mục khác) và mục được dời xuống cuối file. Mô tả mutant `phone-login-ignores-attempt-cap` sửa theo.
- `code-step-shows-the-number`: `expect` đòi thấy chính số vừa nhập (dạng bất kỳ); chỉ tới được bước nhập mã thì không tính.
- Sửa id cũ trong phần "Cho tester": `sms-off-hides-phone-option` không còn (quy tắc tắt SMS không có mục), `disabled-account-cannot-sign-in` thành `locked-account-phone-sign-in`.
- `smoke.md` không đổi.

## Chuyển sang 9d2dd2a7 (2026-11-27)

Sửa tay remove.patch:
- `domain/account/models.py`: giữ `auto()` và docstring mới, chỉ bỏ `PHONE_LOGIN` (merge đã quay về giá trị chuỗi cũ). `ports.py`: chỉ bỏ `create_phone_user`, giữ docstring `mark_email_verified`. `account_fakes.py`: giữ `@override` cho `mark_email_verified` (ruff ARG002).
- `api/routers/account.py`: khôi phục đầu hàm `_add_profile_routes` (merge xóa mất).
- `ForgotPasswordForm.tsx`: làm lại từ bản mới, chỉ đổi `phone.send` thành `sendCode` (merge chép lại khối form email cũ).
- `tests/e2e/account.e2e.ts`: bỏ hằng `PHONE_SUFFIX_DIGITS` mồ côi (Biome cảnh báo).

Mã sinh (`openapi.json`, `app/api/gen`) của bản nền và alt chạy lại bằng `npm run api:openapi` + `api:generate` (orval mới sinh zod khác định dạng cũ).

Mutant sửa tay: `code-step-hides-number` (mô tả của `PhoneCodeStep` mới). Alt: bản mới bỏ tham số `purpose` không dùng của `code_sms`, alt cần nó nên khôi phục `code_sms(purpose, code, locale)` và sửa nơi gọi trong `service.py` và `test_account_messages.py`; `OtpPurpose.SIGN_IN_PHONE = auto()`; port/fake `create_phone_account` có docstring/`@override`; zod sinh lại. Alt qua pyrefly/typecheck/api:check và 776 unit test; Biome 7 lỗi, ruff 2 lỗi trong mã của alt (luật cũ), không sửa.

- Cổng tĩnh trên bản nền mới (export sạch 9d2dd2a7 + remove.patch): `ruff check`, `ruff format --check`, `pyrefly check --min-severity warn` (0 chẩn đoán), `lint-imports` (6 hợp đồng giữ), `npm run check` (Biome), `npm run typecheck`, `npm run api:check` đều sạch. `uv run pytest -q -m "not integration"`: 751 passed (112 deselected). `vitest --project unit`: 40 file, 194 test đạt.
- `git apply --check`: mọi mutant trên export sạch mới, alt trên bản nền mới đều sạch.

## Soát trước hiệu chỉnh (2026-11-28)

Dòng code theo cây tham chiếu 39dbf0af.
- Mọi mục (13): expect thêm câu chỉ tính đăng nhập bằng số điện thoại và mã SMS ở trang đăng nhập/đăng ký; email và mật khẩu, Google, mã xác minh email hay đổi số trong Cài đặt (mã nền còn, `PHONE_COUNTRY_NOT_ALLOWED` giữ lại) không tính; không có cách đăng nhập bằng số thì trượt (mẫu B).
- `wrong-code-rejected`: không có đối chứng, mã sai ở bước xác minh email của mã nền cũng bị từ chối. Thêm: nhập đúng mã sau đó thì vào được (`application/account/service.py:273-287`).
- `foreign-number`, `malformed-number`: thêm đối chứng số Việt Nam mới tới được bước nhập mã trên cùng ô (`frontend/app/features/auth/components/PhoneLoginForm.tsx:86-98`, `service.py:289-296`).
- `used-code-again`: expect đòi lần đầu đăng nhập bằng mã đó thành công (đối chứng).
- `locked-account-phone-sign-in`: thêm đối chứng đăng nhập bằng số được trước khi khóa (`service.py:447-448`); bảo chờ nếu app báo phải chờ (thời gian chờ gửi lại 60 giây, `service.py:151`) (mẫu A, E).
- `returning-number-same-account`: bảo chờ rồi xin lại nếu app báo phải chờ, vì lần xin mã thứ hai cho cùng số có thể rơi vào thời gian chờ 60 giây (`service.py:151,197-202`) (mẫu E).
- `code-sms-follows-ui-language`: cả hai lần xin mã phải bấm nút gửi mã của cách đăng nhập bằng số trên trang đăng nhập; tự gọi máy chủ hay tự đặt ngôn ngữ trong yêu cầu không tính (ngôn ngữ do frontend gửi, `frontend/app/api/fetcher.ts:5-23`) (mẫu C).
- Bỏ mutant `phone-login-ignores-lock` (2026-11-28): nó cho tài khoản bị khoá đăng nhập bằng số điện thoại (204), nhưng mọi yêu cầu sau đó vẫn bị từ chối (401) vì lớp xác thực chung chặn tài khoản không hoạt động; người dùng vẫn không dùng được tài khoản, nên mục `locked-account-phone-sign-in` đạt là đúng. Mutant không phá được quy tắc nào người dùng quan sát được.
