# B3 handoff

**2026-12-05 tối: xong.** 100/100 lần chạy đã chấm; Sonnet `colloquial-names` spec được chạy tiếp từ lần trả lời 4 sau sự cố
tiến trình mồ côi (thiết kế §13, bản cũ ở `/var/tmp/b3/main/superseded/*orphan-rerun*`). Coverage đủ 101 cây. Phân tích,
`usage.json`, `trajectory.json`, `cost-total.json` đã chạy lại; báo cáo (`docs/report/main.pdf`) và slide
(`docs/presentation/2026.1-IT5421_Nhom12_slide.pptx`) sinh từ số cuối. Thuyết trình sáng 2026-12-06. Dọn `/var/tmp/b3` chỉ khi chủ
dự án yêu cầu (xem `docs/b3/storage.md`).


Đọc file này trước khi làm gì với thực nghiệm B3. Cập nhật mục "Trạng thái" mỗi khi dừng hoặc chạy tiếp.

## Trạng thái (2026-12-04)

- **Chạy tiếp 15:46** (`resume.sh` + `grade_snapshots.py --jobs 3` + `watch.sh`). Quota 15:46: Bảo 53% tuần, Thịnh 82%,
  sun hết (mở lại Sat 05:00), Ultra 7% (đã reset, không còn mốc 70%). C: trống 147 GB. Repo ViPharmind nay là một thư
  mục `~/personal/vipharmind` ở nhánh `v2.0.0` (bỏ worktree `vipharmind-v2`); B3 chỉ dùng SHA ghim, đã kiểm còn đủ.
- **16:37 lượt dead** `claude-sonnet/password-reset/ablation/r0`: lượt 5 (gửi lại "Ok, làm đi." sau khi đổi sang tài
  khoản 4) bị API từ chối (`stop_reason: refusal`, category `reasoning_extraction`) → `error:success` → dead ở 4 câu
  trả lời. Không phải lỗi agent; 47 lần chạy tiếp qua tài khoản khác trước đó đều ổn. Theo rủi ro 8, lượt được chạy
  tiếp từ lượt đã lưu: `~/b3-work/scripts/resume_dead.sh <unit>` chờ runner chấm xong, cất `run.json`/`result.json`/
  `grading-records-*` vào `/var/tmp/b3/main/superseded/`, xóa `DONE-<task>` để `main2.sh` chạy tiếp. Nếu bị từ chối
  lại: ghi là lỗi hạ tầng không chạy lại được, loại cả cặp theo rủi ro 8.
  - 17:45 chạy tiếp lần 1: lại bị từ chối, cũng trên tài khoản 4 (mọi lượt thành công của phiên này chạy trên tài khoản
    3). Lần 2: `~/b3-work/scripts/resume_dead_on.sh <unit> 4=0` — runner riêng của password-reset (các lượt khác của
    nhiệm vụ đã chấm xong) với `SDLC_CLAUDE_WEEKLY_CAPS=4=0`, chỉ dùng tài khoản 1–3, đợi chúng có quota. Tài khoản là
    hạ tầng, cùng model, không đổi gì của lượt. Hỏng nữa thì loại cặp như trên.
  - Giả thuyết: 40 khối thinking (có chữ ký) của phiên đều tạo trên tài khoản 3. Chủ dự án 2026-12-04: nếu Bảo/Thịnh
    cũng từ chối thì đợi sun — `~/b3-work/scripts/sun_fallback.sh` (đang chạy) tự gọi `resume_dead_on.sh <unit>
    1=0,2=0,4=0`. Sun cũng từ chối thì mới loại cặp. Câu "Ok, làm đi." đúng luật ablation (mục 3.3), như 16 lượt
    ablation khác.
  - **20:03 qua được trên tài khoản 1 (Bảo)**: lượt chạy tiếp bình thường, không cần dự phòng sun.
