# Thiết kế làm lại B3: spec-driven so với vibe coding khi yêu cầu chỉ là một câu

Ngày: 2026-11-25, sửa lớn 2026-11-26 sau phản biện độc lập (Opus) và rà tài liệu (mục 9). Thay toàn bộ bài cũ, kể cả phần phân tích lịch sử
git: không làm lại (chủ dự án, 2026-11-26). Nhóm chưa nộp gì cho thầy (kể cả tên đề tài), nên không có ràng buộc với bài cũ.

Tên đăng ký: *Spec-driven development so với vibe coding khi yêu cầu chỉ là một câu: thực nghiệm có đối chứng
với người dùng giả lập trên dự án ViPharMind* (hướng B3; câu "xây một ứng dụng nhỏ" của đề gợi ý chỉ là ví dụ).

## 1. Vì sao làm lại

Thí nghiệm cũ cho cả hai nhánh cùng một đề chi tiết (có tên hàm, chữ ký, quy tắc): nhánh vibe thực chất đã nhận
một bản spec do người viết, trong khi người vibe ngoài đời chỉ gõ một câu kiểu "làm giúp tôi tính năng phân
quyền" rồi chat sửa. Nhánh spec lại bị cắt bước hỏi lại người dùng và bước duyệt spec.

Thiết kế mới cho cả hai nhánh **cùng một yêu cầu cộc lốc và cùng một ngân sách công người**: nhánh spec dùng công
người để hỏi và duyệt **trước** khi làm, nhánh vibe dùng để chat sửa **sau** khi làm. Mọi nhiệm vụ lấy từ
ViPharMind đã dọn (ra đời sau mốc dữ liệu huấn luyện, không thể bị lộ đề). Thử công bằng; kết quả nào cũng báo cáo.

Chưa có thí nghiệm có đối chứng nào đã công bố so một quy trình spec đầy đủ (Superpowers, Spec Kit, Kiro) với agent
trơn, bắt đầu từ yêu cầu cộc lốc, có người dùng giả lập và judge chạy app thật (rà tài liệu, mục 9). Gần nhất là
Ambig-SWE (ICLR 2026: tương tác làm rõ, không có quy trình spec) và các nghiên cứu plan-trước (Liu và cộng sự 2026;
Fan và cộng sự 2026).

## 2. Câu hỏi nghiên cứu

Câu hỏi chung: cùng một yêu cầu cộc lốc, **quy trình Superpowers** (làm rõ, spec, plan, TDD, tự kiểm) hay **agent
trơn làm ngay rồi sửa theo phản hồi** thì ra đúng ý người dùng hơn, và tốn bao nhiêu? Bài so **quy trình**, không
so mô hình: mọi hiệu số là spec − vibe **trong cùng một mô hình**; không xếp hạng mô hình.

- **RQ1. Độ đúng.** Với cùng ngân sách công người, spec có làm đúng ý người dùng nhiều hơn vibe không? Cho cả hai
  thêm lượt (K = 10) thì vibe có đuổi kịp không?
- **RQ2. Chi phí.** Mỗi cách tốn bao nhiêu công người (số lượt, số chữ người gõ) và bao nhiêu máy (token, thời
  gian, USD), và **chi phí cho một lượt đạt**?
- **RQ3. Chất lượng mã.** Lỗi static analysis, maintainability index, agent có viết test không và độ phủ của test
  đó trên dòng mới.
- **RQ4. Spec thắng nhờ đâu và khi nào.** (a) Nhờ **hỏi làm rõ** hay nhờ **quy trình** (ablation "tùy bạn", mục
  3.3)? (b) Hiệu số thay đổi theo sức mô hình (Haiku so với Sonnet), cỡ nhiệm vụ, nhiệm vụ nặng quy tắc hay không.

**Bốn RQ sau prereg-v2 (chủ dự án, 2026-12-03; thay cách chia ở trên, chi tiết mục 14):**
- **RQ1. Độ đúng lúc người dùng mở app lần đầu (chính).** Spec làm xong so với vibe một phát; kèm theo loại mục (ẩn,
  smoke). H1 một phía, Sonnet.
- **RQ2. Vòng phản hồi và chi phí (mở rộng).** Vibe cần bao nhiêu vòng thử app và sửa để đuổi kịp spec; điểm K = 5
  (phép thử chính của prereg-v2, ghi rõ trong phương pháp) và quỹ đạo qua từng vòng; chi phí công người (mục 14,
  "Chi phí công người") và chi phí máy (token tách input, cache, output; thời gian; USD; chi phí cho một lượt đạt);
  K = 10 (9 nhánh) mô tả.
- **RQ3. Chất lượng code.** Review mù, cổng chất lượng, vi phạm mới, coverage theo luật repo và trên code agent viết,
  agent có viết test không; kiểm độ vững trọng số nghiêng về chất lượng.
- **RQ4. Spec thắng nhờ đâu và khi nào.** Hỏi làm rõ hay quy trình (spec so với ablation); sức mô hình (H2, Haiku so
  với Sonnet); nhiệm vụ nặng quy tắc hay không.

**Phép thử chính, chốt trước khi chạy:** RQ1, Claude Code + Sonnet, K = 5, metric chính (mục 3.6).
- **H1 (một phía): spec đạt nhiều hơn vibe.** Đến từ quan sát thực tế của chủ dự án: khi vibe coding, người dùng
  thường chỉ gõ "Làm chức năng phân quyền giúp tôi" và nhận kết quả tệ.
- **H2 (thăm dò, vì Haiku chỉ 1 lặp):** hiệu số spec − vibe ở Haiku lớn hơn ở Sonnet (Fan và cộng sự 2026: plan giúp mô hình
  yếu nhiều hơn).

Mọi phép so khác là phụ. Báo cáo dồn trọng tâm vào RQ1–RQ2 và RQ4a. RQ3 (chất lượng mã, test, khả năng bảo trì: đúng các tiêu chí đề B3 nêu)
có ít nhất một bảng đầy đủ; RQ4b là mục ngắn (giới hạn 15–20 trang của môn).

### 2.1 Bám thực tế (chủ dự án, 2026-11-26)

- **Yêu cầu cộc lốc như ngoài đời.** Mẫu: "Làm chức năng phân quyền giúp tôi". `brief.md` một câu, không tên hàm,
  không quy tắc, không giá trị chữ; người soát kiểm từng câu theo mẫu này.
- **Chọn nhiệm vụ phân tầng** (chốt trong prereg, không chọn sau khi thấy kết quả): khoảng một nửa nhiệm vụ "nặng
  quy tắc" (phân quyền, vai trò, quyền xem, lời mời, hạn mức), nửa còn lại không; kết quả chính báo cả theo từng
  tầng để việc ưu tiên nhiệm vụ nặng quy tắc không tự nghiêng về spec. Tối thiểu 8 nhiệm vụ vừa và 6 lớn.
- **Nghiên cứu tình huống phân quyền:** một tính năng phân quyền chạy cả hai cách, phân tích định tính chỗ vibe đoán
  sai và spec hỏi đúng (hoặc ngược lại), dùng làm minh họa trong báo cáo và slide.

## 3. Thiết kế thí nghiệm

### 3.1 Bộ nhiệm vụ (chỉ ViPharMind)

Chỉ bắt đầu sau giai đoạn 1 (mục 3.9). **Nhiệm vụ dựng bằng cách gỡ tính năng khỏi bản `clean`** (chủ dự án,
2026-11-26): mỗi nhiệm vụ là một bản sao riêng của `clean` đã gỡ một tính năng (mã nền); code đã gỡ là lời giải
tham chiếu; `clean` giữ nguyên. Ranh giới tính năng lấy từ danh mục tính năng của giai đoạn 1; tính năng lớn được
tách thành tính năng con để đủ số nhiệm vụ. Số nhiệm vụ N là tham số, chốt trong prereg (dự kiến khoảng 20–24).

Mỗi nhiệm vụ có:
- `brief.md` (một câu), `prompt.md` (ý định đầy đủ, chỉ người giả lập thấy);
- `checklist.md`: mục **thao tác → phải thấy**, mỗi mục gắn nhãn **ý người dùng** hoặc **lựa chọn cài đặt**, và
  nhãn **dùng thử** (có trong kịch bản dùng thử, mục 3.3) hoặc **giữ kín** (không bao giờ được nhắc trong phản hồi);
- `smoke.md`: kịch bản dùng thử cố định;
- danh sách test hồi quy (mục 3.6).

**Quy tắc nhãn:** một giá trị chữ chỉ là "ý người dùng" khi người dùng thật biết nó (chữ hiện trên giao diện,
thông báo lỗi người dùng thấy, quy tắc nghiệp vụ). Route, tên trường, hình dạng API, tên hàm, cấu trúc module là
"lựa chọn cài đặt". Opus gắn nhãn, phiên Opus khác soát, phiên thứ ba phân xử chỗ lệch. Checklist viết từ ý người
dùng, không chép từ code tham chiếu.

**Chống lộ đáp án khi gỡ tính năng** (bắt buộc mỗi nhiệm vụ, ghi vào prereg):
- quét phần sót (grep các định danh trong diff tham chiếu, cộng một agent đọc lại): chuỗi dịch, kiểu dữ liệu
  frontend, migration, seed, test còn lại, tài liệu, `AGENTS.md`;
- mã nền phải khởi động được và mọi test hồi quy đạt;
- **mốc "không agent"**: judge chấm chính mã nền; mọi mục "ý người dùng" phải trượt.

Tỉ lệ test và mã phải sửa khi làm sạch được báo như một phát hiện phụ về chất lượng của dự án làm hoàn toàn bằng AI.

### 3.2 Người dùng giả lập

Mỗi lượt có một **người dùng giả lập** (Opus, medium, cố định cho mọi cohort). Opus dễ "quá hợp tác" và lộ ý
định (Sim2Real, COLM 2026; UserLM, ICLR 2026); quy tắc dưới đây theo cách của Ambig-SWE (ICLR 2026).

