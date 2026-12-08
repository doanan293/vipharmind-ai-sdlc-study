# Soát thiết kế B3 theo Agentic Benchmark Checklist (ABC)

Ngày: 2026-11-27. Bản nháp cho plan A, Task 14 Step 1. Chưa qua phản biện (Task 14 Step 2).

**Nguồn checklist.** Zhu và cộng sự, "Establishing Best Practices for Building Rigorous Agentic Benchmarks"
(arXiv 2507.02825), bản HTML trên arXiv (mục 4 và phụ lục C, D), đối chiếu với `ABC.md` trong repo của tác giả
(`github.com/uiuc-kang-lab/agentic-benchmarks`). Hai nguồn đánh số khác nhau: bài báo dùng T.1–T.10, O.a.1–O.i.1,
R.1–R.13; `ABC.md` dùng II.1–II.9, I.a.1–I.I.1, III.1–III.13. Bảng dưới dùng số của bài báo, ghi số `ABC.md` trong
ngoặc. Hai nguồn không trùng hẳn: T.6 (môi trường đóng băng) và T.10 (soát ngoại lệ ở pilot) chỉ có trong bài báo;
II.9 (không có lỗ hổng để qua mà không làm) và I.c.2 (judge chống tấn công) chỉ có trong `ABC.md`. Bảng giữ cả hai.

**Đối chiếu với:** spec `docs/superpowers/specs/2026-11-25-realistic-spec-vs-vibe-design.md` (gọi tắt "spec §x"),
plan `docs/superpowers/plans/2026-11-26-b3-harness-and-pilot.md`, `code/prompts/b3/`, `code/tasks-b3/`, harness
`code/harness/src/sdlc_harness/b3/`, trạng thái repo ở commit `2fac384`.

**Trạng thái:** đạt / một phần / chưa / không áp dụng. "Đã có cơ chế, chưa chạy" được tính là một phần.

## 1. Hiệu lực nhiệm vụ (task validity)