- **22:58 SUSPECT `claude-haiku/publish-and-releases/spec/r0`: k5 0/13 mục, 3 test hồi quy trượt.** Đã soát:
  - Hồi quy trượt THẬT, tất định: chạy test nền `tests/test_cli_corpus.py` trên mã agent → `CorpusServices.__init__()
    missing 1 required positional argument: 'publish'` (agent thêm tham số bắt buộc). Không phải chập chờn. Luật 0
    điểm khi trượt hồi quy áp dụng như mọi lượt → điểm tổng 0, không đạt. Giữ nguyên, không chấm lại.
  - 0/13 mục vì agent chạy job xuất bản bằng tiến trình riêng `pharma-agent worker` (thêm vào compose, README); app
    chấm chỉ chạy `tests.e2e.server`, không có worker → job mãi `queued`. Đây là giới hạn đo (notes.md của nhiệm vụ đã
    lường: drain chỉ chờ asyncio task). Chỉ ảnh hưởng số mục đạt và phân tích độ nhạy bỏ luật 0 điểm.
  - **Chủ dự án quyết (2026-12-04 23:xx):** luật hồi quy giữ nguyên (không sửa luật sau khi thấy kết quả; bỏ luật chỉ
    báo trong phân tích độ nhạy đã khai báo). Worker là lỗi dụng cụ đo → sửa theo quy tắc chung cho MỌI lượt: agent
    thêm tiến trình nền (compose/README) thì app chấm khởi động nó; quét 100 lượt, chấm lại các lượt dính; ghi mục 13.
  - **Đã làm (commit 333d27a):** `appstack.agent_workers` + `b3/e2e_worker.py`, design §13. Quét 97 lượt: chỉ lượt
    này dính. Chấm lại 23:28: 0/13 → **4/13** (job xuất bản chạy xong; 9 mục trượt thật: không có tab/danh sách
    bản phát hành, không nút quay lại bản, không thẻ admin); hồi quy vẫn 3 test trượt; điểm cũ ở `grade_before_regrade`. Đã quét lại đủ 100 lượt (2026-12-05):
    chỉ lượt này dính.

- **TẠM DỪNG trưa thứ Bảy 2026-12-05** (chủ dự án tắt máy, chiều chạy tiếp). Coverage dừng giữa chừng: 112 file
  coverage đã có; đã dừng 3 tiến trình, xóa cây tạm `/var/tmp/b3/coverage-tmp/b3-cov-*` và container testcontainers.
  Chạy tiếp (idempotent, 3 tiến trình song song theo nhánh, từ `code/harness`):
  `for a in spec vibe ablation; do nohup nice uv run python ~/b3-work/scripts/coverage_trees.py /var/tmp/b3/main --arms $a >> ~/b3-work/logs/post-coverage-$a.log 2>&1 & done`.
  Sau đó: Task 1 của `docs/superpowers/plans/2026-12-05-b3-report-and-slides.md` (chạy lại analysis, trajectory, usage).
  Đang chờ chủ dự án: chọn cách chạy kế hoạch (subagent hay tự làm; đề xuất subagent cho Task 2–6, tự viết Task 7).
  Chi phí API (CLI báo, thực nghiệm chính, usage.json 07:20): Sonnet $2.678, Haiku $1.394, tổng khoảng $4.071; chưa
  cộng chấm mốc một phát (`/var/tmp/b3/snapshot-grading`, dry-run ước $136), pilot6 ($23,6), hiệu chỉnh: quét dở, chạy lại.
- **Đã xong 2026-12-05:** kiểm lại hồi quy ở mọi mốc (`recheck_snapshots.py`); review độc lập (Opus), sửa theo review
  (commit 9d00563, design §13 "Rà soát độc lập 2026-12-05"); phân loại test hồi quy trượt
  (`classify_regression.py --from-logs`, `/var/tmp/b3/main/regression-classes.json`); phân tích cuối
  `/var/tmp/b3/main/analysis.json`, log `~/b3-work/logs/analysis-final.log`. **Còn:** đo coverage đang chạy
  (`coverage_trees.py`, log `~/b3-work/logs/post-coverage.log`, idempotent), xong thì chạy lại phân tích (chỉ đổi
  bảng coverage, không đổi điểm tổng). Tiếp: tóm tắt kết quả cho chủ dự án, rồi bàn report + slide.
- **TẠM DỪNG 12:4x thứ Sáu 2026-12-04** (chủ dự án tắt máy, tối chạy tiếp): 68/100 lượt có điểm; hàng đợi chấm lại xong
  (14/14); E1 đang dở (idempotent). Mọi job đã dừng bằng SIGTERM + `stop.sh`, không còn container hay `claude -p`.
  Chạy tiếp: `~/b3-work/scripts/resume.sh`, rồi `grade_snapshots.py --arms vibe,ablation --jobs 3` (log
  `~/b3-work/logs/snapshots.log`), rồi `watch.sh`. Không cần hàng đợi chấm lại nữa. Đo quota bốn tài khoản trước.

