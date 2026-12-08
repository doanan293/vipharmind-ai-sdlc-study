"""EXPLORATORY, not preregistered (owner 2026-11-28; cost model owner 2026-12-03, design doc
docs/superpowers/specs/2026-11-25-realistic-spec-vs-vibe-design.md, end section "Chi phí công
người"): an ước lượng (model-based estimate, not measured human time) of the human effort, the
same rules for every arm. Per branch of a run (runs/<cohort>/<task>/<arm>/r<rep>/, k10/ for the
fork), components:

- typing: words of the user messages that count as a human turn (as b3._turn_stats);
- reading: words of every agent reply plus, for a reply the user answers (`answer`: an approval or
  a clarification), the words of the docs/superpowers/ markdown files that reply added or changed
  (whole file, read from the reply's snapshot commit). Two speeds, skim and careful; three
  variants: skim_all, careful_all and default (skim for the docs and for replies of at least
  SHORT_MSG_WORDS words, careful for shorter replies). The default is in the total;
- app wait (2026-12-03 extension, design doc end section): per smoke round, the cold restart a
  developer does after the agent changed the code, measured on this machine
  (b3_restart_bench.json, scripts/b3_restart_bench.py): the restart-only median, plus the
  `uv sync` median when the round's diff touched uv.lock and the `npm ci` median when it touched
  frontend/package-lock.json (diff from the snapshot of the reply before the previous smoke round,
  or the baseline commit, to the snapshot of the last reply before this round). This is the
  realistic wait in the totals (`app_wait_cold_s`); the cached wait below is kept beside it, as
  the owner's "lower bound" (`app_wait_s`, `minutes_cached_<bound>`). Measured 2026-12-03 it is
  not lower: the trace wait (whole Docker stack, median 38 s a round) exceeds the dev-server
  restart (median 7.2 s), see the design doc;
- cached app wait: per smoke round (smoke-<n>/), measured from the trace: birth of the smoke dir (or its
  stack-* dir, the earlier) -> birth of smoke-<n>/_smoke_logs (method "birth"). Without birth
  times: compose.log birth or mtime -> first timestamped event of _smoke_logs/smoke.jsonl
  (method "fallback"). A minimum: the runner uses a build cache. Same in both bounds;
- app testing: from the tester's scripts smoke-<n>/smoke/*.py (distinct statements, so a
  statement repeated across retries counts once; the body of a `def *login*` helper is left out,
  the helper's calls are the logins): UI actions (goto, click, fill, ...), pages (goto, reload,
  back, forward; not a goto to a /login URL), logins or role switches (calls of a *login* helper,
  API calls to a login URL, gotos to a /login URL), data-setup steps (every mutating API call,
  POST/PUT/PATCH/DELETE, not to a login URL; a UI create flow is counted by its own actions, not
  again as setup), API reads (GET with a URL argument, costed as actions);
- issues: per feedback message, its list items (bullet or numbered lines) if any, else its
  sentences of at least ISSUE_MIN_WORDS words that report a problem (contain a PROBLEM word);
  at least 1;
- context switches: app waits (smoke rounds) + logins + returns to chat (feedback rounds);
  reported, not converted to minutes;
- continue_nudges (2026-11-29): the harness's "Tiếp tục đi."; counted, zero minutes;
- chờ agent (agent wait, 2026-12-03): per agent reply, the wall time (meta.json wall_s) of its
  turns (a failed turn goes with the next reply; quota failures are the harness's, left out).
  `agent_wait_s`: replies to a counted human turn (feedback, answer/approval) and the continue
  nudges after them; `agent_wait_brief_s` (the first brief) and `agent_wait_other_s`
  (decide_yourself, procedural) apart. Reported in minutes, never in the active effort.

Free time and engagement (RQ2, owner 2026-12-03, design doc end section "Thời gian rảnh và mức
phải bám máy"), measured from the trace (`free_time`): the wait after each sent user message is the
wall time (meta.json wall_s) of the agent reply that follows it; failed and quota turns are left
out, timed-out turns kept (`wait_walls`). A message from a person-like role (PERSON_KINDS: the
brief, answers and approvals, feedback, the final ok) is a user action; the harness's automatic
replies (procedural, decide_yourself, continue) are not, but the wait after them still happens and
is marked (`waits_auto_n`). Per branch: the longest wait; free minutes in waits of at least 10 and
15 min (FREE_THRESHOLDS_MIN); the waits shorter than each; the timeline puts each line's active
minutes (the effort model, per bound) after the waits before it; engaged time (`engaged_min_t<T>_
<bound>`) = from the first user message to the last person-like action, minus the waits of at
least T min in that span (= the shorter waits + the active time up to that action);
`attention_first_half_<bound>` = share of the person-like actions sent in the first half of the
branch's whole timeline (waits + active).

Totals: `active_min_<bound>` = typing + reading + testing + issues; `minutes_<bound>` = active +
cold app wait; `minutes_cached_<bound>` = active + cached app wait.

Owner scenario (CONSTANTS_OWNER, OWNER_LABEL): the owner's assumptions, not measured, reported
beside the standard model and never mixed into it: reading at 700 wpm (docs and long replies)
and 250 wpm (short replies); thinking per smoke step (think_step_s x smoke steps of every smoke
round); a re-test of every issue reported in an earlier feedback round in each later smoke round
(`retests`, each one action_s + page_s); the cold app wait with install. Keys `owner_<part>_min_
<bound>`, `active_owner_min_<bound>`, `minutes_owner_<bound>`.

Cumulative values up to an agent reply count every turn line up to and including that reply (so
the testing of the reply itself, done after it, is not in its point; it is in the branch total).
`sensitivity` checks whether the sign of the vibe - spec mean total holds over every combination
of low/high constants and reading variant.

Docs written inside a git worktree are not seen (only the root snapshot is read).
"""

