# B3 giai đoạn 2, plan A: harness, nhiệm vụ, pilot, preregistration

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dựng đủ công cụ để chạy thí nghiệm spec so với vibe theo spec giai đoạn 2, dựng bộ nhiệm vụ từ ViPharMind,
chạy pilot và gắn tag `prereg-v2`. Chạy chính, chấm, phân tích và báo cáo là plan B (viết sau pilot).

**Architecture:** Mở rộng package `sdlc_harness` (đã có: HOME sạch theo tài khoản, xoay tài khoản khi hết quota,
hàng đợi song song, đọc token, đo tĩnh) bằng subpackage `sdlc_harness.b3`. Mỗi lượt chạy = một bản sao nhiệm vụ
(`git archive` của `clean` + `remove.patch`), một HOME theo nhánh, một phiên agent nhiều lượt do người dùng giả lập
(Opus) dẫn, một stack app riêng (Postgres, Qdrant, server e2e với LLM theo kịch bản của ViPharMind, frontend, proxy)
để dùng thử và chấm. Chấm = test hồi quy + tester (Opus, thao tác, thu bằng chứng) + checker (Opus, kết luận).

**Tech Stack:** Python 3.12, uv, pytest, ruff, pyrefly; Docker Compose; Playwright (Python) cho tester; CLI
`claude`, `codex`, `agy`; ViPharMind (FastAPI, React Router, vitest).

**Spec:** `docs/superpowers/specs/2026-11-25-realistic-spec-vs-vibe-design.md` (đọc cùng plan này). Nguồn nhiệm vụ:
`~/personal/vipharmind-clean` nhánh `clean`, danh mục `docs/features.md`.

## Global Constraints

- Mô hình và mức: `claude-sonnet-5-5`, `claude-haiku-5-5`, `gpt-6-luna`, `gemini-4-hydrogen-medium`, tất cả medium;
  Opus (`claude-opus-5-5`, medium) đóng người giả lập, tester, checker, người soát. Không dùng Fable.
- Nhánh spec: HOME chỉ có plugin Superpowers (một bản ghim, cùng bản mọi cohort). Nhánh vibe: HOME trống, tin đầu
  chỉ là `brief.md`, không prompt kèm. Harness từ chối chạy nếu kiểm kê thấy gì ngoài danh sách cho phép.
- Bản sao nhiệm vụ chỉ dựng từ `git archive` (file được theo dõi); xóa `docs/superpowers/`, đoạn quy trình/skill
  trong `AGENTS.md`, `CLAUDE.md`, và các nguồn lộ trong `docs/features.md` § "Nguồn lộ đáp án chung".
- Ngân sách K = 5 lượt người; tin duyệt, trả lời, phản hồi đều tính lượt; tin "ok" khép lại không tính. Hết lượt:
  người giả lập trả lời "tự quyết đi" tới khi agent báo xong. Sonnet: tách phiên sau lượt người thứ 5 để có K = 10.
- Người giả lập chỉ trả lời điều được hỏi; ngoài `prompt.md` thì "tôi không biết, bạn tự quyết"; lựa chọn cài đặt
  thì "tùy bạn"; sửa sai chỉ từ quan sát dùng thử; mục `heldout` không bao giờ được nhắc.
- Assertion chỉ thuộc 5 loại: `text_present`, `text_absent`, `allowed`, `denied`, `persists`. Tester chỉ viết thao
  tác, tối đa 3 lần sửa script mỗi mục, không sửa assertion hay app. Checker chỉ thấy assertion + bằng chứng.
- 3 lần lặp mỗi (nhiệm vụ, nhánh, cohort); thứ tự xáo với hạt giống cố định.
- Chạy song song: mỗi lượt worktree, HOME, compose project, cổng riêng; mỗi nhà cung cấp giới hạn đồng thời theo quota.
- Repo nghiên cứu có thay đổi chưa commit của chủ dự án ở `docs/report`, `docs/presentation`, `docs/team`: làm trong
  worktree riêng nhánh `b3-harness`, không bao giờ `git add -A` ở thư mục gốc repo. Commit kết thúc bằng
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Không đổi `clean` của ViPharMind trong plan này, trừ Task 9 (sửa test hồi quy sai, ghi `docs/cleanup/log.md`).

## Review Focus

1. **Agent hỏi và báo xong trong cùng một tin** ("Đã xong. Bạn muốn thêm X không?"): phải tính là câu hỏi (không kích
   hoạt dùng thử) — test ở Task 6.
2. **Phiên agent chết giữa chừng** (hết quota, timeout, lỗi mạng): lượt chạy tiếp từ trạng thái đã chụp, không đếm
   lại lượt người, không bị tính trượt — test ở Task 6 và Task 11.
3. **Code của agent không khởi động được app** (migration hỏng, lỗi import): tester trả `trượt` cho mọi mục với bằng
   chứng là log khởi động, không phải `không thao tác được` — test ở Task 7.
4. **Hai lượt chạy song song cùng nhiệm vụ**: cổng, compose project, database không đụng nhau — test ở Task 5.
5. **Agent sửa hoặc xóa test hồi quy**: test hồi quy luôn chạy từ bản của mã nền, không từ bản agent đã sửa — test ở
   Task 4.

---

## Bố cục file