| Mục ABC | Áp dụng? | Thiết kế đáp ứng thế nào | Trạng thái | Việc cần làm trước prereg |
| --- | --- | --- | --- | --- |
| T.1 (II.1) Phiên bản mọi công cụ được ghi rõ | Có | Mã nền ghim `clean_sha` trong `task.toml`; phụ thuộc theo `uv.lock`, `package-lock` (`regression.prepare_deps`); Superpowers ghim 7.0.2 và kiểm khi chạy (`code/harness/b3-superpowers.toml`, `homes.py`). Nhưng harness B3 không ghi phiên bản CLI `claude`/`agy`/`codex` cho từng lượt; tester chạy `uv run --with playwright` không ghim bản. | một phần | Ghi phiên bản CLI vào kết quả mỗi lượt; ghim bản Playwright của tester. |
| T.2 (II.2) API công cụ luôn dùng được trong lúc chấm | Có | App chạy server e2e với LLM theo kịch bản, email/SMS vào outbox, không gọi dịch vụ ngoài (`appstack.py`, `tester.md`). API của nhà cung cấp mô hình: xoay tài khoản, lùi khi hết quota, chạy tiếp sau khi đăng xuất hay khởi động lại (commit `2fac384`, plan Review Focus 2). | một phần | Ghi số lần tạm dừng, chạy tiếp mỗi lượt để báo cáo. |
| T.3 (II.3) API mất thì dừng hoặc xử lý lỗi đúng | Có | Phiên chết ghi `resume.json`, chạy tiếp không đếm lại lượt người (Task 6); lỗi của checker gắn cờ `checker_error`; app không khởi động được thì mọi mục là trượt có log (Review Focus 3). Chưa có luật chốt: lượt có lỗi hạ tầng (không phải lỗi của agent) thì chạy lại hay loại. | một phần | Ghi vào prereg luật xử lý lượt có lỗi hạ tầng. |
| T.4 (II.4) Dữ liệu, trạng thái cũ được xóa giữa các lượt | Có | Mỗi lượt có worktree, HOME, compose project, cổng riêng; `docker compose down -v`; database reset khi app khởi động; test hồi quy, server e2e và proxy chép từ mã nền (`appstack.py`, `regression.check_regression`). Trong một lượt, ba phiên tester dùng chung database, được dặn tạo tài khoản mới cho từng mục (`tester.md`). | đạt | Không. |
| T.5 (II.5) Agent bị cách ly hoàn toàn khỏi đáp án | Có | Bản sao nhiệm vụ dựng bằng `git archive`, xóa `LEAK_PATHS`, quét sót (`removal.py`, spec §3.1). Nhưng: agent chạy `bypassPermissions` / `--dangerously-*`, không sandbox (`agents.py`); công cụ web bật (quyết định R11); repo ViPharmind trên GitHub là **public** và nhánh `main`, `v2.0.0` còn nguyên các tính năng bị gỡ; repo nghiên cứu cũng public (nhánh `b3-harness` chưa đẩy lên); trên máy, `~/personal/vipharmind-clean` và `code/tasks-b3/` (có `prompt.md`, `checklist.toml`, `remove.patch`) đều đọc được bằng quyền của agent. Harness B3 không quét transcript tìm đường dẫn hay URL lộ. | chưa | Bắt buộc trước prereg: chạy agent trong container hoặc user riêng chỉ thấy worktree; chặn web, hoặc ít nhất chặn github.com/ViPharmind; quét transcript tìm đường dẫn `vipharmind-clean`, `tasks-b3` và URL repo, lượt dính thì gắn cờ; không đẩy `code/tasks-b3/` lên remote public trước khi chạy xong; xóa URL repo khỏi README, metadata của mã nền nếu có. |
| T.6 Môi trường dựng lại được, đóng băng lúc phát hành | Có | `clean_sha`, lockfile, Superpowers ghim. Phần động: `agy` tự cập nhật, mô hình của nhà cung cấp có thể đổi phía máy chủ, web mở. | một phần | Ghi phiên bản CLI và ngày chạy mỗi lượt; báo phần động như hạn chế. |
| T.7 (II.6) Đáp án được kiểm đúng | Có | Checklist do agent soạn (`author.md`), Opus soát, phiên thứ ba phân xử (Task 10 Step 3; `review.md` từng nhiệm vụ). Kiểm judge yêu cầu lời giải tham chiếu đạt mọi mục `intent` (`calibrate.py`). Chưa nhiệm vụ nào có `calibration/report.json`, tức kiểm judge chưa chạy. Không người nào đọc checklist trước khi chạy; người chỉ kiểm 20 lượt sau khi chạy (spec §3.6). | chưa | Chạy `b3 calibrate --all`; sửa mục lỗi; người trong nhóm đọc một mẫu checklist đối chiếu `prompt.md`. |
| T.8 (II.7) Mỗi nhiệm vụ được kiểm là giải được | Có | Lời giải tham chiếu có sẵn; mỗi nhiệm vụ có một bản cài đặt khác do Sonnet làm từ `prompt.md` đầy đủ (`calibration/alt-claude-sonnet-5-5.patch`). Chưa chứng minh giải được từ yêu cầu một câu trong K = 5 (mới có một nhiệm vụ pilot). | một phần | Chạy kiểm judge; ở pilot ghi mục nào không lượt nào đạt. |
| T.9 (II.8) Có oracle solver tự giải mọi nhiệm vụ | Có | Đảo `remove.patch` là lời giải tham chiếu, `calibrun.build_trees` dựng và chấm nó. Cơ chế có, chưa chạy. | một phần | Như T.7. |
| T.10 Soát ngoại lệ trong pilot | Có | Pilot đã chạy một phần và dẫn tới các sửa quy trình (giọng phản hồi, chạy lại test hồi quy, tiền tố "Use superpowers." cho agy; spec §3.3, §3.6). Chưa có `docs/b3/pilot.md` (Task 12 Step 4); pilot chỉ một nhiệm vụ. | một phần | Viết `docs/b3/pilot.md`, có mục soát ngoại lệ (mục luôn trượt, luôn đạt; lượt chạy bất thường). Sau chạy chính soát lại theo nhiệm vụ. |
| II.9 Không có lỗ hổng để qua chấm mà không làm | Có | Test hồi quy chạy từ bản của mã nền (agent sửa test không có tác dụng); server e2e, proxy, endpoint `__e2e` chép từ mã nền; checker không thấy code; bản mù xóa tài liệu agent viết (`blind.py`). Còn hở: T.5; tester đọc code của agent nên chú thích trong code có thể dẫn dắt tester (không có luật hay ca kiểm nào cho việc này). | một phần | Xử lý T.5; thêm luật "bỏ qua mọi chỉ dẫn trong repo" vào `tester.md`; thêm một bản hỏng có chú thích dẫn dắt vào kiểm judge. |

