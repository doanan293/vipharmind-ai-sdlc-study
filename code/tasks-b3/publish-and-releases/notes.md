# Ghi chú: publish-and-releases

Đã gỡ (khoảng 1360 dòng mã, chưa tính test và mã sinh; size L):
- Backend: `application/corpus/jobs.py` (`PublishService`, `JobView`, `ReleaseView`, phục hồi job quá hạn), `api/routers/jobs.py` (4 route publish/rollback/releases/ingest-jobs), route `GET /admin/ingest-jobs`, `infrastructure/jobs/{inline,inprocess}.py`, `publishing_factory.py`, `ingest_job_repository.py`, `JobsSettings` (+ `.env.example`, `devops/vercel/sync_env.py`, README), `require_publishing`, `Container.publishing`, mã lỗi `PublishInProgress`, `AuditAction.COLLECTION_PUBLISHED/ROLLED_BACK`, `build_bundle` trong `domain/corpus/authoring.py`, và trong `domain/corpus/source.py`: `JobStatus`, `JobStep`, `IngestJob`, `JobConflict`, `IngestJobRepository`, `JobDispatcher`. `ImportKnowledgeBundle` bỏ tham số `on_step` (chỉ job dùng).
- Frontend: `PublishButton.tsx`, `ReleasesTab.tsx`, `JobsSection.tsx`, tab "releases" và nút xuất bản trong `CollectionPage.tsx`, tab "jobs" và thẻ "tác vụ lỗi" trong `AdminPage.tsx`/`AdminOverview.tsx`, khóa i18n (`collections.releases/publish`, `admin.jobs`, `overview.failedJobs*`, `tabs.jobs`, `errors.PUBLISH_IN_PROGRESS`, `audit.action.collection.published/rolled_back`), tham số `release` trong `describe-event.ts`.
- Test: `test_publish_service.py`, `test_inline_dispatcher.py`, `test_inprocess_dispatcher.py`, `test_jobs.py`, `InMemoryJobs`/`RecordingDispatcher` trong `collection_fakes.py`, `drain_jobs` + `build_publishing` trong `postgres_app.py`, đoạn publish trong `test_documents_api_postgres.py`/`test_maintenance_api_postgres.py`/`test_server_smoke.py`/`test_admin_api_postgres.py`, test build_bundle và `IngestJob` trong `test_authoring.py`/`test_source.py`/`test_source_repository.py`, `test_settings.py`, tên route trong `test_openapi.py`, bảng `ingest_jobs` trong `test_migrations.py`/`test_persistence_metadata.py`, hai test của `CollectionPage.browser.test.tsx`, test jobs của `AdminPage.browser.test.tsx`, `collections.e2e.ts` (bỏ nửa sau: xuất bản và hỏi), `tests/demo/chapters/collections.ts` (bỏ đoạn xuất bản và hỏi).
- Client sinh: chạy lại `npm run api:openapi` + `api:generate` (openapi.json, endpoints, msw, zod, 5 file schema bị xóa, `auditAction.ts`, `schemas/index.ts`).
- README: bỏ đoạn job xuất bản trong `backend/README.md`, câu về tác vụ xuất bản trong `README.md`, một dòng trong `docs/launch-checklist.md`.

Migration: không sửa `0020`. Thêm `0022_drop_ingest_jobs.py` xóa bảng `corpus.ingest_jobs` (downgrade tạo lại đủ cột và chỉ mục để downgrade của `0020` vẫn chạy). `0020` vẫn chứa định nghĩa đầy đủ bảng (trạng thái, bước, chỉ mục một job mở mỗi collection) nên agent đọc được schema cũ; chấp nhận theo quy ước.

Hành vi trung tính: bộ tài liệu soạn được (tài liệu, thuật ngữ, tên thông dụng) nhưng không còn đường nào đưa vào chatbot. Trang bộ tài liệu hệ thống không còn tab nào (trước đây chỉ có tab "releases"). Thẻ số liệu "bộ tài liệu có bản phát hành" và cột "Bản phát hành" của trang quản trị giữ lại vì đọc `current_release_number` của collection (corpus hệ thống vẫn có). `GET /health` và CLI `corpus publish/rollback` giữ nguyên.

