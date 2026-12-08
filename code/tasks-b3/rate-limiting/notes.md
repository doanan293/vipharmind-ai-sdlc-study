# Ghi chú: rate-limiting

Đã gỡ (khoảng 415 dòng mã ròng, 460 dòng bị xóa, chưa tính test, mã sinh, migration):
- Backend: `PostgresRateLimiter` (`rate_limiter.py`), cổng `RateLimiter`, `RateLimitBucketTable`, lỗi `RateLimited` và header `Retry-After`, `_send_limits/_limit_send/_refund_send/check_login_allowed/record_login_failure` và các trường giới hạn của `AccountPolicy`, `_limit` + `InvitationPolicy` giới hạn lời mời, hai biến môi trường `PHARMA_AUTH__CODE_SENDS_PER_IP_PER_HOUR`, `...LOGIN_FAILURES_PER_WINDOW` (cả trong `compose.demo.yaml`), phần dọn bucket trong `session_cleanup.py`/`maintenance.py`/`cli.py` (trường `rate_limit_buckets_deleted` của báo cáo bảo trì), `429` trong `problem_responses` của router account và invitations.
- Tham số `client_ip` của các hàm trong `AccountService` (chỉ dùng để giới hạn) và dependency `ClientIp` trong `api/deps.py`; `authenticate` trong `users.py` không còn kiểm tra khóa. `client_ip.py` giữ nguyên (danh sách phiên vẫn dùng).
- Frontend: đếm ngược trong `resend-code-button.tsx` (nút chỉ còn "Gửi lại mã"), `hooks/use-countdown.ts`, đọc `Retry-After` (`retryAfter`) trong `api/problem.ts`, khóa i18n `RATE_LIMITED` và `code.resendIn`. `RegisterForm.tsx` giữ nguyên: sau đăng ký nó vẫn xin mã lần hai (để hiện lỗi gửi thất bại); khi chưa có giới hạn, lần này sẽ gửi thêm một thư và làm mã đầu mất hiệu lực. Đây là hành vi mã nền, cooldown của tính năng là thứ chặn nó trong mã tham chiếu (khi tester kiểm "chỉ có thư đầu" ở mục `resend-code-needs-a-wait` thì phụ thuộc vào đó).
- README: đoạn "Giới hạn" của `backend/README.md`; `.env.example` bỏ nhắc "rate-limit rows".
- Test đã xóa hoặc sửa: `test_account_service.py` (7 test giới hạn), `test_account_settings_service.py` (test dò địa chỉ theo IP), `test_invitation_service.py` (`test_sending_to_one_address_is_rate_limited`), `test_account_postgres.py` (3 test `rate_limiter_*`), `test_account_api_postgres.py` (`resend_inside_the_cooldown`, `login_is_throttled`; test IP chuyển tiếp chỉ còn kiểm IP phiên), `test_account_factory.py` (xóa cả file), `InMemoryLimiter` trong `account_fakes.py`, `postgres_app.py` (`TRUNCATE`), `test_session_cleanup.py`, `test_maintenance_api_postgres.py`, `test_cli.py`, `test_migrations.py`, `test_persistence_metadata.py` (tên bảng); frontend: `problem.test.ts`, `code-step.browser.test.tsx`, `RegisterForm.browser.test.tsx`. Mọi `client_ip=` trong test của service bị bỏ.
- Client sinh: chạy lại `npm run api:openapi` + `api:generate`. Chỉ `openapi.json` đổi (bỏ response 429, trường báo cáo bảo trì); `app/api/gen` không đổi.

Migration: không sửa `0013`/`0015` (lịch sử của mã nền). Thêm `0022_drop_rate_limit_buckets.py` xóa bảng `rate_limit_buckets` (đây là trạng thái mã nền).
Phụ thuộc: không còn gì gọi vào tính năng, không cần hành vi thay thế; việc gửi mã và đăng nhập sai chạy như cũ nhưng không giới hạn.