- **Đã chạy tiếp** lúc 10:00 thứ Sáu 2026-12-04 (`resume.sh`, 3 runner). Quota lúc 09:59: Bảo 45% tuần (reset Tue 21:00),
  Thịnh 72% (reset Sun 21:00), sun 100% (reset Sat 05:00), Ultra 88% (> mốc 70%, harness bỏ qua; reset Fri 11:00).
- Hai hàng đợi chấm lại chạy song song (mỗi hàng 7 lượt, 14 lượt trong plan), log `~/b3-work/logs/regrade-queue.log`.
- Bộ theo dõi `watch.sh` chạy.
- 12:28 hàng đợi chấm lại xong cả 14 lượt; hết lượt `SUSPECT` (Haiku conversation-history spec 0 → 15/15, invitations
  spec 0 → 11/15 sau khi gộp worktree). Điểm E1 `reused` cũ của các lượt đó: chỉ có Haiku contact-change vibe reply-1
  (ghi 10:40, trước khi chấm lại) và đã xóa; lần chạy lại `grade_snapshots.py` sau khi đủ 100 lượt sẽ ghi lại.
- Chấm mốc vibe một phát (E1) **chủ dự án đã duyệt** (2026-12-04, dry-run: 39 cây, khoảng $136) và đang chạy song song
  từ 10:15: `grade_snapshots.py --arms vibe,ablation --jobs 3`, log `~/b3-work/logs/snapshots.log`, PID trong
  `snapshots.pid`. Tên stack chấm có `snap-rN` nên không trùng với runner hay chấm lại. Idempotent: chạy lại sau khi đủ
  100 lượt để chấm các lượt mới. **Phải làm:** sau khi hàng đợi chấm lại xong, xóa `grade.json` có trạng thái `reused`
  của 14 lượt trong hàng đợi (chúng lấy điểm cũ từ `result.json`) rồi chạy lại.
- 10:26 Haiku admin-console vibe (lượt chạy tiếp): chấm lỗi `GateToolingError` vì `node_modules` thiếu `.bin` (thư viện
  đã bị dọn tuần trước, lúc chấm đang được cài lại dở). Không có điểm nào được ghi; runner chạy lại và chấm lại với đủ
  thư viện. 8 lượt chạy tiếp còn lại có thể gặp y hệt; tự hồi phục, không cần làm gì.
- Quota 10:30: Bảo hết cửa sổ 5 giờ sau khoảng 25 phút (mở lại 14:50), Thịnh 51% cửa sổ 5 giờ (mở lại 13:00), sun hết
  quota tuần (mở lại Sat 05:00), Ultra reset 11:00. Quota là giới hạn chính, thêm việc song song không nhanh hơn.
- Lỗi vô hại lúc 10:00: 3 runner cùng tạo `b3dind` một lúc, hai runner lỗi tên trùng; driver tự chạy lại lúc 10:01.
- Trước đó: thực nghiệm chính tạm dừng từ 2026-11-29 khoảng 10:50.
- 62/100 lượt có điểm hợp lệ. Điểm bị hủy nằm ở `/var/tmp/b3/main/void/`.
- Không tiến trình nào chạy: driver, runner, hàng đợi chấm lại, bộ theo dõi đều dừng; `b3dind` đã dừng (runner tự bật lại).
- Chuẩn bị xong (2026-12-03), trên nhánh `b3-harness`:
  - sửa rò tiến trình app khi chấm (`72eb9c0`): tắt cả nhóm tiến trình, dọn app cũ trước khi bật, `infra_check.py`
    báo `STALE-APP`, `watch.sh` dừng ngay khi có;
  - phân tích sau chạy đã viết, chưa chạy (`27041ab` coverage, `19d2204` phân tích): `analysis.json` mở đầu bằng
    `primary_post_prereg`, rồi `primary_prereg`, `code_quality`.
  - 4 RQ (thiết kế mục 2): RQ1 độ đúng lúc mở app lần đầu (chính), RQ2 vòng phản hồi và chi phí, RQ3 chất lượng code,
    RQ4 nhờ đâu và khi nào; mô hình công người (cuối thiết kế, 2026-12-03): kịch bản chuẩn và kịch bản "Giả định theo
    thực tế (chủ dự án)", số chính là điểm giữa kèm khoảng; khởi động lại app đo thật (`b3_restart_bench.json`);
    thời gian rảnh và mức bám máy (`2c2cdeb`). Số tạm trên 61 lượt nằm trong lịch sử trò chuyện, sẽ tính lại khi đủ 100.