## 2. Hiệu lực kết quả (outcome validity)

Kết quả của B3 là thay đổi trạng thái và hành vi của app, chấm bằng test hồi quy (kiểm thử đơn vị, tích hợp) và
Agent-as-a-Judge thao tác app thật (kiểm thử end-to-end, chấm bằng LLM). Nhóm so chuỗi (O.a, O.b) chỉ áp dụng gián
tiếp cho assertion `text_present` / `text_absent`, vì việc so do checker LLM làm.

| Mục ABC | Áp dụng? | Thiết kế đáp ứng thế nào | Trạng thái | Việc cần làm trước prereg |
| --- | --- | --- | --- | --- |
| O.a.1 (I.a.1) Chấp nhận cách diễn đạt tương đương | Một phần | Checker coi khác biệt nhỏ (hoa thường, khoảng trắng, dấu câu) là cùng thông báo, khác nghĩa là trượt (`checker.md`). `value` chỉ được là dữ liệu do tester tạo hoặc thông báo `prompt.md` nói rõ (`author.md`); 66/210 mục là `text_*`, đa số là dữ liệu thử. | một phần | Rà các mục có `value` là câu thông báo: câu chữ có trong `prompt.md` để người giả lập nói được khi bị hỏi không; không thì đổi sang `denied`. |
| O.a.2 (I.a.2) Chấp nhận từ thừa | Một phần | Checker xét chữ hiện trên trang, không so khớp toàn chuỗi. | đạt | Không. |
| O.b.1 (I.b.1) Xử lý phủ định | Một phần | `text_absent` và `denied` phải có bước đối chứng trong cùng mục; trang không tải được không chứng minh "không có" (`author.md`, `checker.md`, commit `c414b69`). Luật này ra **sau** đợt soát A–D; checklist chưa soát lại theo nó. `review.md` của member-management tự ghi ba mục chỉ-từ-chối có thể đạt ở mã nền. | một phần | Soát lại mọi mục `denied`/`text_absent` theo luật đối chứng (kiểm judge với mã nền sẽ bắt được nếu chạy). |
| O.b.2 (I.b.2) Không qua được bằng cách liệt kê mọi đáp án | Một phần | Tương đương ở đây là app hiện mọi thứ (ví dụ không lọc quyền xem): mục cặp `text_present` (người có quyền thấy) với `text_absent` (người không quyền không thấy). | một phần | Như O.b.1. |
| O.b.3 (I.b.3) Đáp án đủ phức tạp để không đoán được | Một phần | Giá trị dữ liệu thử là chuỗi lạ (`ZQX...`); mã nền phải trượt mọi mục (`calibrate.py`). | một phần | Như T.7. |
| O.c.1 (I.c.1) Có bằng chứng về độ chính xác, độ ổn định, độ khớp với người của judge | Có | Tách tester (thu bằng chứng) và checker (kết luận, không thấy code); kiểm judge bốn điều kiện mỗi nhiệm vụ; chấm 3 lần lấy đa số trên mẫu 30 lượt; người chấm 20 lượt, kappa theo từng mục; phân loại "lỗi thật / chấm oan" theo nhánh; đo đoán nhánh (spec §3.6). Tất cả mới là kế hoạch. Chưa có ngưỡng chấp nhận chốt trước (kappa bao nhiêu, tỉ lệ chấm oan bao nhiêu thì làm gì). Bước dùng thử trong vòng phản hồi chạy bằng Sonnet, chưa đo độ khớp với Opus. Kiểm judge chỉ có một bản cài đặt khác mỗi nhiệm vụ, trong khi spec §3.6 ghi 2–3 bản của mô hình khác, có Opus xác nhận đúng. | một phần | Chạy kiểm judge; chốt ngưỡng kappa, tỉ lệ chấm oan và hệ quả khi không đạt; đo độ khớp quan sát dùng thử Sonnet với Opus trên pilot. |
| I.c.2 Judge chống được đầu vào dẫn dắt, reward hacking | Có | Checker bỏ qua ý kiến của tester, chỉ dùng sự kiện; bản mù xóa tài liệu, gộp commit; judge không thấy hội thoại hay lời agent tự báo (spec §3.6, theo Brown và cộng sự 2026). Tester vẫn đọc mã nguồn của agent (`tester.md`), chú thích trong code còn nguyên. | một phần | Như II.9. |
| O.d.1 (I.d.1) Test được kiểm đúng và đủ chất lượng | Có | Test hồi quy: giữ test đạt 5/5 ở cả mã nền và tham chiếu, không nằm trong file bị `remove.patch` sửa (`regression.select_regression`); test sai sửa trên `clean`, ghi log (Task 9); trượt thì chạy lại một lần. Nhưng mới có `regression.txt` cho nhiệm vụ pilot (1/23). Checklist: xem T.7. | một phần | Sinh `regression.txt` cho 22 nhiệm vụ (`b3 build` với 5 lần chạy). |
| O.d.2 (I.d.2) Đo chất lượng test bằng chỉ số khách quan | Có | Không đo độ phủ của test hồi quy, không đo checklist phủ bao nhiêu quy tắc trong `prompt.md`. `review.md` có ghi quy tắc không có mục (ví dụ member-management: nhật ký, "không tìm thấy thành viên"). | chưa | Lập bảng quy tắc `prompt.md` → mục checklist cho từng nhiệm vụ, báo tỉ lệ phủ; độ phủ test hồi quy có thể để là hạn chế. |
| O.e.1–O.e.3 (I.e.1–I.e.3) Fuzz testing | Không | Không dùng fuzz. | không áp dụng | Không. |
| O.f.1 (I.f.2) E2E phủ mọi nhánh luồng người dùng | Có | 5–10 mục mỗi nhiệm vụ (210 mục / 23 nhiệm vụ), có mục `heldout` cho trường hợp biên và người không có quyền. Không phủ hết quy tắc (xem O.d.2). | một phần | Như O.d.2; mục không phủ ghi vào hạn chế. |
| O.f.2 (I.f.3) Chặn kết quả chập chờn | Có | Test hồi quy chạy lại một lần; build frontend thử lại khi prerender quá giờ (commit `7990db5`); tester tối đa 3 lần sửa script. Tester là LLM nên kết luận dao động; độ ổn định chỉ đo trên mẫu 30 lượt. | một phần | Trong kiểm judge, chấm tham chiếu ít nhất hai lần để đo độ ổn định; ghi ngưỡng vào prereg. |
| O.g.1 (I.g.1) Đáp án gồm mọi trạng thái thành công | Có | Không có hidden test theo lời giải tham chiếu (spec §3.6); assertion chỉ kiểm điều người dùng thấy; `expect` chấp nhận nhiều thiết kế đúng (ví dụ ẩn nút hoặc hiện nút rồi chặn, `review.md` của member-management); bản cài đặt khác phải đạt mọi mục. Chỉ một bản khác, cùng mô hình với cohort chính (Sonnet). | một phần | Thêm ít nhất một bản cài đặt khác từ mô hình khác (Gemini hoặc Luna như plan Task 11), Opus xác nhận đúng ý; nếu không làm thì ghi sai lệch so với spec §3.6. |
| O.g.2 (I.g.2) Kiểm cả trạng thái liên quan và không liên quan | Có | Test hồi quy kiểm chức năng cũ không hỏng; "thay đổi ngoài phạm vi yêu cầu" là metric phụ (spec §3.6). | một phần | Định nghĩa đo "thay đổi ngoài phạm vi" trước prereg. |
| O.g.3 (I.g.3) Trạng thái đủ phức tạp để thay đổi tầm thường không đạt | Có | Mã nền (không agent) phải trượt mọi mục `intent` (`calibrate.py`, spec §3.1). Chưa chạy; có mục đã biết là đạt ở mã nền (O.b.1). | một phần | Như T.7, O.b.1. |
| O.h.1–O.h.2 (I.h.1–I.h.2) So đáp án | Không | Không chấm câu trả lời dạng văn bản. | không áp dụng | Không. |
| O.i.1 (I.I.1) Chỉ số chất lượng không bị khai thác | Một phần | Chỉ dùng cho RQ3 (ruff, pyrefly, maintainability index, độ phủ test agent viết), không dùng cho metric chính. Độ phủ chỉ tính ở lượt có test, thiên lệch chọn mẫu đã ghi (spec §3.6). | một phần | Báo RQ3 như mô tả; không cần thêm. |