Grep sau khi gỡ (`rate_limit`, `RateLimit`, `RATE_LIMITED`, `retry_after`, `Retry-After`, `429`, `cooldown`, `throttl`, `check_login_allowed`, `record_login_failure`, `useCountdown`, `resendIn`, `CODE_SENDS_PER_IP`, `LOGIN_FAILURES_PER_WINDOW`) trên mã nền (không kể `docs/research`, `pharma-lab`, `uv.lock`, `package-lock.json`): chỉ còn migration `0013`, `0015`, `0022` (cố ý), vài chữ "retry" của chat/corpus không liên quan, và `docs/research/` (tài liệu nghiên cứu, không nói về tính năng này). `CODE_TTL`/docstring trong `codes.py` nằm trong hạ tầng OTP dùng chung nên giữ.

Kiểm tra (export sạch + patch):
- `git apply --check remove.patch` sạch.
- Backend: `uv sync --frozen --all-packages --all-groups`, rồi `uv run pytest -m "" -q` trong backend/: 844 passed.
- Frontend: `npm ci`, `npx vitest run --maxWorkers=2`: 80 file, 334 test đạt (vài file báo "Failed to fetch dynamically imported module" khi máy bận vì nhiều bản chạy vitest cùng cổng; chạy lại thì xanh). `npm run typecheck`, `npm run lint`, `prettier --check app` sạch. `ruff format` + `ruff check` sạch.

Cho tester (hằng số của mã tham chiếu chỉ để biết cỡ; các mục chấm hành vi):
- **Chấm bằng một phiên tester duy nhất, chạy các mục đúng thứ tự trong `checklist.toml`.** Mọi yêu cầu của tester đến từ cùng một IP và e2e server không đổi cấu hình, nên bộ đếm theo IP dùng chung cả phiên (tối đa 20 mã/giờ cho cả IP; khóa đăng nhập sai theo IP 15 phút ở mã tham chiếu). Không chạy song song hai phiên tester trên cùng app.
- Một tài khoản A dùng cho hầu hết các mục để tiết kiệm lượt gửi mã của IP: A đăng ký và xác minh ở các mục gửi lại mã, nhận thêm thư quên mật khẩu ở `address-code-cap`, tạo tổ chức và mời E ở `invitation-resend-capped` (người đăng ký nào cũng tạo được tổ chức), rồi bị khóa ở `wrong-password-locks-sign-in`. Sau mục khóa, IP không đăng nhập được khoảng 15 phút, nên mọi mục cần đăng nhập đều làm trước. `one-machine-cap-on-codes` làm cuối cùng vì sau nó IP không xin được mã thêm trong một giờ; mục này chỉ dùng quên mật khẩu (không cần đăng nhập).
- Mã OTP đọc qua `GET /api/v1/__e2e/outbox/messages?to=`. Các mục `surface = "api"` gọi thẳng thao tác quên mật khẩu (không cần đăng nhập) mà form quên mật khẩu của app gọi.
- `resend-allowed-after-the-wait` cần chờ khoảng 70 giây; `address-code-cap` cần vài lần chờ hơn 70 giây (khoảng 4–5 phút).
- Không có mục cho việc hoàn lượt khi nhà cung cấp lỗi và việc dọn bucket vì tester không quan sát được trên một app e2e (outbox luôn gửi được). Không có mục "nhập sai vài lần rồi đúng vẫn vào được": mã nền đạt sẵn mục đó, và một mục khóa thứ hai sẽ đụng khóa theo IP của mục đầu.

## Mục thêm (2026-11-27)

