# Ghi chú: theme-switch

Đã gỡ (khoảng 110 dòng mã, chưa tính test; chỉ frontend, không đụng backend):
- `ThemeRadioGroup.tsx`, `lib/theme.server.ts`, `routes/actions/theme.ts`, dòng route `actions/theme` trong `routes.ts`, `<ThemeRadioGroup />` trong `SettingsPage.tsx`.
- `root.tsx`: bỏ `ThemeProvider`, `PreventFlashOnWrongTheme`, đọc theme trong loader; `components/document.tsx`: bỏ lớp `class` trên thẻ `html` từ `useTheme`.
- Gói `remix-themes` (`npm uninstall`, lockfile cập nhật), `THEME_COOKIE_SECRET` trong `frontend/.env.example`, `frontend/README.md`, `docs/launch-checklist.md`.
- i18n: khóa `settings.json.theme` (vi, en). Tiêu đề thẻ "Language and appearance" / "Ngôn ngữ và giao diện" đổi thành "Language" / "Ngôn ngữ" vì thẻ chỉ còn chọn ngôn ngữ.
- Test: `theme.server.test.ts`; test theme trong `SettingsPage.browser.test.tsx`, `document.test.tsx`, `tests/e2e/settings.e2e.ts`, `tests/demo/chapters/account.ts`; dòng cookie `theme` trong `csrf.browser.test.tsx` (thay bằng cookie giả khác).

Cố ý để lại: CSS `.dark` và `@custom-variant dark` trong `app.css`, các class `dark:` trong component UI (nền sẵn có; agent phải tự gắn class `dark` lên `html`). Mã nền không có `prefers-color-scheme` nào nên chế độ "Theo hệ thống" phải do agent tự làm.

Migration: không. Phụ thuộc ngược: không. Không client sinh.

Grep sau khi gỡ (`remix-themes`, `theme.server`, `actions/theme`, `THEME_COOKIE`, `ThemeRadio`, `useTheme`) ra rỗng trên mã nền (trừ `docs/research`, không liên quan).

Kiểm tra (export sạch + patch; `git apply --check` sạch): `npm ci`, `npm run typecheck` (react-router typegen + tsc) và `npm run lint` sạch; `npx vitest run`: xem số liệu báo cáo (máy đang tải nặng do nhiều tác giả chạy song song, nên chạy `--maxWorkers=1`; chạy mặc định thì nhiều file browser test lỗi "Failed to fetch dynamically imported module", không liên quan patch).

Cho tester: không cần dữ liệu đặc biệt, chỉ cần tài khoản thường (OTP email qua `/__e2e/outbox`). Để thử "Theo hệ thống", dùng emulate `prefers-color-scheme` của trình duyệt. Mục `no-flash-on-first-paint` khó quan sát bằng mắt; người giả lập có thể tải lại với nền tối bằng trang cài đặt.