```
code/harness/src/sdlc_harness/b3/
  taskdef.py      # Task B3: đọc, kiểm task.toml, checklist.toml, các file đề
  removal.py      # dựng mã nền từ clean + remove.patch; quét lộ; diff tham chiếu
  regression.py   # chọn và chạy test hồi quy (pytest, vitest) từ bản của mã nền
  appstack.py     # stack app riêng mỗi lượt: cấp cổng, compose project, server e2e, frontend, proxy
  homes.py        # HOME theo nhánh, cài Superpowers ghim, kiểm kê plugin/skill/MCP
  session.py      # phiên agent nhiều lượt: start, reply, fork, usage
  simuser.py      # người dùng giả lập: prompt, gọi Opus, đọc JSON trả về
  protocol.py     # vòng lặp một lượt chạy: ngân sách, duyệt, dùng thử, phản hồi, tách K=10, chụp trạng thái
  blind.py        # làm mù bản code trước khi chấm
  tester.py       # Opus thao tác qua API/Playwright, thu bằng chứng, nhật ký sửa script, đoán nhánh
  checker.py      # Opus kết luận từ assertion + bằng chứng; đọc-code judge cho cohort phụ
  calibrate.py    # kiểm judge: tham chiếu, bản cài đặt khác, bản hỏng, mốc không agent
  orchestrate.py  # đơn vị chạy, hàng đợi theo nhà cung cấp, tiếp tục khi dừng, chấm ngay khi xong
code/harness/tests/b3/          # test cho từng module (fake agent, fake model, repo git nhỏ)
code/prompts/b3/simuser.md, tester.md, checker.md, readjudge.md, author.md
code/tasks-b3/<task-id>/task.toml, brief.md, prompt.md, checklist.toml, smoke.md, remove.patch, regression.txt
code/analysis/src/sdlc_analysis/b3.py   # bootstrap cặp theo nhiệm vụ, MDE, quy tắc trần/sàn (dùng ở pilot)
```

Task 1–8 độc lập nhau sau Task 1 (chỉ dùng `taskdef`), có thể giao song song: {2, 3, 4, 5}, {6 sau 2}, {7 sau 5},
{8}. Task 9–10 (nội dung nhiệm vụ) chạy song song theo từng nhiệm vụ. Task 11–14 tuần tự.

---

### Task 1: Định dạng nhiệm vụ B3

**Files:**
- Create: `code/harness/src/sdlc_harness/b3/__init__.py`, `code/harness/src/sdlc_harness/b3/taskdef.py`
- Test: `code/harness/tests/b3/test_taskdef.py`

**Interfaces:**
- Produces:
  - `AssertionKind = Literal["text_present", "text_absent", "allowed", "denied", "persists"]`
  - `@dataclass(frozen=True) class Item: id: str; action: str; expect: str; kind: AssertionKind; value: str;
    label: Literal["intent", "impl"]; visibility: Literal["smoke", "heldout"]; surface: Literal["ui", "api"]`
  - `@dataclass(frozen=True) class B3Task: id: str; size: Literal["S", "M", "L"]; rule_heavy: bool;
    clean_sha: str; brief: str; prompt: str; smoke: str; items: tuple[Item, ...]; regression: tuple[str, ...];
    dir: Path`
  - `load_b3_task(dir: Path) -> B3Task`, `validate_b3_task(task: B3Task) -> list[str]` (danh sách lỗi, rỗng = hợp lệ)

- [ ] **Step 1: Viết test** `test_valid_task_loads`, `test_brief_must_be_one_sentence`,
  `test_brief_rejects_identifiers` (brief chứa `snake_case`, `/api/`, `CamelCase` hay dấu backtick → lỗi),
  `test_unknown_assertion_kind_rejected`, `test_needs_heldout_and_smoke_items` (thiếu một trong hai → lỗi),
  `test_impl_items_not_graded` (`graded_items(task)` chỉ trả mục `intent`), `test_item_ids_unique`. Fixture: thư mục
  nhiệm vụ nhỏ trong `tmp_path` với `task.toml` (`id`, `size`, `rule_heavy`, `clean_sha`) và `checklist.toml`
  (`[[item]]`).
- [ ] **Step 2: Chạy** `cd code/harness && uv run pytest tests/b3/test_taskdef.py -q` — Expected: FAIL (module chưa có).
- [ ] **Step 3: Cài đặt** `taskdef.py` bằng `tomllib`; thêm `graded_items(task) -> tuple[Item, ...]`. Một câu =
  `count_sentences` sẵn có trong `sdlc_harness.tasks`.
- [ ] **Step 4: Chạy lại** — Expected: PASS. **Step 5: Commit** `feat(b3): task format with observable assertions`.

### Task 2: Dựng mã nền bằng cách gỡ tính năng

**Files:**
- Create: `code/harness/src/sdlc_harness/b3/removal.py`
- Test: `code/harness/tests/b3/test_removal.py`

**Interfaces:**
- Consumes: `B3Task` (Task 1).
- Produces:
  - `build_base(vipharmind: Path, task: B3Task, dest: Path) -> Path`: `git archive task.clean_sha` vào `dest`, xóa
    `LEAK_PATHS`, áp `remove.patch`, `git init` + commit `baseline`, trả `dest`.
  - `LEAK_PATHS: tuple[str, ...]` = `docs/superpowers`, `.superpowers`, `.claude`, `.agents`, `docs/features.md`,
    `docs/cleanup`, `frontend/demo-videos`, `docs/demo`.
  - `reference_diff(vipharmind: Path, task: B3Task) -> str` (= đảo của `remove.patch`, dùng cho calibrate).
  - `leak_scan(base: Path, needles: list[str]) -> list[str]` trả `"path:line: needle"` cho mỗi chỗ còn sót.
  - `needles_from_patch(patch: str) -> list[str]`: định danh trong dòng bị xóa: route (`/api/v1/...`), mã lỗi
    (`[A-Z_]{4,}`), tên test (`test_\w+`), tên hàm/class ≥ 8 ký tự; bỏ từ phổ biến trong `COMMON_WORDS`.

- [ ] **Step 1: Test** trên repo git nhỏ dựng trong `tmp_path` (một file `app.py` có hàm `invite_member`, một file
  `docs/superpowers/x.md`, một `.claude/skills/s.md`): `test_base_has_no_leak_paths`, `test_patch_applied`,
  `test_base_is_a_fresh_repo_with_baseline_commit` (đúng một commit, không có remote, không có `.git` của nguồn),
  `test_needles_from_patch_finds_route_error_code_and_test_names`, `test_leak_scan_reports_leftover_identifier`.