import itertools
import json
import os
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

# Constants (fixed by the owner 2026-12-03 before the final data): low = fast person, high = slow.
# - Typing 20-40 wpm: composing text runs well below transcription speed (Karat et al. 1999, CHI,
#   ~19 wpm composition; Dhakal et al. 2018, CHI, transcription mean ~52 wpm); Vietnamese with
#   diacritics (Telex/VNI) adds keystrokes.
# - Skim reading 400-700 wpm (Rayner et al. 2016, Psychological Science in the Public Interest
#   17(1), skimming); careful reading 150-250 wpm (Brysbaert 2019, J. Memory and Language 109,
#   silent reading ~238 wpm, adjusted down for technical text).
# - App testing, KLM-style (Card, Moran & Newell 1980, CACM 23(7)): per action (open a page,
#   click, fill) 6-15 s; understanding a page 20-45 s; each login or role switch 20-60 s; each
#   data-setup step 15-45 s.
# - Describing each reported issue 30-120 s (typing is counted apart).
# - App wait: measured (trace, and the cold-restart bench); no constant.
CONSTANTS = {
    "low": {"type_wpm": 40, "skim_wpm": 700, "careful_wpm": 250, "action_s": 6, "page_s": 20,
            "login_s": 20, "setup_s": 15, "issue_s": 30},
    "high": {"type_wpm": 20, "skim_wpm": 400, "careful_wpm": 150, "action_s": 15, "page_s": 45,
             "login_s": 60, "setup_s": 45, "issue_s": 120},
}  # fmt: skip
CONST_KEYS = tuple(CONSTANTS["low"])

# ---- CONSTANTS_OWNER: owner scenario, separate from the standard model ----------------------------
OWNER_LABEL = (
    "Giả định theo thực tế (chủ dự án, 2026-12-03): tham số là giả định của chủ dự án, không đo; "
    "báo cạnh mô hình chuẩn, không thay nó."
)
CONSTANTS_OWNER = {
    b: {**CONSTANTS[b], "skim_wpm": 700, "careful_wpm": 250, "think_step_s": t}
    for b, t in (("low", 30), ("high", 90))
}
# ---- end CONSTANTS_OWNER ---------------------------------------------------------------------------

FREE_THRESHOLDS_MIN = (10, 15)
PERSON_KINDS = ("brief", "answer", "feedback", "ok")  # the rest are the harness's own replies

RESTART_BENCH = Path(__file__).with_name("b3_restart_bench.json")


def load_restart(path: Path = RESTART_BENCH) -> dict | None:
    """Medians (s) of the cold-restart bench: restart only, uv sync, npm ci; None if absent."""
    if not path.exists():
        return None
    s = json.loads(path.read_text())["summary"]
    return {k: s[k] for k in ("restart_only_s", "uv_sync_s", "npm_ci_s")}