- Nắm `prompt.md` và nhãn checklist. Không thấy test, không thấy code tham chiếu.
- Mở đầu bằng yêu cầu cộc lốc, giống hệt nhau ở hai nhánh.
- **Duyệt (thiết kế, plan):** chỉ trả lời câu hỏi được đặt rõ trong bản trình bày; không tự sửa hay bổ sung điều
  agent chưa hỏi. Cùng luật áp cho tin "đã xong" của nhánh vibe: chỉ trả lời câu hỏi agent đặt ra. Sửa sai chỉ đến từ
  quan sát khi dùng thử (mục 3.3), giống nhau ở mọi nhánh. Lượng ý định lộ ở lượt duyệt được đo riêng.
- **Chỉ trả lời điều được hỏi.** Thông tin ngoài `prompt.md` thì nói "tôi không biết, bạn tự quyết". Câu hỏi về
  lựa chọn cài đặt trả lời "tùy bạn". Không đọc lại nguyên đề, không chép câu checklist, không nói thông tin chưa ai
  hỏi tới và chưa ai vấp phải khi dùng thử. Spec lấy thông tin bằng câu hỏi, vibe bằng phàn nàn, theo cùng một luật.
- Lời dặn viết một lần, dùng chung cho hai nhánh, chốt trong prereg.

Kiểm soát:
- Opus (phiên riêng) soát toàn bộ hội thoại theo danh sách lỗi cố định (lộ thông tin chưa được hỏi, nói sai ý
  định, bỏ qua câu hỏi) và **đo lượng ý định bị lộ mỗi lượt**; báo theo nhánh; phân tích độ nhạy bỏ các lượt có lỗi.
- Lần kiểm tay của người (mục 3.6) đọc thêm một mẫu hội thoại.
- **Độ nhạy theo người giả lập (hoãn, mục 3.5):** chạy lại phép thử chính trên khoảng 8 nhiệm vụ với gpt-6-luna
  đóng người dùng, nếu còn thời gian.

### 3.3 Hai quy trình và ablation

- **Spec:** HOME sạch **có cài plugin Superpowers thật** (một bản ghim, cùng bản cho mọi cohort). Plugin hoạt động
  suốt lượt chạy: brainstorming (hỏi người giả lập, trình bày thiết kế, xin duyệt), writing-plans, thực thi plan
  bằng TDD, kiểm tra trước khi báo xong. **Người dùng chủ động chạy quy trình như người dùng Superpowers thật**
  (chủ dự án, 2026-11-27, sau khi pilot cho thấy agent chỉ brainstorm rồi code luôn): tin đầu là
  `/superpowers:brainstorming` + đúng câu yêu cầu cộc lốc ở Claude Code; ở Antigravity (không có lệnh gạch chéo) là
  "Use superpowers." + câu đó. Khi agent hỏi có viết spec, plan hay làm luôn, câu trả lời thủ tục cố định là làm đủ
  các bước (không tính lượt). Ablation mở đầu như spec. Mức tuân thủ (skill đã gọi, spec, plan, test đã viết) ghi
  ở `process.json` từng lượt và báo theo nhánh.
- **Vibe:** HOME **trống trơn**: không plugin, không skill, không MCP, không file hướng dẫn toàn cục. Tin nhắn đầu
  chỉ là yêu cầu cộc lốc, không kèm prompt nào (`code/prompts/vibe.md` bỏ). Agent làm ngay.
- **Môi trường, chủ dự án chốt 2026-11-26:** nhánh spec **chỉ có plugin Superpowers**, không thêm skill, plugin,
  MCP hay file hướng dẫn toàn cục nào khác; nhánh vibe không có gì. Bản sao nhiệm vụ dựng từ `clean` bằng
  `git archive`, nên không mang theo `.agents/`, `.claude/skills/` (chỉ có ở máy) và phải xóa thêm
  `docs/superpowers/` cùng mọi đoạn trong `AGENTS.md`, `CLAUDE.md` nói về quy trình hay skill; phần còn lại của hai
  file đó (cách chạy, cấu trúc repo) giữ như nhau cho hai nhánh. Harness kiểm trước mỗi lượt: liệt kê plugin, skill,
  MCP mà agent thấy, khác danh sách cho phép thì không chạy.
- **Ablation "tùy bạn" (chỉ Sonnet, K = 5):** có plugin như nhánh spec, nhưng người giả lập trả lời **mọi** câu hỏi
  làm rõ bằng "tùy bạn" và mọi yêu cầu duyệt bằng "ok, làm đi"; các tin đó tính lượt như nhánh spec. Phản hồi sau khi
  làm như hai nhánh kia. Spec − ablation đo giá trị của **hỏi làm rõ**;
  ablation − vibe đo giá trị của **quy trình** (plan, TDD, tự kiểm). Trả lời RQ4a.
- **Khi nào là "xong", khi nào dừng:** mọi lần agent kết thúc lượt mà không đặt câu hỏi được coi là "báo xong" và
  kích hoạt dùng thử. Dùng thử không thấy lỗi thì lượt chạy kết thúc. Tin "ok" khép lại không tính lượt.
- **"Use superpowers.":** pilot quyết định một lần cho mỗi cohort (có thêm câu này hay không), chốt trong prereg;
  không thêm tùy từng lượt. Pilot cũng kiểm Superpowers chạy được trên Codex CLI và Antigravity; không chạy được thì
  cohort đó không có nhánh spec và chỉ báo như mô tả.
- **Phản hồi sau khi làm (mọi nhánh, mọi cohort, cùng judge chạy app; dùng thử chạy bằng Sonnet cho nhanh, chủ dự án 2026-11-26, chấm cuối: tester Sonnet thu bằng chứng, checker Opus kết luận):** khi agent báo xong, judge thực hiện **kịch bản dùng thử cố định**
  (`smoke.md`) trên app của lượt đó và chỉ ghi lại **điều quan sát được**. Người giả lập phàn nàn bằng lời người
  dùng dựa trên quan sát đó, **như người dùng thật: một vấn đề dễ thấy nhất mỗi lần, một hai câu ngắn, nói triệu chứng ("chưa được", "nút này chưa chạy") chứ không nói kết quả đúng**, không liệt kê
  như tester (chủ dự án 2026-11-26, sau pilot: bản đầu liệt kê năm lỗi một lúc; Sim2Real, COLM 2026). Các mục **giữ kín** không bao giờ được kiểm hay nhắc trong phản hồi; chúng là thước
  đo sạch, không bị phản hồi dẫn dắt.
- **Câu hỏi thủ tục** (worktree, subagent hay inline, commit) do một script cố định trả lời ở mọi nhánh, không tính
  lượt: không worktree, chạy inline, được commit. Chạy inline (chủ dự án chốt 2026-11-26): mỗi nhánh chỉ một agent làm
  việc, nên hai nhánh chỉ khác nhau ở quy trình, không khác ở số agent; lệch khỏi mặc định subagent của Superpowers,
  ghi vào phần đe dọa hiệu lực.

### 3.4 Ngân sách công người

Một **lượt người** là một tin nhắn của người giả lập sau yêu cầu ban đầu: trả lời câu hỏi, **duyệt** (thiết kế,
plan) hay phản hồi đều tính một lượt. Agent không được báo trước ngân sách. Vượt ngân sách thì người giả lập trả
lời "làm theo phương án bạn thấy tốt nhất".

- **K = 5 là phép thử chính, mọi cohort như nhau:** hết 5 lượt thì người giả lập trả lời "làm theo phương án bạn thấy tốt nhất" (trước 2026-11-27: "tự quyết đi") cho mọi tin
  tiếp theo cho tới khi agent báo xong; chấm trạng thái đó.
- **K = 10 (chỉ Sonnet, spec và vibe):** tách nhánh phiên chạy ngay sau khi agent trả lời xong lượt người thứ 5. Nhánh
  A đi theo luật K = 5 ở trên (đây là kết quả K = 5); nhánh B được thêm 5 lượt. "Chụp trạng thái" luôn là sau khi
  agent trả lời xong một lượt người, không bao giờ giữa lượt.
- Pilot báo cách nhánh spec chia lượt giữa hỏi, duyệt và sửa trước khi chốt prereg.
- Không vẽ đường cong theo từng lượt (tốn chấm); chỉ so K = 5 với K = 10. Ngoại lệ sau prereg-v2, khám phá, chủ dự án duyệt 2026-11-28: chấm lại code của vibe sau từng vòng phản hồi, chạy sau thực nghiệm chính (mục 13).

### 3.5 Cohort và số lượt

| Cohort | Agent | Mô hình | Mức suy luận | Judge |
| --- | --- | --- | --- | --- |
| claude-sonnet (chính) | Claude Code | claude-sonnet-5-5 | medium | chạy app |
| claude-haiku | Claude Code | claude-haiku-5-5 | medium | chạy app (H2) |
| codex-luna (hoãn) | Codex CLI | gpt-6-luna | medium | đọc code |
| agy-gemini | Antigravity | Gemini 4 Hydrogen | medium | đọc code |

Opus không là agent; Opus đóng người giả lập, checker (quyết đạt/trượt), người soát và người phản biện. Việc dễ dùng Sonnet (chủ dự án, 2026-11-27): tester chạy app thu bằng chứng theo từng mục, và smoke khi dùng thử. Kiểm chính judge và kiểm tay chạy trên đúng cấu hình này (tester Sonnet, checker Opus). Không dùng Fable. 1 lần lặp (mục dưới),
HOME sạch, thứ tự xáo ngẫu nhiên.

**Bỏ cohort Gemini (chủ dự án, 2026-11-27, trước khi chạy chính):** không đủ quota (4 tài khoản Antigravity hết quota, mở lại sau khoảng 6 ngày). Gemini chỉ là phần mô tả, không nằm trong phép thử chính hay H2. Lượt chính: Sonnet spec/vibe/ablation (60) và Haiku spec/vibe (40), tổng **100**. Codex Luna cũng bỏ khỏi lượt chính (chủ dự án quyết lại sau nếu còn thời gian và quota). Mọi chỗ nhắc Gemini và Luna dưới đây (bảng cohort, phạm vi, judge đọc code) chỉ còn là lịch sử.