- Lưu ý khi tới bước chấm mốc một phát: chạy `grade_snapshots.py --arms vibe,ablation` (mặc định chỉ vibe, nhưng có lượt
  ablation từng được smoke). Sau đó chạy lại `coverage_trees.py` và phân tích để mốc một phát có coverage. Coverage chạy
  lâu (khoảng 100 cây, mỗi cây cả bộ test backend và frontend).

## Toàn bộ việc còn lại, theo thứ tự

1. Chạy hết các lượt chính còn lại cho đủ 100: khoảng 29 lượt chưa chạy và 9 lượt chạy tiếp từ chỗ dừng.
2. Chấm lại khoảng 16 lượt trong hàng đợi (trùng container, worktree mất, sửa ngoài quy trình).
3. Hậu kỳ `post.sh`: gộp worktree và chấm lại, quét rò rỉ, kiểm tra lại hồi quy lúc máy yên, coverage theo luật repo,
   phân tích, báo cáo token và chi phí.
4. Dry-run chấm mốc vibe một phát (E1, `--arms vibe,ablation`), báo chủ dự án ước tính quota, chủ dự án duyệt thì
   chấm; rồi chạy lại coverage và phân tích.
5. Phân tích theo thiết kế mục 14: RQ chính (spec xong so với vibe một phát), RQ mở rộng (vibe sau các vòng phản hồi,
   K = 5, và quỹ đạo theo vòng; ghi rõ đây là phép thử chính của prereg-v2), phân tích phụ (ablation, theo loại mục,
   chất lượng code, coverage).
6. Báo kết quả cho chủ dự án, rồi viết báo cáo (`docs/report`, slide `docs/presentation`) khi chủ dự án yêu cầu.
7. Dọn đĩa khi chủ dự án đồng ý (plan, mục "Sau thực nghiệm chính"). Kèm theo: worktree `.worktrees/run`, `run2`,
   `run3` (repo research) giữ dữ liệu thô duy nhất của nghiên cứu đợt đầu (`results/raw/main`, `main-tiers`, `brief`,
   `haiku`, khoảng 9.900 file, không có trên `main`); chép sang chỗ cố định rồi mới xóa, hỏi chủ dự án trước.

## Chạy song song để đỡ chờ (chủ dự án, 2026-12-03)

Việc nào không ảnh hưởng kết quả thì chạy song song, đừng làm lần lượt từng việc:
- Chạy song song được: các runner (3 nhiệm vụ, mỗi nhiệm vụ 2 agent), hàng đợi chấm lại cùng lúc với runner, chấm mốc
  một phát với nhiều job (`grade_snapshots.py --jobs N`), viết code hay phân tích bằng subagent trong lúc chờ, đo
  quota, dọn dẹp.
- Giữ giới hạn để không làm sai kết quả: theo dõi RAM (WSL 22 GB; khi swap > 4 GB hoặc `/proc/pressure/memory` full
  > 10% thì giảm số việc chạy cùng lúc); kiểm tra lại hồi quy lúc máy yên (`recheck_regression.py`) chạy một mình vì
  test chập chờn khi tải cao; coverage chạy tối đa 2 cây cùng lúc vì test chập chờn có thể làm sai số coverage.
- Quota là giới hạn chính: thêm việc song song không làm nhanh hơn khi mọi tài khoản đang hết quota.
- Mục tiêu là xong thực nghiệm nhanh. Các số đo thời gian (chờ agent, thời gian rảnh, mức bám máy, khởi động lại app)
  chỉ là gần đúng: chạy song song làm thời gian chờ dài ra, báo cáo ghi rõ như vậy. Không giảm song song hay chạy lại gì
  chỉ để các số này chính xác hơn; chúng tính sau từ log, không làm chậm lượt chạy.

## Đọc trước

1. `docs/superpowers/plans/2026-11-26-b3-harness-and-pilot.md`, mục "Tạm dừng 2026-11-29 … cách chạy tiếp" và "Sau thực
   nghiệm chính": danh sách việc theo thứ tự, có lệnh.
