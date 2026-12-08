# Ghi chú: contact-change

Đã gỡ (khoảng 390 dòng mã, chưa tính test và mã sinh):
- Backend: 4 route `POST /account/email`, `/account/email/confirm`, `/account/phone`, `/account/phone/confirm` (`api/routers/account.py`); `request_/confirm_email_change`, `request_/confirm_phone_change` trong `AccountService`; `email_changed_notice` và các mẫu thư/SMS của hai mục đích mã; `OtpPurpose.CHANGE_EMAIL/CHANGE_PHONE` (cùng `CHANNEL_BY_PURPOSE`); lỗi `EmailAlreadyUsed`, `PhoneAlreadyUsed` (+ ánh xạ 409 trong `api/errors.py`); `set_email`/`set_phone` ở port, repository Postgres và fake (chỉ chức năng này dùng).
- Frontend: `ContactChangeFlow.tsx` (+ test); i18n `settings.json.account` (`sendCode`, `confirm`, và `add/change/newLabel/sentTo/saved` của email/phone), `errors.json` (`EMAIL_ALREADY_USED`, `PHONE_ALREADY_USED`).
- Test: `test_change_email_*`, `test_change_phone_*`, `test_a_code_for_someone_else_*`, `test_probing_taken_addresses_*`, `test_*_taken_meanwhile_*` trong `test_account_settings_service.py`; đoạn đổi email trong `test_account_api_postgres.py` (test đổi tên thành `test_settings_change_password_and_profile`); test `set_phone`/`set_email` trong `test_account_postgres.py`; `test_notice_escapes_the_address`; bốn tên route trong `test_openapi.py`.
- Client sinh: chạy lại `npm run api:openapi` + `api:generate`.
- `backend/README.md`: bỏ nhắc đổi email/SĐT trong mục OTP.

Migration: không (OTP dùng cột chuỗi, không có ràng buộc theo mục đích; không có bảng/cột riêng).

Thay bằng hành vi trung tính: `AccountSection.tsx` không còn nút đổi; hiện email (và SĐT nếu tài khoản có) chỉ đọc, kèm nhãn đã/chưa xác minh (thành phần nhỏ `ContactValue`). Phần SĐT trước đây hiện khi SMS bật; nay chỉ hiện khi tài khoản đã có số. `_require_sms`, `get_by_phone`, hạ tầng OTP, giới hạn gửi mã giữ nguyên vì đăng nhập SĐT, đặt lại mật khẩu, xác minh email còn dùng.

Grep sau khi gỡ (`ContactChange`, `account:email`, `account:phone`, `account/email`, `account/phone`, `EMAIL_ALREADY_USED`, `PHONE_ALREADY_USED`, `CHANGE_EMAIL`, `CHANGE_PHONE`, `email_changed`, `set_email`, `set_phone`, `useAccountEmail`, `useAccountPhone`) ra rỗng. Còn cố ý: `UPDATE_USER_EMAIL_ALREADY_EXISTS` trong `errors.json` (mã chung của fastapi-users, không thuộc tính năng); `EmailCodeBody` (dùng bởi xác minh email và đặt lại mật khẩu). `docs/` đã bị xóa theo quy tắc export.

Kiểm tra (trong bản export sạch + patch):
- `git apply --check remove.patch` sạch; áp xong, diff trùng bản làm việc.
- Backend: `uv sync --frozen --all-packages --all-groups`, `uv run pytest -m "" -q` trong backend/: 849 passed (một lần chạy 848 passed và 1 fail do chưa sửa `test_openapi.py`; chạy lại file đó: 7 passed). `ruff check` và `ruff format --check` sạch.
- Frontend: `npm ci`, `npx vitest run --maxWorkers=2`: máy tải cao (load average 20-30) nên mỗi lần chạy toàn bộ có 3-9 file browser test lỗi "Failed to import / iframe did not become ready" (chập chờn, mỗi lần một nhóm file khác nhau, không có test nào thất bại); chạy lại riêng các file đó với `--maxWorkers=1` thì đều đạt. Tổng 334 test đạt (322 trong lần chạy đầy đủ cuối + 12 trong 3 file chạy lại). `tsc --noEmit` chỉ báo lỗi `+types` do chưa chạy typegen của react-router.