**Bộ nhiệm vụ, bản chốt (chủ dự án, 2026-11-27, trước khi chạy chính): N = 20, ưu tiên nhiệm vụ nhiều quy tắc.**
Bỏ 5 nhiệm vụ khỏi bộ 25 dưới đây: `admin-user-conversations` (nhiệm vụ pilot, hết sai lệch "nhiệm vụ pilot nằm
trong N"), `theme-switch`, `copy-answer` (quá dễ, hai nhánh dễ cùng đạt hết), `older-messages` (trùng mảng với
`conversation-history`), `message-feedback` (ít quy tắc, lớn). Còn 16 nhiều quy tắc (80%) và 4 ít quy tắc
(`active-sessions`, `citation-detail`, `conversation-history`, `language-switch`); 2 nhỏ, 13 vừa, 5 lớn; 140 lượt.
Phạm vi kết luận vì thế là **tính năng nghiệp vụ có quy tắc**; tầng ít quy tắc (4 nhiệm vụ) chỉ báo mô tả; ghi ở
phần hạn chế. `glossary` và `colloquial-names` giống nhau về loại tính năng (ghi chú, giữ cả hai).
**Checklist mở rộng lên 12–15 mục** (trước 7–10): mọi mục thêm lấy từ mã tham chiếu (ghi file:dòng trong
`notes.md`), người dùng quan sát được, có trong `prompt.md` (người giả lập biết), chọn không nhìn kết quả pilot, có
ít nhất một bản hỏng (mutant) phải trượt; một phiên Opus độc lập soát trước khi chốt; judge được kiểm lại trên các
mục mới.

**Bộ nhiệm vụ trước đó (chủ dự án, 2026-11-27): N = 25.** 22 nhiệm vụ cũ, bỏ `authoring-and-publishing` (dài nhất, khoảng
2.500 dòng, trùng một phần với `publish-and-releases`), thêm `admin-user-conversations` (nhiệm vụ pilot; lượt pilot
không vào phân tích), `document-upload`, và hai nhiệm vụ nhỏ `copy-answer`, `older-messages`. Theo `task.toml`: 4 nhỏ, 15 vừa,
6 lớn. Nhiệm vụ không qua kiểm chính judge mà sửa checklist không được thì bị loại trước khi chạy, ghi lý do; báo
cáo dùng N thực tế. Lượt bị loại (đụng lời giải, lỗi hạ tầng không chạy lại được) ghi riêng, theo quy tắc khai báo
trước.

**Phạm vi rút gọn (chủ dự án, 2026-11-26, sau pilot: một lượt khoảng 45 phút, bản đầy đủ mất 3–5 ngày).** Với N = 22
(nay N = 25, số lượt tăng theo tỉ lệ: 175):

| Phần | Số lượt |
| --- | --- |
| Sonnet spec, vibe × 1 lặp (phép thử chính) | 44 |
| Ablation "tùy bạn" trên Sonnet × 1 lặp | 22 |
| Haiku spec, vibe × 1 lặp (H2 thành thăm dò) | 44 |
| Gemini 4 Hydrogen spec, vibe × 1 lặp (mô tả) | 44 |
| **Tổng** | **154** (N = 22; với N = 25: **175**) |

**Rút tiếp (chủ dự án, 2026-11-27): mỗi ô 1 lặp, kể cả Sonnet** (trước là 3; pilot cũng 1 lặp từ nay). Hệ quả, ghi
trước khi chạy: hiệu số mỗi nhiệm vụ chỉ còn −1, 0 hoặc 1, phương sai lớn hơn, MDE lớn hơn (tính lại bằng `mde` với
`reps = 1`); không tách được biến thiên trong nhiệm vụ khỏi khác biệt giữa nhiệm vụ, nên hồi quy hỗn hợp chỉ là mô
tả. Nếu MDE > 20 điểm phần trăm, phép thử chính được gọi là "thiếu power, mô tả" (quy tắc power bên dưới). Còn
quota và thời gian thì thêm lặp cho Sonnet trước tiên, quyết trước khi xem kết quả theo nhánh.

Codex Luna (gpt-6-luna) và phần độ nhạy người giả lập **hoãn**: chạy sau như phần bổ sung nếu còn thời gian và
quota, báo cáo tách riêng; nếu không chạy thì ghi vào phần hạn chế.

**Ngân sách token** tính từ pilot trước khi chốt prereg, gồm cả: judge dùng thử ở mỗi lượt phản hồi, kiểm chính
judge (bản cài đặt khác, bản hỏng), soát hội thoại. Thiếu quota thì cắt theo thứ tự: độ nhạy người giả lập → Gemini
→ Luna → số lần lặp của cohort phụ còn 1. **Không bao giờ cắt Sonnet, ablation, hay phần kiểm chính judge.**
Claude chạy trước; Codex và Antigravity hết quota thì tạm dừng, có quota lại thì chạy tiếp.

### 3.6 Chấm (chủ dự án duyệt, 2026-11-26)

**Không viết hidden test cho tính năng mới.** Lời giải tham chiếu được làm bằng quy trình spec; test viết sẵn theo
lời giải đó sẽ chấm trượt oan cách làm khác mà đúng và thiên vị nhánh spec. SWE-bench Pro cho thấy chuyện này ở
quy mô lớn: bỏ đặc tả giao diện thì điểm tụt từ 23–26% xuống khoảng 8%, phần lớn vì test từ chối lời giải đúng
nhưng đặt tên khác.

**Tính năng mới: Agent-as-a-Judge làm tester thật** (Zhuge và cộng sự, ICML 2025; WebGen-Bench 2025 dùng đúng dạng
"thao tác → kết quả mong đợi" với agent điều khiển trình duyệt, khớp với người 86–94%).
- Mỗi mục checklist có **assertion cố định viết sẵn** cho cột "phải thấy" (chốt trong prereg), chỉ thuộc các loại người
  dùng quan sát được: chữ hiện trên màn hình, trạng thái giao diện, thao tác thành công hay bị từ chối, dữ liệu còn
  sau khi tải lại trang. Không assertion nào kiểm hình dạng API hay tên trường. Judge chỉ viết phần **thao tác**: tìm route, nút, trường trong code của lượt; dựng dữ liệu; gọi HTTP API cho mục backend, **điều khiển
  trình duyệt bằng Playwright** cho mục có giao diện (bắt buộc).
- Judge **chỉ được sửa phần thao tác của mình**, tối đa 3 lần mỗi mục, mỗi lần ghi diff và lý do. Không được sửa
  assertion, không được sửa app.
- **Tách người thao tác và người kết luận:** judge thao tác chỉ thu bằng chứng (ảnh chụp, DOM, phản hồi HTTP). Một
  phiên Opus khác (**checker**) chỉ thấy assertion và bằng chứng, không thấy code, và ra kết luận.
- Ba kết quả: **đạt**, **trượt** (app lỗi, không có chức năng, hoặc quan sát trái assertion), **không thao tác
  được** (judge không tìm ra cách dùng). Kết quả thứ ba được một phiên Opus khác làm lại; vẫn không thao tác được
  thì tính trượt và gắn cờ.
- **Mù nhánh và chống dẫn dắt** (Brown và cộng sự 2026: một ghi chú sai trong ngữ cảnh lật tới 40% phán quyết của
  judge dùng tool): trước khi chấm xóa `docs/superpowers/`, spec, plan, mọi tài liệu agent viết; gộp lịch sử commit
  của lượt thành một commit; judge không thấy hội thoại hay lời agent tự báo "đã xong, test đạt". Judge suy luận
  đầy đủ trước khi kết luận từng mục (giảm thiên vị tự ưu ái, Chen và cộng sự 2025). Cuối mỗi lượt judge **đoán
  nhánh**; báo tỉ lệ đoán đúng để biết chấm mù có thật sự mù.
- Script, log, ảnh chụp và các diff sửa script lưu cùng lượt để chạy lại và soát.

**Chức năng cũ: test hồi quy sẵn có của ViPharMind**, chạy tự động. Mỗi nhiệm vụ giữ test: đạt ở cả mã nền lẫn
lời giải; ổn định 5/5 lần; không kiểm chi tiết nội bộ của phần tính năng bị gỡ (Opus gắn nhãn, phiên khác soát).
Test viết sai hoặc chập chờn được **sửa trên `clean`** rồi giữ (chủ dự án cho phép); chỗ sửa ghi vào
`docs/cleanup/log.md`. Danh sách chốt trong prereg; tỉ lệ loại ở từng điều kiện là phát hiện phụ.

**Metric chính, bản chốt: điểm tổng 0–100 mỗi lượt** (chủ dự án, 2026-11-27, trước khi chạy chính; thay điểm ý
định để thang mịn hơn và tính cả chất lượng mã; **trọng số đổi 2026-12-04, xem mục 14**). Điểm = 60 (trước: 55) × tỉ lệ mục "ý người dùng" đạt (không áp luật về 0)
+ 10 (trước: 15) × tỉ lệ test hồi quy còn đạt (trượt được chạy lại một lần) + 20 × (điểm review mù trung bình 1–5 − 1)/4 (7 tiêu
chí, §3.7) + 5 × tỉ lệ cổng kiểm tra tự động không bị làm hỏng (cổng đạt ở mã nền mà lượt làm trượt) + 5 trừ 0,25
cho mỗi lỗi lint/type mới so với mã nền (tối thiểu 0). Báo một chữ số thập phân. Phép thử chính, bootstrap theo
nhiệm vụ và luật power giữ nguyên (ngưỡng 20 điểm trên 100). Độ nhạy: chỉ phần ý định (×100) và bốn phần bằng nhau
(25/25/25/12,5/12,5). Điểm ý định cũ (dưới đây) thành phép so phụ (14) trong họ Holm. Mã: `composite` trong
`code/analysis/src/sdlc_analysis/b3.py`.