Checklist từ 9 lên 13 mục (4 smoke, 9 heldout); mục cũ giữ nguyên, thứ tự chấm mới ở đầu `checklist.toml`. Căn cứ (dòng ở 69634d38):
- `cooldown-counted-per-purpose`: khóa chờ một phút gồm cả việc (`otp-cooldown:{purpose}:{destination}`), `backend/src/pharma_agent/application/account/service.py:184-190` (dòng 187); xin mã quên mật khẩu đi qua `_limit_send` riêng ở `service.py:342`. Prompt thêm câu "Thời gian chờ tính riêng cho từng việc ...".
- `phone-code-resend-needs-a-wait`: `request_phone_login` lấy lượt gửi trước khi gửi SMS, `service.py:370` (cùng các giới hạn ở `service.py:179-196`).
- `blocked-send-says-try-later`: lỗi `RateLimited` (`service.py:216`) ánh xạ thành từ chối kèm thời gian chờ ở `backend/src/pharma_agent/api/errors.py:60,131-135`; thông báo `RATE_LIMITED` ở `frontend/app/i18n/resources/vi/errors.json:25`; form quên mật khẩu hiện lỗi máy chủ ở `frontend/app/features/auth/components/ForgotPasswordForm.tsx:63-74,119-125`.
- `inviter-hourly-invite-cap`: `InvitationPolicy.invites_per_inviter_per_hour = 20` ở `backend/src/pharma_agent/application/organizations/invitations.py:61`, khóa `invite-by:{inviter}` ở `invitations.py:267-281` (dòng 269), gọi từ `_send` ở `invitations.py:237`.

Ngân sách và thứ tự (một IP, một phiên):
- Lượt mã theo IP trước mục cuối khoảng 10 (A: 1 đăng ký + 1 gửi lại + 3 ở `address-code-cap`; F: 2 ở `cooldown-counted-per-purpose`; 1 SMS ở `phone-code-resend-needs-a-wait`; 1 ở `unknown-address-limited-too`; 1 ở `blocked-send-says-try-later`). Lần xin bị chặn không ăn lượt IP (khóa IP lấy sau cùng và được trả lại khi khóa trước từ chối). `one-machine-cap-on-codes` vẫn phải bị chặn muộn nhất ở yêu cầu thứ 21 của mục.
- Lời mời không tính vào lượt mã theo IP. `inviter-hourly-invite-cap` dùng lại A (đã có 5 lời mời tính vào giới hạn người mời ở `invitation-resend-capped`), nên mã tham chiếu chặn ở khoảng lời mời thứ 16 của mục; phải làm trước mục khóa đăng nhập vì cần A đăng nhập.
- Các mục mới không có lần nhập sai mật khẩu nào, nên không đụng bộ đếm khóa theo IP; không mục mới nào cần chờ dài (cả phiên vẫn chỉ có khoảng 70 giây + 4–5 phút chờ như trước).

Cân nhắc nhưng không thêm: "nhập sai vài lần rồi đúng vẫn vào được" (mã nền đạt sẵn, hiệu chỉnh đòi mã nền trượt mọi mục), "hết 15 phút thì mở khóa" và "khóa cả máy với tài khoản khác" (cần chờ 15 phút trong phiên tester giới hạn một giờ, hoặc cần đối chứng đăng nhập trước khi IP bị khóa ở một mục khác), "đoán mật khẩu ở bước xác minh email" (sẽ khóa IP sớm, phá đối chứng của mục khóa).

Mutant mới: `cooldown-shared-across-purposes`, `phone-code-sends-unlimited`, `no-per-inviter-cap`; `reset-limit-after-lookup` thêm `blocked-send-says-try-later` (địa chỉ chưa đăng ký không bị chờ nên không có thông báo).

## Soát 2026-11-27

Theo bản soát độc lập; vẫn 13 mục (4 smoke, 9 heldout).
- Tester chỉ thấy action/expect/value, không thấy chú thích đầu `checklist.toml` hay `notes.md`, nên thứ tự chạy và cách dùng hạn mức đã đưa vào đầu mỗi action: "Thứ tự chạy N/13", "dùng lại tài khoản A, không đăng ký lại", và lý do mục 11 (khóa tạm chặn cả máy) phải chạy sau các mục cần đăng nhập bằng A. `resend-allowed-after-the-wait` thêm bước A nhập mã mới nhất để xác minh email (mục 9 và 11 cần A đã xác minh).
- `prompt.md`: câu thời gian chờ tính riêng cho từng việc viết lại bằng lời người dùng ("việc phải chờ chỉ áp dụng khi xin lại mã cho cùng một việc").
- `smoke.md` không đổi.

