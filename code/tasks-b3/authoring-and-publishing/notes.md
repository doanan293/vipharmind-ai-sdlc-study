# Ghi chú: authoring-and-publishing (gộp #21 authored-documents, #22 document-upload, #25 publish-and-releases)

Đã gỡ (khoảng 3.150 dòng mã thực, chưa tính test và mã sinh; size L):
- Backend: `application/corpus/jobs.py` (PublishService, JobView, ReleaseView), `api/routers/jobs.py`, `infrastructure/publishing_factory.py`, `infrastructure/jobs/{inline,inprocess}.py`, `PG/ingest_job_repository.py`, `domain/corpus/authoring.py` (tách Markdown, dựng bundle, `slugify`, `section_choices`), phần document và upload của `content.py` (`DocumentInput/View/Detail`, `read_upload`, `UploadResult`, kiểm tra hạn mức văn bản `_check_text`, đếm tài liệu), 6 route document/upload trong `routers/documents.py`, route `GET /admin/ingest-jobs`, `SourceDocument`/`IngestJob`/`JobStatus`/`JobStep`/`JobDispatcher`/`IngestJobRepository`/`document_problem`/`DocumentKeyConflict`/`JobConflict` trong `domain/corpus/source.py`, `PublishInProgress`, `PayloadTooLarge`, `JobsSettings` (+ `PHARMA_JOBS__*` trong `.env.example`, `devops/vercel/sync_env.py`), `QuotaSettings.document_chars/documents_per_collection`, `AuditAction.DOCUMENT_*`, `COLLECTION_PUBLISHED`, `COLLECTION_ROLLED_BACK`, `CollectionStats.documents`, đoạn xuất bản trong `backend/README.md` và `docs/launch-checklist.md`.
- `ImportKnowledgeBundle` (CLI `corpus import/publish/rollback`, `CorpusService`) ở lại, chỉ bỏ tham số `on_step` (chỉ job xuất bản dùng).
- Frontend: `DocumentsTab`, `DocumentEditorPage`, `MarkdownEditor`, `EditorToolbar`, `UploadButton`, `PublishButton`, `ReleasesTab`, `JobsSection` (+ test), route `collections/:id/documents/:documentId`, tab "Tài liệu" và "Bản phát hành" trong `CollectionPage`, tab "Xuất bản" và thẻ "Tài liệu"/"Job lỗi" ở admin, cột "Tài liệu" của bảng bộ tài liệu admin, khóa i18n (`collections.documents/editor/publish/releases`, `admin.jobs`, `errors` `PUBLISH_IN_PROGRESS`/`PAYLOAD_TOO_LARGE`, `audit` document/published/rolled_back), thư viện Tiptap trong `package.json`, câu "tài liệu" trong chính sách quyền riêng tư, dòng Tiptap trong `frontend/README.md`, `tests/e2e/collections.e2e.ts`, phần soạn/xuất bản của `tests/demo/chapters/collections.ts` (chương còn lại chỉ tạo bộ và đặt hiển thị).
- Client sinh: chạy lại `npm run api:openapi` và `npm run api:generate`.

Migration: thêm `0022_drop_authored_documents_and_jobs` xóa `corpus.source_documents` và `corpus.ingest_jobs` (0020 không sửa, vì glossary và colloquial cùng nằm trong 0020 và ở lại). Có downgrade tạo lại hai bảng để vòng upgrade/downgrade của `test_migrations` vẫn chạy.

Chỗ thay bằng hành vi trung tính (agent phải dựng lại hành vi thật):
- `SourceRepository` chỉ còn glossary, colloquial và `purge_content`; `text_usage` và `count_documents` biến mất. `GET /collections/quota` luôn trả `text_used = 0` (thanh hạn mức văn bản hiện 0 cho tới khi có tài liệu), hạn mức vẫn do #20 giữ.
- `GET /collections/{id}/sections` giữ route (tab Tên thông dụng dùng) nhưng trả danh sách rỗng; `replace_colloquial` bỏ bước kiểm tra "section_keys phải thuộc bộ" vì không còn tài liệu để đối chiếu.
- `deleted_with_releases` (purge collection đã xóa) giờ tính "còn nội dung" theo glossary/colloquial thay vì tài liệu.
- Tab hệ thống (`is_system`) của `CollectionPage` không còn tab nào (trước đây chỉ có "Bản phát hành").
- `ContentService` không còn nhận `organizations/accounts/quotas`; `CollectionService.overview` bỏ trường `documents`.
- Endpoint e2e `POST /__e2e/jobs/drain` còn nhưng dùng duck typing: gọi `container.publishing.dispatcher.drain()` nếu có, nếu không thì không làm gì (204). Cách cài của agent có thể không khớp, nên tester không được dựa vào nó: sau khi bấm Xuất bản, hãy đợi tới khi giao diện báo xong (hoặc thăm dò trạng thái) rồi mới hỏi chatbot.

Grep còn sót có chủ ý: `DocumentKind` (định dạng bundle của CLI), `current_release_number` (bộ hệ thống nạp bằng CLI), `JobStep` không còn, `authoring` không còn. `uv.lock` không đổi. Thư mục `docs/` còn lại chỉ là tài liệu nghiên cứu, không nhắc tính năng.

Kiểm tra (bản export sạch + patch, đã sửa trong thư mục tạm):
- `git apply --check remove.patch` trên export mới của `clean_sha` (sau khi xóa các đường dẫn trong author.md) sạch.
- Backend: `uv sync --frozen --all-packages --all-groups`, rồi `uv run pytest -m ""  -q` trong `backend/`: 831 passed (hai lần chạy toàn bộ mỗi lần có một test Qdrant chập chờn do máy tải, chạy riêng thì đạt).
- Frontend: `npm ci` rồi `npx vitest run --maxWorkers=2`: 325 test (78 file) đạt (file bị "Failed to fetch dynamically imported module" do tải thì chạy riêng đạt); `react-router typegen && tsc` và `oxlint --type-aware --deny-warnings` sạch.

Cho tester:
- Tài khoản thường: đăng ký rồi lấy mã qua `/__e2e/outbox/messages?to=`. Trình soạn tài liệu và nút Xuất bản do agent dựng nên tên nút có thể khác; mục kiểm tra dựa vào tên tài liệu do tester đặt.
- Các mục heldout cần: một tổ chức (tạo qua UI), một biên tập, một thành viên thường và một người ngoài; mời thành viên bằng lời mời qua email (đọc link ở `/__e2e/outbox/messages`), đổi vai trò thành biên tập khi cần. Ba mục `surface = "api"` (`member-adds-document`, `member-publishes`, `outsider-reads-documents`) có bước đối chứng: biên tập làm thao tác qua giao diện trước, tester xem request giao diện gửi rồi gọi lại đúng thao tác đó bằng cookie của thành viên/người ngoài. Ở `member-publishes`, đợi lần xuất bản của biên tập xong và để biên tập sửa một tài liệu trước khi thành viên thử, để lời từ chối không thể đến từ "đang xuất bản" hay "nội dung không đổi".
- Chat dùng LLM theo kịch bản: câu trả lời cố định có trích dẫn `[1]`, nên trích dẫn chỉ cho thấy tên tài liệu khi chọn đúng bộ làm nguồn (bộ vừa xuất bản) trong chat. Embedding giả 4 chiều nên mọi câu hỏi đều ra cùng kết quả tìm kiếm trong bộ đã chọn.
- Mục `rollback-and-chat-answers`: tên tài liệu thay đổi giữa hai bản là thứ duy nhất tester dùng để phân biệt bản nào đang được trích.