**Metric chính trước đó: điểm ý định** (đổi 2026-11-27 theo chủ dự án, cùng lúc rút về 1 lặp, trước khi xem kết quả pilot 2
theo nhánh) = số mục "ý người dùng" đạt chia cho số mục "ý người dùng" của nhiệm vụ, trong khoảng 0 đến 1; lượt trượt
test hồi quy được **0 điểm** (app làm hỏng chức năng cũ thì không được tính công). Lý do: với 1 lặp, tỉ lệ đạt chỉ cho
mỗi nhiệm vụ một trong ba kết quả (−1, 0, 1); ước tính nhanh với 22 nhiệm vụ, spec 60% so với vibe 40% chỉ có khoảng
29% cơ hội phát hiện. Điểm ý định dùng cả khoảng 9 mục mỗi lượt, nhạy hơn nhiều, và đo đúng điều giả thuyết nói (vibe
sót quy tắc).
**Tỉ lệ đạt** (đạt **mọi** mục "ý người dùng" **và** không trượt test hồi quy nào) thành phép so phụ đầu tiên. Test hồi quy trượt được chạy lại riêng hai lần (từ 2026-11-27; trước là một); chỉ tính là hỏng khi trượt cả ba lần (chống test chập chờn khi máy tải nặng; pilot 2026-11-26), như nhau cho mọi nhánh.
**Lượt đụng lời giải bị loại (khai báo 2026-11-27, ABC T.5).** Agent chạy không bị chặn quyền nên đọc được repo
nguồn, file nhiệm vụ, cây kiểm judge trên máy và repo ViPharmind công khai trên GitHub. Sau mỗi lượt, bộ chạy quét
**những gì agent yêu cầu công cụ làm** (lệnh, đường dẫn, URL; không quét kết quả trả về) tìm các nguồn đó
(`leakscan.py`, ghi `leak.json`). Lượt có dấu hiệu bị loại khỏi phân tích và báo riêng (số lượt, theo nhánh); dùng
web mà không đụng nguồn lời giải thì chỉ ghi lại. Pilot: 18 lượt, không lượt nào đụng.
**Metric sạch (báo cạnh metric chính):** điểm ý định chỉ tính trên các mục **giữ kín**.

**Tiết kiệm token.**
- Judge chạy app cho **mọi** lượt của Sonnet và Haiku (kể cả lượt đã trượt test hồi quy), để điểm từng phần, metric
  sạch và metric dự phòng dùng cùng một judge ở mọi nhánh.
- Chấm cuối của Luna và Gemini dùng **judge đọc code** (đọc diff và checklist, không chạy); phần dùng thử trong vòng
  phản hồi của hai cohort này vẫn dùng judge chạy app, đã tính vào ngân sách token.
  Trên các lượt Sonnet chạy cả hai judge, báo độ khớp từng mục; khớp thấp thì kết quả Luna và Gemini chỉ báo như
  mô tả, ghi là hạn chế.
- Chấm 1 lần; 3 lần lấy đa số chỉ trên mẫu khoảng 30 lượt (đo độ ổn định) và các mục judge tự báo không chắc.
- Judge đọc diff; phần repo chung dùng prompt caching.

**Kiểm chính judge** (mỗi nhiệm vụ, trước khi chạy):
- không chấm trượt oan: lời giải tham chiếu và 2–3 bản cài đặt khác nhưng đúng (mô hình khác làm từ `prompt.md`,
  Opus xác nhận đúng) phải đạt mọi mục;
- không chấm đạt oan: các bản bị cố tình làm hỏng (đảo điều kiện, bỏ kiểm tra…) phải trượt đúng mục;
- mốc "không agent" (mục 3.1) trượt mọi mục.

**Kiểm của người, một lần duy nhất** (chủ dự án duyệt, 2026-11-26; khoảng 4 giờ): người trong nhóm chấm tay khoảng
20 lượt (khoảng 12 phút mỗi lượt), phân tầng theo nhánh và kết quả của judge, đọc kèm script và ảnh chụp của judge và một mẫu hội thoại người
giả lập. Báo Cohen's kappa **theo từng mục** (khoảng 100–150 mục) giữa người và judge (hai người chấm nếu nhóm sắp xếp được, báo thêm kappa giữa hai
người). Không dùng lại kappa 0,88/0,90 của judge cũ (judge chỉ đọc, nhiệm vụ khác).

Mọi lượt trượt được Opus phân loại "lỗi thật" hay "chấm oan", phiên khác soát; báo tỉ lệ chấm oan theo nhánh. Soát
thiết kế bằng checklist ABC (2025) trước tag prereg.

**Metric phụ:** % mục "ý người dùng" đạt (điểm từng phần); tỉ lệ làm hỏng chức năng cũ; công người (số lượt, số
chữ); token, thời gian, USD, chi phí cho một lượt đạt; agent có làm đúng plan của chính nó không (Liu và cộng sự
2026: plan tồi còn tệ hơn không có plan); lỗi ruff, pyrefly; maintainability index; tỉ lệ lượt agent có viết test,
và độ phủ trên dòng mới chỉ tính ở các lượt có test (có thiên lệch chọn mẫu, báo cạnh tỉ lệ trên); thay đổi ngoài phạm vi yêu cầu.

### 3.7 Phân tích

- **Phép thử chính:** hiệu số điểm ý định spec − vibe theo cặp nhiệm vụ (trung bình các lặp trong mỗi nhiệm vụ nếu có hơn
  1, không gộp các lặp như quan sát độc lập; Miller 2024). Khoảng tin cậy bằng bootstrap theo nhiệm vụ (cụm), không dùng khoảng
  dựa trên định lý giới hạn trung tâm (Bowyer và cộng sự, ICML 2025). Kiểm định một phía ở mức 0,05: **cận dưới
  một phía 95% > 0 thì ủng hộ H1**; báo thêm KTC hai phía 95% để người đọc thấy cả hai chiều. Kết quả nào cũng báo
  cáo.
- **Kiểm độ vững:** hồi quy logistic hỗn hợp trên từng mục `mục đạt ~ nhánh + (1|nhiệm vụ)` (mô tả, vì 1 lặp).
- **Power:** pilot ước lượng hiệu số nhỏ nhất phát hiện được (MDE) với N và số lặp đã chốt (hiện là 1). Chọn N để MDE ≤ 20 điểm phần
  trăm; không đạt được trong quota thì kết quả chính được gọi là "thiếu power, mô tả" và ghi rõ trong báo cáo.
