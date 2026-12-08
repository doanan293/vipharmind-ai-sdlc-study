# Báo cáo và slide B3: kế hoạch thực hiện

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Báo cáo LaTeX 5 phần (thân bài khoảng 18 trang) và bộ slide 15 phút cho đề tài B3, mọi con số sinh từ dữ liệu
B3 cuối cùng và được kiểm tự động.

**Architecture:** Gói `docs/report/scripts` (report-data) được viết lại cho B3: đọc output phân tích ở `/var/tmp/b3/main`,
sinh `generated/numbers.{tex,json}`, bảng, chart. Diagram vẽ bằng draw.io, xuất PDF cho báo cáo và PNG cho slide. Báo cáo
dùng khung LaTeX có sẵn; slide dựng bằng skill ppt-master trên `docs/presentation/template-vi.pptx`, rồi qua
`check_numbers.py`.

**Tech Stack:** Python 3.12 + uv, matplotlib, pytest, ruff; XeLaTeX + latexmk; draw.io CLI (`/usr/bin/drawio`);
ppt-master; python-pptx.

**Spec:** `docs/superpowers/specs/2026-12-05-b3-report-and-slides-design.md` (đọc kèm design B3
`2026-11-25-realistic-spec-vs-vibe-design.md` §14 cho thứ tự kết quả).

## Global Constraints

- Làm trên nhánh `b3-harness`, worktree `/home/andv/personal/HUST/research-topic-1/.worktrees/b3-harness`. Không sửa,
  không commit file ở bản checkout chính.