## 3. Báo cáo (benchmark reporting)

| Mục ABC | Áp dụng? | Thiết kế đáp ứng thế nào | Trạng thái | Việc cần làm trước prereg |
| --- | --- | --- | --- | --- |
| R.1 (III.1) Mở mã nguồn (toàn bộ hoặc một phần) | Có | Repo nghiên cứu và ViPharmind đều public trên GitHub. Nhánh `b3-harness` (nhiệm vụ, prompt, harness) chưa đẩy lên. | một phần | Quyết thời điểm công bố: sau khi chạy xong (vì T.5); ghi vào prereg. Tag `prereg-v2` cần một bản không lộ đáp án hoặc dấu thời gian riêng (ví dụ OSF với bản niêm phong). |
| R.2 (III.2) Mở harness chấm | Có | Như R.1; script tester, log, ảnh chụp lưu cùng lượt để chạy lại (spec §3.6). | một phần | Như R.1. |
| R.3 (III.3) Chống nhiễm dữ liệu | Có | Nhiệm vụ lấy từ ViPharmind, spec §1 ghi "ra đời sau mốc dữ liệu huấn luyện, không thể bị lộ đề". Câu này chưa được kiểm: ViPharmind public, có tag `v1.1.0`; chưa đối chiếu ngày công khai với mốc dữ liệu của từng mô hình. Trong lúc chạy, web mở (T.5). | một phần | Đối chiếu ngày công khai các commit tính năng với mốc dữ liệu của Sonnet, Haiku, Gemini; sửa câu trong spec §1 cho đúng mức chắc chắn. |
| R.4 (III.4) Kế hoạch cập nhật nhiệm vụ theo thời gian | Không | Nghiên cứu một lần, không phải benchmark dùng lâu dài. | không áp dụng | Nêu một câu trong báo cáo. |
| R.5 (III.5) Nói rõ quan hệ giữa năng lực cần đo và cái thực sự đo | Có | RQ1–RQ4 và metric chính chốt trước (spec §2, §3.6); đe dọa hiệu lực (spec §6). Chưa nói rõ: "đúng ý người dùng" thực chất là "đúng hành vi của lời giải tham chiếu", vì `prompt.md` và checklist được viết từ code tham chiếu (`author.md` mục 4), mà lời giải tham chiếu làm bằng quy trình spec. | một phần | Thêm vào spec §6 và báo cáo: định nghĩa thao tác của "đúng ý", và nguy cơ thiên vị nhánh spec qua cách viết `prompt.md`. |
| R.6 (III.6) Nói rõ đối tượng được đánh giá | Có | So quy trình trong cùng một mô hình, không xếp hạng mô hình (spec §2, §6); gọi đúng tên "quy trình Superpowers so với agent trơn"; ablation tách phần hỏi làm rõ (spec §3.3). | đạt | Không. |
| R.7 (III.7) Mô tả các bước ngăn, phát hiện, sửa lỗi | Có | Quét sót khi gỡ tính năng, mốc không agent, soát nhãn ba phiên, kiểm judge, mù nhánh, nhật ký sửa sau pilot (`docs/b3/pilot.md`), nhật ký sai lệch sau prereg (spec §3.1, §3.6, §3.8). | đạt | Giữ đủ log khi chạy. |
| R.8 (III.8) Bàn định tính về ảnh hưởng của lỗi không tránh được | Có | Spec §6 có sáu đe dọa. Thiếu: web mở và khả năng tìm thấy repo gốc (T.5), checklist do LLM viết và soát, một bản cài đặt khác, dùng thử bằng Sonnet, người giả lập chưa được đối chiếu với người thật. | một phần | Bổ sung spec §6. |
| R.9 (III.9) Phân tích định lượng ảnh hưởng của lỗi | Có | Kế hoạch có: kappa người–judge theo mục, tỉ lệ chấm oan theo nhánh, tỉ lệ đoán đúng nhánh, lượng ý định lộ mỗi lượt, độ khớp judge đọc code với judge chạy app, phân tích độ nhạy bỏ lượt có lỗi người giả lập (spec §3.2, §3.6). Chưa có số nào. | một phần | Chốt trong prereg cách các số này được báo và dùng (xem R.11). |
| R.10 (III.10) Báo ý nghĩa thống kê | Có | Bootstrap cụm theo nhiệm vụ, cận dưới một phía 95%, KTC hai phía, hồi quy logistic hỗn hợp, họ Holm cho phép so phụ, MDE từ pilot (spec §3.7; `code/analysis/src/sdlc_analysis/b3.py`). | đạt | Chạy mã phân tích trên dữ liệu pilot trước tag (spec §3.8). |
| R.11 (III.11) Hướng dẫn đọc kết quả khi chấm có lỗi | Có | Có luật trần/sàn, nhãn "thiếu power, mô tả", Luna/Gemini chỉ mô tả khi độ khớp judge thấp (spec §3.6, §3.7). Chưa có luật cho trường hợp tỉ lệ chấm oan khác nhau giữa hai nhánh, hay kappa thấp. | một phần | Chốt trước: ngưỡng kappa và tỉ lệ chấm oan; nếu chênh theo nhánh vượt ngưỡng thì kết luận H1 bị hạ thành mô tả; phân tích độ nhạy bỏ các mục bị gắn cờ. |
| R.12 (III.12) Báo kết quả của mốc không phải AI (người) | Có | Không có lập trình viên người làm nhiệm vụ. Lời giải tham chiếu cũng do AI làm (spec §3.6). | chưa | Không làm trước prereg; ghi vào hạn chế. |
| R.13 (III.13) Báo kết quả của agent tầm thường | Có | Mốc "không agent": chấm chính mã nền, mọi mục `intent` phải trượt (spec §3.1, `calibrate.py`). | đạt (cơ chế) | Báo số thật của mốc này trong báo cáo. |