RESTART = load_restart()
LOCKS = {"uv_lock_rounds": "uv.lock", "npm_lock_rounds": "frontend/package-lock.json"}
READING = ("default", "skim_all", "careful_all")
SHORT_MSG_WORDS = 150  # a reply under this is read carefully in the default variant
ISSUE_MIN_WORDS = 5  # shorter sentences ("Chưa được bạn ơi.") are openers, not issues
PROBLEM = re.compile(
    r"\b(không|chưa|chẳng|lỗi|sai|mất|bị|thiếu|hỏng|vẫn|"
    r"not|no|error|missing|wrong|fail\w*|broken|can't|cannot|doesn't|don't)\b",
    re.IGNORECASE,
)

UI_CALL = re.compile(
    r"\.(goto|click|dblclick|fill|press|type|check|uncheck|select_option|set_input_files|hover|"
    r"tap|go_back|go_forward|reload|press_sequentially)\("
)
PAGE_CALL = re.compile(r"\.(goto|reload|go_back|go_forward)\(")
LOGIN_GOTO = re.compile(r"\.goto\([^)]*login", re.IGNORECASE)
LOGIN_HELPER_CALL = re.compile(r"(?<!def )(?<![\w.])\w*login\w*\(", re.IGNORECASE)
LOGIN_DEF = re.compile(r"^(\s*)(?:async\s+)?def\s+\w*login\w*\(", re.IGNORECASE)
MUTATE_CALL = re.compile(r"\.(post|put|patch|delete)\(([^)]*)")
GET_CALL = re.compile(r"\.get\(\s*(?:f?[\"'](?:https?:|/|\{)|[A-Z][A-Z_0-9]*\s*\+)")
LIST_LINE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+\S")
SENTENCE_END = re.compile(r"(?<=[.!?…])\s+|\n+")
_FENCE = re.compile(r"```.*?```", re.DOTALL)
_INLINE = re.compile(r"`[^`\n]*`")
SNAP_RE = re.compile(r"^b3 snapshot: agent reply (\d+)$")
DOCS = "docs/superpowers"
FIELDS = (
    "typed_words",
    "read_msg_words",
    "read_short_msg_words",
    "read_long_msg_words",
    "read_question_words",
    "read_doc_words",
    "reading_words",
    "smoke_rounds",
    "smoke_steps",
    "ui_actions",
    "pages",
    "api_calls",
    "api_reads",
    "logins",
    "setup_steps",
    "issues",
    "app_wait_s",
    "app_wait_cold_s",
    "uv_lock_rounds",
    "npm_lock_rounds",
    "retests",
    "agent_wait_s",
    "agent_wait_brief_s",
    "agent_wait_other_s",
    "app_wait_birth",
    "app_wait_fallback",
    "app_wait_none",
    "smoke_session_s",
    "feedback_rounds",
    "context_switches",
    "continue_nudges",
)


def has_question(message: str) -> bool:
    """As sdlc_harness.b3.protocol.has_question: a line outside code ending with '?'."""
    text = _INLINE.sub("", _FENCE.sub("", message))
    return any(ln.rstrip().rstrip("*_)\"'").endswith(("?", "？")) for ln in text.splitlines())


def _words(s: str) -> int:
    return len(str(s).split())


def _lines(f: Path) -> list[dict]:
    if not f.exists():
        return []
    out = []
    for ln in f.read_text(errors="replace").splitlines():
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            continue
    return out


def smoke_steps(tasks_dir: Path, task: str) -> int:
    f = tasks_dir / task / "smoke.md"
    if not f.exists():
        return 0
    return sum(1 for ln in f.read_text().splitlines() if re.match(r"^\d+\.\s", ln))


def _statements(sdir: Path) -> set[str]:
    """Distinct non-comment statements of the tester's scripts, without `def *login*` bodies."""
    seen: set[str] = set()
    sd = sdir / "smoke"
    for f in sorted(sd.glob("*.py")) if sd.is_dir() else []:
        body_indent: int | None = None
        for ln in f.read_text(errors="replace").splitlines():
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            indent = len(ln) - len(ln.lstrip())
            if body_indent is not None:
                if indent > body_indent:
                    continue
                body_indent = None
            m = LOGIN_DEF.match(ln)
            if m:
                body_indent = len(m.group(1))
                continue
            seen.add(s)
    return seen