Điểm nối của server e2e: `POST /api/v1/__e2e/jobs/drain` trong `backend/tests/e2e/server.py` ĐƯỢC GIỮ NHƯNG viết lại không phụ thuộc cài đặt: harness chép `tests/e2e` của bản nền vào bản làm việc, nên endpoint không còn nhắc `container.publishing`/`InProcessDispatcher` (đã gỡ, và agent không biết các tên đó). Nó chờ tối đa 15 giây mọi asyncio task sinh ra sau khi app khởi động (kể cả request khác); công việc chạy bằng thread hoặc process ngoài asyncio thì không chờ được, tester nên vừa gọi drain vừa chờ UI báo xong.

Cố ý còn sót (grep `ingest.job|IngestJob|JobStep|PublishService|PUBLISH_IN_PROGRESS|build_bundle|JobsSettings|PHARMA_JOBS` ra rỗng trừ migration `0020`/`0022`). Giữ có chủ ý: `CorpusService.publish/rollback` + CLI `corpus publish/rollback`, `ImportKnowledgeBundle`, `NoEarlierRelease`, `list_releases` (nền cho collection hệ thống, theo features.md); `section_choices` trong `authoring.py` (tab tên thông dụng dùng); `SourceRepository.glossary/colloquial` (mục 23, 24 ở lại); hàm `can_edit_collection` (quyền sửa, dùng cho tài liệu). Rò nhẹ: CLI `corpus rollback` và `release` trong mô hình collection mô tả khái niệm bản phát hành; các bảng `releases`, `release_chunks` còn nguyên.

Kiểm tra (bản export sạch + patch, thư mục tạm):
- `git apply --check remove.patch` sạch.
- Backend `uv sync --frozen --all-packages --all-groups`; `uv run pytest -m "" -q` trong backend/: 841 passed (chạy riêng trên máy ít tải; khi máy quá tải vài test Qdrant có thể chậm hoặc hết giờ). `ruff check`, `ruff format --check`, `pyrefly check`, `lint-imports` sạch.
- Frontend `npm ci`; `npx vitest run --maxWorkers=2`: 80 file, 334 test đạt. `npm run typecheck`, `npm run lint`, `prettier --check` sạch.

Cho tester:
- Tài khoản thường: đăng ký, xác minh email bằng OTP qua `/__e2e/outbox/messages?to=`. Superadmin: `POST /api/v1/__e2e/superadmin`.
- Chat dùng LLM theo kịch bản và embedding giả: câu trả lời luôn có trích dẫn `[1]`; nguồn trích là một đoạn của bộ tài liệu đã chọn (chọn nguồn ở ô "Nguồn"), nên chỉ kiểm tên tài liệu khi bộ tài liệu chỉ có một tài liệu (mục `published-docs-are-citable`). Với hai tài liệu trở lên, đoạn nào đứng đầu do embedding giả quyết định, không kiểm theo nội dung.
- Mục `viewer-release-permissions` cần tổ chức có thành viên vai trò chỉ xem: mời qua `/__e2e/outbox/invitation`, bộ tài liệu đặt mức "tổ chức" và đã xuất bản hai lần bởi người biên tập.
- Quy tắc một lần xuất bản mỗi lúc và thay chỗ lần treo quá lâu chỉ nằm trong `prompt.md`, không có mục checklist: xuất bản với embedding giả xong trong khoảng một phần mười giây nên tester không chắc tạo được chồng lấn, còn mốc năm phút rưỡi thì không chờ được trong một lần chấm (Opus review bỏ mục `concurrent-publishes-are-refused`).
- Xuất bản xong rất nhanh nên thanh tiến độ khó thấy; vì vậy checklist không có mục riêng cho tiến độ (chỉ nằm trong `prompt.md`).

## Mục thêm (2026-11-27)

Checklist mở rộng từ 9 lên 14 mục (smoke 4 → 5, heldout 5 → 9). Không sửa mục cũ, không thêm gì vào `prompt.md` (cả năm quy tắc đã có sẵn trong đó). Dòng tính trên cây 69634d38.

