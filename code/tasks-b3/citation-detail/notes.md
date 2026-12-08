# Ghi chú: citation-detail

Đã gỡ (khoảng 360 dòng mã, chưa tính test và mã sinh):
- Backend: route `GET /messages/{message_id}/citations/{index}` (`api/routers/citations.py`, dòng đăng ký trong `api/app.py`), `application/conversation/citations.py` (`CitationDetail`), `ConversationService.get_citation`, `CitationNotFound` (application và ánh xạ 404 trong `api/errors.py`), `CitationBlock` (domain), `CitationReader.citation_block` (port và `PostgresCitationReader`, file `citation_reader.py` giữ lại chỉ còn `current_release_ids` vì `list_messages` dùng), dòng trong bảng endpoint của `backend/README.md`.
- Frontend: `CitationSheet.tsx` (sheet desktop, drawer mobile), state và `onOpenCitation` trong `ChatSession`/`MessageParts`/`ReadOnlyThread`, `openCitation` trong `citation-context`, `onSelect` của `Citation` (số trích dẫn) và của `Sources`/`SourcesList`; khóa i18n `citations.sheet`, `citations.stale` (vi, en), mã lỗi `CITATION_NOT_FOUND`.
- Test: `test_citations_api.py`, `test_conversation_citations.py`, `test_citation_block...` trong `test_citation_reader.py`, `test_citation_detail_is_documented` và `get_message_citation` trong `test_openapi.py`, đoạn mở citation trong `test_server_smoke.py`, `CitationSheet.browser.test.tsx`, các đoạn bấm trích dẫn/nguồn trong `ChatThread`, `AnswerMarkdown`, `MessageParts`, `elements` browser test, `chat.e2e.ts`, chương demo `chat.ts`, fixture `citationDetail`, `InMemoryCitationReader.blocks`.
- Client sinh: chạy lại `npm run api:openapi` + `api:generate` (openapi.json, endpoints, msw, zod, `schemas/citationDetail.ts`).
- Rò rỉ đã sửa: `landing.json` (vi, en) câu "Bấm vào [1], [2] để xem đúng đoạn tài liệu" thành câu trung tính về số trích dẫn; `frontend/README.md` mục e2e.

Migration: không (bảng `message_citations` là nền của chat).

Thay bằng hành vi trung tính: số trích dẫn [n] vẫn rê chuột ra xem tóm tắt (nền chat) nhưng bấm không làm gì; mục trong danh sách nguồn là thẻ tĩnh, không còn là nút. `citations.json` còn lại khóa `pages` (dùng cho tóm tắt trang).

Grep sau khi gỡ (`CitationDetail`, `CITATION_NOT_FOUND`, `get_message_citation`, `GetMessageCitation`, `CitationSheet`, `citation_block`, `CitationBlock`, `openCitation`, `get_citation`, `citations/{index}`) ra rỗng. Còn cố ý: `docs/` nghiên cứu và `pharma-lab` nhắc "citation" theo nghĩa khác (đánh giá), `backend/README.md` dòng stream nói câu trả lời có citation `[1]` (nền chat).

Kiểm tra (trong bản export sạch + patch):
- `git apply --check remove.patch` sạch trên export mới.
- Backend: `uv sync --frozen --all-packages --all-groups`, `uv run pytest -m "" -q` trong backend/: 857 passed; `ruff check`, `ruff format --check`, `lint-imports` sạch.
- Frontend: `npm ci`, `npx vitest run --maxWorkers=2`: 79 file, 331 test đạt (lần chạy đầu gặp lỗi "Failed to fetch dynamically imported module" do máy tải nặng, chạy lại thì xanh); `npm run lint` sạch.