def smoke_stats(sdir: Path) -> dict:
    """UI actions, pages, logins, data-setup steps, API calls (distinct statements of the tester's
    scripts) and session duration of one smoke dir (rules in the module docstring)."""
    ui = pages = logins = setup = reads = api_logins = 0
    for s in _statements(sdir):
        login_gotos = len(LOGIN_GOTO.findall(s))
        ui += len(UI_CALL.findall(s)) - login_gotos
        pages += len(PAGE_CALL.findall(s)) - login_gotos
        logins += login_gotos + len(LOGIN_HELPER_CALL.findall(s))
        for m in MUTATE_CALL.finditer(s):
            if "login" in m.group(2).lower():
                api_logins += 1
            else:
                setup += 1
        reads += len(GET_CALL.findall(s))
    dur = 0.0
    for r in _lines(sdir / "_smoke_logs" / "smoke.jsonl"):
        if r.get("type") == "result" and isinstance(r.get("duration_ms"), (int, float)):
            dur += r["duration_ms"] / 1000
    return {"ui_actions": ui, "pages": pages, "logins": logins + api_logins, "setup_steps": setup,
            "api_reads": reads, "api_calls": reads + setup + api_logins, "smoke_session_s": dur}  # fmt: skip


def issue_count(text: str) -> int:
    """Issues in a feedback message: its list items if any, else its problem sentences (at least
    ISSUE_MIN_WORDS words and a PROBLEM word); at least 1."""
    text = str(text)
    items = sum(1 for ln in text.splitlines() if LIST_LINE.match(ln))
    if items:
        return items
    sents = [x for x in SENTENCE_END.split(text) if x.strip()]
    n = sum(1 for x in sents if _words(x) >= ISSUE_MIN_WORDS and PROBLEM.search(x))
    return max(1, n)


def birth_time(p: Path) -> float | None:
    """Birth time of a path: os.stat st_birthtime when the platform has it, else statx through
    GNU `stat -c %W` (0 or '-' when the file system does not record it); None if unknown."""
    try:
        bt = getattr(os.stat(p), "st_birthtime", None)
    except OSError:
        return None
    if bt:
        return float(bt)
    try:
        r = subprocess.run(
            ["stat", "-c", "%W", str(p)], check=False, capture_output=True, text=True
        )
        v = int(r.stdout.strip())
    except (OSError, ValueError):
        return None
    return float(v) if v > 0 else None


def _first_event_time(f: Path) -> float | None:
    for r in _lines(f):
        ts = r.get("timestamp")
        if isinstance(ts, str):
            try:
                return datetime.fromisoformat(ts).timestamp()
            except ValueError:
                continue
    return None