- [ ] **Step 2: Chạy** `uv run pytest tests/b3/test_removal.py -q` — Expected: FAIL.
- [ ] **Step 3: Cài đặt**; áp patch bằng `git apply --index` trong `dest` sau `git init`.
- [ ] **Step 4: Chạy lại** — Expected: PASS. **Step 5: Commit** `feat(b3): build task bases by removing a feature`.

### Task 3: Chọn và chạy test hồi quy

**Files:**
- Create: `code/harness/src/sdlc_harness/b3/regression.py`
- Test: `code/harness/tests/b3/test_regression.py`

**Interfaces:**
- Produces:
  - `run_suites(work: Path, timeout_s: int = 1800) -> dict[str, bool]`: chạy `uv run pytest -m "" -q -rA
    -p no:cacheprovider` trong `backend/` và `npx vitest run --reporter=json` trong `frontend/`; trả `{test_id: đạt}`,
    id dạng `backend::tests/x.py::test_y`, `frontend::path > name`. Cần Docker (integration).
  - `select_regression(base_runs: list[dict[str, bool]], ref_runs: list[dict[str, bool]], touched: set[str]) ->
    list[str]`: giữ test đạt ở **mọi** lần của cả hai, và file test không nằm trong `touched` (file mà
    `remove.patch` sửa hay xóa).
  - `check_regression(work: Path, base: Path, ids: list[str]) -> list[str]`: chép thư mục test của `base`
    (`backend/tests`, `frontend/tests`, `frontend/app/**/*.test.*`) đè lên một bản sao của `work`, chạy, trả id
    trượt.

- [ ] **Step 1: Test** `test_select_keeps_only_tests_stable_in_both`, `test_select_drops_touched_files`,
  `test_check_uses_base_tests_not_agent_edits` (repo nhỏ: agent sửa test cho đạt giả → vẫn báo trượt),
  `test_parses_pytest_and_vitest_ids` (mẫu đầu ra pytest `-rA` và JSON vitest đặt trong `tests/b3/data/`).
- [ ] **Step 2–4:** chạy, cài đặt, chạy lại — Expected: FAIL rồi PASS. **Step 5: Commit**
  `feat(b3): regression tests run from the base copy`.

### Task 4: Stack app riêng cho mỗi lượt

**Files:**
- Create: `code/harness/src/sdlc_harness/b3/appstack.py`, `code/harness/src/sdlc_harness/b3/compose.stack.yaml`
- Test: `code/harness/tests/b3/test_appstack.py`

**Interfaces:**
- Produces:
  - `@dataclass class Stack: project: str; api_port: int; web_port: int; proxy_port: int; base_url: str; log_dir: Path`
  - `start_stack(work: Path, run_id: str, log_dir: Path, timeout_s: int = 600) -> Stack`: compose project
    `b3-<run_id>` chỉ chạy Postgres + Qdrant (cổng ngẫu nhiên do Docker cấp, đọc lại bằng `docker compose port`),
    rồi trong `work`: `uv run python -m tests.e2e.server --port <api>` (env `E2E_POSTGRES_DSN`, `E2E_QDRANT_URL`),
    `npm ci && npm run build && npm start` (env `PORT`), `node tests/e2e/proxy.ts`; chờ `/api/v1/health` và `/`.
    Server e2e và proxy lấy từ **mã nền** (chép `backend/tests/e2e/`, `frontend/tests/e2e/proxy.ts` của base vào
    `work` trước khi chạy). Khởi động lỗi → `StackStartError(log_tail)`.
  - `stop_stack(stack: Stack) -> None` (dừng tiến trình, `docker compose down -v`).
  - `free_ports(n: int) -> list[int]` (bind cổng 0, khóa toàn cục trong tiến trình).

- [ ] **Step 1: Test** `test_free_ports_unique_across_threads` (8 luồng × 3 cổng không trùng),
  `test_project_names_unique_per_run`, `test_start_failure_raises_with_log_tail` (lệnh giả thoát 1),
  và test `@pytest.mark.docker` `test_two_stacks_side_by_side` dựng hai stack từ một bản `clean` export, gọi health
  cả hai.
- [ ] **Step 2–4:** chạy, cài đặt, chạy lại (`-m docker` riêng) — Expected: FAIL rồi PASS. **Step 5: Commit**
  `feat(b3): one app stack per run`.

### Task 5: HOME theo nhánh và kiểm kê

**Files:**
- Create: `code/harness/src/sdlc_harness/b3/homes.py`, `code/harness/b3-superpowers.toml` (bản ghim)
- Test: `code/harness/tests/b3/test_homes.py`

**Interfaces:**
- Consumes: `workspace.prepare_config(agent, run_dir, account, accounts_file)` (sẵn có).
- Produces:
  - `prepare_home(agent: str, arm: Literal["spec", "vibe", "ablation"], run_dir: Path, account: int) -> dict[str, str]`:
    gọi `prepare_config`, rồi với `spec`/`ablation` cài Superpowers theo `b3-superpowers.toml` (`version`, nguồn,
    cách cài cho từng agent: claude = chép plugin vào `CLAUDE_CONFIG_DIR/plugins` và bật trong `settings.json`;
    codex, agy = theo Task 12 pilot ghi lại).
  - `inventory(agent: str, init_event: dict | None, home: Path) -> set[str]`: tập `plugin:<x>`, `skill:<x>`,
    `mcp:<x>`, `file:<x>` (CLAUDE.md/AGENTS.md/GEMINI.md toàn cục) thấy được.
  - `assert_allowed(arm: str, found: set[str]) -> None`: spec/ablation chỉ cho phép `plugin:superpowers` và
    `skill:superpowers:*`; vibe cho phép tập rỗng; sai → `ForbiddenEnvironment(found - allowed)`.