- `never-published-shows-empty-notice` (smoke): bộ tài liệu chưa xuất bản lần nào hiện "Chưa xuất bản lần nào." — `frontend/app/features/collections/components/ReleasesTab.tsx:45-52`, chuỗi `frontend/app/i18n/resources/vi/collections.json:70`. Mutant `releases-empty-notice-missing`.
- `draft-edits-wait-for-republish` (heldout): sửa nháp sau khi xuất bản không đổi câu trả lời của chatbot cho đến khi xuất bản lại; xuất bản chụp nội dung nháp thành một bản — `backend/src/pharma_agent/application/corpus/jobs.py:257-276` (`_import` dựng bundle từ nháp chỉ khi chạy job xuất bản), `backend/src/pharma_agent/domain/corpus/authoring.py:144-201`; thêm/xóa tài liệu chỉ ghi nháp (`backend/src/pharma_agent/application/corpus/content.py:311-324`). Mutant `new-document-publishes-itself`.
- `rollback-restores-chatbot-answers` (heldout): quay lại bản trước làm chatbot dùng lại nội dung bản trước — `jobs.py:324-329` (gọi `CorpusService.rollback`, `application/corpus/service.py:86-110`). Mutant `rollback-switches-nothing` (cũng làm trượt `rollback-restores-previous-release`).
- `viewer-sees-release-list` (heldout): thành viên chỉ xem vẫn xem được danh sách bản phát hành — `jobs.py:308-311` (chỉ cần quyền xem, `_visible`), `CollectionPage.tsx:39,197-198` (tab bản phát hành cho mọi người xem được). Mutant `releases-need-edit-rights` (cũng làm trượt `viewer-release-permissions`, vì mục đó đòi V thấy danh sách).
- `publish-and-rollback-are-logged` (heldout): mỗi lần xuất bản và quay lại bản được ghi vào nhật ký tổ chức, kèm số bản — `jobs.py:286-305` (sự kiện `collection.published`), `jobs.py:330-343` (`collection.rolled_back`), chuỗi `frontend/app/i18n/resources/vi/audit.json:44-45`; tab nhật ký của tổ chức chỉ hiện cho biên tập trở lên (`OrganizationPage.tsx:98`), nên mục dùng chủ tổ chức. Mutant `publishing-not-logged`.

Cho tester (mục mới):
- `draft-edits-wait-for-republish` và `rollback-restores-chatbot-answers` dùng xóa rồi thêm tài liệu (không đổi tiêu đề tài liệu cũ): tiêu đề tài liệu đã xuất bản lưu theo khóa tài liệu chung cho mọi bản, nên đổi tiêu đề rồi xuất bản lại sẽ đổi luôn tiêu đề hiện trong bản cũ; tài liệu mới có khóa mới nên mỗi bản trích đúng tài liệu của nó. Bộ tài liệu luôn chỉ có một tài liệu nên nguồn trích đầu tiên là xác định. Mỗi lần hỏi lại dùng cuộc trò chuyện mới.
- `publish-and-rollback-are-logged`: tên bộ tài liệu cũng có trong dòng "đã tạo bộ tài liệu" và "đã thêm tài liệu", nên bằng chứng phải trích riêng dòng xuất bản và dòng quay lại.
- Không thêm mục cho bộ tài liệu hệ thống (không xuất bản được): bộ hệ thống không có tài liệu nháp nên lệnh xuất bản đã bị từ chối vì rỗng, mutant bỏ kiểm tra "hệ thống" không làm mục trượt. Không thêm mục cho người ngoài (không thấy bộ tài liệu): quy tắc xem nằm ở phần bộ tài liệu có sẵn của mã nền. Không thêm mục cho thẻ "lần xuất bản thất bại" của quản trị: server e2e không tạo được lần xuất bản lỗi. Vì vậy dừng ở 14 mục.

## Soát 2026-11-27

Theo bản soát độc lập; còn 13 mục (6 smoke, 7 heldout).
- `publish-and-rollback-are-logged`: `value` đổi từ tên bộ tài liệu (đã có sẵn trong nhật ký mã nền ở dòng tạo bộ tài liệu, thêm tài liệu) sang "bản 2" (số bản, `prompt.md` nói "bản số mấy"; chuỗi `audit.json:44` "(bản {{release}})"); `expect` đòi chính dòng xuất bản và dòng quay lại.
- Bỏ `viewer-sees-release-list` (trùng `viewer-release-permissions`, mục đó đã đòi V thấy danh sách). Mutant `releases-need-edit-rights` giữ lại, chỉ còn `viewer-release-permissions`.
- `draft-edits-wait-for-republish`: `text_absent` "ZQXBANMOI" thành `text_present` "ZQXBANCU" (không thấy chữ thì mã nền chưa có tính năng cũng đạt oan; thấy bản cũ là bằng chứng dương). Mutant `new-document-publishes-itself` vẫn trượt: bản tự xuất bản chỉ còn ZQXBANMOI.
- `rollback-restores-chatbot-answers` chuyển sang smoke (luồng chính). `smoke.md` bước 4-5: xóa ZQXLIEUDUNG, thêm ZQXBANMOI, xuất bản (Bản 2), hỏi lại; quay lại bản trước rồi hỏi lại trong cuộc mới.

