# Ghi chú: document-upload

Nhiệm vụ đứng riêng (features.md mục 22 nói chỉ dùng trong #31; ở đây là bản sao riêng). Chỉ gỡ phần tải tệp lên; soạn tài liệu trong trình soạn (mục 21), xuất bản, thuật ngữ, tên thông dụng ở lại nguyên.

Đã gỡ (192 dòng mã bị xóa, 10 dòng sửa, chưa tính test và mã sinh; size M, cận dưới):
- Backend: `read_upload`, `UploadResult`, `MAX_UPLOAD_BYTES`, `UPLOAD_SUFFIXES` trong `application/corpus/content.py`; route `POST /collections/{id}/documents/upload` (`documents:upload`) trong `api/routers/documents.py`; lớp lỗi `PayloadTooLarge` (`application/errors.py`) và ánh xạ 413 (`api/errors.py`), vì chỉ chức năng này dùng. Docstring của router và của `SourceDocumentTable` (`corpus_tables.py`) bỏ chữ "uploads/uploaded".
- Frontend: xóa `features/collections/components/UploadButton.tsx`; bỏ chỗ gắn nút trong `DocumentEditorPage.tsx` (cùng `useWatch` của tiêu đề chỉ nút này dùng, khung flex quanh nhãn Nội dung, và chữ "or fill it from a file" trong docstring); hai chú thích "(an uploaded file)" trong `MarkdownEditor.tsx` đổi thành trung tính (mã thay nội dung khi `value` đổi từ ngoài vẫn giữ: trình soạn cần nó khi nạp tài liệu có sẵn). i18n: `collections.editor.upload`, `collections.editor.replace` (vi, en) và `errors.PAYLOAD_TOO_LARGE` (vi, en).
- Client sinh: chạy lại `npm run api:openapi` + `npm run api:generate`. Diff chỉ toàn xóa: path upload trong `openapi.json`, `useDocumentsUpload` và mock trong `endpoints.ts`/`endpoints.msw.ts`/`zod.ts`, xóa `schemas/bodyDocumentsUpload.ts`, `schemas/uploadResult.ts`.
- Test: phần upload trong `test_write_upload_and_publish_a_collection` (đổi tên `test_write_and_publish_a_collection`), xóa `test_uploads_must_be_utf8_text_files` (`backend/tests/api/test_documents_api_postgres.py`); tên route `documents:upload` trong `test_openapi.py`; 2 test upload trong `DocumentEditorPage.browser.test.tsx`.

Migration: không có (chức năng không có bảng hay cột).

Thay bằng hành vi trung tính: không có chỗ nào khác gọi vào chức năng.

Còn lại có chủ ý (grep `upload|PAYLOAD_TOO|PayloadTooLarge|read_upload|MAX_UPLOAD|tải lên|editor.replace`):
- `python-multipart` trong `backend/pyproject.toml`: ở lại vì đăng nhập cookie của fastapi-users (form) cần nó.
- `features/legal/lib/content.ts`: "Content you upload ..." trong chính sách quyền riêng tư và điều khoản nói chung về nội dung người dùng đưa vào bộ tài liệu (tài liệu, thuật ngữ, tên gọi), không về nút tải tệp.
- `frontend/.vercelignore`, `frontend/README.md` dòng 60-61: nói về Vercel CLI upload, không liên quan.
- `Body_upload_skill` trong `test_openapi.py`: tên schema của chức năng skills đã gỡ từ trước, không liên quan.
- `docs/research`, `pharma-lab/`, `uv.lock`: ngoài phạm vi. `docs/superpowers` đã bị xóa theo quy tắc export.

Kiểm tra (bản export sạch của `clean_sha` sau khi xóa các đường dẫn quy định, `git apply --check remove.patch` sạch):
- Backend: `uv sync --frozen --all-packages --all-groups`; `ruff check` và `ruff format --check` sạch; `lint-imports` 6 contract giữ; `uv run pytest -m "" -q`: 861 passed (5 phút 29 giây).
- Frontend: `npm ci`; `oxlint`, `prettier --check app` sạch; `tsc --noEmit` chỉ báo lỗi `+types` của react-router (chưa chạy typegen), không liên quan. `npx vitest run --maxWorkers=2`: 80 file, 76 đạt, 4 file lỗi "Failed to import test file .../msw-browser.ts" do máy tải cao (load ~13); chạy lại riêng từng file (`--maxWorkers=1`) đều đạt, tổng 334 test đạt.

Cho tester:
- Dữ liệu: đăng ký, xác minh email bằng OTP qua `/__e2e/outbox/messages?to=`, tạo một bộ tài liệu cá nhân (không cần tổ chức, không cần xuất bản), vào tab tài liệu, bấm thêm tài liệu mới. Mọi mục dùng cùng một tài khoản.
- Tester tự tạo các tệp thử nhỏ trong thư mục tạm của mình, rồi đưa vào ô chọn tệp bằng Playwright (`setInputFiles` trên `input[type=file]`, hoặc bắt sự kiện `filechooser` sau khi bấm nút tải lên; cách này bỏ qua bộ lọc `accept` của trình duyệt, đúng ý: việc từ chối phải thật sự xảy ra). Ví dụ bằng Python:
  - `zqx-ibu.md` (UTF-8): `"# Ibuprofen ZQXMD\n\nKháng viêm ZQXBODY\n"`
  - `zqx-draft.md` (UTF-8): `"# Nháp ZQXDRAFT\n\nChưa lưu.\n"`
  - `ghi-chu-zqxtxt.txt` (UTF-8): `"Liều dùng ZQXTXT cho người lớn\n"`
  - `zqx-win.txt` (không phải UTF-8, không có byte NUL): `open("zqx-win.txt","wb").write("Liêu dùng ZQXWIN\n".encode("cp1252"))` (byte 0xEA, 0xF9 không hợp lệ trong UTF-8). Không dùng UTF-16: có byte NUL, bị từ chối vì lý do khác.
  - `zqx-big.md` (~10 MB, UTF-8): `"# Lớn ZQXBIG\n\n" + "Paracetamol 500 mg mỗi 6 giờ. " * 300000` (34 byte mỗi câu, khoảng 10,2 MB)
  - `zqx-doc.pdf`: một PDF thật, ví dụ Playwright `page.set_content("<p>ZQXPDF</p>"); page.pdf(path="zqx-doc.pdf")`.
- Mã tham chiếu giới hạn 1 MB; checklist chỉ kiểm "tệp ~10 MB bị từ chối" vì prompt chỉ nói "cỡ vài MB trở lên" (10 MB rõ ràng thuộc đó, nên lời giải chọn giới hạn 2, 5 hay 8 MB đều đạt). Lưu ý: tài liệu soạn tay giới hạn 200.000 ký tự khi lưu, nên một lời giải nạp tệp 10 MB vào trình soạn rồi chỉ báo lỗi lúc lưu vẫn trượt mục `very-large-files` (prompt nói từ chối ngay, không nạp).
- `upload-over-typed-content`: bản tham chiếu hỏi bằng hộp thoại trong trang; lời giải khác có thể dùng `window.confirm`. Trong Playwright đăng ký `page.once("dialog", ...)` (dismiss lần đầu, accept lần sau) trước khi chọn tệp. Chọn lại cùng một tệp: gọi `setInputFiles` lần nữa (Playwright vẫn phát sự kiện change); nếu không ăn, dùng bản sao cùng nội dung tên khác (tiêu đề lấy từ dòng "# " nên không đổi).
- Mã tham chiếu chỉ kiểm quyền xem bộ tài liệu khi đọc tệp (không lưu gì); không có mục checklist về quyền vì màn hình soạn đã chỉ dành cho người soạn được, và lưu vẫn qua quy tắc soạn tay có sẵn.
- Không chấm: nội dung thông báo lỗi cụ thể, tệp .txt có dòng "# " (tham chiếu vẫn lấy tên tệp), tệp có BOM. (Đuôi `.markdown`, tệp rỗng, tiêu đề từ dòng "# " không ở dòng đầu đã thành mục từ 2026-11-27, xem dưới.)

Mutant (`calibration/mutants/`, áp lên cây tham chiếu = export sạch còn chức năng; cả ba đã `git apply --check`):
- `no-size-limit`: bỏ kiểm cỡ và đọc hết tệp; trượt `very-large-files`.
- `lenient-decoding`: giải mã UTF-8 với ký tự thay thế thay vì báo lỗi; trượt `non-utf8-files`.
- `replace-without-asking`: tệp luôn thay nội dung ngay, không hỏi; trượt `upload-over-typed-content`.

## Mục thêm (2026-11-27)

Checklist từ 8 mục (3 smoke / 5 heldout) lên 13 mục (3 smoke / 10 heldout). Mọi mục mới là heldout; `smoke.md` không đổi. Dòng tham chiếu ở 69634d38:

- `empty-file-refused`: tệp rỗng bị từ chối. `backend/src/pharma_agent/application/corpus/content.py:431-432` (`if not text or "\x00" in text: raise InvalidInput`).
- `markdown-without-heading-filename-title`: tệp .md không có dòng "# " lấy tên tệp bỏ đuôi làm tiêu đề. `content.py:433-438` (title mặc định = tên tệp, chỉ thay khi gặp dòng "# ").
- `subheading-not-used-as-title`: chỉ dòng "# " (tiêu đề lớn) đầu tiên làm tiêu đề, dòng "## " bỏ qua. `content.py:435-438` (`line.startswith("# ")`, dừng ở dòng đầu khớp).
- `markdown-extension-accepted`: nhận đuôi .markdown. `content.py:407` (`UPLOAD_SUFFIXES = (".md", ".markdown", ".txt")`), `content.py:422`.
- `upload-into-existing-document`: nút tải tệp có cả khi sửa tài liệu đã có, lưu vào tài liệu đó. `frontend/app/features/collections/components/DocumentEditorPage.tsx:280-287` (UploadButton luôn gắn, cả khi `documentId` khác null), lưu qua nhánh update ở `DocumentEditorPage.tsx:157-160`.

`upload-into-existing-document` là luồng chính nhưng để heldout: tài liệu đã có nội dung nên app luôn hỏi trước khi thay, nhắc nó trong `smoke.md` sẽ lộ mục heldout `upload-over-typed-content`. Tester: mục này chấp nhận cả lời giải không hỏi (chỉ kiểm nội dung tệp được lưu vào tài liệu đã có).

prompt.md thêm một vế: "tiêu đề nhỏ hơn như dòng "## " thì không tính" (làm rõ "dòng tiêu đề lớn đầu tiên"). Các quy tắc khác của mục mới đã có sẵn trong prompt.

Tệp thử mới (UTF-8): `zqx-empty.md` (0 byte); `zqx-noheading.md`: `"Thuốc hạ sốt ZQXNOHEAD\n"`; `zqx-sub.md`: `"## Mục phụ ZQXSUB\n\nĐoạn mở đầu.\n\n# Tiêu đề ZQXREAL\n\nNội dung.\n"`; `zqx-alt.markdown`: `"# Aspirin ZQXMDOWN\n\nGiảm đau.\n"`; `zqx-new.md`: `"# Mới ZQXNEW\n\nNội dung mới ZQXNEWBODY\n"`.

Mutant mới (đã `git apply --check` trên export 69634d38), mỗi cái chỉ phá một quy tắc:
- `empty-file-accepted`: bỏ kiểm tệp rỗng; trượt `empty-file-refused`.
- `md-title-from-first-line`: tệp .md không có "# " lấy dòng đầu làm tiêu đề; trượt `markdown-without-heading-filename-title`.
- `any-heading-level-title`: dòng bắt đầu bằng "#" ở mọi cấp đều làm tiêu đề; trượt `subheading-not-used-as-title`.
- `markdown-suffix-rejected`: bỏ đuôi .markdown khỏi danh sách nhận; trượt `markdown-extension-accepted`.
- `upload-only-new-documents`: nút tải tệp chỉ hiện khi tạo mới; trượt `upload-into-existing-document`.

## Soát 2026-11-27

- `upload-into-existing-document` chuyển sang smoke (luồng chính); smoke.md thêm bước 5 ("đồng ý nếu app hỏi"). Câu này không nói app phải hỏi, không nói gõ tay rồi hủy thì giữ nội dung, nên không lộ quy tắc của heldout `upload-over-typed-content` (đổi ý so với ghi chú trên: chỉ để chung chung "đồng ý nếu app hỏi" là đủ).
- `text-file-title-from-filename` và `markdown-without-heading-filename-title`: `expect` đòi giá trị của chính ô nhập tiêu đề, vì tên tệp vừa chọn có thể hiện ở chỗ khác trên trang.
- Tester không đọc notes.md: mọi action thêm cách tạo tệp và đưa vào ô chọn tệp (setInputFiles/filechooser, bỏ qua bộ lọc của trình duyệt, nội dung zqx-ibu.md); `non-utf8-files` ghi cách tạo tệp cp1252 (không dùng UTF-16); `very-large-files` ghi nội dung tệp 10 MB; `unsupported-file-type` ghi cách tạo PDF thật; `very-large-files` thêm "không nạp kể cả nạp một phần đã cắt ngắn" (nguyên tắc độ dài); `upload-over-typed-content` ghi cách xử lý hộp xác nhận của trình duyệt và chọn lại cùng tệp.
- Cuối cùng: 13 mục, 4 smoke / 9 heldout.

## Chuyển sang 9d2dd2a7 (2026-11-27)

`clean_sha` đổi sang 9d2dd2a741da1019c5ee953a4fd9a49e6fd887a3 (bản chuẩn hoá: ruff/pyrefly strict, Biome, JSDoc, tách component). Làm tay trong `/var/tmp/b3/rebase-r2/document-upload` (helper `~/b3-work/scripts/rebase_manual_r2.py`): remove.patch dựng lại bằng cherry-pick phần gỡ cũ lên clean mới (không dùng `-X ours`), xung đột giải tay.
- remove.patch: `PayloadTooLarge` (nay có docstring) xoá; `DocumentEditorPage.tsx` đã tách form ra `ContentField` + `use-document-form`: bỏ `UploadButton` và `useWatch` tiêu đề trong `ContentField`, nhãn Nội dung không còn khung flex; test mới của bản chuẩn hoá (`describe("DocumentEditorPage uploads")` 3 test, hằng `UPLOAD_URL`, `UPLOADED`) xoá cùng 2 test upload cũ. Docstring mới của router `documents.py` ("uploads", "upload") sửa thành trung tính.
- Mutant `upload-only-new-documents`: `ContentField` nhận thêm `documentId` từ `DocumentForm` để ẩn nút khi sửa tài liệu có sẵn (cùng hành vi cũ). 7 mutant còn lại áp sạch, nội dung không đổi.
- Alt `alt-claude-sonnet-5-5`: phần trạng thái/handler và JSX của nút tải lên chuyển vào `DocumentForm` mới (dùng `form` từ `useDocumentForm`), thêm import `toast`.
- Kiểm (export sạch 9d2dd2a7 + remove.patch): ruff check, ruff format --check, pyrefly `--min-severity warn` (0), lint-imports (6 contract), `npm run check` (Biome), `npm run typecheck`, `npm run api:check` đều đạt; `api:openapi` xuất ra đúng `openapi.json` trong patch; `pytest -m "not integration"` đạt. Mọi mutant `git apply --check` sạch trên clean, alt sạch trên base; mỗi mutant/alt sau khi áp vẫn qua pyrefly và tsc.
- Lưu ý chung (không sửa ở đây vì là mã harness): 9d2dd2a7 commit cả `frontend/coverage/` (báo cáo coverage HTML/JSON có mã `UploadButton.tsx`), làm lộ chức năng đã gỡ; cần thêm `frontend/coverage` vào `LEAK_PATHS` của `removal.py`.