Cho tester:
- Mã OTP lấy qua `GET /api/v1/__e2e/outbox/code?to=<email hoặc số E.164>`. Số điện thoại phải là số di động Việt Nam (SMS chỉ cho VN); SMS bật sẵn với cấu hình mặc định (`log`) nên mọi mục kiểm được trên một server cố định, không cần tắt SMS.
- Số có thể hiển thị ở dạng chuẩn hóa (+84...), nên mục SĐT dùng `allowed` thay vì so chuỗi.
- Quy tắc "thư thông báo tới email cũ" có mục `old-email-gets-change-notice` (tester đọc toàn bộ thư qua `/__e2e/outbox/messages`, xem "Mục thêm"). Quy tắc "một địa chỉ chỉ thuộc một tài khoản" cần hai tài khoản, tester tự đăng ký.
- Mục `code-used-by-another-account` là `surface = "api"`: tester gọi thẳng đường xác nhận bằng cookie của tài khoản B (cần CSRF) với mã gửi tới địa chỉ của A.
- Đổi sang email chưa ai dùng nên dùng địa chỉ mới duy nhất cho mỗi lần thử (giới hạn gửi mã áp theo địa chỉ và IP).

## Mục thêm (2026-11-27)

Checklist từ 9 lên 14 mục (3 smoke, 11 heldout); mục cũ giữ nguyên; `smoke.md` không đổi (mục mới đều heldout). Các mục mới khác hẳn mục của profile-and-password (ở đây là địa chỉ liên hệ, mã xác nhận, thư báo; bên kia là tên hiển thị và mật khẩu). Căn cứ (dòng ở 69634d38):
- `old-email-gets-change-notice`: sau khi đổi, gửi thư báo tới email cũ có địa chỉ mới, `backend/src/pharma_agent/application/account/service.py:485-495`; nội dung thư ở `backend/src/pharma_agent/application/account/messages.py:57-67,83-86`. Ghi chú cũ nói outbox chỉ trả mã; nay tester đọc được toàn bộ thư qua `GET /api/v1/__e2e/outbox/messages?to=`, nên quy tắc này kiểm được.
- `code-sent-only-to-new-address`: mã chỉ gửi tới địa chỉ mới, `service.py:467` (`_deliver_code(... address ...)`).
- `current-email-entered-again`: `service.py:465-466` ("this is already your email"), thông báo hiện ở form qua `frontend/app/features/settings/components/ContactChangeFlow.tsx:78-90`.
- `foreign-phone-number-refused`: `request_phone_change` chuẩn hóa số và kiểm vùng SMS được phép, `service.py:503` gọi `_phone` (`service.py:280-287`, từ chối ở dòng 286). Ví dụ số Mỹ hợp lệ (+1 650 253 0000) để form phía trình duyệt không chặn trước, quy tắc phải nằm ở máy chủ. Prompt thêm "(hiện chỉ Việt Nam); số sai hay số nước ngoài thì báo lỗi và không gửi mã".
- `retry-after-wrong-change-code`: mã sai không tiêu mã, chỉ tính một lượt đoán (`service.py:263-278`, tối đa 5 lượt ở `domain/account/codes.py:12`); `confirm_email_change` dùng `_consume` ở `service.py:477`; bước nhập mã của `ContactChangeFlow.tsx:92-107` giữ nguyên bước khi xác nhận lỗi.

Mutant mới: `no-notice-to-old-email`, `code-also-sent-to-old-email`, `current-email-accepted`, `phone-change-any-country`, `wrong-code-burns-change-code`.

## Soát 2026-11-27