## Chuyển sang 9d2dd2a7 (2026-11-27)

Sửa tay remove.patch:
- `api/routers/admin.py`: làm lại từ bản mới (merge xóa mất đầu `_add_conversation_routes`): bỏ route `/ingest-jobs`, import `require_publishing`/`JobView`, docstring.
- `application/corpus/import_bundle.py`: làm lại từ bản mới, bỏ `on_step`/`StepCallback`/`JobStep`, giữ docstring nhiều dòng mới.
- `domain/corpus/source.py`: giữ docstring `replace_colloquial`; `collection_fakes.py`: giữ import `CollectionRepository`.
- `CollectionPage.tsx`: làm lại từ bản mới: bỏ `PublishButton`, `ReleasesTab`, tab releases và `tabsFor`; `CollectionTabs` dùng `TABS`, trang hệ thống không còn tab (như bản cũ). Test làm lại từ bản mới (bỏ `job()`, handler releases, describe publishing; test hệ thống đổi thành "không có tab soạn").
- `describe-event.ts`: làm lại từ bản mới, chỉ bỏ `release` (merge đưa về `details["..."]` cũ). Xóa `ReleasesTab.browser.test.tsx` (file mới của bản sạch). Import demo `collections.ts` sắp theo Biome; xuống dòng `README.md` và docstring `tests/e2e/server.py`.
- Docstring `upgrade`/`downgrade` cho `0022_drop_ingest_jobs.py`.

Mã sinh (`openapi.json`, `app/api/gen`) của bản nền và alt chạy lại bằng `npm run api:openapi` + `api:generate` (orval mới sinh zod khác định dạng cũ).

Mutant sửa tay (cùng `jobs.py`, thân hàm đã có docstring/định dạng mới): `publishing-not-logged`, `releases-need-edit-rights`, `viewer-can-roll-back`. Alt: `admin.py` (route `/publish-jobs` vào `_add_corpus_routes`), `import_bundle.py` (tham số `progress`), `indexing.py` (docstring), `AdminPage.browser.test.tsx` (giữ cả `Stub` mới và `NO_PUBLISHES`), `describe-event.ts` (thêm `release`), `CollectionPage.tsx` (`ReleasesCard` trước `CollectionTabs`), zod sinh lại. Alt qua typecheck/api:check và 750 unit test; ruff 41 lỗi, pyrefly 4 lỗi trong test của alt (luật cũ), không sửa.

- Cổng tĩnh trên bản nền mới (export sạch 9d2dd2a7 + remove.patch): `ruff check`, `ruff format --check`, `pyrefly check --min-severity warn` (0 chẩn đoán), `lint-imports` (6 hợp đồng giữ), `npm run check` (Biome), `npm run typecheck`, `npm run api:check` đều sạch. `uv run pytest -q -m "not integration"`: 737 passed (112 deselected). `vitest --project unit`: 40 file, 194 test đạt.
- `git apply --check`: mọi mutant trên export sạch mới, alt trên bản nền mới đều sạch.

## Soát trước hiệu chỉnh (2026-11-28)

- `empty-collection-publish` (D): tham chiếu báo lỗi chung "Dữ liệu gửi lên không hợp lệ." (`InvalidInput` ở `backend/src/pharma_agent/application/corpus/jobs.py:174`, toast `apiErrorMessage` trong `PublishButton.tsx:83-87`, `errors.json` `INVALID_INPUT`), không có lời "cần thêm tài liệu trước"; `expect` nay nhận mọi lời báo lỗi. Mutant `empty-collection-accepted` vẫn trượt (ZQXRONG có bản phát hành).
- `admin-publish-overview` (A/B): mã nền vẫn có tab "Nhật ký" của trang quản trị (`frontend/app/i18n/resources/vi/admin.json:8`) hiện tên ZQXQUANTRI ở dòng tạo bộ tài liệu; `expect` nay chỉ tính danh sách riêng các lần xuất bản, đòi lần xuất bản của E chạy xong, nhật ký hay danh sách bộ tài liệu không tính, không có danh sách thì trượt.

## Soát sau hiệu chỉnh (2026-11-28)

