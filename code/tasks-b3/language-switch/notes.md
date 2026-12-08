# Ghi chú: language-switch

Đã gỡ (khoảng 110 dòng mã, chưa tính test; không có mã sinh nào bị ảnh hưởng vì không có route backend):
- `LanguageSelect.tsx` và chỗ dùng trong `SettingsPage.tsx`.
- Action frontend `routes/actions/locale.ts` và dòng route `actions/locale` trong `routes.ts`.
- Hàm `setLocale` (cùng schema form và import không còn dùng) trong `i18n/locale.server.ts`.
- Khóa i18n `settings.json` `language.label` và `language.description` (vi, en). Hai file dịch vi/en vẫn đủ.
- Tiêu đề thẻ `appearance.heading` ("Ngôn ngữ và giao diện" / "Language and appearance") đổi thành "Giao diện" / "Appearance" vì không còn chọn ngôn ngữ.
- Test: `i18n/locale.server.test.ts` (xóa cả file), phần ngôn ngữ trong `SettingsPage.browser.test.tsx`, test ngôn ngữ trong `tests/e2e/settings.e2e.ts`; `frontend/README.md` bỏ "language" khỏi danh sách luồng e2e.

Migration: không. Phụ thuộc: không cần hành vi thay thế.

Còn lại có chủ ý: `localeCookie` (tên cookie `lng`) trong `locale.server.ts` vì `i18n/middleware.server.ts` đọc nó để chọn ngôn ngữ khi render (middleware phát hiện theo thứ tự cookie, rồi Accept-Language, rồi vi). Đây là gợi ý nhỏ về cách lưu lựa chọn, chấp nhận được. `fetcher.ts` vẫn gửi Accept-Language theo ngôn ngữ hiện tại nên email đi đúng ngôn ngữ khi agent đổi được ngôn ngữ trang.

Kiểm tra (trong bản export sạch + patch): `git apply --check` sạch; backend `uv sync --frozen --all-packages --all-groups` rồi `uv run pytest -m "" -q`; frontend `npm ci`, `npx vitest run --maxWorkers=2` (một số file browser test báo "Failed to fetch dynamically imported module" do tải máy, chạy riêng thì xanh; kết quả cuối ở báo cáo của tác giả).

Cho tester:
- Đặt ngôn ngữ trình duyệt là tiếng Việt trước khi bắt đầu (nếu không Accept-Language có thể làm app mặc định tiếng Anh và mục đầu vô nghĩa).
- Mục `email-language`: sau khi chọn English và đăng xuất, đăng ký tài khoản mới; đọc thư mã xác minh qua `GET /api/v1/__e2e/outbox/messages?to=<email>`; tiêu đề thư tiếng Anh là "Your ViPharmind verification code".
- Lựa chọn lưu bằng cookie trình duyệt: tester phải dùng cùng một ngữ cảnh trình duyệt xuyên suốt đăng xuất/đăng nhập.

## Mục thêm (2026-11-27)

Checklist mở rộng từ 7 lên 14 mục (5 smoke, 9 heldout). Mã gỡ chỉ khoảng 110 dòng nên đây gần như là toàn bộ quy tắc người dùng thấy được; không thêm mục mặc định theo ngôn ngữ trình duyệt (`prompt.md` để ngỏ "tiếng Việt hoặc theo trình duyệt", và phần đó do middleware của mã nền làm, không thuộc phần bị gỡ). Mọi dòng dưới đây là ở 69634d38.

- `options-named-in-own-language` (smoke): hai lựa chọn ghi bằng tên tự gọi, không dịch. `frontend/app/features/settings/components/LanguageSelect.tsx:19-28` (`LANGUAGE_NAMES`, dùng ở :59-63).
- `vietnamese-choice-persists` (smoke): chọn lại Tiếng Việt cũng được lưu (cookie ghi đè lựa chọn English), không chỉ đổi trang. `LanguageSelect.tsx:43-52` (gửi lựa chọn mọi ngôn ngữ khác ngôn ngữ hiện tại), `frontend/app/i18n/locale.server.ts:18-33` (`setLocale` ghi cookie cho cả vi và en).
- `picker-shows-current-language` (heldout): ô chọn hiện ngôn ngữ đang dùng. `LanguageSelect.tsx:33-35, 42, 56` (`current` từ `i18n.resolvedLanguage`, `value={current}`, `SelectValue`).
- `choice-survives-browser-restart` (heldout): lựa chọn còn sau khi đóng mở trình duyệt. `locale.server.ts:6, 8-14` (cookie `maxAge` một năm ở :13, không phải cookie phiên).
- `choice-beats-browser-language` (heldout): lựa chọn thắng ngôn ngữ trình duyệt. `locale.server.ts:29` (lưu cả lựa chọn tiếng Việt) cùng thứ tự phát hiện cookie trước header ở `frontend/app/i18n/middleware.server.ts:18-19` (mã nền, giữ lại).
- `error-messages-in-english` (heldout): thông báo lỗi theo ngôn ngữ đã chọn. `LanguageSelect.tsx:48-52` (đổi ngôn ngữ toàn app và lưu cookie để trang chưa đăng nhập render đúng ngôn ngữ); thông báo dịch qua `frontend/app/i18n/error-message.ts:13-25`, chữ "Incorrect email or password." là `frontend/app/i18n/resources/en/errors.json:15` (mã nền).
- `sms-follows-chosen-language` (heldout): tin nhắn mã gửi ngay sau khi đổi (không tải lại) theo ngôn ngữ đã chọn. `LanguageSelect.tsx:52` (`i18n.changeLanguage` đổi `lang` của trang qua `frontend/app/components/document.tsx:11`), `frontend/app/api/fetcher.ts:5-23` gửi `Accept-Language` theo `lang`, `backend/src/pharma_agent/application/account/messages.py:53-56, 80` (nội dung SMS vi/en, mã nền).