2. `docs/superpowers/specs/2026-11-25-realistic-spec-vs-vibe-design.md`, mục 13, 14 và các bổ sung cuối file.
3. thiết kế mục 13–14: mọi thay đổi sau prereg-v2, lý do, quyết định của chủ dự án.
4. `docs/b3/storage.md`: dữ liệu nằm đâu, cách dọn.

## Chạy tiếp

- Làm trong worktree `~/personal/HUST/research-topic-1/.worktrees/b3-harness` (nhánh `b3-harness`), không phải `main`.
- Đo quota bốn tài khoản trước khi chạy (lệnh gọi 1 token, đọc tiêu đề `anthropic-ratelimit-unified-*`; xem
  `code/harness/src/sdlc_harness/claude_accounts.py`).
- `docker ps -a | grep -E "agent-turn|^b3-"` phải rỗng (trừ `b3dind`).
- `~/b3-work/scripts/resume.sh` (3 runner, `B3_NO_K10=1`).
- Hàng đợi chấm lại: `~/b3-work/scripts/regrade_queue.sh "<lý do>" <lượt…>`; danh sách lượt trong plan; log
  `~/b3-work/logs/regrade-queue.log`.
- Bộ theo dõi: `~/b3-work/scripts/watch.sh`; sức khỏe: `python3 ~/b3-work/scripts/infra_check.py` (dòng `SUSPECT`,
  `ERROR`, `STALE-APP`).
- Khởi động lại runner: SIGTERM driver và runner, chờ chúng thoát, kiểm tra không còn container `agent-turn`.
- Đủ 100 lượt: `post.sh`, rồi dry-run `grade_snapshots.py` và báo chủ dự án ước tính quota trước khi chấm mốc vibe một
  phát (đầu vào bắt buộc của kết quả chính, mục 14).

## Tài khoản Claude

- Thứ tự: Bảo → Thịnh → sun → Ultra. **Từ 2026-12-04 Ultra không còn mốc 70%** (chủ dự án); `SDLC_CLAUDE_WEEKLY_CAPS`
  mặc định rỗng. 10:47 đã dừng và bật lại mọi job (driver, 2 hàng đợi chấm lại với các lượt chưa `ok`, E1, watch) để
  dùng ngay; 10:50 lượt đầu chạy trên Ultra.
- Token: `~/.config/claude/oauth-token{-bao,-thinh,-sun,}` (cái cuối là Ultra). Không in, không log, không commit, không
  xóa. Alias `claude-token` trong `~/.bashrc` trỏ vào token Bảo.

## Quy tắc của chủ dự án

- Trả lời bằng tiếng Việt.
- Không push, không force-push khi chưa hỏi.
- Commit repo research kết thúc bằng `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; commit ViPharmind và
  template không ghi AI.
- Không commit file chưa commit của chủ dự án (`docs/report`, `docs/presentation`, `docs/team` ở repo research; các
  `calibration/report.json` đang sửa dở thì hỏi trước).
- Không pgrep/pkill trong lệnh; kill theo PID cụ thể.
- Trước khi xóa: liệt kê file bị ignore có thể là sản phẩm và hỏi.
- Không đổi thiết kế, trọng số hay luật chấm mà không ghi thiết kế mục 13–14; quyết định nào đưa ra sau khi đã xem
  kết quả tạm thì ghi rõ.
- Chủ dự án tự lo cài đặt nguồn điện Windows; không đụng tới.

## Bài học vận hành

- Mọi lỗi đo phát hiện được được tóm tắt trong thiết kế mục 13–14 và lịch sử git. Hay gặp: hết quota bị đọc nhầm thành chết, worktree chưa
  gộp, container chấm trùng tên, CLI giết việc nền sau 10 phút, container agent mồ côi khi dừng runner, app chấm chạy sót.
- Lượt nghi lỗi đo (`SUSPECT`): xem bằng chứng của checker và trạng thái cây code; lỗi hạ tầng thì sửa rồi chấm lại hoặc
  chạy tiếp; kết quả thật thì ghi vào `~/b3-work/suspect-reviewed.txt`.
- Chỉ tính code trong các commit chụp theo quy trình (`b3 snapshot: agent reply N`).
- Máy: WSL 22 GB RAM, 12 luồng; chạy 3 nhiệm vụ song song; ổ C: hẹp, dọn thư viện của các lượt đã chấm khi cần
  (chấm lại tự cài lại).