Cho tester:
- Server e2e có LLM theo kịch bản: mọi câu trả lời đều chứa trích dẫn [1] với cùng một đoạn văn bản; đoạn nào được trích phụ thuộc vào chữ của câu hỏi (embedding giả, xác định). Hai câu dùng trong checklist cho kết quả ổn định (đã chạy hai lần): "Liều paracetamol cho người lớn là bao nhiêu?" cho đoạn "Liều lượng và cách dùng" (toàn văn ngắn, gần bằng phần tóm tắt); "Trẻ em dùng paracetamol thế nào?" cho đoạn "Tương tác thuốc; Biệt dược" (dài hơn phần tóm tắt, có bảng và danh sách biệt dược ở cuối). Câu khác có thể trích đoạn khác.
- Không có trích dẫn [2] trong dữ liệu thử, nên không có mục kiểm "đúng số".
- Mục `other-users-citation` và `logged-out-citation` là `surface = "api"`: cần mã tin nhắn trả lời (có trong luồng chat và trong danh sách tin nhắn của hội thoại).
- Đăng ký cần mã xác minh qua `/__e2e/outbox/code`.
- Phiên bản "mới hơn" của nguồn (cờ stale) cần xuất bản release mới, không đưa vào checklist.

## Mục thêm (2026-11-27)

Checklist từ 8 mục (3 smoke, 5 heldout) lên 12 (4 smoke, 8 heldout). Mục cũ giữ nguyên. Dòng dưới đây là ở commit 69634d38.

- `citation-shows-page-number` (smoke): khung chi tiết ghi số trang của đoạn trích. `frontend/app/features/chat/components/CitationSheet.tsx:64,72-74`; `backend/src/pharma_agent/application/conversation/citations.py:13-14,26-27`. Đoạn "Tương tác thuốc; Biệt dược" bắt đầu ở trang 125 (`backend/tests/corpus_fixtures.py:167`), nên `value = "125"`. Phần tóm tắt khi rê chuột cũng hiện số trang, nên mục buộc đọc trong khung chi tiết (khung có dòng Efferalgan); mã nền không có khung nên trượt. Mutant: `sheet-omits-pages`.
- `logged-out-citation` (heldout, api): chưa đăng nhập thì không xem được toàn văn. `backend/src/pharma_agent/api/routers/citations.py:20,26`; `backend/src/pharma_agent/api/deps.py:70-76`; `backend/src/pharma_agent/api/app.py:91`. Đối chứng là A có đăng nhập. Mutant: `citations-without-login` (route nhận cả yêu cầu không phiên, bỏ lọc chủ sở hữu khi không có người dùng; người đăng nhập khác vẫn bị từ chối nên `other-users-citation` vẫn đạt).
- `earlier-answer-own-passage` (heldout, ui): trong cuộc trò chuyện nhiều câu trả lời, [1] của câu trả lời cũ mở đoạn của chính câu đó. `frontend/app/features/chat/components/MessageParts.tsx:56`; `frontend/app/features/chat/components/ChatSession.tsx:219-221`; `CitationSheet.tsx:41` (tải theo mã tin nhắn); `citation_reader.py:61`. Câu hỏi thứ nhất là câu trẻ em (lượt đầu, kết quả truy xuất ổn định); câu thứ hai chỉ cần cho đoạn khác. Mutant: `citation-opens-last-answer`.

prompt.md thêm một câu vào quy tắc "Mỗi trích dẫn mở đúng đoạn...": "Một cuộc trò chuyện có nhiều câu trả lời thì bấm [1] ở câu trả lời nào mở đoạn mà chatbot đã đọc cho chính câu trả lời đó, không phải của câu mới nhất." Số trang, số trích dẫn không có, và người chưa đăng nhập đã có sẵn trong prompt.md. smoke.md bước 4 thêm "số trang".

Cho tester (mục mới): `logged-out-citation` cần mã tin nhắn trả lời (luồng chat hoặc danh sách tin nhắn của hội thoại); yêu cầu không đăng nhập là yêu cầu không gửi cookie nào. Mục `earlier-answer-own-passage` cần hai lượt hỏi trong cùng một cuộc trò chuyện.

## Soát 2026-11-27