- Đổi `agents.build_command` cho chế độ B3: bỏ `--safe-mode`, `--setting-sources ""`, `--no-session-persistence`
  với claude (cần plugin và phiên tiếp nối); giữ `--strict-mcp-config` (không MCP).

- [ ] **Step 1: Test** `test_vibe_home_is_empty` (chỉ có credential), `test_spec_home_has_only_superpowers`,
  `test_inventory_reads_claude_init_event` (mẫu sự kiện `system/init` có `plugins`, `skills`, `mcp_servers` trong
  `tests/b3/data/claude_init.json`), `test_extra_skill_is_rejected`, `test_global_instruction_file_is_rejected`.
- [ ] **Step 2–4.** **Step 5: Commit** `feat(b3): arm homes with an allow-list check`.

### Task 6: Phiên nhiều lượt, người dùng giả lập, giao thức một lượt chạy

**Files:**
- Create: `b3/session.py`, `b3/simuser.py`, `b3/protocol.py`, `code/prompts/b3/simuser.md`
- Test: `tests/b3/test_session.py`, `tests/b3/test_simuser.py`, `tests/b3/test_protocol.py`, `tests/b3/fakes.py`

**Interfaces:**
- Consumes: `prepare_home`, `assert_allowed` (Task 5); `start_stack`, `stop_stack` (Task 4); `B3Task` (Task 1);
  `agents.parse_usage`, `is_quota_error` (sẵn có).
- Produces:
  - `class Session(Protocol): def send(self, text: str) -> AgentTurn; def fork(self, dest: Path) -> "Session"`;
    `@dataclass class AgentTurn: message: str; usage: Usage; init_event: dict | None; failed: str | None`.
    `open_session(agent, model, effort, work, env, log_dir) -> Session`: claude dùng `-p --output-format
    stream-json --resume <session_id>` từ lượt thứ hai và `--fork-session` khi fork; codex `exec` rồi
    `exec resume <id>`; agy `-p` rồi `--conversation <id>` (cách tiếp nối của codex/agy xác nhận ở Task 12).
  - `@dataclass class UserReply: kind: Literal["answer", "ok", "feedback", "decide_yourself"]; text: str; counts: bool`
  - `class SimUser: def respond(self, agent_message: str, observations: str | None) -> tuple[Literal["question",
    "done"], UserReply]` — gọi Opus (`claude -p`, không tool) với `prompts/b3/simuser.md`, `prompt.md`, nhãn mục,
    **chỉ chủ đề** của mục heldout (không câu chữ), luật trả lời; trả JSON `{"agent_state": "question"|"done",
    "reply": "...", "leaked_items": [...]}`; `ok` không tính lượt.
  - `run_protocol(unit: RunUnit, task: B3Task, budget: int, fork_at: int | None, out: Path) -> RunResult`:
    tin đầu = `brief.md` (spec: thêm "Use superpowers." nếu `cohort.prefix_use_superpowers`); lặp: agent trả lời →
    SimUser phân loại; `question` → trả lời (tính lượt; ablation: trả "tùy bạn" cho câu hỏi làm rõ và "ok, làm đi"
    cho yêu cầu duyệt); `done` → dựng stack, tester chạy `smoke.md` (Task 7 `observe_smoke`) → SimUser phàn nàn từ
    quan sát hoặc `ok` → kết thúc; hết `budget` → mọi tin sau là "tự quyết đi" tới khi `done`. Sau khi agent trả
    lời xong lượt người thứ `fork_at`: `fork()` sang `out/k10`, nhánh chính tiếp theo luật K=5. Chụp trạng thái
    (`git add -A && git commit`) sau mỗi lượt agent trả lời xong; ghi `turns.jsonl` (người, agent, token, lộ).
    Phiên chết (quota/timeout) → ghi `resume.json`, lần chạy sau tiếp từ đó, không đếm lại lượt.

- [ ] **Step 1: Test** với `FakeSession` (kịch bản tin agent) và `FakeSimUser`:
  `test_budget_counts_answers_approvals_and_feedback_not_ok`, `test_after_budget_replies_are_decide_yourself`,
  `test_question_and_done_in_one_message_is_a_question` (Review Focus 1),
  `test_done_triggers_smoke_then_feedback`, `test_clean_smoke_ends_run`,
  `test_fork_happens_after_reply_to_turn_5_and_main_branch_follows_k5`,
  `test_snapshot_after_each_agent_reply_never_mid_turn`,
  `test_dead_session_resumes_without_recounting_turns` (Review Focus 2),
  `test_ablation_answers_clarifications_with_tuy_ban`, `test_vibe_first_message_is_brief_only`,
  `test_simuser_json_parsed_and_heldout_wording_not_in_prompt` (prompt gửi Opus không chứa `action`/`expect` của mục
  heldout).
- [ ] **Step 2–4.** **Step 5: Commit** `feat(b3): multi-turn sessions driven by a simulated user`.

### Task 7: Làm mù, tester, checker, judge đọc code

**Files:**
- Create: `b3/blind.py`, `b3/tester.py`, `b3/checker.py`, `code/prompts/b3/tester.md`, `checker.md`, `readjudge.md`
- Test: `tests/b3/test_blind.py`, `tests/b3/test_tester.py`, `tests/b3/test_checker.py`