- Commit kết thúc bằng `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Không push.
- Báo cáo: đúng 5 phần (`\section`), tối đa khoảng 4 `\subsection` mỗi phần, không `\subsubsection`; thân bài 15–20 trang
  (`check.sh` đo từ `sec:first` đến `sec:last`), mục tiêu khoảng 18.
- Mọi số trong báo cáo đến từ macro `\Num...` hoặc bảng sinh ra; mọi số trên slide có trong `numbers.json` hoặc bảng.
- Kết quả chính luôn có điểm tổng (60/10/20/5/5) và "chỉ phần ý người dùng (×100)", cho Sonnet và Haiku.
- Không xuất hiện trọng số 55/15/20/5/5, không câu nào nói trọng số chốt sau khi xem kết quả tạm, không kể lịch sử sửa lỗi.
- Khoảng thời gian luôn kèm trung bình: trung bình (thấp + cao)/2 của từng lượt, rồi trung vị qua nhiệm vụ; in dạng
  `17,1 (12–22)`.
- Số kiểu Việt Nam: dấu phẩy thập phân (`fmt.number`); hiệu số có dấu `+`/`−`.
- Văn xuôi theo skill humanizer (`.claude/skills/humanizer`): không "không phải X mà là Y", không câu chốt thừa, không
  chữ đậm trang trí, không gạch dài nối câu (gạch nối khoảng số như `15–20` được giữ).
- Slide: tiêu đề là một câu nêu ý chính; hình (diagram, chart, ảnh chụp, ví dụ) chiếm phần lớn; vài dòng chú thích đủ để
  đọc theo; notes có lời nói và nhắc giờ (khoảng 55 giây mỗi slide).

## Review Focus

- Nhánh hay cohort thiếu trong dữ liệu (một khóa không có): macro phải thành `\pending{...}` và `check.sh` (bản nộp) báo
  lỗi, không được im lặng in 0. Test ở Task 2.
- Làm tròn ở biên (`9,45` → `9,5`, số âm `−1,5` có dấu trừ Unicode, `0` không dấu): test ở Task 2.
- Coverage còn thiếu file cho vài cây: bảng coverage ghi số cây đo được (n), không chia cho 20 cố định. Test ở Task 3.
- Số trên slide khớp số đã làm tròn trong `numbers.json` (ví dụ `+9,4`, không `+9,398`): `check_numbers.py` ở Task 9.
- Video demo không phát được trong pptx khi chiếu: slide 16 có đường dẫn file và ảnh bìa video; kiểm ở Task 9.

---

### Task 1: Làm mới dữ liệu phân tích

Chạy sau khi ba tiến trình coverage (`~/b3-work/logs/post-coverage-{spec,vibe,ablation}.log`) đã thoát.

**Files:** không sửa code. Output: `/var/tmp/b3/main/{analysis,trajectory,usage}.json`.

- [ ] **Step 1: Kiểm coverage xong.** Run: `cd code/harness && uv run python ~/b3-work/scripts/coverage_trees.py /var/tmp/b3/main --list | grep -vc "has a report"`. Expected: `0`.
- [ ] **Step 2: Chạy lại phân tích.** Từ `code/analysis`:
  `uv run python -m sdlc_analysis.b3 /var/tmp/b3/main ../tasks-b3 --json /var/tmp/b3/main/analysis.json > ~/b3-work/logs/analysis-final.log`;
  `uv run python -m sdlc_analysis.b3_trajectory /var/tmp/b3/main ../tasks-b3 --json /var/tmp/b3/main/trajectory.json`;
  `uv run python -m sdlc_analysis.b3_usage /var/tmp/b3/main --json /var/tmp/b3/main/usage.json`.
  Expected: cả ba exit 0; trong log `POST-PREREG` Sonnet vẫn `+9.398` (coverage không vào điểm tổng);
  `trees without a coverage file` toàn 0.
- [ ] **Step 3: Ghi vào handoff** (`docs/b3/handoff.md`): coverage xong, phân tích cuối chạy lúc nào. Commit.

### Task 2: Module số liệu B3

**Files:**
- Create: `docs/report/scripts/src/report_data/b3.py`
- Create: `docs/report/scripts/tests/test_b3.py`, fixture `docs/report/scripts/tests/fixtures/b3/{analysis,trajectory,usage,regression-classes}.json` (cắt nhỏ từ file thật: 2 cohort, 3 nhánh, 3 nhiệm vụ)
- Modify: `docs/report/scripts/src/report_data/fmt.py` (thêm `signed`)

**Interfaces:**
- Produces: `fmt.signed(x: float, decimals: int = 1) -> str` (`+9,4`, `−1,5`, `0,0`);
  `b3.load(b3_root: Path, tasks_dir: Path) -> dict[str, Any]` (khóa `analysis`, `trajectory`, `usage`,
  `regression_classes`, `tasks`; thiếu file thì `None`);
  `b3.KEYS: list[str]`; `b3.numbers(data: dict) -> dict[str, str | None]`.
- Tên khóa (macro là `\Num` + khóa), cohort viết `Sonnet`/`Haiku`, nhánh `Spec`/`Vibe`/`Abl`:
  - Phép so chính, mỗi cohort `C`, mỗi thước đo `M ∈ {Comp, Intent}`: `MainCM` (ước lượng), `MainCMLo`, `MainCMHi`
    (KTC 95%), `MainCMP` (p), `MainCMLower` (cận dưới một phía); `MainNTasks`.
  - Mức điểm: `ScoreCArmPoint` cho `Comp`/`Intent` (spec K = 5, vibe và cắt bỏ một phát), ví dụ `ScoreSonnetVibeIntent`.
  - K = 5: `KfiveComp`, `KfiveCompLo`, `KfiveCompHi`, `KfiveIntent...`; cắt bỏ: `AblComp`, `AblCompLo`, `AblCompHi`,
    `AblCompLower`; H2: `HtwoComp`, `HtwoCompLo`, `HtwoCompHi`.
  - Độ nhạy, mỗi cohort và mỗi mục trong `sensitivity`/`haiku_sensitivity`: `SensC<Name>`, `SensC<Name>Lower`,
    `SensC<Name>N` (Name: `EqualWeights`, `NoWaitingSmoke`, `BeforeWorkerFix`, `NoWorkerFixTask`).
  - Công người, mỗi cohort và nhánh: `EffortCArm{Mid,Lo,Hi}` (mô hình chuẩn, `minutes_low/high`),
    `OwnerCArm{Mid,Lo,Hi}` (`minutes_owner_low/high`), `EngagedCArm{Mid,Lo,Hi}` (`engaged_min_t10_*`),
    `SwitchesCArm`, `SmokeRoundsCArm`, `FeedbackRoundsCArm`, `TurnsCArm` (trung vị, nhánh `main`).
  - Chi phí máy: `TokensCArm` (triệu token, trung bình mỗi lượt), `UsdCArm` (USD trung bình mỗi lượt), `UsdTotalCArm`
    (tổng USD của nhánh), từ `usage.json` (`summary_cohort_arm_role`, role `all`, `cost_usd_sum`).
  - Tổng chi phí API của thực nghiệm (chủ dự án 2026-12-05: báo cáo và slide phải có), từ `cost-total.json` ở
    `b3_root` (khóa `main_usd`, `snapshot_usd`, `pilot_usd`, `total_usd`): `CostMainUsd`, `CostSnapshotUsd`,
    `CostPilotUsd`, `CostTotalUsd` (số nguyên USD, dấu chấm nghìn); `load` thêm khóa `cost_total`.
  - Hồi quy: `RegUnitsCArm`, `RegBehaviourUnitsCArm`, `RegInterfacePct` (tỉ lệ test loại (a) trên tổng).
  - Chung: `Tasks` (20), `Units` (100), `RulesTasks` (số nhiệm vụ nặng quy tắc).

- [ ] **Step 1: Test hỏng.** Trong `test_b3.py`:
  `test_signed_rounding` (`fmt.signed(9.398) == "+9,4"`, `fmt.signed(-1.466) == "−1,5"`, `fmt.signed(0.04) == "0,0"`,
  `fmt.signed(9.45) == "+9,5"`); `test_main_keys_from_fixture` (`numbers(load(FIX, TASKS))["MainSonnetComp"]` bằng
  `fmt.signed` của `primary_post_prereg.estimate` trong fixture; `MainHaikuIntent` lấy từ
  `haiku_sensitivity.composite_intent_only.estimate`); `test_effort_midpoint` (với hai lượt low 10/high 20 và low 12/high
  30, `EffortSonnetSpecMid == "17,5"`, `Lo == "11,0"`, `Hi == "25,0"`; trung vị trên từng đầu mút);
  `test_missing_source_gives_none` (thư mục rỗng: mọi giá trị trong `KEYS` là `None`, đủ khóa).
- [ ] **Step 2:** `cd docs/report/scripts && uv run pytest tests/test_b3.py -q`. Expected: FAIL (module chưa có).
- [ ] **Step 3: Viết `fmt.signed` và `b3.py`.** Dùng lại `build._group` cho nhóm thiếu nguồn. Dấu trừ là `−` (U+2212).
- [ ] **Step 4:** chạy lại test. Expected: PASS. `uv run ruff check src tests`: sạch.
- [ ] **Step 5: Commit** `report-data: B3 numbers`.

### Task 3: Bảng LaTeX B3

**Files:**
- Modify: `docs/report/scripts/src/report_data/b3.py` (thêm `write_tables(data, out: Path) -> None`)
- Test: `docs/report/scripts/tests/test_b3.py`

**Interfaces:**
- Consumes: `b3.numbers`, `build._tabular`, `build._pending_table`.
- Produces: `generated/tables/` các file `b3_main.tex` (RQ1: 2 cohort × 2 thước đo: ước lượng, KTC 95%, p),
  `b3_k5.tex` (RQ2), `b3_effort.tex` (công người, trung bình (khoảng), kèm USD trung bình mỗi lượt), `b3_quality.tex` (RQ3, mỗi cohort × nhánh:
  ý người dùng, hồi quy, review, cổng, vi phạm, điểm tổng; từ `code_quality.components_post_prereg`),
  `b3_coverage.tex` (backend, frontend dòng, frontend câu lệnh, đạt 90%, diff coverage, n), `b3_regression.tex`
  (số lượt có test trượt, số lượt có loại (b), số test loại (a)/(b)/(c) theo nhánh), `b3_sensitivity.tex` (phụ lục),
  `b3_tasks.tex` (20 nhiệm vụ: tên, cỡ, nặng quy tắc; từ `code/tasks-b3/*/task.toml`).

- [ ] **Step 1: Test hỏng.** `test_tables_render`: `write_tables(load(FIX, TASKS), tmp)` tạo đủ 8 file; `b3_main.tex`
  chứa giá trị `MainSonnetComp` và `MainHaikuIntent`; `b3_effort.tex` chứa chuỗi `Mid (Lo–Hi)` của Sonnet spec;
  `test_coverage_uses_measured_n`: fixture có 2 cây đo được ở một nhánh thì cột n của nhánh đó là `2`;
  `test_table_pending_when_missing`: nguồn thiếu thì file vẫn có và chứa `\pending`.
- [ ] **Step 2:** chạy, Expected: FAIL.
- [ ] **Step 3: Viết `write_tables`.** Tiêu đề cột tiếng Việt; không in trọng số prereg.
- [ ] **Step 4:** test PASS, ruff sạch.
- [ ] **Step 5: Commit** `report-data: B3 tables`.

### Task 4: Chart B3

**Files:**
- Create: `docs/report/scripts/src/report_data/figures_b3.py`
- Test: `docs/report/scripts/tests/test_b3.py`

**Interfaces:**
- Produces: `figures_b3.draw(data: dict, out_dir: Path) -> list[Path]`, mỗi hình ghi cả `.pdf` (báo cáo) và `.png`
  200 dpi (slide), nền trắng, phông có dấu tiếng Việt, bảng màu thống nhất (spec, vibe, cắt bỏ cố định màu):
  `main_effects` (forest: 2 cohort × 2 thước đo, điểm và KTC 95%, vạch 0), `per_task_diff` (hiệu số điểm tổng theo
  nhiệm vụ, sắp xếp, hai cột Sonnet/Haiku), `trajectory` (điểm vibe qua vòng phản hồi, trung vị và từng nhiệm vụ mờ, vạch
  mức spec), `effort` (thanh trung bình, vạch khoảng thấp–cao, theo nhánh và cohort), `quality` (thành phần chất lượng
  theo nhánh).

- [ ] **Step 1: Test hỏng.** `test_figures_written`: `draw(load(FIX, TASKS), tmp)` trả về 10 đường dẫn, file tồn tại, kích
  thước > 0.
- [ ] **Step 2:** FAIL. **Step 3:** viết module (theo skill dataviz cho màu và nhãn). **Step 4:** PASS; mở từng PNG bằng
  Read để xem bằng mắt: chữ đọc được, không chồng nhãn.
- [ ] **Step 5: Commit** `report-data: B3 figures`.

### Task 5: Lệnh build B3 và dọn code v1

**Files:**
- Modify: `docs/report/scripts/src/report_data/cli.py` (lệnh `build` nhận `--b3 PATH` mặc định `/var/tmp/b3/main`,
  `--tasks PATH` mặc định `<root>/code/tasks-b3`, `--out`)
- Modify: `docs/report/scripts/src/report_data/build.py` (`write` chỉ còn phần B3 cộng helper dùng chung)
- Delete: `explore.py`, `results.py`, `labels.py`, `passcheck.py`, `figures_vi.py`, các nhánh v1 trong `sources.py` và
  test v1 trong `tests/test_build.py` không còn dùng
- Modify: `docs/report/check-allow.txt` (bỏ mục v1 không còn dùng)

- [ ] **Step 1: Test hỏng.** `test_cli_build_b3`: `cli.main(["build", "--root", REPO, "--b3", FIX, "--tasks", TASKS,
  "--out", tmp])` tạo `numbers.tex` chứa `\newcommand{\NumMainSonnetComp}` và không chứa `\NumCommits`.
- [ ] **Step 2:** FAIL. **Step 3:** sửa CLI, xóa module v1. **Step 4:** toàn bộ test PASS, ruff sạch.
- [ ] **Step 5:** chạy thật: `uv run report-data build --root ../../.. --out ../generated`. Expected: in "nguồn chưa
  có: không". Commit `report-data: build B3 only, drop v1 sources`.

### Task 6: Diagram

**Files:**
- Create: `docs/report/diagrams/{architecture,arms,harness,grading}.drawio`
- Create: `docs/report/diagrams/export.sh` (xuất PDF cắt sát vào `docs/report/generated/figures/` và PNG 2x cho slide)

Nội dung (tiếng Việt, ít chữ, cùng bảng màu với chart):
- `architecture`: người dùng → frontend (React) → backend FastAPI → RAG (Qdrant, embedder, LLM) và Postgres; worker xuất
  bản; nguồn tài liệu dược. Lấy thành phần thật từ repo ViPharmind trong `base/` của một lượt (compose, README).
- `arms`: ba làn spec, vibe, cắt bỏ: brief một dòng → (spec: hỏi làm rõ, spec, plan, code; cắt bỏ: như spec nhưng người dùng
  chỉ trả lời "ok, làm đi"; vibe: code) → mốc một phát (vibe: trước smoke đầu tiên) → smoke và phản hồi → K = 5.
- `harness`: người dùng giả lập (Sonnet) ↔ agent trong Docker, snapshot mỗi lượt trả lời, chấm mốc một phát và K = 5.
- `grading`: cây code → app chấm (backend e2e, frontend, worker) → giám khảo chạy kịch bản theo mục ý người dùng; test
  hồi quy; review mù 7 khía cạnh; cổng chất lượng; → điểm tổng 60/10/20/5/5.

- [ ] **Step 1:** vẽ 4 file. **Step 2:** `bash docs/report/diagrams/export.sh`; Expected: 4 PDF + 4 PNG. **Step 3:** xem từng
  PNG bằng Read, sửa chỗ chồng chữ. **Step 4:** đối chiếu với design B3 (§3) từng bước trong `arms` và `grading`.
- [ ] **Step 5: Commit** `report: diagrams`.

### Task 7: Viết báo cáo

**Files:**
- Modify: `docs/report/main.tex` (giữ khung; thêm phần nạp diagram), `docs/report/sections/00-frontmatter.tex` (tóm tắt),
  `01-introduction.tex`, `02-related-work.tex`, `03-method.tex`, `04-results.tex`, `05-conclusion.tex`, `06-ai-use.tex`,
  `appendix.tex`; `references.bib` (thêm nguồn mới nếu cần)
- Đọc trước: diff chưa commit của chủ dự án ở bản checkout chính (`git -C /home/andv/personal/HUST/research-topic-1 diff
  -- docs/report docs/team`), mang sang những câu còn đúng cho B3.

Cấu trúc (khớp spec): 1 Giới thiệu (không mục con) · 2 Nghiên cứu liên quan (2 mục con) · 3 Phương pháp (3.1 ViPharmind
và 20 nhiệm vụ, 3.2 Ba cách làm và người dùng giả lập, 3.3 Chấm điểm và phân tích) · 4 Kết quả và thảo luận (4.1–4.4 như
spec) · 5 Kết luận. Hình: `architecture`, `arms` trong 3; `main_effects`, `trajectory`, `effort` trong 4; bảng
`b3_main`, `b3_k5`/`b3_effort`, `b3_quality`, `b3_coverage`, `b3_regression` trong 4; `b3_tasks`, `b3_sensitivity`,
`grading`, `harness` trong phụ lục hoặc 3.3 nếu còn trang.

- [ ] **Step 1:** viết phần 3 rồi 4 (dùng skill research-paper-writing cho mạch đoạn văn), sau đó 1, 2, 5, tóm tắt,
  phụ lục, khai báo AI.
- [ ] **Step 2: Kiểm.** `cd docs/report && bash check.sh`. Expected: exit 0 (build sạch, thân bài 15–20 trang, không số gõ
  tay, không `[chờ kết quả]`). Đếm cấu trúc: `grep -c '\\section{' sections/0[1-5]*.tex` tổng 5,
  `grep -c '\\subsubsection' sections/*.tex` tổng 0.
- [ ] **Step 3: Rà văn.** Chạy skill humanizer (file mode) trên từng file `sections/*.tex`; sau đó `grep -n '—' sections/*.tex`
  rỗng; `grep -n '55/15\|55 / 15' sections/*.tex` rỗng.
- [ ] **Step 4:** `bash check.sh` lại, exit 0. Commit `report: B3 report`.

### Task 8: Review báo cáo

- [ ] **Step 1:** gửi một subagent Opus mới đọc `docs/report/main.pdf`, spec báo cáo, design B3 §14 và
  `analysis-final.log`; yêu cầu tìm: số sai hoặc nói quá, câu trái với kết quả, thiếu hạn chế nêu trong spec, chỗ khó hiểu
  với thầy (người không biết harness).
- [ ] **Step 2:** sửa theo những phát hiện đúng; `bash check.sh` exit 0; commit `report: review fixes`.
- [ ] **Step 3:** gửi chủ dự án PDF để duyệt trước khi làm slide.

### Task 9: Slide

**Files:**
- Create: `docs/presentation/b3/` (workspace ppt-master), output `docs/presentation/b3-slides.pptx` và `.pdf`
- Modify: `docs/presentation/check_numbers.py` (đọc `numbers.json` B3; ALLOW thêm hằng thiết kế: 60/10/20/5/5, K = 5,
  20, 100, 15, thời lượng video)
- Create: `docs/presentation/rehearsal-b3.md` (bản đề xuất lời nói theo slide), `docs/team/qa-prep-b3.md` (đề xuất)

- [ ] **Step 1:** chạy skill ppt-master, route "fill native PPTX template" với `template-vi.pptx`; nội dung từng slide theo
  bảng 16 slide trong spec (cột "hình chính"), số lấy từ `numbers.json`, hình từ `generated/figures/*.png`. Slide 3 dùng
  ảnh chụp ViPharmind (chụp từ video demo bằng `ffmpeg -ss <giây> -frames:v 1`). Slide 16 nhúng
  `docs/demo/vipharmind-demo.mp4` kèm ảnh bìa; không commit video vào repo nếu file chưa được theo dõi.
- [ ] **Step 2:** `python3 docs/presentation/check_numbers.py docs/presentation/b3-slides.pptx --final`. Expected: exit 0.
- [ ] **Step 3:** xuất PDF bằng LibreOffice, xem từng trang bằng Read: chữ không tràn, hình rõ, mỗi slide một ý; đếm 15
  slide nói + slide video + 4 dự phòng.
- [ ] **Step 4:** rà notes và chú thích bằng humanizer; tổng thời lượng notes khoảng 14–15 phút.
- [ ] **Step 5:** commit `slides: B3 deck`; gửi chủ dự án duyệt.