Theo bản soát độc lập; vẫn 14 mục (4 smoke, 10 heldout).
- `prompt.md` thêm: nhập sai mã thì mã đã gửi vẫn dùng được, gõ lại đúng mã là đổi được (căn cứ cho `retry-after-wrong-change-code`).
- `code-sent-only-to-new-address`: thành `text_absent` (mã gửi tới a2 không có trong thư nào của a1), đối chứng trong cùng mục là thư mã tới a2.
- `current-email-entered-again` và `foreign-phone-number-refused`: bỏ bước "hủy": ở bước nhập mã của bản tham chiếu không có nút hủy (`ContactChangeFlow.tsx` chỉ có nút hủy ở bước nhập địa chỉ), nên thay bằng tải lại trang Cài đặt.
- `sign-in-with-new-email` chuyển sang smoke (luồng chính); `smoke.md` bước 4 thêm đăng xuất rồi đăng nhập bằng a2.
- Sửa ghi chú cũ trong "Cho tester": id `other-account-cannot-use-code` thành `code-used-by-another-account`; câu "thư thông báo tới email cũ không có mục" mâu thuẫn với `old-email-gets-change-notice`, đã sửa.

## Chuyển sang 9d2dd2a7 (2026-11-27)

`clean_sha` đổi sang 9d2dd2a741da1019c5ee953a4fd9a49e6fd887a3 (bản chuẩn hoá: ruff/pyrefly strict, Biome, docstring/JSDoc, tách router). Làm tay trong `/var/tmp/b3/rebase-r2/contact-change` (helper `~/b3-work/scripts/rebase_manual_r2.py`): remove.patch dựng lại bằng cherry-pick phần gỡ cũ lên clean mới (không dùng `-X ours`), xung đột giải tay.
- remove.patch: router `account.py` mới tách route đổi email/số điện thoại thành `_add_contact_routes`; xoá cả hàm và lời gọi trong `build_account_router`. `AccountService.request/confirm_email_change`, `request/confirm_phone_change`, `email_changed_notice`, `set_email`/`set_phone` (Postgres, fake; fake giữ `@override` của `set_password`), `OtpPurpose.CHANGE_EMAIL/CHANGE_PHONE` (nay dùng `auto()`) xoá như cũ. `AccountSection.tsx`: `ContactValue` (chỉ đọc) đặt trước JSDoc mới của `AccountSection`. Mã sinh (`zod.ts`, `openapi.json`, `emailCodeBody.ts`) giải tay; `api:check` và `api:openapi` xác nhận khớp.
- 8 mutant áp sạch (cherry-pick không xung đột).
- Alt `alt-claude-sonnet-5-5`: `ports.py` thêm `change_email/change_phone` cạnh docstring mới; route của alt đặt cuối `_add_profile_routes`; `OtpPurpose` thêm hai giá trị bằng `auto()` (cùng chuỗi `change_email`/`change_phone`); fake thêm `@override`. `zod.ts` của alt sinh lại bằng `api:generate` từ `openapi.json` của alt. Alt vẫn trượt pyrefly strict ở test riêng của nó (`tests/application/test_contact_change.py`: tham số không chú thích kiểu), không sửa vì là mã gốc của alt, không ảnh hưởng hành vi.
- Kiểm (export sạch 9d2dd2a7 + remove.patch): ruff check, ruff format --check, pyrefly `--min-severity warn` (0), lint-imports (6 contract), `npm run check` (Biome), `npm run typecheck`, `npm run api:check` đạt; `api:openapi` ra đúng `openapi.json` trong patch; `pytest -m "not integration"`: 744 passed, 114 deselected. Mutant `git apply --check` sạch trên clean, alt sạch trên base; mutant qua pyrefly và tsc sau khi áp.
- `current-email-entered-again` (2026-11-28): bản tham chiếu từ chối bằng thông báo chung "Dữ liệu gửi lên không hợp lệ." (InvalidInput, account/service.py:546), không nói "đã là email của bạn"; expect nới thành bị từ chối với thông báo bất kỳ, không gửi mã.