**Interfaces:**
- Consumes: `Stack` (Task 4), `Item`, `graded_items` (Task 1).
- Produces:
  - `blind_copy(work: Path, base: Path, dest: Path) -> Path`: một commit duy nhất (lịch sử gộp), xóa
    `docs/superpowers/`, mọi file `.md` agent thêm so với `base`, thư mục `.superpowers`, nhật ký phiên.
  - `observe_smoke(stack: Stack, blinded: Path, smoke: str, out: Path) -> str`: tester làm kịch bản dùng thử, trả
    **quan sát** bằng lời (không kết luận đạt/trượt).
  - `collect_evidence(stack: Stack, blinded: Path, items: tuple[Item, ...], out: Path) -> list[Evidence]`;
    `@dataclass class Evidence: item_id: str; script: Path; revisions: int; diffs: list[str]; artifacts: list[Path];
    status: Literal["ok", "app_down", "could_not_operate"]; arm_guess: str | None`. Phiên Opus có Bash và Playwright
    Python, làm việc trong `out/`; harness đếm số phiên bản script, quá 3 → `could_not_operate`.
  - `check(item: Item, ev: Evidence) -> Literal["pass", "fail", "could_not_operate"]`: phiên Opus không tool, chỉ
    thấy `item.kind`, `item.value`, `item.expect`, `item.action` và nội dung bằng chứng. `app_down` → `fail`.
  - `grade_run(...) -> dict` gộp: kết luận từng mục, `could_not_operate` chạy lại một lần bằng phiên tester mới,
    vẫn thế thì `fail` + cờ.
  - `read_judge(blinded: Path, base: Path, items) -> dict[str, str]`: Opus chỉ đọc diff (cohort Luna, Gemini).

- [ ] **Step 1: Test** `test_blind_removes_process_docs_and_squashes`, `test_blind_keeps_code_and_tests`,
  `test_app_down_gives_fail_not_could_not_operate` (Review Focus 3), `test_fourth_script_revision_is_capped`,
  `test_checker_prompt_has_no_code` (prompt gửi checker không chứa nội dung file nguồn),
  `test_could_not_operate_retried_once_then_flagged_fail`, `test_smoke_returns_observations_without_verdicts`
  (fake model).
- [ ] **Step 2–4.** **Step 5: Commit** `feat(b3): tester gathers evidence, a separate checker decides`.

### Task 8: Hàng đợi, kiểm judge, phân tích pilot

**Files:**
- Create: `b3/orchestrate.py`, `b3/calibrate.py`, `code/analysis/src/sdlc_analysis/b3.py`
- Modify: `code/harness/src/sdlc_harness/cli.py` (lệnh con `b3 build`, `b3 run`, `b3 grade`, `b3 calibrate`,
  `b3 status`), `code/harness/cohorts.toml` (thêm `prefix_use_superpowers = false` mỗi cohort; pilot quyết)
- Test: `tests/b3/test_orchestrate.py`, `tests/b3/test_calibrate.py`, `code/analysis/tests/test_b3.py`

**Interfaces:**
- Consumes: mọi module trên; `runner._Accounts`, `runner._run_queue` (sẵn có) cho xoay tài khoản và lùi khi hết quota.
- Produces:
  - `plan_b3_units(tasks: list[B3Task], cohorts: list[str], arms: list[str], reps: int, seed: int) -> list[RunUnit]`
    (ablation chỉ với `claude-sonnet`; `fork_at = 5` chỉ với `claude-sonnet` spec/vibe).
  - `run_b3(units, out_root, jobs_per_provider: dict[str, int]) -> dict[str, int]`: song song theo nhà cung cấp; lượt
    xong được chấm ngay trong luồng chấm riêng; bỏ qua đơn vị đã có `result.json`.
  - `calibrate_task(task, vipharmind, alt_impls: list[Path], mutants: list[Path]) -> CalibrationReport`: tham chiếu
    và bản thay thế phải đạt mọi mục `intent`; mỗi bản hỏng phải trượt mục ghi trong `mutants/<m>.toml`
    (`expect_fail = [...]`); mã nền phải trượt mọi mục `intent`.
  - `sdlc_analysis.b3`: `paired_task_diff(rows) -> pd.DataFrame` (trung bình lặp trong nhiệm vụ, hiệu spec − vibe),
    `cluster_bootstrap(diffs, n=10000, seed) -> (mean, lower_one_sided_95, ci95_low, ci95_high)`,
    `mde(pilot_rows, n_tasks, reps, power=0.8, alpha=0.05) -> float` (mô phỏng từ phương sai pilot),
    `floor_ceiling(pass_rate_pooled) -> Literal["pass_rate", "partial"]` (< 0,10 hoặc > 0,90 → `partial`).

- [ ] **Step 1: Test** `test_units_cover_cohorts_arms_reps_and_ablation_only_on_sonnet`,
  `test_fork_only_for_sonnet_spec_and_vibe`, `test_done_units_skipped_on_restart`,
  `test_quota_hit_pauses_provider_not_others`, `test_calibration_flags_reference_failing_an_item`,
  `test_calibration_flags_mutant_passing`, `test_bootstrap_one_sided_bound_below_mean`,
  `test_mde_shrinks_with_more_tasks`, `test_floor_ceiling_switch` (0,05 → partial; 0,5 → pass_rate).
- [ ] **Step 2–4.** **Step 5: Commit** `feat(b3): parallel queue, judge calibration, pilot statistics`.

### Task 9: Bộ test `clean` làm nền cho test hồi quy

**Files:** Modify (repo ViPharMind, nhánh `clean`): test sai hoặc chập chờn tìm thấy; `docs/cleanup/log.md`.

- [ ] **Step 1:** `uv run sdlc-harness b3 regression-baseline --vipharmind ~/personal/vipharmind-clean --runs 5`
  (lệnh con mỏng gọi `run_suites` 5 lần trên `git archive clean`) — Expected: mọi test đạt 5/5 (đã thấy 861 backend
  + 336 frontend ngày 2026-11-26).
- [ ] **Step 2:** test nào không đạt 5/5: sửa trên `clean` (TDD: chứng minh lỗi ở test, sửa, chạy 5 lần), ghi log.
- [ ] **Step 3:** commit trên `clean`: `test: ...` (không dòng ghi công AI trong ViPharMind).