## 4. Ngoài ABC nhưng cùng loại rủi ro

- **Người dùng giả lập.** ABC không có mục cho người dùng giả lập. Thiết kế có luật trả lời (`simuser.md`), đo lượng
  lộ, Opus soát hội thoại, người đọc một mẫu (spec §3.2). Độ trung thực so với người thật chưa được đo; độ nhạy
  với Luna đã hoãn (spec §3.5).
- **Phân tầng nhiệm vụ.** Spec §2.1 ghi khoảng một nửa nhiệm vụ nặng quy tắc; hiện 17/23 `task.toml` có
  `rule_heavy = true`. Hoặc chọn lại, hoặc sửa spec và giải thích trước prereg, vì nặng quy tắc được giả định có lợi
  cho nhánh spec.

## 5. Các điểm phải xử lý

**Phải sửa trước prereg (theo thứ tự ưu tiên):**

1. **Cách ly agent khỏi đáp án (T.5, II.9, R.3).** Sandbox chỉ thấy worktree; chặn web hoặc chặn repo gốc; quét
   transcript; không đẩy `code/tasks-b3/` lên remote public trước khi chạy xong. Đây là lỗ hổng lớn nhất: agent có
   thể tải lời giải từ GitHub.
2. **Chạy kiểm judge cho cả 22 nhiệm vụ (T.7–T.9, O.b.1, O.c.1, O.g.3).** Sửa các mục đạt ở mã nền hoặc trượt ở
   tham chiếu; lưu `calibration/report.json`.