`prompt.md` thêm hai câu: ô chọn luôn hiện ngôn ngữ đang dùng; đã chọn thì theo lựa chọn kể cả khi trình duyệt đặt ngôn ngữ khác.

Mutant mới (mỗi cái chỉ phá một quy tắc): `endonym-translated`, `vietnamese-choice-not-saved` (phá cả `choice-beats-browser-language`), `picker-label-fixed`, `session-only-cookie`, `default-choice-clears-cookie`, `errors-not-translated`, `no-language-on-requests` (cũng phá mục cũ `email-language`, vốn chưa có mutant). Ba mutant cuối sửa mã nền (`config.ts`, `fetcher.ts`) hoặc hàm đã gỡ: quy tắc "lỗi/tin nhắn theo ngôn ngữ" không có chỗ phá nào chỉ nằm trong phần gỡ.

Cho tester (mục mới):
- `choice-survives-browser-restart` cần hồ sơ trình duyệt lưu trên đĩa (Playwright `launch_persistent_context`), đóng hẳn rồi mở lại; chép `storage_state` sẽ giữ cả cookie phiên nên không phân biệt được.
- `choice-beats-browser-language` là mục duy nhất dùng trình duyệt tiếng Anh (`locale="en-US"`); các mục khác dùng tiếng Việt.
- `sms-follows-chosen-language`: thêm số điện thoại trong Cài đặt, đọc tin qua `GET /api/v1/__e2e/outbox/messages?to=<+84...>`; tin tiếng Anh bắt đầu "ViPharmind: your code is".
- `no-language-on-requests` chỉ lộ khi trình duyệt của tester đặt tiếng Việt (trình duyệt tự gửi Accept-Language của nó).

## Soát 2026-11-27

Theo bản soát độc lập; vẫn 14 mục (6 smoke, 8 heldout).
- `choice-survives-browser-restart`: giữ; action nói rõ mở một phiên trình duyệt hoàn toàn mới chỉ mang theo cookie lâu dài (bỏ cookie phiên và bộ nhớ khác), hồ sơ trên đĩa chỉ là cách dự phòng. Calibration phải xác nhận mutant `session-only-cookie` trượt mục này (cookie không hạn dùng bị bỏ khi mở phiên mới); nếu không trượt thì cách chạy của tester chưa mô phỏng đúng việc đóng trình duyệt.
- `error-messages-in-english` và `sms-follows-chosen-language`: thành `allowed`, chỉ kiểm "thông báo/tin nhắn bằng tiếng Anh" (câu chữ bất kỳ), không đòi chuỗi mã nền mà `prompt.md` không trích. (`email-language` vẫn so tiêu đề thư tiếng Anh của mã nền; ngoài phạm vi bản soát.)
- `picker-shows-current-language`: chuyển sang smoke; `value` là giá trị hiện trên ô chọn đang đóng, không phải nhãn trong danh sách. `smoke.md` bước 1 và 4 xem ô chọn đang đóng.

- `email-language`: bỏ yêu cầu đúng tiêu đề "Your ViPharmind verification code" (prompt.md không nêu câu chữ); chỉ cần thư bằng tiếng Anh, như hai mục đã nới ở trên.

## Chuyển sang 9d2dd2a7 (2026-11-27)

`clean_sha` đổi từ 69634d38 sang 9d2dd2a7. Sửa tay `remove.patch` một chỗ: `i18n/locale.server.ts` bản mới dùng `ONE_YEAR_SECONDS` từ `~/lib/time` cho `maxAge` của cookie; gộp `-X ours` xoá luôn import này cùng `z`/`SUPPORTED_LANGUAGES`, nên giữ lại import. Mutant (9) và alt áp sạch, không đổi nội dung (alt đối chiếu lại từ alt gốc: giống hệt).

Kiểm tra trên mã nền mới (export 9d2dd2a7 + `remove.patch`): `ruff check`, `ruff format --check`, `pyrefly check --min-severity warn`, `lint-imports`, `npm run check` (Biome), `npm run typecheck`, `npm run api:check` đều sạch; `pytest -m "not integration"` 756 passed; `vitest run` 98 file, 451 test đạt.

## Soát sau hiệu chỉnh (2026-11-28)

- `switch-to-english-immediately`, `sms-follows-chosen-language`, `email-language`: tester bấm trước khi trang sẵn sàng, hoặc gọi API trực tiếp và tự đặt header ngôn ngữ, nên bỏ qua đúng cách app gửi ngôn ngữ (mutant `no-language-on-requests` đạt oan; bản alt trượt mà chưa chắc là lỗi thật). Ba mục nay chỉ thao tác qua giao diện của app.
- Bản alt (2026-11-28): `switch-to-english-immediately` và `sms-follows-chosen-language` ghi là lỗi thật của bản alt (`calibration/alt-claude-sonnet-5-5.toml`): chọn English qua giao diện, app nhận yêu cầu nhưng trang vẫn tiếng Việt, lặp lại ở 3 lần thử; bản tham chiếu đạt cả hai.