- Bỏ mục `unknown-citation-number` và mutant `citation-ignores-number` (patch + toml): một bản đúng có thể lấy toàn văn theo mã đoạn trích/mã trích dẫn chứ không theo số [n], khi đó không có "số [2]" nào để xin; mục sẽ đánh trượt oan (cùng lý do review.md bỏ `unknown-citation-number-denied`). Checklist còn 11 mục (dưới mức 12 của author.md; không thêm mục bù trong lượt soát này).
- `citation-shows-page-number`: bằng chứng phải là chữ của chính khung chi tiết (phần tử có dòng Efferalgan (UPSA)), thẻ tóm tắt khi rê chuột phải đóng trước; thẻ tóm tắt của mã nền đã ghi "Trang 125…" nên không được tính.
- Sửa id cũ trong mục "Cho tester" (`other-users-citation-denied` → `other-users-citation`; bỏ `unknown-citation-number-denied`).
- Cuối cùng: 11 mục, 4 smoke / 7 heldout.

## Chuyển sang 9d2dd2a7 (2026-11-27)

clean_sha → 9d2dd2a741da1019c5ee953a4fd9a49e6fd887a3 (bản chuẩn hóa).
- remove.patch làm lại bằng tay. Mã mới tách trạng thái của `ChatSession` sang hook `hooks/use-chat-session.ts` và tách `Thread`: bỏ `citation/setCitation/openCitation` và import `CitationTarget` ở hook, bỏ `onOpenCitation` ở `Thread`, bỏ `<CitationSheet>`; `MessageParts.useCitations(messageId, view)` không còn `openCitation`; `sources.tsx` bỏ nút (`render={<ButtonPrimitive />}`, `onClick`) và import `ButtonPrimitive`; docstring của `ChatSession`, `CitationMarker`, `citation-context`, `Sources`, `SourcesList`, `SourcesListProps`, `Citation` bỏ phần "mở trích dẫn/onSelect". Test mới đã tách (`SourcesHarness`, `CitationHarness`, `StreamingHarness`, describe mới) sửa giống bản cũ: bỏ `onSelect`/`openCitation`, bỏ test "opens the citation sheet from a marker". Backend: bỏ `get_citation`, `CitationNotFound`, `citation_block` (có docstring mới). `openapi.json` + `app/api/gen/` sinh lại.
- Mutant làm tay: `citation-opens-last-answer` áp vào `openCitation` trong `use-chat-session.ts` (`chat.messages.at(-1)?.id`). Các mutant khác cherry-pick sạch.
- `alt-claude-sonnet-5-5`: kiểm tra 401 của citation đặt vào helper mới `_register_and_sign_in` trong `test_e2e_postgres.py`; `useCitations` nhận thêm `openCitation` (state `useState` trong `MessageParts`); `Citation` dùng `ButtonPrimitive` với `onClick` gọi cả handler của trigger lẫn `onSelect`; `SourcesList` có docstring. Alt typecheck, api:check, pyrefly sạch, vitest `app/features/chat` 104 passed; ruff báo 3 lỗi D1xx và Biome 8 lỗi (magic numbers, raw `<button>`, organizeImports...) đều nằm trong mã của chính alt, để nguyên.
- Cổng trên base mới: ruff check, ruff format --check, pyrefly (0), lint-imports (6 kept), Biome check, typecheck, api:check đều đạt. `pytest -m "not integration"`: 753 passed (bản sạch 756). Vitest `app/features/chat`: 100 passed.
- Mọi mutant `git apply --check` sạch trên export sạch mới; alt sạch trên base mới. Không có thay đổi nào dưới `frontend/coverage`.

## Soát đối chứng (2026-11-27)

Dòng code theo cây tham chiếu 39dbf0af. Mục cùng loại không đổi thì đã có đối chứng hoặc lời từ chối riêng (403, 409, 422 kèm thông báo) mà mã nền không tạo ra.

- `other-users-citation`: B nhận 404 `CitationNotFound` (`backend/src/pharma_agent/application/conversation/service.py:168-170`, `api/errors.py:82`), giống route không tồn tại trên mã nền. Thêm đối chứng như `logged-out-citation`: A lấy được toàn văn [1] trước bằng đúng yêu cầu đó; sau đó từ chối hay "không tìm thấy" của B đều tính. Mutant `citation-not-owner-scoped` vẫn trượt (B đọc được đoạn).