## Chuyển sang 9d2dd2a7 (2026-11-27)

`clean_sha` đổi từ 69634d38 sang 9d2dd2a7. Sửa tay `remove.patch`:
- Docstring mới (bản chuẩn hoá) nhắc tính năng: thêm lại docstring cho `request_email_verification`, `request_password_reset`, `request_phone_login` (D102) không có dòng `RateLimited`; bỏ dòng `Raises: RateLimited` ở `request_email_change`, `request_phone_change`, `InvitationService.invite`/`approve`; sửa docstring `AuthSettings`, `UserManager`, `authenticate`, `on_after_register`, `application_error_handler`, `InvitationService.__init__` (không còn "limiter", "rate limit", `Retry-After`). Migration `0022` thêm docstring.
- Frontend: `RegisterForm.tsx` theo bản mới (logic chuyển sang `hooks/use-register-form.ts`, sửa chú thích ở đó); `RegisterForm.browser.test.tsx` sửa trong `mockRegisterAndVerify` (202 thay 429, nút "Gửi lại mã" bật); bỏ hằng `RETRY_AFTER_SECONDS`/`PAST_COOLDOWN_MS` không dùng; `ResendCodeButton` có JSDoc không nhắc cooldown. Test mới `OrganizationsPage.browser.test.tsx` dùng lỗi `RATE_LIMITED` (khoá i18n bị gỡ): đổi sang 403 `FORBIDDEN_ROLE`.
- `backend/tests/e2e/test_server.py`: bỏ `test_code_sends_per_ip_limit_defaults_to_production_and_can_be_raised` (đọc `AuthSettings.code_sends_per_ip_per_hour` đã gỡ; pyrefly và pytest lỗi). `tests/e2e/server.py` giữ nguyên núm `E2E_CODE_SENDS_PER_IP_PER_HOUR` vì harness (`appstack.E2E_ENV`, `task.toml` `e2e_env`) dùng nó.
- Mutant (6) áp thẳng. Alt: lấy lại từ alt gốc; giữ chữ ký có `client_ip` của alt với docstring mới, thân `authenticate` của alt dưới docstring mới, helper của alt trước JSDoc `ResendCodeButton` (giống hệt bản script tạo).

Kiểm tra trên mã nền mới (export 9d2dd2a7 + `remove.patch`): `ruff check`, `ruff format --check`, `pyrefly check --min-severity warn`, `lint-imports`, `npm run check` (Biome), `npm run typecheck`, `npm run api:check` đều sạch; `pytest -m "not integration"` 742 passed; `vitest run` 99 file, 452 test đạt.

## Soát trước hiệu chỉnh (2026-11-28)

- `lockout-message-says-try-later` (C): action đòi thử đăng nhập bằng form trên trang đăng nhập của app và đọc thông báo trên trang (không gọi thẳng API, vì mục chấm thông báo người dùng thấy: `RATE_LIMITED` "Bạn thao tác quá nhanh. Vui lòng thử lại sau." ở `frontend/app/i18n/resources/vi/errors.json:25`, hiện qua `frontend/app/features/auth/hooks/use-login-form.ts:70-75`). Mutant không đổi.

## Soát sau hiệu chỉnh (2026-11-28)

- `resend-allowed-after-the-wait`, `cooldown-counted-per-purpose`: bản gốc (không có thời gian chờ) đạt oan vì checker chỉ xét vế được phép. Nay expect ghi rõ: lần xin ngay không bị chặn thì trượt; `cooldown-counted-per-purpose` có đối chứng xin lại mã xác minh ngay phải bị chặn.
- `one-machine-cap-on-codes`: bản tham chiếu trượt vì script hiệu chỉnh không truyền `e2e_env` (giới hạn 20 mã/giờ/máy) cho app; script đã sửa (chấm lượt chính vẫn truyền đúng).