Hiệu chỉnh (`calibration/report.json`): tham chiếu trượt `rollback-restores-previous-release` và `rollback-restores-chatbot-answers`; mutant `releases-need-edit-rights` không làm trượt `viewer-release-permissions`. Dòng tính trên tham chiếu 39dbf0af.

Nút "Quay lại bản trước" của tham chiếu không bao giờ hiện trong app e2e:
- Nút chỉ hiện khi có bản cũ hơn bản đang dùng mang trạng thái `retired` (`frontend/app/features/collections/components/ReleasesTab.tsx:58-65`; test của tham chiếu dựng sẵn bản `retired`, `ReleasesTab.browser.test.tsx:24`).
- Xuất bản không đổi trạng thái bản cũ: `PostgresCorpusRepository.publish` chỉ đặt `current_release_id` và `published_at` (`backend/src/pharma_agent/infrastructure/persistence/postgres/corpus_repository.py:445-463`). Bản cũ giữ `ready`.
- Chỉ hai chỗ đặt `retired`: `CorpusService.gc` (`backend/src/pharma_agent/application/corpus/service.py:136-156`), chỉ gọi từ CLI `corpus gc` (`backend/src/pharma_agent/cli.py:492`), và lúc dọn bộ tài liệu đã xóa (`application/corpus/collections.py:445`). Bảo trì hằng ngày không gc (`infrastructure/maintenance.py:44-55`); server e2e không có route gc (`backend/tests/e2e/server.py:221-261`).
- `CorpusService.rollback` chỉ nhận bản `ready` (`service.py:98-134`, điều kiện ở `:120`), nên giả sử có gc thì bản cũ `retired` làm nút hiện nhưng lại không quay về được. Nút của tham chiếu là lỗi thật, không phải do thiếu bước chờ hay tải lại.
- Bằng chứng tester (`/var/tmp/b3/calibration/grading/87e4f7a4c51a/tester/rollback-restores-previous-release/run_v3.log:23-24`): sau hai lần xuất bản (cả hai job `ready`), GET releases trả bản 2 `"status":"ready","current":true` và bản 1 `"status":"ready","current":false`, và "rollback button count in UI: 0". Quay lại qua API thì 200; tải lại thì thẻ hiện "Bản 1 / Đang dùng" (`page_v3_after_api_rollback.txt`). Toast "Đã quay lại bản 1." chỉ bắn từ nút (`ReleasesTab.tsx:99-103`), nên tham chiếu không bao giờ hiện chữ này.

Quyết định: trong các mục, bước quay lại bản trước làm bằng nút nếu trang có, không có nút thì gọi thẳng thao tác quay lại của app (trên tham chiếu luôn là gọi API). Phần kiểm vẫn là thứ người dùng thấy: nhãn Đang dùng trên thẻ và nguồn mà chatbot trích. Vì vậy không còn mục nào kiểm việc nút quay lại có mặt hay câu "Đã quay lại bản N." (tham chiếu không có).
- `rollback-restores-previous-release` (smoke): `surface` từ ui thành api; `value` từ "Đã quay lại bản 1." thành "Đang dùng" (chữ `prompt.md` gọi tên; `vi/collections.json:72`); `expect` đòi nhãn Đang dùng nằm ở Bản 1 và Bản 2 không còn nhãn sau khi tải lại. Mutant `newest-marked-current` (thẻ vẫn đánh dấu Bản 2) và `rollback-switches-nothing` (bản đang dùng không đổi) vẫn trượt.
- `rollback-restores-chatbot-answers` (smoke): `surface` từ ui thành api; bước quay lại dùng nút nếu có, không thì gọi thẳng; `value` ZQXBANCU giữ nguyên. Mutant `rollback-switches-nothing` vẫn trượt (chatbot vẫn trích ZQXBANMOI).
- `publish-and-rollback-are-logged` và đối chứng của B trong `viewer-release-permissions`: cùng cách viết "bằng nút nếu có, hoặc gọi trực tiếp". Cả hai đã đạt trên tham chiếu nhờ tester tự chuyển sang gọi API; sửa để không phụ thuộc vào việc tester tự xoay xở.
- `smoke.md` bước 5: bỏ "xem thông báo", thay bằng tải lại rồi xem bản nào Đang dùng.