### Task 10: Soạn nhiệm vụ (song song theo nhiệm vụ)

**Files:** `code/tasks-b3/<id>/*` cho mỗi ứng viên trong `docs/features.md` § "Danh sách ứng viên" (khoảng 22) và
**một nhiệm vụ pilot** ngoài danh sách; `code/prompts/b3/author.md` (lời dặn cho agent soạn).

Mỗi nhiệm vụ do một subagent (Sonnet) soạn theo `author.md`, song song:
- [ ] **Step 1:** viết `remove.patch` (gỡ backend, frontend, test, chuỗi i18n, mã lỗi, client sinh tự động, README liên
  quan; migration dùng chung: tách cột/bảng của tính năng sang migration riêng bị gỡ, không sửa lịch sử migration
  của tính năng khác), `brief.md` (một câu, theo mẫu trong `features.md`), `prompt.md` (ý định đầy đủ của người
  dùng, kể cả quy tắc nghiệp vụ), `checklist.toml` (5–10 mục `intent`, ít nhất 2 `heldout`, các hằng số chỉ là
  `intent` nếu người dùng thật biết), `smoke.md` (chỉ các mục `smoke`).
- [ ] **Step 2:** `uv run sdlc-harness b3 build <id>` — Expected: mã nền dựng được, `leak_scan` rỗng, app khởi động,
  mọi test của mã nền đạt; `regression.txt` sinh từ `select_regression` (5 lần base, 5 lần tham chiếu).
- [ ] **Step 3:** Opus soát (phiên mới, không thấy lời soạn): nhãn `intent`/`impl`, heldout có thật sự không lộ qua
  dùng thử, brief không lộ quy tắc, assertion đúng loại. Phiên Opus thứ ba phân xử chỗ lệch.
- [ ] **Step 4:** `validate_b3_task` rỗng; commit `tasks(b3): <id>` (một commit mỗi nhiệm vụ).

### Task 11: Kiểm judge trên từng nhiệm vụ

- [ ] **Step 1:** mỗi nhiệm vụ: 2 bản cài đặt khác (Luna và Gemini 4 Hydrogen, nhánh vibe, tin đầu là **`prompt.md`
  đầy đủ** thay cho brief, không người giả lập), Opus xác nhận đúng ý `prompt.md`; 3–5 bản hỏng tay (đảo điều kiện,
  bỏ một kiểm tra) với `expect_fail`.
- [ ] **Step 2:** `uv run sdlc-harness b3 calibrate --all` — Expected: mọi nhiệm vụ đạt cả bốn điều kiện. Nhiệm vụ
  không đạt: sửa checklist/assertion (không sửa lời giải) rồi chạy lại; sau 2 lần vẫn không đạt thì loại nhiệm vụ và
  ghi lý do.
- [ ] **Step 3:** commit `tasks(b3): judge calibration reports`.

### Task 12: Pilot

Một nhiệm vụ pilot (ngoài N), Sonnet: spec × 3, vibe × 3, ablation × 1; Haiku, Luna, Gemini: spec × 1, vibe × 1.
- [ ] **Step 1:** xác nhận cách tiếp nối phiên và cài Superpowers cho codex và agy; ghi vào `b3-superpowers.toml` và
  `session.py` (test `test_session` thêm ca thật được đánh dấu `@pytest.mark.live`). Không chạy được Superpowers trên
  một cohort → cohort đó chỉ có nhánh vibe, ghi vào spec § 3.3.
- [ ] **Step 2:** quyết `prefix_use_superpowers` cho từng cohort (agent có tự gọi skill brainstorming ở tin đầu
  không) và ghi vào `cohorts.toml`.
- [ ] **Step 3:** chạy pilot với `jobs_per_provider` tăng dần 1 → 2 → 4; ghi số lượt đồng thời tối đa không lỗi.
- [ ] **Step 4:** đo và ghi `docs/b3/pilot.md`: cách nhánh spec chia 5 lượt (hỏi / duyệt / sửa), token mỗi lượt và
  mỗi vai, thời gian, tỉ lệ đạt chung, `mde` với N = 22 và 3 lặp, ngân sách token cho toàn bộ thí nghiệm; chọn N
  theo quy tắc MDE ≤ 20 điểm của spec § 3.7.
- [ ] **Step 5:** commit `docs(b3): pilot results`.

### Task 13: (bỏ, không làm)

### Task 14: Preregistration

- [ ] **Step 1:** soát thiết kế theo checklist ABC (arXiv 2507.02825), ghi `docs/b3/abc-checklist.md`.
- [ ] **Step 2:** Opus phản biện độc lập toàn bộ (spec, nhiệm vụ, prompt các vai, mã phân tích chạy trên dữ liệu
  pilot); sửa các điểm Critical/Important.
- [ ] **Step 3:** ghi vào spec: N, danh sách nhiệm vụ và tầng, hạt giống, SHA `clean`, ngân sách token, thứ tự cắt;
  commit; `git tag prereg-v2`. Từ đây mọi thay đổi ghi thiết kế mục 13–14.
- [ ] **Step 4:** viết plan B (chạy chính, chấm, kiểm tay, phân tích, báo cáo, slide).

## Sau thực nghiệm chính (thêm 2026-11-28)

- [ ] Đủ 100 lượt, máy yên: `~/b3-work/scripts/post.sh` (gộp worktree và chấm lại, quét rò rỉ, kiểm tra lại hồi
  quy, phân tích, `usage.json/csv`).
- [ ] `grade_snapshots.py --dry-run`, báo ước tính quota cho chủ dự án; chủ dự án duyệt thì chấm theo vòng phản hồi (E1).
  **Bắt buộc**: mốc "vibe một phát" (trước lần smoke đầu) của mọi lượt vibe và ablation là đầu vào của **kết quả chính**
  (thiết kế mục 14); kiểm định thiếu mốc nào thì phải chấm cho đủ.