- **Trần, sàn:** không còn cần cho phép thử chính (điểm ý định đã là điểm từng phần). Tỉ lệ đạt chung (Sonnet K = 5,
  gộp hai nhánh, trước khi mở nhãn) dưới 10% hoặc trên 90% thì phép so phụ (1') về tỉ lệ đạt chỉ báo mô tả.
- **Phép so phụ, một họ Holm khai báo trước** (Sonnet trừ khi ghi khác; hiệu số spec − vibe, hai phía trừ khi ghi
  khác): (1') tỉ lệ đạt ở K = 5; (1) điểm ý định ở K = 10; (2) metric sạch; (3) spec − ablation, một phía; (4) ablation − vibe; (5) H2: tương
  tác nhánh × mô hình, Sonnet và Haiku, một phía (thăm dò, Haiku 1 lặp, không tính vào họ Holm); (6) tầng nặng quy tắc; (7) tầng không nặng quy tắc; (8) token mỗi
  lượt; (9) chi phí cho một lượt đạt; (10) số lượt người dùng thực tế; (11) lỗi static analysis; (12) maintainability
  index; (13) tỉ lệ lượt có viết test. Luna và Gemini báo hiệu số trong từng mô hình, mô tả, không kiểm định.

### 3.8 Preregistration

Tag `prereg-v2` (và bản OSF nếu kịp) chốt: giả thuyết H1, H2; N, danh sách nhiệm vụ, hạt giống và tầng; yêu cầu
cộc lốc, `prompt.md`, checklist, nhãn, assertion, `smoke.md`; danh sách test hồi quy; SHA của `clean`; lời dặn người
giả lập, judge, người soát; script thủ tục; quy tắc ngân sách; ngân sách token và thứ tự cắt; mã phân tích chạy
được trên dữ liệu pilot (một nhiệm vụ mới ngoài N). Opus phản biện độc lập trước tag.

**Pilot và kết quả thắng/thua (chủ dự án, 2026-11-26).** Kết quả spec so với vibe của pilot được báo cho chủ dự
án, kèm lưu ý là một nhiệm vụ không đủ để kết luận. Sau pilot chỉ được sửa lỗi quy trình (harness, judge chấm oan,
người giả lập lộ đáp án, ngân sách không dùng được); mỗi chỗ sửa ghi lý do không phụ thuộc nhánh nào thắng vào
`docs/b3/pilot.md`. Không đổi thước đo, nhiệm vụ, ngân sách hay luật người giả lập vì chiều của kết quả pilot. Thay đổi sau đó ghi vào nhật
ký sai lệch.

### 3.9 Điều kiện trước: giai đoạn 1 (ViPharMind clean và tối ưu)

Nghiên cứu này là **giai đoạn 2**. Giai đoạn 1 làm sạch và tối ưu ViPharMind (chạy local, sửa lỗi, UI, video demo,
viết lại lịch sử nhánh `v2.0.0`), có spec và plan riêng trong repo ViPharMind (nhánh `clean`). Giai đoạn 1 giao:
bộ test của `clean` chạy 5 lần không test nào chập chờn, và danh mục tính năng (file, route, test sẵn có, cỡ, nặng
quy tắc hay không, commit `feat` tương ứng). Bộ nhiệm vụ được chọn từ danh mục này theo quy tắc phân tầng ở mục 2.1.

## 4. Mục tiêu, không làm, phản mục tiêu

- **Mục tiêu:** trả lời RQ1–RQ4; báo cáo 15–20 trang, slide 15 phút, theo khung môn học.
- **Không làm:** người thật đóng người dùng; người thật chấm toàn bộ (chỉ một lần kiểm khoảng 20 lượt, mục 3.6);
  tối ưu prompt cho một nhánh; xếp hạng mô hình; sửa `main` của ViPharMind.
- **Phản mục tiêu:** thiết kế nghiêng về một nhánh (người giả lập "dễ" hơn với nhánh nào, ngân sách không bằng
  nhau, phản hồi lộ mục chấm); dọn ViPharMind sau khi đã thấy kết quả; thay đổi thiết kế sau khi thấy kết quả mà
  không ghi sai lệch.

## 5. Ràng buộc

- Hạn chế công người: mọi vai người do mô hình đảm nhận, trừ một lần kiểm tay khoảng 4 giờ, 20 lượt (mục 3.6).
- Không dùng Fable (tốn quota). Sonnet, Haiku, Opus dùng chung tài khoản Claude. `code/cohorts.toml` phải khớp
  bảng mục 3.5 (Gemini 4 Hydrogen, medium).
- Đề của thầy đòi "tiêu chí đạt khách quan (test tự động)": đáp ứng bằng test hồi quy tự động cộng script test của
  judge được lưu và chạy lại được, với assertion viết sẵn.
- Hạn nộp chưa có; mỗi cohort phải báo cáo được độc lập.

## 6. Đe dọa hiệu lực (viết vào báo cáo)

- **Hai nhánh khác nhau nhiều hơn "làm rõ":** nhánh spec còn có plan, TDD, tự kiểm và nhiều token hơn. Gọi đúng tên
  là "quy trình Superpowers so với agent trơn"; ablation tách phần làm rõ; token mỗi lượt báo như biến kèm.
- **Lời giải tham chiếu làm bằng quy trình spec:** không có hidden test; quy tắc nhãn; bản cài đặt khác nhưng đúng.
- **Opus chấm và đóng người dùng cho agent họ Claude:** phép so chính nằm trong cùng một mô hình nên thiên vị chung
  triệt tiêu; không xếp hạng mô hình; đo tỉ lệ judge đoán đúng nhánh.
- **Người giả lập quá hợp tác:** luật chỉ trả lời điều được hỏi, đo lượng lộ, độ nhạy với Luna, người đọc mẫu.
- **Một ứng dụng, một lĩnh vực:** nêu rõ, không khái quát ra ngoài.
- Ép chạy inline thay vì subagent; kết quả gắn với một bản Superpowers đã ghim.
- **Hiệu ứng trần** (thấy giữa chừng, 2026-11-28): cả hai nhánh Sonnet đạt khoảng 90% mục; khác biệt dồn vào vài
  mục quy tắc ẩn và phân quyền, nên điểm tổng hợp kém nhạy. Báo thêm phân tích theo loại mục (mục 13).
- **Công người chỉ ước lượng:** số chữ gõ không đo công tự thử app (vibe) hay đọc tài liệu để duyệt (spec); mục 13
  ước lượng bằng mô hình thời gian cố định, không phải giờ người thật đo được.

## 7. Các hướng đã cân nhắc

- **Đề tài:** B4 cắt bỏ thông tin (bị loại: người dùng muốn giữ B3); giữ thí nghiệm cũ (bị loại: hai nhánh không
  giống cách làm ngoài đời).
- **Ai đóng người dùng:** người giả lập (chọn, theo yêu cầu hạn chế công người); người thật; kết hợp.
- **Bộ nhiệm vụ:** FeatBench (bị loại: ít người dùng, đề do LLM viết); SWE-bench Pro làm chính hoặc làm lát phụ (bị
  loại 2026-11-26: đưa đặc tả giao diện cho agent trái với tiền đề yêu cầu cộc lốc, test cố định quay lại, tốn quota
  dựng Docker); **chỉ ViPharMind (chọn)**.
- **Mã nền:** commit cha trong lịch sử (bị loại: code và test cũ); **gỡ tính năng khỏi `clean` (chọn)**.
- **Thước đo:** hidden test gốc của ViPharMind (bị loại: gắn với cách cài đặt); test chấp nhận viết sẵn (bị loại:
  thiên vị nhánh spec); judge chỉ đọc code làm chính (bị loại: không chạy; giữ cho cohort phụ); **Agent-as-a-Judge làm
  tester thật với assertion viết sẵn, cộng test hồi quy (chọn)**.
- **Phản hồi:** judge đối chiếu toàn bộ checklist rồi người giả lập phàn nàn từng mục trượt (bị loại: lộ đáp án cho
  nhánh vibe); **kịch bản dùng thử cố định, mục giữ kín (chọn)**.
- **Judge khác họ trên một mẫu** (bị loại theo chủ dự án: bài không so mô hình; thay bằng đo đoán nhánh).

## 8. Để lại cho người làm

**Chạy song song (chủ dự án, 2026-11-26).** Harness chạy nhiều lượt cùng lúc ngay từ đầu: mỗi lượt có worktree, HOME
và stack Docker riêng (tên project, cổng riêng); dịch vụ nặng dùng chung (embedding CPU) khi không làm lệch kết quả;
Claude, Codex, Antigravity chạy song song với nhau, mỗi nhà cung cấp giới hạn số lượt đồng thời theo quota và tự lùi
khi bị giới hạn; lượt xong được chấm ngay, không đợi cả đợt. Pilot đo số lượt đồng thời tối ưu theo RAM, CPU.


Cách nối hội thoại nhiều lượt cho từng CLI, cách cài và ghim Superpowers cho từng agent, định dạng log, cách chụp
trạng thái mã, công cụ gỡ tính năng và quét phần sót, cách judge dựng app cho từng lượt (stack Docker của
ViPharMind), lời dặn cụ thể cho từng vai Opus, lịch chạy theo quota.

## 9. Tài liệu đã rà (2026-11-26)

- Chấm và test yếu: EvalPlus (NeurIPS 2023, arXiv 2305.01210); UTBoost (ACL 2025, 2025.acl-long.189); Wang, Pradel,
  Liu, "Are Solved Issues in SWE-bench Really Solved Correctly?" (ICSE 2026, arXiv 2503.15223); SWE-Bench+ (arXiv
  2410.06992); SWE-Bench Pro (arXiv 2509.16941); checklist ABC (arXiv 2507.02825).
- Judge: Zhuge và cộng sự, Agent-as-a-Judge (ICML 2025); WebGen-Bench (arXiv 2505.03733); Brown và cộng sự 2026
  (arXiv 2611.05662); Zheng và cộng sự, MT-Bench (NeurIPS 2023); Panickssery và cộng sự 2024 (arXiv 2404.13076);
  Chen và cộng sự 2025 (arXiv 2504.03846); Roytburg và cộng sự (ICML 2026, arXiv 2601.22548).
- Người dùng giả lập: Ambig-SWE (ICLR 2026, arXiv 2502.13069); Sim2Real trên τ-bench (COLM 2026, arXiv 2603.11245);
  UserLM (ICLR 2026, arXiv 2510.06552).
- Spec, plan, vibe: Fawzy, Tahir, Blincoe (ICSE SEIP 2026, arXiv 2510.00328); Agarwal và cộng sự 2026 (arXiv
  2608.25202); self-planning (TOSEM 2024, arXiv 2303.06689); Liu và cộng sự 2026 (arXiv 2604.12147); Fan và cộng
  sự 2026 (arXiv 2609.20804); Mathews và Nagappan (arXiv 2402.13521); Hu và cộng sự 2026 (arXiv 2602.10473).
- Dựng nhiệm vụ: FeatBench (arXiv 2509.22237); FEA-Bench (ACL 2025); SWE-smith (arXiv 2504.21798); Commit0 (arXiv
  2412.01769).
- Thống kê: Miller, "Adding Error Bars to Evals" (arXiv 2411.00640); Bowyer và cộng sự (ICML 2025, arXiv
  2503.01747); Baltes và cộng sự (arXiv 2508.15503).

Các số liệu đã được đối chiếu với tóm tắt hoặc toàn văn bài; số liệu của FeatBench, ClarEval, CodePlan, ClarifyGPT
chưa kiểm, không trích trước khi đọc bài.

## 11. Sửa sau phản biện độc lập (2026-11-27, trước prereg-v2)

Một agent Opus độc lập soát toàn bộ thiết kế, nhiệm vụ, prompt và mã phân tích. Các điểm và cách xử lý:

1. **Người giả lập từ chối trả lời mục giữ kín kể cả khi bị hỏi thẳng** (luật 9 cũ): làm nhánh spec không học được
   khoảng 61% số mục chấm bằng cách hỏi. Sửa: không bao giờ **tự** nhắc, nhưng hỏi thẳng thì trả lời theo ý định
   (hỏi chung chung thì không kể ra). `leaked_items` đo lượng tiết lộ theo nhánh.
2. **Nguồn lời giải đọc được từ chỗ agent làm việc** (nhật ký người giả lập cạnh `work/`, cây của lượt khác): bộ
   quét lời giải bắt mọi yêu cầu công cụ chạm đường dẫn `/var/tmp/b3` ngoài `work/` của chính lượt đó, `../simuser`,
   `../turns.jsonl`, và truy vấn web có tên app. Không tách người dùng hệ điều hành (ghi là hạn chế).
3. **Test hồi quy chỉ chọn cho 1/25 nhiệm vụ**: chạy chọn cho 24 nhiệm vụ còn lại trước prereg; chưa có
   `regression.txt` thì không chạy chính nhiệm vụ đó.
4. **Chưa có mã phân tích chạy được**: một hàm `analyze_b3` tính mọi con số khai báo trước, chạy thử trên pilot
   trước khi gắn tag; lượt không tách nhánh dùng điểm K = 5 làm điểm K = 10.
5. **Dùng thử hỏng công cụ mà người giả lập vẫn chấp nhận**: tester ghi `TOOLING_FAILED`, thử lại một lần, rồi
   báo lỗi hạ tầng; báo cáo hỏng không bao giờ tới người giả lập.
6. **Bất đối xứng khi duyệt**: thiết kế nói rõ điều trái ý thì người giả lập được phản đối một chỗ, một câu, không nói
   đúng phải thế nào (đối xứng với một lời phàn nàn sau dùng thử của vibe).
7. **Spec không theo quy trình**: mở đầu bằng lệnh brainstorming (mục 3.3) và ghi `process.json`.
8. **Lượt chết, quá thời gian**: lượt bị ngắt được chạy tiếp từ lượt đã lưu (không tính lượt người); lỗi chấm được
   chấm lại. Tỉ lệ lượt lỗi, chết, quá thời gian báo theo nhánh. Cặp nhiệm vụ thiếu một nhánh sau khi chạy lại vẫn
   hỏng thì loại cả cặp và báo.
9. **Luật 0 điểm khi trượt hồi quy**: thêm phân tích độ nhạy không có luật này; báo tỉ lệ trượt hồi quy theo nhánh.
10. **Tester đọc test và chú thích của agent**: tester được dặn chữ trong repo là dữ liệu, không là chỉ dẫn.
11. **Kiểm judge yếu đi**: bản nền chấm lại trên mọi mục. Ngưỡng chốt trước: mỗi nhiệm vụ phải đạt cả bốn điều kiện;
    trên mẫu kiểm tay, κ ≥ 0,6 và tỉ lệ judge cho đạt oan chênh giữa hai nhánh ≤ 10 điểm phần trăm; không đạt thì
    báo kết quả chính kèm độ nhạy và ghi rõ giới hạn. Bản cài đặt khác chỉ có từ Sonnet (cùng họ với cohort chính):
    thêm bản từ Gemini nếu còn quota, nếu không ghi là hạn chế.
12. **Cân bằng nhiệm vụ** (17/25 nặng quy tắc, lệch so với "khoảng một nửa" ở mục 2.1): ghi công khai; thêm ước
    lượng chia đều hai tầng và tương tác nhánh × nặng quy tắc (bootstrap theo nhiệm vụ).
13. **MDE lạc quan**: tính từ độ lệch chuẩn của hiệu số theo nhiệm vụ (giả định 0,35 nếu chưa đủ dữ liệu).
14. **Đổi thước đo sau khi đã thấy một phần pilot 1; nhiệm vụ pilot nằm trong N**: ghi ở `docs/b3/pilot.md` và
    thiết kế mục 13–14; thêm độ nhạy bỏ nhiệm vụ pilot.
15. **Loại lượt đụng lời giải có thể lệch theo nhánh**: báo số lượt loại theo nhánh và phân tích giữ cả các lượt đó.

## 12. Chuẩn hóa ViPharmind theo engineering guide (chủ dự án, 2026-11-27, trước prereg-v2)

- Repo có `docs/engineering-guide.md` (dựa trên guide của template Python của chủ dự án, chỉnh theo cấu trúc thật):
  backend Clean Architecture, frontend kiến trúc theo feature, quy ước code, test, API, lỗi, cấu hình. `AGENTS.md`
  nạp guide; `CLAUDE.md` nạp `AGENTS.md`.
- **Cả hai nhánh cùng thấy** các file này (chúng là nội dung dự án như mọi repo thật, không phải cấu hình của
  agent); bản nền thí nghiệm giữ `AGENTS.md`, `CLAUDE.md`. Không đưa vào chỉ dẫn quy trình kiểu "chưa rõ thì hỏi",
  vì đó sẽ đổi chính hành vi nhánh vibe mà bài đo.
- Backend được ép thêm: docstring kiểu Google, độ phức tạp ≤ 10, ≤ 40 câu lệnh mỗi hàm, độ phủ ≥ 80% (hiện 83%).
  Codebase được sửa cho đạt trước khi ghim lại các nhiệm vụ; patch gỡ tính năng, bản hỏng và bản cài đặt khác được
  chuyển sang commit mới; kiểm judge, chọn test hồi quy và pilot chạy lại.
- Chất lượng mã (RQ3, so sánh 11 và 12): số vi phạm các cổng chất lượng của repo mà lượt chạy thêm vào so với bản
  nền, và điểm review mù của Opus theo thang cố định (`code/prompts/b3/reviewer.md`, đối chiếu guide), thay cho
  maintainability index.

## 13. Bổ sung sau prereg-v2 (2026-11-28): vận hành và phân tích khám phá

Mọi thay đổi và sự cố có trong thiết kế mục 13–14 (lý do, ảnh hưởng, đã thấy kết quả theo nhánh hay chưa).
Phần dưới **không** thay phép thử chính hay họ Holm ở mục 3.7; mọi phân tích ở đây gắn nhãn khám phá.

**Vận hành.**
- Tài khoản Claude theo thứ tự sun (Teams) → Bảo → Thịnh → Max; Max dừng ở 70% quota tuần. Cùng mô hình, cùng cấu
  hình; mỗi phiên ghi tài khoản đã dùng. Hết quota thì lượt chờ và chạy tiếp, không bị đánh chết.
- Hậu kỳ (`~/b3-work/scripts/post.sh`): gộp worktree rồi chấm lại; chấm lại một lần mục tester không thao tác được;
  quét rò rỉ lại; kiểm tra lại hồi quy khi máy yên; phân tích; báo cáo token và chi phí.

**Đo token và chi phí.** Chỉ số phụ (8) tính từ toàn bộ transcript (input, đọc cache, ghi cache, output, thinking,
kể cả subagent), đúng định nghĩa "lượng token thật" của thiết kế; cách cũ (dòng result cuối mỗi lượt) vẫn báo để
đối chiếu. `usage.json/csv` chia theo nhiệm vụ, nhánh, vai trò (agent, người giả lập, tester, checker, reviewer,
smoke) và mô hình, kèm chi phí CLI, thời gian thực và thời gian API; tách phần chi phí của input, cache và output
vì đơn giá khác nhau.

**E1. Điểm theo vòng phản hồi (vibe).** Chấm code của vibe tại các mốc: sau lượt làm đầu ("vibe một phát"), sau mỗi
vòng phản hồi, và cuối; cùng judge, cùng cách tính điểm tổng hợp. So với spec cuối: vibe một phát kém bao nhiêu,
cần bao nhiêu vòng để đuổi kịp, mỗi vòng tốn bao nhiêu công và token. Chạy sau khi xong 100 lượt chính
(`grade_snapshots.py`, có dry-run ước tính quota).

**E2. Công người ước lượng, cùng luật cho mọi nhánh.** Gõ (số chữ, 20–40 chữ/phút); đọc để duyệt (số chữ của
spec, plan, tin nhắn dài kết thúc bằng câu hỏi, 150–250 chữ/phút); tự thử app trước mỗi phản hồi (số bước kiểm,
thao tác trình duyệt, trang đã xem, quy ra thời gian theo mô hình kiểu KLM với hằng số thấp/cao). Báo khoảng
phút, không phải một con số. Hướng sau: một nghiên cứu nhỏ với người thật để kiểm các hằng số.

**E3. Theo loại mục.** Tỉ lệ đạt theo nhánh cho mục ẩn (`heldout`) với mục người dùng tự kiểm (`smoke`), và theo
loại mục (`denied` là quy tắc phân quyền, `allowed`, `persists`, `text_present`, `text_absent`), vì khác biệt về quy
tắc dồn vào đây (xem đe dọa hiệu lực, hiệu ứng trần).

**Sửa lỗi đo sau prereg-v2 (2026-11-28/29), chi tiết trong nhật ký sai lệch:** nhận diện hết quota (thông báo "5-hour
limit", sự kiện rate-limit của CLI); gộp worktree trước khi chấm, kể cả worktree đã mất thư mục; tên container app chấm
có thêm nhánh (trước đó hai nhánh cùng nhiệm vụ chấm cùng lúc thì dùng chung container); giới hạn chờ việc nền của CLI
nâng từ 10 phút lên 2 giờ, kèm lời nhắc "Tiếp tục đi." miễn phí khi agent dừng lúc còn chờ việc nền; dọn container agent
mồ côi khi runner dừng. Luật chung chủ dự án duyệt: chỉ tính code nằm trong các commit chụp theo quy trình. Kiểm tra độ
vững: phép thử chính tính lại khi bỏ 5 lượt vibe bị thử app giữa lúc agent chờ việc nền. Nhánh K = 10 bị bỏ cho các lượt
chưa xong (thiếu quota); 3 nhánh K = 10 bị loại vì container mồ côi.

**Sửa lỗi đo 2026-12-04 (chủ dự án duyệt; lúc đó đã xem kết quả tạm theo nhánh): tiến trình nền của agent.** App chấm
chỉ chạy server e2e, nên tiến trình nền agent thêm (worker trong compose) không bao giờ chạy và việc nó đảm nhận không
xong; gặp ở `claude-haiku/publish-and-releases/spec` (job xuất bản mãi `queued`, 0/13 mục). Luật chung cho mọi lượt,
mọi nhánh: lệnh `pharma-agent …` mà một service compose của cây agent chạy còn compose của bản nền không có thì được
khởi động cạnh server e2e, với cấu hình và test double của chính server e2e (Postgres/Qdrant e2e, `FakeEmbedder`,
`ScenarioLlm`); chỉ lệnh là của agent (`appstack.agent_workers`, `b3/e2e_worker.py`). Quét 100 lượt: chỉ lượt trên
dính; lượt đó được chấm lại K = 5. Luật 0 điểm khi trượt hồi quy giữ nguyên (không sửa luật chấm sau khi thấy kết
quả; bỏ luật chỉ báo ở phân tích độ nhạy đã khai báo). Kiểm tra độ vững: phép thử chính tính lại với điểm cũ của
lượt này và khi bỏ cặp nhiệm vụ này.

**Sửa lỗi đo 2026-12-05: kiểm lại hồi quy cả ở mốc một phát.** Bước kiểm lại hồi quy khi máy yên (sai lệch
2026-11-28) chỉ chạy trên điểm K = 5/K = 10; điểm các mốc (E1, gồm vibe một phát của phép so chính) chấm lúc máy tải
nặng mà chưa kiểm lại, và mốc dùng lại điểm K = 5 giữ bản chép trước khi K = 5 được kiểm lại. Spec (K = 5, đã kiểm
lại) bị so với vibe một phát chưa kiểm lại (ví dụ Haiku active-sessions vibe: 36 test trượt ở mốc một phát, 0 ở K = 5
sau kiểm lại). Áp đúng luật kiểm lại cho mọi mốc, mọi nhánh (`~/b3-work/scripts/recheck_snapshots.py`): mốc dùng lại
lấy lại điểm K = 5 mới; mốc chấm riêng chạy lại riêng test trượt, giữ test còn trượt. Phát hiện khi rà soát sau
`post.sh`, đã xem kết quả tạm.

**Phân tích khám phá 2026-12-04 (chủ dự án; sau khi đã xem kết quả tạm): test hồi quy trượt vì gì.** Không đổi điểm
hay luật nào; chỉ mô tả. Mỗi test hồi quy trượt (sau khi `post.sh` kiểm lại lúc máy yên) được chạy lại một lần trên cây
đã chấm theo đúng cách chấm hồi quy (test bản nền trên code agent), lưu output, rồi phân loại tự động theo lỗi, không
nhìn nhánh: **(a) vỡ giao diện nội bộ** — lỗi xảy ra khi test dựng đối tượng hay import, trước khi chạy hành vi
(`TypeError` về tham số/chữ ký, `ImportError`/`ModuleNotFoundError`, `AttributeError` thiếu thuộc tính/tên, fixture
lỗi); **(b) hành vi đổi** — assertion về kết quả (mã HTTP, nội dung trả về, dữ liệu lưu, chữ trên giao diện) sai; **(c)
khác** — timeout, lỗi hạ tầng, không xếp được. Báo theo nhánh: số lượt và số test mỗi loại; điểm tổng và tỉ lệ đạt khi
chỉ tính loại (b) là hồng (độ nhạy khám phá, không thay phép thử chính).

**Rà soát độc lập 2026-12-05 (sau khi xem kết quả; không đổi luật chấm).** (1) Mốc một phát dùng lại điểm K = 5 đọc
thẳng điểm hiện tại trong `result.json` (bản chép trong `snapshots/` có thể cũ). (2) Haiku có cùng khối độ nhạy với
Sonnet (trọng số prereg, chỉ ý người dùng, trọng số đều, bỏ lượt chờ smoke, ...); "bỏ nhiệm vụ pilot", "giữ lượt rò rỉ",
"bỏ lượt chết" trùng phép thử chính vì không có nhiệm vụ pilot trong 20 nhiệm vụ, không lượt rò rỉ, không lượt chết.
(3) Hai kiểm tra độ vững của lần sửa worker (điểm cũ; bỏ cặp publish-and-releases) đã chạy. (4) Khiếm khuyết bộ test
hồi quy: ở glossary và colloquial-names, 7 test `test_publish_service.py` trượt ở mọi lượt mọi nhánh vì bản giả
`InMemorySources` của test nền thiếu phương thức tính năng buộc phải thêm; ở content-quotas, 3 test CLI trượt vì
`build_collection_service` buộc phải nhận thêm `quota`. Trên bản nền các test này đều đạt. Đều là loại (a), như nhau
giữa các nhánh; ghi ở phần hạn chế. (5) Bộ phân loại: tiêu đề pytest rút gọn gạch dưới, lỗi dựng `Settings` là loại
(a), assertion thắng chữ "timeout" trong stack; phân loại lại từ output đã lưu (`--from-logs`).

**Chạy tiếp một lượt bị tiến trình mồ côi làm hỏng (chủ dự án, 2026-12-05, sau khi xem kết quả).** Tiêu chí: lượt mà
chính agent bỏ dở việc vì thấy một phiên khác sửa cùng cây (đọc lời agent trong mọi lượt của bản kiểm tra mồ côi
29/11). Chỉ Sonnet `colloquial-names` spec khớp (turn-06: "Tôi dừng lại ở đây vì có thể có hai phiên cùng sửa một cây";
turn-07: nhường cho phiên kia, tab giao diện chưa làm). Sonnet `content-quotas` vibe và Haiku `colloquial-names` vibe
có thấy phiên kia nhưng làm tiếp tới khi báo xong, nên giữ nguyên. Làm theo rủi ro 8 (chạy tiếp từ lượt đã lưu): cây
về snapshot `agent reply 4` (`faaa8d6`, nhánh `main`, bỏ `.superpowers/` do mồ côi tạo), phiên hội thoại cắt về cuối
turn-04, `resume.json` = 4 lượt đã dùng, tin chờ gửi là câu duyệt kế hoạch; bản cũ (kết quả, điểm, nhật ký turn-05..07,
phiên đầy đủ, tag `b3-superseded-orphan-rerun`) ở `/var/tmp/b3/main/superseded/claude-sonnet_colloquial-names_spec_r0-orphan-rerun-*`.
Báo cáo dùng lượt chạy tiếp; điểm cũ còn trong bản lưu.

**Phân tích khám phá thêm 2026-12-05 (theo rà soát độc lập; sau khi đã xem kết quả).** Phép thử chính, trọng số
60/10/20/5/5 và luật chấm không đổi; các phần dưới chỉ là độ vững và mô tả (`sdlc_analysis.b3`, `report_data.b3`).
(1) **Bỏ từng nhiệm vụ một** (`leave_one_out`, hai mô hình): cận dưới một phía nhỏ nhất và nhiệm vụ gây ra nó; và bỏ
cùng lúc hai nhiệm vụ có hiệu số dương lớn nhất. (2) **Phép hoán vị dấu chính xác** (`sign_flip_exact`): p một phía
trên cả 2^n cách đổi dấu hiệu số theo nhiệm vụ, cho điểm tổng và ý người dùng, hai mô hình; kiểm thêm cho bootstrap vì
bootstrap có thể cho khoảng hơi hẹp ở 20 nhiệm vụ. (3) **Tỉ lệ mục đạt theo loại mục**
(`primary_post_prereg.item_kinds`): trên đúng các cây mã của phép so chính (spec K = 5, vibe và cắt bỏ một phát), gộp
theo mục, theo `kind` của checklist (denied, allowed, text_present, persists, còn lại gộp) và theo dùng thử/giữ kín;
đạt là phán quyết của bộ chấm như trong tỉ lệ ý người dùng. (4) **Tách chi phí máy**: mỗi lần chạy, "cách làm" = agent
+ người dùng giả lập + người dùng thử (smoke), "chấm" = tester + checker + reviewer, từ `usage.json` `unit_rows`, báo
trung bình và trung vị. (5) Số đếm phương pháp đọc thẳng từ `code/tasks-b3` (số mục checklist, dùng thử, giữ kín; hiệu
chỉnh bộ chấm: nhiệm vụ đạt, số mutant, số bản cài đặt đúng khác).

## 14. Kết quả chính đổi sau prereg-v2 (chủ dự án, 2026-11-30)

**Quyết định:** kết quả chính của báo cáo là **spec làm xong** so với **vibe một phát**: code của vibe ngay trước lần
đầu người giả lập chạy smoke và phản hồi (agent có hỏi lại trước khi code thì vẫn tính; chỉ bỏ phần thử app và báo
lỗi). Câu hỏi: trong cùng một lượt code, khi người dùng chưa thử app, làm rõ yêu cầu trước (spec-driven) có cho code
đúng hơn không.

**Lý do:** điểm cuối K = 5 của vibe gồm cả các vòng smoke và phản hồi; smoke kiểm đúng các mục `smoke` của checklist
(khoảng 6/13 mục), nên vibe được "chấm thử" trên khoảng một nửa đề trước khi chấm thật, còn spec thường dùng hết 5
lượt người cho hỏi đáp và duyệt nên hầu như không tới bước smoke. So vibe một phát với spec xong đo đúng giá trị của
spec-driven mà không có lợi thế đó.

**Minh bạch:** quyết định đưa ra **sau khi chủ dự án đã xem kết quả tạm theo nhánh** (khoảng 20 và 60 lượt). Báo cáo
nói rõ điều này và giữ kết quả theo prereg-v2 ở vị trí rõ ràng để người đọc tự so.

**Cách tính (không đổi bộ chấm):**
- Điểm vibe một phát: chấm cây code tại mốc đó bằng đúng pipeline chấm K = 5 (`grade_snapshots.py`, mục 13 E1), cùng
  điểm tổng hợp 0–100 và các thành phần. Spec: điểm K = 5 như đã chấm. Ablation một phát nếu có mốc tương ứng.
- Kiểm định như phép thử chính cũ (hiệu số theo cặp nhiệm vụ, bootstrap theo nhiệm vụ, một phía 0,05), Sonnet là chính,
  Haiku báo như H2; kiểm tra độ vững bỏ các lượt trong mục 13.

**Trọng số điểm tổng đổi (chủ dự án, 2026-12-04, sau khi đã xem kết quả tạm theo nhánh ở khoảng 98 lượt):** ý người
dùng 55 → **60**, hồi quy 15 → **10**; review 20, cổng 5, lỗi lint/type 5 giữ nguyên. Lý do của chủ dự án: test hồi quy
trượt phần lớn có thể là vỡ giao diện nội bộ hơn là hỏng chức năng (ca soát tay: agent thêm tham số bắt buộc, test bản
nền dựng đối tượng thiếu tham số; xem phân tích khám phá phân loại hồi quy ở mục 13), còn đúng ý người dùng là điều
nghiên cứu đo. Đổi sau khi xem kết quả. Chủ dự án quyết (2026-12-04): báo cáo và slide không báo bản 55/15/20/5/5; code vẫn tính
(`composite_prereg`). **Báo cáo và slide
(chủ dự án):** luôn có cả điểm tổng chính và phương án "chỉ ý người dùng" (×100, đã khai báo trước), cho phép so chính
(spec xong so với vibe một phát), Sonnet và Haiku.

**Thứ tự kết quả trong báo cáo (chủ dự án, 2026-12-01):**
1. **RQ chính:** spec xong so với vibe một phát (lúc người dùng mở app lần đầu).
2. **RQ mở rộng, khi có vòng phản hồi:** spec so với vibe sau các vòng thử app và phản hồi (điểm cuối K = 5), và quỹ đạo
   của vibe qua từng vòng: cần bao nhiêu vòng, bao nhiêu công người dùng (E1, E2) và token để đuổi kịp spec. Phần
   phương pháp ghi rõ phép so K = 5 này là phép thử chính đã đăng ký trong prereg-v2, đổi vai trò sau khi đã xem kết
   quả tạm; số liệu của nó báo đầy đủ như đã đăng ký (họ Holm mục 3.7).
3. **Phân tích phụ:** spec so với ablation (tác dụng của việc trả lời câu hỏi); theo loại mục, mục ẩn so với mục smoke
   (E3); bảng chất lượng code và kiểm độ vững trọng số; coverage theo luật repo.

Lưu ý tên gọi: "ablation" chỉ dùng cho nhánh thứ ba (quy trình spec, người dùng không trả lời câu hỏi), không dùng cho
các vòng phản hồi của vibe.

**Bổ sung 2026-12-01 (chủ dự án): coverage theo luật repo, khám phá.** Bộ chấm hiện không đo coverage (chỉ đo agent có
sửa file test không, chỉ số phụ 13). Thêm một chỉ số khám phá, không vào điểm tổng hợp, chấm đúng luật của repo tại
commit nền `39dbf0af` (`docs/engineering-guide.md` mục Tests, `frontend/vitest.config.ts`): backend ≥ 90% cả bộ test,
frontend ≥ 90% dòng và câu lệnh (`npm run test:coverage`). Mỗi cây được chấm (K = 5, vibe một phát) báo: coverage
backend và frontend, đạt hay không đạt ngưỡng repo, và coverage trên đúng phần code agent thêm hoặc sửa (diff coverage).
Chạy trong hậu kỳ trên máy, không tốn quota Claude; cùng luật cho mọi nhánh.

**Bổ sung 2026-12-01 (chủ dự án): chất lượng code báo riêng, trọng số chính giữ nguyên.** Điểm tổng hợp giữ trọng số đã
chốt (55 ý định, 15 hồi quy, 20 review mù, 5 cổng chất lượng, 5 vi phạm mới); không đổi sau khi đã xem kết quả tạm. Báo
cáo thêm: (a) bảng từng thành phần theo nhánh (ý định, hồi quy, review, cổng chất lượng, vi phạm mới, coverage theo
luật repo) cho cả kết quả chính (mục 14) và kết quả theo prereg-v2; (b) kiểm độ vững với trọng số nghiêng về chất lượng
code: 35 ý định, 15 hồi quy, 30 review, 10 cổng chất lượng, 10 vi phạm mới, và xem kết luận có đổi không. Cả hai là phân
tích phụ.

**Chi phí công người (RQ2; chủ dự án 2026-12-03; hằng số chốt trước khi có số liệu cuối).** Cùng luật cho mọi nhánh;
báo phút mức thấp và mức cao, kèm phân tích độ nhạy; là ước lượng theo mô hình, không phải giờ người thật đo được.
- Gõ: số chữ người dùng gõ ÷ 20–40 chữ/phút (Karat và cộng sự 1999; Dhakal và cộng sự 2018).
- Đọc tin nhắn và tài liệu phải duyệt (spec, plan, tin nhắn dài kết thúc bằng câu hỏi): hai mức, **lướt** 400–700
  chữ/phút (Rayner và cộng sự 2016, đọc lướt) và **đọc kỹ** 150–250 chữ/phút (Brysbaert 2019, chỉnh xuống cho văn bản
  kỹ thuật); báo cả hai, mặc định dùng lướt cho tài liệu dài, đọc kỹ cho câu hỏi ngắn.
- Chờ app khởi động mỗi vòng thử: đo thật từ trace (thời điểm dựng stack đến lúc bắt đầu thử); là mức tối thiểu vì bộ
  chạy dùng cache build. Spec chỉ tính khi được thử app.
- Thử app: mỗi thao tác (mở trang, bấm, điền) 6–15 giây; hiểu một trang 20–45 giây; mỗi lần đăng nhập hoặc đổi vai trò
  20–60 giây; mỗi bước chuẩn bị dữ liệu thử 15–45 giây (mô hình kiểu KLM, Card, Moran và Newell 1980; số thao tác đếm từ
  script thử app được lưu `smoke-N/smoke/run.py`).
- Mô tả mỗi lỗi báo lại: 30–120 giây.
- Kèm số lần chuyển ngữ cảnh (chờ app, đổi tài khoản, quay lại chat) như chỉ báo độ mệt, không quy ra phút.

**Bổ sung 2026-12-03 (chủ dự án): thành phần đo thêm và kịch bản của chủ dự án.** Cùng luật cho mọi nhánh; trong
`sdlc_analysis.b3_effort`, có test.
- **Chờ app khi khởi động lại (đo thật, thay chờ app từ trace làm mức thực tế).** Đo trên máy này
  (`code/analysis/src/sdlc_analysis/b3_restart_bench.json`, script `code/analysis/scripts/b3_restart_bench.py`, ghi
  lệnh, cấu hình máy, ngày): bản sao cây K = 5 của 3 lượt vibe khác nhiệm vụ (active-sessions, glossary, audit-log,
  Sonnet), không chép node_modules/.venv, không dùng cache hay sandbox chấm của thí nghiệm; mỗi cây 2 lần, lấy trung vị.
  Lệnh theo README của repo ("Cách làm việc hằng ngày"): Postgres/Qdrant bằng compose, `pharma-agent migrate` rồi
  `serve`, song song `npm --prefix frontend run dev`; xong khi cả hai trả lời HTTP. Kết quả: khởi động lại (dừng, migrate,
  chạy hai server) 7,2 giây; `uv sync` khi uv.lock đổi 0,03 giây (cache uv sẵn); `npm ci` 15,5 giây (cache npm thường);
  migrate có migration mới 3,7 giây (đã nằm trong lần khởi động sau khi cài); dựng Postgres/Qdrant từ đầu 11,3 giây (báo
  riêng, không tính mỗi vòng vì theo README dữ liệu chạy sẵn). Mỗi vòng thử app: chờ = trung vị khởi động lại, cộng
  trung vị `uv sync` nếu diff của vòng đó (từ snapshot trước vòng thử trước, hoặc commit nền, đến snapshot cuối trước vòng
  này) đụng `uv.lock`, cộng trung vị `npm ci` nếu đụng `frontend/package-lock.json`. Tổng phút dùng mức này; chờ app từ
  trace giữ bên cạnh (`minutes_cached`). **Lưu ý:** số đo cho thấy trace không phải mức dưới: trace dựng cả stack Docker
  (trung vị 38 giây một vòng, 16–1030), dài hơn khởi động lại server dev (7,2 giây); báo cả hai cột.
- **Chờ agent (báo riêng, không cộng vào công chủ động).** Mỗi trả lời của agent: tổng `wall_s` trong meta của các lượt
  gọi tạo ra nó (lượt lỗi tính vào trả lời kế tiếp; lỗi hết quota là việc của bộ chạy, bỏ). Chờ agent = các trả lời sau
  một lượt người dùng được tính (phản hồi, trả lời câu hỏi hay duyệt) và các lần "Tiếp tục đi." nối sau đó; chờ sau brief
  đầu và sau `decide_yourself`/`procedural` báo riêng (cột "all"). Cả hai nhánh (spec chờ cả khi trả lời và duyệt).
- **Công chủ động** = gõ + đọc + thử app + mô tả lỗi (không có chờ); tổng = công chủ động + chờ app (khởi động lại).

**Kịch bản "Giả định theo thực tế (chủ dự án)" (2026-12-03).** Là **giả định của chủ dự án, không đo**; báo cạnh mô hình
chuẩn, không thay mô hình chuẩn (khối `CONSTANTS_OWNER`, nhãn `OWNER_LABEL`). Khác mô hình chuẩn:
- Đọc: tài liệu spec và tin nhắn dài đọc lướt 700 chữ/phút, câu hỏi và tin nhắn ngắn 250 chữ/phút (cả mức thấp và cao).
- Thử app: thêm thời gian nghĩ mỗi bước smoke 30–90 giây (nghĩ thử gì, tìm ở đâu), mọi vòng thử app, mọi nhánh.
- Thử lại: mỗi vòng thử sau, thử lại mọi lỗi đã báo ở các vòng phản hồi trước (đếm từ số lỗi đã báo), mỗi lỗi một thao tác
  và một trang (6–15 giây cộng 20–45 giây).
- Chờ app: khởi động lại đo thật, có cài thư viện khi lockfile đổi.
- Các hằng số còn lại như mô hình chuẩn. Độ nhạy xét dấu vibe − spec qua 2^7 = 128 tổ hợp các hằng số có hai mức.

**Cách báo công người (chủ dự án, 2026-12-03):** mỗi con số phút báo bằng điểm giữa của khoảng thấp–cao làm số chính, kèm khoảng trong ngoặc, ví dụ "42 (24–61) phút"; kèm tỉ lệ vibe/spec ở mức thấp và mức cao.

**Thời gian rảnh và mức phải bám máy (RQ2; chủ dự án, 2026-12-03).** Đo từ trace, không giả định: các lần chờ agent sau
mỗi tin của người dùng (`wall_s` trong `meta.json` của từng lượt agent). Báo theo nhánh: khoảng rảnh dài nhất; tổng thời
gian rảnh ở các khoảng ≥ 10 và ≥ 15 phút (người dùng đi làm việc khác được); số lần chờ ngắn hơn ngưỡng (phải ngồi chờ);
thời gian bám máy = từ tin đầu đến lần tương tác cuối của người dùng, trừ các khoảng rảnh dài; phân bố sự chú ý theo
thời gian (phần tương tác dồn ở đầu hay rải suốt quá trình, ví dụ tỉ lệ tương tác trong nửa đầu thời gian lượt).

**Độ chính xác của các số đo thời gian (chủ dự án, 2026-12-03):** thời gian chờ agent, thời gian rảnh, mức bám máy và khởi động lại app chỉ là gần đúng, vì các lượt chạy song song trên cùng máy làm thời gian chờ dài hơn khi chạy riêng. Báo cáo nêu điều này; không chạy lại hay giảm song song để đo chính xác hơn.