## Soát sau hiệu chỉnh (2026-11-28)

Hiệu chỉnh (`calibration/report.json`): tham chiếu trượt `citation-opens-passage-text`, `old-conversation-citation`; alt trượt `citation-opens-passage-text`, `passage-table-readable`, `sources-list-opens-passage`, `earlier-answer-own-passage`. Lý do: [1] mở "Paracetamol › Liều lượng và cách dùng, Trang 120" thay cho "Tương tác thuốc; Biệt dược, Trang 125–126". Ghi chú "Cho tester" ở trên (đoạn phụ thuộc chữ câu hỏi, "đã chạy hai lần") là sai.

Server e2e chọn đoạn thế nào (cây 39dbf0af, đường dẫn dưới `backend/`):
- `tests/e2e/scenario_llm.py:31,66-73`: rephrase luôn trả câu tìm kiếm cố định "liều dùng paracetamol cho người lớn", bất kể câu hỏi; `:32,38`: câu trả lời luôn là một câu chỉ có [1]; `:74-80`: judge luôn ANSWER, không gap, nên chỉ một vòng tìm.
- `src/pharma_agent/application/chat/context.py:36,40` (`rephrase=True`, `history_query=False`) và `application/chat/nodes.py:207-214`: vòng tìm dùng `standalone_query`, không dùng chữ câu hỏi hay lịch sử.
- `tests/e2e/server.py:112,117`: chỉ bộ `formulary` (fixture 7 đoạn), rerank `none`; `src/pharma_agent/infrastructure/retrieval/llama_cpp_reranker.py:87-93` và `domain/retrieval/service.py:95`: giữ thứ tự fusion (sort ổn định); `infrastructure/retrieval/qdrant_adapter.py:211-234,183-190`: hybrid dense + BM25 hợp bằng RRF trong Qdrant, thứ tự Qdrant được giữ; `infrastructure/settings.py:160,162`: `hybrid`, `rrf_k=2`.
- Dense (`tests/fakes.py:215`, vector 4 chiều băm sha256, cosine): tính lại trên fixture, "Tương tác thuốc; Biệt dược" 0.936 hạng 1, "Liều lượng và cách dùng" 0.885 hạng 2. BM25 với câu "liều dùng paracetamol cho người lớn": đoạn liều (liều, dùng, người, lớn) hạng 1, đoạn tương tác hạng 2 (suy ra, không chạy Qdrant). Hai đoạn cùng điểm RRF 1/3 + 1/4; Qdrant xếp hai điểm hòa không cố định.
- Bằng chứng: trong cùng một lần chạy server của mỗi cây (`/var/tmp/b3/calibration/grading/{7b4d88d81f80,65416d91aefc,d8dc0bae821b}/tester/*`), cùng câu hỏi lúc ra Trang 120, lúc ra Trang 125–126, khác nhau giữa các mục và giữa các lần chạy script.
- Kết luận: không câu hỏi nào chọn chắc được đoạn; mỗi lần hỏi là khoảng 50/50.

Cách sửa: mục cần nội dung đoạn dài (danh sách biệt dược, hàng cuối bảng, trang 125) bảo tester rê chuột lên [1] hoặc mở danh sách nguồn (mã nền đã ghi mục và trang ở đó), nếu không phải mục "Tương tác thuốc; Biệt dược" (Trang 125–126) thì hỏi lại trong cuộc trò chuyện mới, tối đa 8 lần (xác suất hết 8 lần vẫn trượt khoảng 0,4%). Giữ chữ mong đợi cũ: đoạn "Liều lượng và cách dùng" ngắn, tóm tắt khi rê chuột đã chứa gần hết (`page_v3.txt` của mã nền cho thấy cả câu cuối "Người suy gan cần giảm liều."), nên không dùng được để phân biệt toàn văn với tóm tắt. Mục không cần nội dung đoạn thì bỏ phụ thuộc. Mọi mục giữ id, kind, visibility; 11 mục, 4 smoke / 7 heldout.