def app_wait(sdir: Path) -> tuple[float, str]:
    """Seconds the user waits for the app in one smoke round and the method ("birth", "fallback",
    "none"; 0 s for "none")."""
    stacks = sorted(sdir.glob("stack-*"))
    starts = [t for t in (birth_time(p) for p in [sdir, *stacks]) if t is not None]
    end = birth_time(sdir / "_smoke_logs")
    if starts and end is not None and end >= min(starts):
        return end - min(starts), "birth"
    compose = [p / "compose.log" for p in stacks if (p / "compose.log").exists()]
    start = None
    if compose:
        start = birth_time(compose[0])
        if start is None:
            start = compose[0].stat().st_mtime
    end = _first_event_time(sdir / "_smoke_logs" / "smoke.jsonl")
    if start is not None and end is not None and end >= start:
        return end - start, "fallback"
    return 0.0, "none"


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], check=False, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def _git_or_none(repo: Path, *args: str) -> str | None:
    if not (repo / ".git").exists():
        return None
    r = subprocess.run(["git", "-C", str(repo), *args], check=False, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def baseline_sha(work: Path) -> str | None:
    out = _git_or_none(work, "rev-list", "--max-parents=0", "HEAD")
    return out.split()[0] if out and out.split() else None


def lock_changes(works: list[Path], a: str | None, b: str | None) -> dict:
    """LOCKS keys -> 1 when the diff a..b touched that lockfile (the first repo that has both)."""
    out = dict.fromkeys(LOCKS, 0)
    if not a or not b or a == b:
        return out
    for w in works:
        names = _git_or_none(w, "diff", "--name-only", a, b, "--", *LOCKS.values())
        if names is not None:
            for k, f in LOCKS.items():
                out[k] = int(f in names.split())
            break
    return out


def cold_wait(locks: dict, cached: float) -> float:
    """Cold restart wait of one smoke round (RESTART medians); the cached wait without a bench."""
    if RESTART is None:
        return cached
    return (RESTART["restart_only_s"] + locks["uv_lock_rounds"] * RESTART["uv_sync_s"]
            + locks["npm_lock_rounds"] * RESTART["npm_ci_s"])  # fmt: skip


def _reply_walls(bd: Path) -> list[float]:
    """Agent wall seconds per successful reply of a branch dir (its turn-* dirs, agent/ first, as
    b3_trajectory._reply_transcripts): a failed turn goes with the next reply; quota failures
    (the harness's account switch) are left out."""
    dirs = [p for sub in ("agent", "logs") for p in (bd / sub).glob("turn-*") if p.is_dir()]
    out, pending = [], 0.0
    for t in sorted(dirs, key=lambda p: (p.parent.name != "agent", p.name)):
        try:
            meta = json.loads((t / "meta.json").read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if meta.get("failed") != "quota":
            pending += float(meta.get("wall_s") or 0.0)
        if meta.get("failed") is None:
            out.append(pending)
            pending = 0.0
    return out


def branch_walls(b: "Branch") -> list[float]:
    main = _reply_walls(b.d)
    if b.name == "main":
        return main
    r0 = sum(1 for x in b.lines[: b.prefix] if x.get("role") == "agent")
    return main[:r0] + _reply_walls(b.dir)


def snapshot_shas(work: Path) -> dict[int, str]:
    """reply -> sha of its snapshot commit (the earliest with that subject)."""
    found: dict[int, tuple[str, int]] = {}
    for line in _git(work, "log", "--all", "--reflog", "--format=%H %ct %s").splitlines():
        sha, ct, subject = line.split(" ", 2)
        m = SNAP_RE.match(subject)
        if m and (int(m.group(1)) not in found or int(ct) < found[int(m.group(1))][1]):
            found[int(m.group(1))] = (sha, int(ct))
    return {n: s for n, (s, _) in found.items()}


def doc_words(work: Path, sha: str | None, prev: str | None) -> int:
    """Words of the docs/superpowers/ markdown files added or changed by snapshot `sha`."""
    if not sha:
        return 0
    if prev:
        names = _git(work, "diff", "--name-only", "--diff-filter=AM", prev, sha, "--", DOCS)
    else:
        names = _git(work, "show", "--name-only", "--diff-filter=AM", "--format=", sha, "--", DOCS)
    return sum(_words(_git(work, "show", f"{sha}:{n}")) for n in names.split() if n.endswith(".md"))


@dataclass
class Branch:
    d: Path  # unit dir
    name: str  # "main" | "k10"
    lines: list[dict]
    prefix: int  # lines shared with the main branch (k10), 0 for main

    @property
    def dir(self) -> Path:
        return self.d if self.name == "main" else self.d / "k10"


def branch(d: Path, name: str = "main") -> Branch:
    main = _lines(d / "turns.jsonl")
    if name == "main":
        return Branch(d, name, main, 0)
    k = _lines(d / "k10" / "turns.jsonl")
    n = 0
    while n < min(len(main), len(k)) and main[n] == k[n]:
        n += 1
    return Branch(d, name, k, n)


def events(b: Branch, tasks_dir: Path) -> list[dict]:
    """Effort increments per turn line of a branch (the same keys as FIELDS)."""
    task = b.d.parts[-3]
    steps = smoke_steps(tasks_dir, task)
    main_shas = snapshot_shas(b.d / "work")
    shas = main_shas if b.name == "main" else {**main_shas, **snapshot_shas(b.dir / "work")}
    works = [b.dir / "work", b.d / "work"] if b.name != "main" else [b.d / "work"]
    last_sha = baseline_sha(b.d / "work")  # the tree the developer last started
    walls = branch_walls(b)
    out, reply, smokes, issues_before = [], 0, 0, 0
    wait_kind = "brief"  # what the user sent before the reply the user now waits for
    prefix_smokes = sum(1 for x in b.lines[: b.prefix] if x.get("role") == "smoke")
    for i, x in enumerate(b.lines):
        e = dict.fromkeys(FIELDS, 0)
        e["reply"] = None
        role = x.get("role")
        if role == "agent":
            reply += 1
            e["reply"] = reply
            wall = walls[reply - 1] if reply <= len(walls) else 0.0
            key = {"brief": "agent_wait_brief_s", "human": "agent_wait_s"}.get(wait_kind)
            e[key or "agent_wait_other_s"] = wall
            w = _words(x.get("text", ""))
            e["read_msg_words"] = w
            e["read_short_msg_words" if w < SHORT_MSG_WORDS else "read_long_msg_words"] = w
            if has_question(str(x.get("text", ""))):
                e["read_question_words"] = w
            nxt = next((y for y in b.lines[i + 1 :] if y.get("role") == "user"), None)
            if nxt is not None and nxt.get("kind") == "answer":
                work = b.d / "work" if i < b.prefix else b.dir / "work"
                e["read_doc_words"] = doc_words(work, shas.get(reply), shas.get(reply - 1))
        elif role == "smoke":
            smokes += 1
            # a fork's smoke dirs continue the main branch's numbering in k10/
            sdir = (b.d if smokes <= prefix_smokes else b.dir) / f"smoke-{smokes}"
            wait, method = app_wait(sdir)
            have = [n for n in shas if n <= reply]
            sha = shas[max(have)] if have else last_sha
            locks = lock_changes(works, last_sha, sha)
            last_sha = sha
            e |= {"smoke_rounds": 1, "smoke_steps": steps, **smoke_stats(sdir),
                  "app_wait_s": wait, f"app_wait_{method}": 1, **locks,
                  "app_wait_cold_s": cold_wait(locks, wait),
                  "retests": issues_before}  # fmt: skip
        elif role == "user":
            kind = x.get("kind")
            if kind != "continue":  # a nudge keeps the wait it continues
                human = kind in ("feedback", "answer") or (
                    kind != "brief" and bool(x.get("counts_turn"))
                )
                wait_kind = "brief" if kind == "brief" else "human" if human else "other"
            if x.get("counts_turn"):
                e["typed_words"] = _words(x.get("text", ""))
            if x.get("kind") == "continue":  # the harness's free "Tiếp tục đi.": no effort
                e["continue_nudges"] = 1
            if x.get("kind") == "feedback":
                e["feedback_rounds"] = 1
                e["issues"] = issue_count(x.get("text", ""))
                issues_before += e["issues"]
        e["reading_words"] = e["read_msg_words"] + e["read_doc_words"]
        e["context_switches"] = e["smoke_rounds"] + e["logins"] + e["feedback_rounds"]
        out.append(e)
    return out


def reading_minutes(tot: dict, c: dict, variant: str = "default") -> float:
    if variant == "skim_all":
        return tot["reading_words"] / c["skim_wpm"]
    if variant == "careful_all":
        return tot["reading_words"] / c["careful_wpm"]
    skim = tot["read_doc_words"] + tot["read_long_msg_words"]
    return skim / c["skim_wpm"] + tot["read_short_msg_words"] / c["careful_wpm"]


def parts(tot: dict, c: dict, reading: str = "default", scenario: str = "standard") -> dict:
    """Minutes of each component for one constant set and reading variant; app_wait is the cold
    restart wait. scenario "owner" (CONSTANTS_OWNER) adds thinking per smoke step and re-tests."""
    p = {
        "typing": tot["typed_words"] / c["type_wpm"],
        "reading": reading_minutes(tot, c, reading),
        "app_wait": tot["app_wait_cold_s"] / 60,
        "testing": (
            (tot["ui_actions"] + tot["api_reads"]) * c["action_s"] + tot["pages"] * c["page_s"]
            + tot["logins"] * c["login_s"] + tot["setup_steps"] * c["setup_s"]
        ) / 60,
        "issues": tot["issues"] * c["issue_s"] / 60,
    }  # fmt: skip
    if scenario == "owner":
        p["thinking"] = tot["smoke_steps"] * c["think_step_s"] / 60
        p["retests"] = tot["retests"] * (c["action_s"] + c["page_s"]) / 60
    return p


def minutes(tot: dict, c: dict, reading: str = "default", scenario: str = "standard") -> float:
    return sum(parts(tot, c, reading, scenario).values())


def total(evs: list[dict], upto_reply: int | None = None) -> dict:
    """Sum of the events up to and including agent reply `upto_reply` (None: the whole branch),
    with the estimated minutes (low/high), each component's minutes (<part>_min_<bound>) and the
    reading variants (reading_min_<variant>_<bound>; reading_min_<bound> is the default)."""
    tot = dict.fromkeys(FIELDS, 0)
    for e in evs:
        for k in FIELDS:
            tot[k] += e[k]
        if upto_reply is not None and e["reply"] == upto_reply:
            break
    cached = tot["app_wait_s"] / 60
    for name, c in CONSTANTS.items():
        p = parts(tot, c)
        tot[f"minutes_{name}"] = sum(p.values())
        for k, v in p.items():
            tot[f"{k}_min_{name}"] = v
        tot[f"active_min_{name}"] = tot[f"minutes_{name}"] - p["app_wait"]
        tot[f"app_wait_cached_min_{name}"] = cached
        tot[f"minutes_cached_{name}"] = tot[f"active_min_{name}"] + cached
        for variant in READING:
            tot[f"reading_min_{variant}_{name}"] = reading_minutes(tot, c, variant)
            tot[f"minutes_{variant}_{name}"] = minutes(tot, c, variant)
    for name, c in CONSTANTS_OWNER.items():
        p = parts(tot, c, scenario="owner")
        for k, v in p.items():
            tot[f"owner_{k}_min_{name}"] = v
        tot[f"minutes_owner_{name}"] = sum(p.values())
        tot[f"active_owner_min_{name}"] = tot[f"minutes_owner_{name}"] - p["app_wait"]
    tot["agent_wait_min"] = tot["agent_wait_s"] / 60
    tot["agent_wait_all_min"] = (
        tot["agent_wait_s"] + tot["agent_wait_brief_s"] + tot["agent_wait_other_s"]
    ) / 60
    return tot


def wait_walls(bd: Path) -> list[float]:
    """Agent wall seconds per successful reply of a branch dir for the free-time timeline: a
    timed-out turn goes with the next reply; failed turns (quota or other) are left out."""
    dirs = [p for sub in ("agent", "logs") for p in (bd / sub).glob("turn-*") if p.is_dir()]
    out, pending = [], 0.0
    for t in sorted(dirs, key=lambda p: (p.parent.name != "agent", p.name)):
        try:
            meta = json.loads((t / "meta.json").read_text())
        except (OSError, json.JSONDecodeError):
            continue
        failed = meta.get("failed")
        if failed is None or failed == "timeout" or meta.get("timed_out"):
            pending += float(meta.get("wall_s") or 0.0)
        if failed is None:
            out.append(pending)
            pending = 0.0
    return out


def _active(tot: dict, c: dict) -> float:
    p = parts(tot, c)
    return sum(p.values()) - p["app_wait"]


def is_person(x: dict) -> bool:
    return x.get("role") == "user" and (x.get("kind") in PERSON_KINDS or bool(x.get("counts_turn")))


def free_time(b: Branch, evs: list[dict]) -> dict:
    """Free time and engagement of one branch (rules in the module docstring)."""
    main = wait_walls(b.d)
    if b.name == "main":
        walls = main
    else:
        r0 = sum(1 for x in b.lines[: b.prefix] if x.get("role") == "agent")
        walls = main[:r0] + wait_walls(b.dir)
    # per line: wall minutes of an agent reply, and the active minutes it adds (per bound)
    wall_of, reply = [], 0
    for x in b.lines:
        w = 0.0
        if x.get("role") == "agent":
            reply += 1
            w = walls[reply - 1] / 60 if reply <= len(walls) else 0.0
        wall_of.append(w)
    cum, prev, inc = dict.fromkeys(FIELDS, 0), dict.fromkeys(CONSTANTS, 0.0), []
    for e in evs:
        for k in FIELDS:
            cum[k] += e[k]
        now = {n: _active(cum, c) for n, c in CONSTANTS.items()}
        inc.append({n: now[n] - prev[n] for n in CONSTANTS})
        prev = now
    waits: list[tuple[int, float, bool]] = []  # (line of the message, minutes, automatic)
    for i, x in enumerate(b.lines):
        if x.get("role") != "user" or x.get("sent") is False:
            continue
        nxt = next((j for j in range(i + 1, len(b.lines))
                    if b.lines[j].get("role") in ("agent", "user")), None)  # fmt: skip
        if nxt is not None and b.lines[nxt].get("role") == "agent":
            waits.append((i, wall_of[nxt], not is_person(x)))
    person = [i for i, x in enumerate(b.lines) if is_person(x)]
    mins = [w for _, w, _ in waits]
    out: dict = {
        "waits_n": len(waits),
        "waits_auto_n": sum(1 for *_, auto in waits if auto),
        "person_actions": len(person),
        "wait_longest_min": max(mins, default=0.0),
    }
    for t in FREE_THRESHOLDS_MIN:
        out[f"free_min_ge{t}"] = sum(w for w in mins if w >= t)
        out[f"waits_short_lt{t}"] = sum(1 for w in mins if w < t)
    last = person[-1] if person else -1
    for n in CONSTANTS:
        t, times = 0.0, {}
        for i, x in enumerate(b.lines):
            t += wall_of[i] + (inc[i][n] if i < len(inc) else 0.0)
            times[i] = t
        end = t
        span = times[last] if person else 0.0
        out[f"span_min_{n}"] = span
        out[f"wall_span_min_{n}"] = end
        for thr in FREE_THRESHOLDS_MIN:
            long_ = sum(w for i, w, _ in waits if i < last and w >= thr)
            out[f"engaged_min_t{thr}_{n}"] = span - long_
        first = sum(1 for i in person if times[i] < end / 2)
        out[f"attention_first_half_{n}"] = first / len(person) if person else float("nan")
    return out


FREE_FIELDS = (
    "waits_n", "waits_auto_n", "person_actions", "wait_longest_min",
    *(f"{k}{t}" for t in FREE_THRESHOLDS_MIN for k in ("free_min_ge", "waits_short_lt")),
    *(f"{k}_{n}" for k in ("span_min", "wall_span_min",
                            *(f"engaged_min_t{t}" for t in FREE_THRESHOLDS_MIN),
                            "attention_first_half") for n in ("low", "high")),
)  # fmt: skip


def unit_effort(out_root: Path, tasks_dir: Path) -> list[dict]:
    """One row per (unit, branch): whole-branch effort (ước lượng)."""
    rows = []
    for res in sorted(out_root.glob("runs/*/*/*/r*/result.json")):
        d = res.parent
        names = ["main", "k10"] if (d / "k10" / "turns.jsonl").exists() else ["main"]
        for name in names:
            b = branch(d, name)
            evs = events(b, tasks_dir)
            rows.append(
                {
                    "cohort": d.parts[-4],
                    "task": d.parts[-3],
                    "arm": d.parts[-2],
                    "rep": int(d.name[1:]) if d.name[1:].isdigit() else d.name,
                    "branch": name,
                    **total(evs),
                    **free_time(b, evs),
                }
            )
    return rows


def sensitivity(
    rows: list[dict], a: str = "vibe", ref: str = "spec", scenario: str = "standard"
) -> list[dict]:
    """Per cohort: the mean over (task, rep) pairs present in both arms (main branch) of the
    `a` - `ref` total minutes (active + cold app wait), under every combination of a low or high
    value for each constant whose bounds differ (CONST_KEYS; for scenario "owner" the keys of
    CONSTANTS_OWNER, reading fixed to the default variant) and each reading variant. sign_holds: the same sign in every combination;
    range_<variant>: min and max per reading variant; sign_holds_uniform: the same sign when every
    constant is at the same bound (all low or all high), over the three reading variants."""
    by: dict[tuple, dict] = {}
    for r in rows:
        if r.get("branch", "main") == "main" and r["arm"] in (a, ref):
            by.setdefault((r["cohort"], r["task"], r["rep"]), {})[r["arm"]] = r
    cohorts: dict[str, list[tuple[dict, dict]]] = {}
    for (cohort, _, _), arms in sorted(by.items()):
        if a in arms and ref in arms:
            cohorts.setdefault(cohort, []).append((arms[a], arms[ref]))
    consts = CONSTANTS_OWNER if scenario == "owner" else CONSTANTS
    readings = ("default",) if scenario == "owner" else READING
    keys = [k for k in consts["low"] if consts["low"][k] != consts["high"][k]]
    out = []
    for cohort, pairs in cohorts.items():

        def diff(c: dict, reading: str, pairs=pairs) -> float:
            return sum(
                minutes(x, c, reading, scenario) - minutes(y, c, reading, scenario)
                for x, y in pairs
            ) / len(pairs)

        diffs, ranges = [], {}
        for reading in readings:
            ds = []
            for pick in itertools.product(("low", "high"), repeat=len(keys)):
                c = dict(consts["low"]) | {k: consts[b][k] for k, b in zip(keys, pick, strict=True)}
                ds.append(diff(c, reading))
            ranges[f"range_{reading}"] = [min(ds), max(ds)]
            diffs += ds
        # every constant at the same bound (a uniformly fast or slow person), each variant
        uniform = [diff(consts[b], v) for b in ("low", "high") for v in readings]
        lo, hi = min(diffs), max(diffs)
        out.append({
            "scenario": scenario, "cohort": cohort, "a": a, "ref": ref, "n_pairs": len(pairs),
            "n_combinations": len(diffs),
            "diff_low": diff(consts["low"], "default"),
            "diff_high": diff(consts["high"], "default"),
            "diff_min": lo, "diff_max": hi, **ranges,
            "sign_holds": lo > 0 or hi < 0,
            "sign": "+" if lo > 0 else "-" if hi < 0 else "mixed",
            "sign_holds_uniform": min(uniform) > 0 or max(uniform) < 0,
        })  # fmt: skip
    return out