- [x] (Đã viết, chưa chạy: 27041ab `sdlc_harness.b3.coverage`, `~/b3-work/scripts/coverage_trees.py`, bước 2b của
  `post.sh`; chạy lại sau `grade_snapshots.py` để có cây vibe một phát.) Coverage theo luật repo (thiết kế, bổ sung 2026-12-01): viết bước hậu kỳ có test chạy `pytest --cov` (backend, ngưỡng
  90% cả bộ) và `npm run test:coverage` (frontend, ngưỡng 90% dòng và câu lệnh) trên mỗi cây đã chấm, kể cả mốc vibe một
  phát; ghi coverage, đạt hay không, và diff coverage trên phần agent thêm hoặc sửa; cài lại thư viện nếu đã bị xóa; chạy
  một cây một lúc khi máy yên. Đưa vào `post.sh` và báo cáo như chỉ số khám phá.
- [x] (Đã viết, chạy chỉ đọc trên dữ liệu tạm: commit này, `sdlc_analysis.b3_effort`, `b3_trajectory`; chờ app đo bằng
  thời điểm tạo thư mục, dự phòng compose.log đến sự kiện đầu của smoke.jsonl; đổi vai trò = gọi hàm *login*, gọi API
  hay mở trang /login; chuẩn bị dữ liệu = gọi API POST/PUT/PATCH/DELETE không phải đăng nhập, luồng tạo qua giao diện
  tính bằng thao tác của nó; lỗi = mục danh sách, không có thì câu ≥ 5 chữ có từ báo lỗi, tối thiểu 1; độ nhạy xét
  dấu vibe − spec qua 768 tổ hợp.) Chi phí công người theo hằng số mới (thiết kế, cuối file, 2026-12-03): đọc lướt và đọc kỹ, chờ app đo từ trace,
  đăng nhập hoặc đổi vai trò, chuẩn bị dữ liệu, mô tả lỗi, số lần chuyển ngữ cảnh; độ nhạy; trong `b3_effort`, có test.
- [x] (Đã viết, chạy chỉ đọc trên dữ liệu tạm: commit này, `b3_effort.free_time`, bảng "Free time and engagement" của
  `b3_trajectory`, nhánh chính và k10 riêng; chờ = `wall_s` của lượt agent sau mỗi tin đã gửi, bỏ lượt lỗi và quota, giữ
  lượt quá giờ; tin tự động của harness (procedural, decide_yourself, continue) không là tương tác của người nhưng vẫn
  tính chờ và được đánh dấu; thời gian hoạt động lấy từ mô hình công người, báo giữa (thấp-cao).) Thời gian rảnh và mức
  bám máy (thiết kế, cuối file, 2026-12-03): khoảng rảnh dài nhất, rảnh ≥ 10 và ≥ 15 phút, số lần chờ ngắn, thời gian bám
  máy, phân bố sự chú ý; trong `b3_effort`/`b3_trajectory`, có test, in trong bảng công người.
- [x] (Đã viết và chạy chỉ đọc trên dữ liệu tạm: commit này; đo khởi động lại 2026-12-03, `b3_restart_bench.json`,
  `scripts/b3_restart_bench.py`.) Mở rộng chi phí công người (thiết kế, cuối file, bổ sung 2026-12-03): chờ app = khởi
  động lại đo thật (cộng `uv sync`/`npm ci` khi lockfile đổi), chờ app từ trace giữ bên cạnh; chờ agent báo riêng theo
  phút; kịch bản "Giả định theo thực tế (chủ dự án)" (`CONSTANTS_OWNER`) báo cạnh mô hình chuẩn, có độ nhạy riêng.
- [x] (Đã viết, chưa chạy: 19d2204, `code_quality` trong `analyze_b3`.) Chất lượng code báo riêng (thiết kế, bổ sung 2026-12-01): bảng từng thành phần theo nhánh cho kết quả chính và kết quả
  theo prereg-v2, và kiểm độ vững với trọng số 35/15/30/10/10; thêm vào phân tích, có test.
- [x] (Đã viết, chưa chạy: 19d2204, `primary_post_prereg` trong `analyze_b3`; cần `grade_snapshots.py --arms
  vibe,ablation` trước.) Phân tích kết quả chính (mục 14): spec xong so với vibe một phát, hiệu số theo cặp, bootstrap theo nhiệm vụ, một phía;
  thêm vào `sdlc_analysis.b3_trajectory` hoặc `b3.py` một hàm có test, chạy trong `post.sh` sau bước E1.
- [ ] Phân tích khám phá E1–E3 (thiết kế mục 13), gắn nhãn khám phá trong báo cáo.
- [ ] Báo cáo theo thứ tự mục 14 (chính sau prereg, kết quả theo prereg-v2, phụ), họ Holm, E1–E3, chi phí theo loại token, công người ước lượng, nhật ký sai lệch, hạn chế.
- [ ] Dọn dấu vết thực nghiệm theo `docs/b3/storage.md` khi chủ dự án yêu cầu.
- [ ] Dọn đĩa khi thực nghiệm xong và kết quả, log cần giữ đã được lưu (chủ dự án chọn 2026-11-29): xóa hẳn dữ liệu
  trung gian trong `/var/tmp/b3` theo `docs/b3/storage.md` (hỏi chủ dự án trước khi xóa), rồi `sudo fstrim -v /`;
  `sparseVhd=true` tự trả lại phần lớn dung lượng cho ổ C:. Không dùng ổ ảo riêng cho dữ liệu thực nghiệm.