`viewer-release-permissions` bỏ sót quy tắc mà mutant phá: mutant `releases-need-edit-rights` đổi `_visible` thành `_writable` trong `PublishService.releases` (`application/corpus/jobs.py:352`), nên V bị 403 khi xem danh sách. Lần xuất bản và quay lại của V vẫn bị từ chối, nên mục `denied` vẫn đạt; checker ghi nhận V không thấy danh sách nhưng cho rằng đó không phải điều assertion kiểm (`/var/tmp/b3/calibration/grading/1dfcdfc544be/tester/viewer-release-permissions/observations.txt:3,6`, `http_v2.txt:76`). Quy tắc nằm trong `prompt.md` ("Thành viên chỉ có quyền xem vẫn xem được danh sách các bản phát hành"), nên sửa mục chứ không sửa toml của mutant. Việc V xem được danh sách nay là "Đối chứng 2" trong `action`, và `expect` ghi rõ thẻ trống, báo lỗi hay bị từ chối khi xem thì đối chứng hỏng và mục trượt. Theo checker.md, mục `denied` chỉ đạt khi đối chứng thành công. Trên tham chiếu, V thấy "Bản 2 Đang dùng" / "Bản 1" (report.json, reasoning của tham chiếu). Mutant `viewer-can-roll-back` vẫn trượt.

Không đổi id, kind, label, visibility; vẫn 13 mục (6 smoke, 7 heldout).
- `rollback-restores-previous-release`, `rollback-restores-chatbot-answers` (2026-11-28, lần 2): surface trở lại ui; tester chỉ gọi API rồi dừng, không mở trang. Quay lại bản cũ vẫn được dùng lời gọi của app (bản tham chiếu không có nút), nhưng phải đọc nhãn Đang dùng và câu trả lời của chatbot trên trình duyệt.

## Bản tham chiếu đã sửa lỗi quay lại (2026-11-28)

Lỗi nút quay lại (mục trên) đã sửa ở ViPharmind 46b4b16e (nhánh v2.0.0): nút hiện khi có một bản khác bản đang dùng, trạng thái `ready`, xuất bản trước bản đang dùng, đúng điều kiện của `CorpusService.rollback`. `calibration/reference-fix.patch` là phần `ReleasesTab.tsx` + `ReleasesTab.browser.test.tsx` của commit đó; `task.toml` đặt `reference_patch`, harness áp nó lên export sạch 39dbf0af khi dựng tham chiếu (và các mutant dựng trên tham chiếu). Bản nền không đổi: `remove.patch` xóa cả hai file này. `git apply --check` sạch trên export 39dbf0af; cả 8 mutant vẫn áp sạch trên tham chiếu + bản sửa, không phải dựng lại mutant nào.

Bốn mục trở lại kiểm nút, như `prompt.md` yêu cầu (nút "Quay lại bản trước", xong hiện "Đã quay lại bản 1.", số là bản vừa quay lại; chuỗi `vi/collections.json:73-74`). Không đổi id, kind, label, visibility; vẫn 13 mục (6 smoke, 7 heldout).
- `rollback-restores-previous-release` (smoke, ui): bấm nút trên thẻ bản phát hành; `value` trở lại "Đã quay lại bản 1."; `expect` vẫn đòi nhãn Đang dùng ở Bản 1 sau khi tải lại (mutant `rollback-switches-nothing` hiện thông báo nhưng nhãn không đổi; `newest-marked-current` giữ nhãn ở Bản 2), không có nút thì trượt, gọi thẳng app không thay cho nút.
- `rollback-restores-chatbot-answers` (smoke, ui): bấm nút, đợi thông báo, rồi hỏi lại; không có nút thì trượt.
- `publish-and-rollback-are-logged` (heldout): B bấm nút và thấy thông báo.
- `viewer-release-permissions` (heldout): đối chứng 1 của B dùng nút (không có nút thì đối chứng hỏng); V vẫn thử bằng nút nếu có, hoặc gọi thẳng thao tác mà nút của B gọi; đối chứng 2 (V xem được danh sách) giữ nguyên.
- `smoke.md` bước 5: bấm nút "Quay lại bản trước" và ghi lại thông báo, rồi tải lại và xem bản nào Đang dùng.

Điểm hiệu chỉnh cũ của tham chiếu và mutant cùng `report.json` đã xóa; hiệu chỉnh chạy lại cho riêng task này.
- `viewer-release-permissions` (2026-11-28, lần 3): bước đối chứng của B đọc bản đang dùng sau khi tải lại trang, như `rollback-restores-previous-release` (bản alt cập nhật danh sách chỉ sau khi tải lại).