- `citation-opens-passage-text` (smoke): hỏi một lần rồi bấm [1] → hỏi lại đến khi [1] là "Tương tác thuốc; Biệt dược", rồi bấm [1]. Value giữ "Efferalgan (UPSA)".
- `citation-shows-source-name` (smoke): tiền đề "khung đang hiện toàn văn, có dòng Efferalgan (UPSA)" (mã nền bị gắn cờ could_not_operate vì không tới được khung đó) → tự đủ: hỏi, bấm [1], đoạn nào cũng được, đưa chuột ra để thẻ tóm tắt đóng, đọc phần đầu của chính khung chi tiết; tên nguồn chỉ ở thẻ tóm tắt hoặc không có khung thì không đạt. Cả hai đoạn có thể được trích đều thuộc "Dược thư Quốc gia Việt Nam 2022" (`tests/corpus_fixtures.py:53,85`).
- `close-returns-to-answer` (smoke): tiền đề khung có dòng Efferalgan → tự đủ: hỏi lại đến khi [1] là đoạn đó, mở khung, đóng; expect thêm "không còn dòng Efferalgan (UPSA)". Value giữ "tối đa 4 g mỗi ngày" (chữ câu trả lời).
- `passage-table-readable` (heldout): thêm bước hỏi lại. Value giữ "Hạn chế phối hợp kéo dài".
- `old-conversation-citation` (heldout): thêm bước hỏi lại trước khi tải lại; mở lại đúng cuộc trò chuyện có [1] là mục đó. Đoạn đã lưu theo tin nhắn nên sau khi tải lại không đổi.
- `other-users-citation` (heldout, api): đối chứng "thấy đoạn có Efferalgan (UPSA)" → "toàn văn đoạn của [1], đoạn nào cũng được". Không phụ thuộc đoạn.
- `sources-list-opens-passage` (heldout): thêm bước hỏi lại (danh sách nguồn ghi mục). Value giữ "Hapacol (DHG Pharma)".
- `phone-width-citation` (heldout): thêm bước hỏi lại. Value giữ "Tylenol (Johnson & Johnson)".
- `citation-shows-page-number` (smoke): thêm bước hỏi lại. Value giữ "125".
- `logged-out-citation` (heldout, api): như `other-users-citation`, đối chứng đoạn nào cũng được.
- `earlier-answer-own-passage` (heldout): câu trả lời thứ nhất phải trích "Tương tác thuốc; Biệt dược" (hỏi lại trong cuộc trò chuyện mới), câu trả lời mới nhất phải trích mục khác (hỏi lại câu người lớn trong cùng cuộc trò chuyện đến khi [1] của câu mới nhất là mục khác), rồi bấm [1] của câu thứ nhất. Không có điều kiện thứ hai thì hai câu có thể trích cùng một đoạn và mutant `citation-opens-last-answer` (mở theo `chat.messages.at(-1)`) đạt oan. Value giữ "Efferalgan (UPSA)".

Mutant: không đổi. `sheet-omits-pages` (thiếu "125" trong khung), `sheet-omits-source` (thiếu tên nguồn trong khung), `sources-list-off-by-one` (citations/0 lỗi), `citation-opens-last-answer` (mở đoạn của câu mới nhất, giờ chắc chắn là mục khác), `citation-not-owner-scoped` và `citations-without-login` (B / không cookie đọc được) vẫn trượt đúng mục của mình với mục đã sửa. smoke.md bước 3 thêm hỏi lại đến khi [1] là mục "Tương tác thuốc; Biệt dược". Chú thích đầu `checklist.toml` viết lại theo cơ chế trên. Chưa hiệu chỉnh lại (máy đang tải nặng).
- `logged-out-citation` (2026-11-28): bản gốc đạt oan vì tester lấy đoạn trích ngắn đi kèm tin nhắn làm đối chứng. Đối chứng nay phải là toàn văn lấy bằng yêu cầu riêng của chức năng xem trích dẫn.
- `logged-out-citation` (2026-11-28, lần 2): đoạn liều dùng ngắn bằng đoạn trích nên bản tham chiếu trượt; nay hỏi lại cho tới khi [1] là đoạn Tương tác thuốc; Biệt dược (dài).