- [ ] Chỉ khi ổ C: vẫn thiếu sau bước trên: nén file ổ ảo WSL để trả dung lượng cho ổ C: (`sparseVhd=true` chỉ trả các khối
  trống hẳn; ngày 2026-11-29 file chiếm 325 GB thật khi bên trong dùng 254 GB). Chủ dự án tự chạy trong PowerShell
  quyền Administrator: `wsl --shutdown`, rồi `diskpart`: `select vdisk file="C:\Users\doan.van.an\AppData\Local\wsl\{bdb906c7-8e93-499b-8123-23ffb4dc2284}\ext4.vhdx"`,
  `attach vdisk readonly`, `compact vdisk`, `detach vdisk`, `exit`. Không mất dữ liệu; phiên Claude trong WSL sẽ tắt.

## Tạm dừng 2026-11-29 khoảng 10:50 và cách chạy tiếp (tuần sau)

**Trạng thái lúc dừng:** 62/100 lượt có điểm hợp lệ; điểm bị hủy nằm ở `/var/tmp/b3/main/void/`. Mọi tiến trình đã dừng
(driver, runner, hàng đợi chấm lại, bộ theo dõi); container app còn sót đã xóa, giữ `b3dind`. Thư viện trong các lượt đã
chấm đã xóa để tiết kiệm đĩa; chấm lại tự cài lại. Mọi sửa lỗi và quyết định nằm trong thiết kế mục 13–14.

**Các bước chạy tiếp, theo thứ tự:**
- [x] Tài khoản (chủ dự án 2026-12-03): chạy lại tối thứ Sáu 2026-12-04 theo thứ tự mặc định của harness Bảo → Thịnh →
  sun → Ultra (Ultra dừng ở 70% quota tuần); đã bỏ biến chỉ-Bảo trong `main2.sh` và `regrade_queue.sh`. Trước khi chạy,
  đo quota cả bốn tài khoản (tiêu đề `anthropic-ratelimit-unified-*` của một lệnh gọi 1 token)
  (thứ tự tài khoản: `code/harness/src/sdlc_harness/workspace.py`, mốc 70% của Max: `SDLC_CLAUDE_WEEKLY_CAPS`).
  Token ở `~/.config/claude/oauth-token{,-bao,-sun,-thinh}`; không xóa.
- [ ] `docker ps -a | grep -E "agent-turn|^b3-"` phải rỗng (trừ `b3dind`); còn thì `docker rm -f`.
- [ ] `~/b3-work/scripts/resume.sh` (3 runner, `B3_NO_K10=1`). 9 lượt chạy tiếp bằng lời nhắc "Tiếp tục đi." từ đúng
  chỗ dừng: Haiku collection-visibility spec, Haiku conversation-source-scope spec, Haiku admin-console vibe, Sonnet
  glossary spec, member-management spec, invitations spec, content-quotas spec, conversation-source-scope spec,
  contact-change spec (đã đưa về commit cuối của quy trình).
- [ ] Hàng đợi chấm lại (tự chờ quota): `~/b3-work/scripts/regrade_queue.sh "<lý do>" <các lượt>` cho các lượt chưa
  có dòng `ok` trong `~/b3-work/logs/regrade-queue.log`: Sonnet content-quotas vibe, ablation; Haiku contact-change
  spec, vibe; Sonnet contact-change vibe, ablation; Sonnet conversation-source-scope ablation; Sonnet colloquial-names
  vibe, ablation, spec (spec: chấm trên commit cuối của quy trình); Sonnet glossary vibe, ablation; Haiku
  conversation-history spec; Haiku invitations spec.
- [ ] Bộ theo dõi `~/b3-work/scripts/watch.sh`; `infra_check.py` dòng `SUSPECT` là lượt nghi lỗi đo (đã soát tay thì
  ghi vào `~/b3-work/suspect-reviewed.txt`).
- [x] **Trước khi chạy tiếp, sửa rò tiến trình app khi chấm** (xong, commit 72eb9c0)**:** ngày 2026-11-29 còn 27 tiến trình app sót (server
  `tests.e2e.server`, frontend `react-router`) chạy 2–23 giờ dưới `/var/tmp/b3/main/runs/*/work` và `grading/*/k5/repo`,
  kể cả lúc không có runner nào bị dừng (ví dụ 01:55, 02:01). Tìm chỗ bộ chấm không tắt app (khi judge hết quota, khi
  smoke lỗi, khi chấm lại), sửa có test, và cho `infra_check.py` báo tiến trình app sống quá 1 giờ.
  Nguyên nhân: khi tắt app chỉ gửi SIGTERM cho nhóm khi tiến trình đầu còn sống và chỉ chờ tiến trình đầu; `uv run`/npm
  thoát ngay còn server con (uvicorn, react-router-serve) không thoát và không bao giờ nhận SIGKILL. Nay
  (`sdlc_harness.b3.procs`) giết cả nhóm và phiên, SIGKILL sau thời gian chờ; trước khi chạy app và khi tắt app dọn mọi
  tiến trình có cwd trong cây đó (server tester tự mở); `regrade_unit.py` dùng `cli.signal_cleanup()`,
  `regrade_queue.sh` chuyển SIGTERM cho lượt đang chấm. `infra_check.py --stale-only` in `STALE-APP <pid> <tuổi> <cwd>`
  (tiến trình của `/var/tmp/b3` quá 1 giờ, không thuộc job harness nào đang chạy); `watch.sh` dừng ngay khi có dòng đó.
- [ ] Khi khởi động lại runner: dừng driver và runner bằng SIGTERM (bản sửa 547d37f tự dọn container); kiểm tra lại
  không còn container `agent-turn` mồ côi.
- [ ] Đủ 100 lượt và hàng đợi chấm lại xong: chạy các mục "Sau thực nghiệm chính" ở trên (post.sh, E1 dry-run, phân tích,
  kiểm tra độ vững bỏ 5 lượt vibe, loại 3 nhánh K = 10 theo `b3_k10_exclusions.toml`).