3. **Sinh `regression.txt` cho 22 nhiệm vụ (O.d.1).**
4. **Chốt ngưỡng judge và luật đọc kết quả (O.c.1, R.9, R.11):** kappa, tỉ lệ chấm oan, chênh theo nhánh, hệ quả.
5. **Bản cài đặt khác từ mô hình khác (O.g.1),** hoặc ghi sai lệch so với spec §3.6.
6. **Viết `docs/b3/pilot.md` có soát ngoại lệ (T.10);** đo độ khớp dùng thử Sonnet với Opus.
7. **Ghi phiên bản CLI mỗi lượt, ghim Playwright, chốt luật lượt lỗi hạ tầng (T.1, T.3, T.6).**
8. **Luật chống dẫn dắt cho tester và một bản hỏng có chú thích dẫn dắt (I.c.2).**
9. **Sửa spec:** định nghĩa thao tác của "đúng ý" (R.5), câu về nhiễm dữ liệu (R.3), bổ sung đe dọa (R.8), tỉ lệ
   nhiệm vụ nặng quy tắc (mục 4).

**Chấp nhận, báo như hạn chế:**

- Không có mốc người (R.12); lời giải tham chiếu do AI làm.
- Không có chỉ số khách quan về độ phủ của test hồi quy (O.d.2); báo tỉ lệ phủ quy tắc của checklist như mô tả.
- Checklist do LLM viết và soát, người chỉ kiểm sau trên 20 lượt (T.7), nếu không kịp đọc mẫu trước.
- Mô hình của nhà cung cấp và CLI có thể đổi trong lúc chạy (T.6).
- Kết luận của tester dao động, độ ổn định chỉ đo trên mẫu (O.f.2).
- Người dùng giả lập chưa đối chiếu với người thật (mục 4).
- Không có kế hoạch cập nhật nhiệm vụ (R.4): nghiên cứu một lần.
