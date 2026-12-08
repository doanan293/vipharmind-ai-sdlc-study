# Ghi chú: copy-answer

Không có mục riêng trong `features.md`; tự tìm tính năng.

Đã gỡ (khoảng 35 dòng mã, chưa tính test; size S):
- `frontend/app/features/chat/components/MessageActions.tsx`: nút sao chép, state `copied`, hẹn giờ trả nút về sau 2 giây (`COPIED_RESET_MS`), hàm `copy()` (`navigator.clipboard.writeText`), prop `text`, import `CheckIcon`/`CopyIcon`/`useEffect`.
- `ChatSession.tsx`: bỏ `text={view.text}` khi dựng `MessageActions`.
- i18n `chat.json` (vi, en): khóa `actions.copy`, `actions.copied`.
- Test: `copies the answer text` trong `MessageActions.browser.test.tsx` (cùng prop `text` của trang thử). Không có test e2e nào cho sao chép.

Bản tham chiếu chép `view.text` = nối các phần chữ của tin nhắn (`textOf`), tức markdown gốc của câu trả lời: giữ nguyên dấu [n], không kèm danh sách nguồn, không có câu hỏi. Nút nằm trong chân tin nhắn, chỉ hiện khi câu trả lời xong, đã lưu và không lỗi (`canGiveFeedback`, dùng chung với nút đánh giá, là nền và không gỡ). Không xử lý lỗi khi ghi bộ nhớ tạm thất bại nên không có mục checklist cho trường hợp đó.

Migration: không. Backend: không đổi gì (không chạy pytest). Thay bằng hành vi trung tính: không cần, chân tin nhắn còn hai nút đánh giá. `view.text` vẫn giữ (dùng cho `hasText` và test `message-view`).

Grep sau khi gỡ (`clipboard`, `actions.copy`, `actions.copied`, `Sao chép`, `CopyIcon`, `COPIED_RESET`) trên mã nền ra rỗng, trừ chữ "copy/copied" theo nghĩa khác (bản quyền ở `legal/lib/content.ts`, docstring `colloquial`, `api-proxy.ts`, pharma-lab).

Kiểm tra (trong export sạch + patch, `/var/tmp/b3/authoring/copy-answer`):
- `git apply --check remove.patch` sạch trên export mới.
- Frontend: `npm ci`; `npx vitest run --maxWorkers=1`: 331 test đạt, nhưng mỗi lần chạy cả bộ có 2–4 file khác nhau lỗi "Failed to fetch dynamically imported module" (máy tải nặng, load ~22); chạy lại riêng các thư mục/file đó thì xanh (42 file, 160 test; ChatThread + MessageActions 18 test). `react-router typegen` + `tsc --noEmit` sạch, `prettier --check` và `oxlint --type-aware --deny-warnings app/features/chat` sạch.
- Ba mutant `git apply --check` sạch trên cây tham chiếu (export không gỡ), và `tsc --noEmit` sạch sau khi áp từng cái.

Cho tester:
- Đọc bộ nhớ tạm trong Playwright cần `context.grant_permissions(["clipboard-read", "clipboard-write"])` (Chromium), rồi `page.evaluate("navigator.clipboard.readText()")`. Trước mỗi lần bấm sao chép, ghi một chuỗi mồi bằng `navigator.clipboard.writeText(...)` để không đọc nhầm nội dung cũ.
- Server e2e dùng LLM theo kịch bản: câu nào không có marker cũng nhận "Người lớn uống 500 mg mỗi 4–6 giờ, tối đa 4 g mỗi ngày [1]." Trên màn hình [1] là nút số "1", chữ "[1]" chỉ có khi chép văn bản gốc. Danh sách nguồn ("1 nguồn") mở ra thấy tên nguồn "Dược thư Quốc gia Việt Nam 2022" (với câu về liều người lớn).
- `[e2e:timeout]` làm lượt chờ khoảng 5 giây rồi báo hết thời gian; dùng cho mục `copy-on-unfinished-answers`.
- Đăng ký cần mã xác minh qua `/__e2e/outbox`.

Lo ngại: tính năng rất mỏng; phần đáng kiểm chủ yếu là chép đúng nội dung gì. Việc "giữ [1], không kèm nguồn" là lựa chọn của bản tham chiếu, được ghi rõ trong `prompt.md` như ý người dùng.
