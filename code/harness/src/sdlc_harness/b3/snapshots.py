"""EXPLORATORY, not preregistered (owner 2026-11-28, design section 13): grade a unit's code at each
feedback round, to see how many rounds vibe needs and what each costs.

The harness commits the work tree after every agent reply ("b3 snapshot: agent reply N",
protocol.snapshot). A grading point is a reply after which the code (backend/, frontend/,
pharma-lab/, with the run's git worktree branches as they stood at that commit) differs from the
previous point and that is followed by a user `feedback` line or ends the branch; the first reply
that changed code is always a point (the "one-shot" tree). The k10 branch (fork at K=5) adds the
points after the fork; the replies before it are the main branch's.

Each point is exported to <unit>/snapshots/reply-<N>/work (k10: k10-reply-<N>) as a clone that
shares the run's objects (the run's repo is only read), the worktree branches of that moment are
merged in as wiring._delivered does at the end (uncommitted worktree changes were never
snapshotted and are recorded as such), deps are installed, and the tree is graded with
wiring.grade_snapshot (the K=5 pipeline). The judges write under a path that does not name the
arm (`g_root`, default <out_root>/../snapshot-grading/<name>). The branch's last point whose
code is the tree graded in result.json takes that grade. A point whose grade.json exists for the
same sha and worktree tips is skipped; deps are deleted after grading.

Effort up to a point (meta): human turns, words typed (as sdlc_analysis.b3._turn_stats), feedback
rounds, agent replies, and the agent's tokens and CLI cost from the turn transcripts up to that
reply (a failed turn counts with the next reply it led to). The analysis
(sdlc_analysis.b3_trajectory) prices the listed transcripts again with b3_usage.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from sdlc_harness.b3.delivered import CODE_DIRS, ID
from sdlc_harness.b3.protocol import K10_DIR

SNAP_DIR = "snapshots"
SNAP_RE = re.compile(r"^b3 snapshot: agent reply (\d+)$")
DEPS = (".venv", "backend/.venv", "frontend/node_modules")
COST_PER_TREE_USD = 3.5  # judge cost of one graded tree (usage data, main run 2026-11-28)


@dataclass
class Point:
    branch: str  # "main" | "k10"
    reply: int
    sha: str
    tips: list[list[str]] = field(default_factory=list)  # [[worktree branch, sha]] to merge
    notes: list[str] = field(default_factory=list)
    first_code: bool = False
    next_kind: str | None = None  # user line after the reply; None: nothing (branch end)
    final: bool = False  # last reply of the branch
    reuse_tag: str | None = None  # "k5" | "k10": the code is the tree graded in result.json
    state: str = ""  # code state key
    effort: dict = field(default_factory=dict)


# --- git ----------------------------------------------------------------------------------------


def _git(repo: Path, *args: str, env: dict | None = None, check: bool = True) -> str:
    opts: list[str] = []
    rest = list(args)
    while rest[:1] == ["-c"]:
        opts += rest[:2]
        rest = rest[2:]
    r = subprocess.run(
        ["git", *opts, "-C", str(repo), *rest],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if check and r.returncode != 0:
        raise subprocess.CalledProcessError(r.returncode, r.args, r.stdout, r.stderr)
    return r.stdout.strip()


class _Scratch:
    """Git env with a throwaway object store and index over the repo's objects: merges and
    tree ids are computed without writing into the run's repo."""

    def __init__(self, repo: Path):
        self.repo = repo
        self._tmp = tempfile.TemporaryDirectory(prefix="b3-snap-")
        objects = _git(repo, "rev-parse", "--path-format=absolute", "--git-path", "objects")
        (Path(self._tmp.name) / "objects").mkdir()
        self.env = {
            **os.environ,
            "GIT_INDEX_FILE": str(Path(self._tmp.name) / "index"),
            "GIT_OBJECT_DIRECTORY": str(Path(self._tmp.name) / "objects"),
            "GIT_ALTERNATE_OBJECT_DIRECTORIES": objects,
        }

    def git(self, *args: str, check: bool = True) -> str:
        return _git(self.repo, *args, env=self.env, check=check)

    def close(self) -> None:
        self._tmp.cleanup()


def _code_key(s: _Scratch, rev: str) -> str:
    return "|".join(
        s.git("rev-parse", "--verify", "-q", f"{rev}:{c}", check=False) or "-" for c in CODE_DIRS
    )


def _merged(s: _Scratch, sha: str, tips: list[list[str]]) -> tuple[str, list[str]]:
    """(commit with every tip merged into sha, branches whose merge conflicted)."""
    cur, conflicts = sha, []
    for name, tip in tips:
        r = subprocess.run(
            ["git", "-C", str(s.repo), "merge-tree", "--write-tree", cur, tip],
            check=False,
            capture_output=True,
            text=True,
            env=s.env,
        )
        if r.returncode != 0:
            conflicts.append(name)
            continue
        tree = r.stdout.split()[0]
        cur = s.git(*ID, "commit-tree", tree, "-p", cur, "-p", tip, "-m", f"b3: merge {name}")
    return cur, conflicts


def snapshot_commits(work: Path) -> dict[int, tuple[str, int]]:
    """reply -> (sha, committer time) of its snapshot commit; a commit copied by a rebase keeps
    the subject, so the earliest one is the snapshot."""
    try:
        out = _git(work, "log", "--all", "--reflog", "--format=%H %ct %s")
    except subprocess.CalledProcessError:
        return {}
    found: dict[int, tuple[str, int]] = {}
    for line in out.splitlines():
        sha, ct, subject = line.split(" ", 2)
        m = SNAP_RE.match(subject)
        if m:
            n = int(m.group(1))
            if n not in found or int(ct) < found[n][1]:
                found[n] = (sha, int(ct))
    return found


def _worktree_branches(work: Path) -> list[str]:
    """Branches of the run's git worktrees, and the ones the final grading merged."""
    names: list[str] = []
    try:
        out = _git(work, "worktree", "list", "--porcelain")
    except subprocess.CalledProcessError:
        return names
    root = work.resolve()
    path = None
    for line in out.splitlines():
        if line.startswith("worktree "):
            path = Path(line.split(" ", 1)[1])
        elif line.startswith("branch ") and path is not None and path.resolve() != root:
            names.append(line.split(" ", 1)[1].removeprefix("refs/heads/"))
    note = work.parent / f"merged-worktrees-{work.parent.name}.json"
    if note.exists():
        names += [b for b in json.loads(note.read_text()) if b not in names]
    return names


def _tip_at(work: Path, branch: str, t: int) -> str | None:
    """The branch's commit at time t: its reflog entry at or before t (else the newest commit
    dated at or before t); None if it did not exist yet."""
    out = _git(
        work, "log", "-g", "--date=unix", "--format=%H %gd", f"refs/heads/{branch}", check=False
    )
    for line in out.splitlines():  # newest first
        m = re.match(r"(\w+) .*@\{(\d+)\}$", line)
        if m and int(m.group(2)) <= t:
            return m.group(1)
    if out:
        return None  # a reflog that starts after t: the branch did not exist yet
    return _git(work, "rev-list", "-1", f"--before={t}", branch, check=False) or None


def _graded_key(work: Path) -> str | None:
    """Code state of the tree graded in result.json: the work tree as it is now (committed,
    staged, unstaged, untracked; ignored excluded)."""
    s = _Scratch(work)
    try:
        s.git("add", "-A")
        tree = s.git("write-tree")
        return _code_key(s, tree)
    except subprocess.CalledProcessError:
        return None
    finally:
        s.close()


# --- turns and effort ---------------------------------------------------------------------------


def _lines(f: Path) -> list[dict]:
    if not f.exists():
        return []
    out = []
    for ln in f.read_text().splitlines():
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            continue
    return out


def branches(d: Path) -> list[str]:
    return ["main", K10_DIR] if (d / K10_DIR / "turns.jsonl").exists() else ["main"]


def _branch_dir(d: Path, branch: str) -> Path:
    return d if branch == "main" else d / K10_DIR


def _turn_dirs(bd: Path) -> list[Path]:
    """Turn dirs of a branch in order (a fork's turns are in agent/ or, later, logs/)."""
    dirs = [p for sub in ("agent", "logs") for p in (bd / sub).glob("turn-*") if p.is_dir()]
    return sorted(dirs, key=lambda p: (p.parent.name != "agent", p.name))


def _reply_transcripts(bd: Path) -> list[list[Path]]:
    """Transcripts of each successful reply of a branch dir, in order; failed or killed turns go
    with the next reply."""
    out, pending = [], []
    for t in _turn_dirs(bd):
        pending.append(t / "transcript.jsonl")
        meta = t / "meta.json"
        ok = False
        if meta.exists():
            try:
                ok = json.loads(meta.read_text()).get("failed") is None
            except json.JSONDecodeError:
                ok = False
        if ok:
            out.append(pending)
            pending = []
    return out


def transcript_usage(path: Path) -> tuple[int, float]:
    """(tokens, CLI cost) of one turn transcript: per claude process the last cumulative result
    line (modelUsage: input + cache read + cache write + output; total_cost_usd)."""
    if not path.exists():
        return 0, 0.0
    sessions: list[dict] = []
    for ln in path.read_text(errors="replace").splitlines():
        if '"type":"result"' not in ln.replace(" ", ""):
            continue
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if r.get("type") != "result":
            continue
        prev = sessions[-1] if sessions else None
        cost = float(r.get("total_cost_usd") or 0.0)
        if prev and prev.get("session_id") == r.get("session_id") and cost >= prev["_cost"]:
            sessions[-1] = r | {"_cost": cost}
        else:
            sessions.append(r | {"_cost": cost})
    tokens = 0
    for r in sessions:
        for u in (r.get("modelUsage") or {}).values():
            if isinstance(u, dict):
                tokens += sum(int(u.get(k) or 0) for k in (
                    "inputTokens", "outputTokens", "cacheReadInputTokens",
                    "cacheCreationInputTokens"))  # fmt: skip
    return tokens, sum(r["_cost"] for r in sessions)


def _prefix_len(a: list[dict], b: list[dict]) -> int:
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return n


def _branch_turns(d: Path, branch: str) -> tuple[list[dict], int, list[list[Path]]]:
    """(turn lines, replies before the fork (0 for main), transcripts per reply)."""
    main = _lines(d / "turns.jsonl")
    main_tr = _reply_transcripts(d)
    if branch == "main":
        return main, 0, main_tr
    k = _lines(d / K10_DIR / "turns.jsonl")
    n = _prefix_len(main, k)
    r0 = sum(1 for x in k[:n] if x.get("role") == "agent")
    return k, r0, main_tr[:r0] + _reply_transcripts(d / K10_DIR)


def _effort(lines: list[dict], upto: int, transcripts: list[list[Path]], reply: int, d: Path):
    """Effort over turn lines [0, upto] (upto: the agent line of `reply`)."""
    human = [x for x in lines[: upto + 1] if x.get("role") == "user" and x.get("counts_turn")]
    paths = [p for group in transcripts[:reply] for p in group]
    tokens, cost = 0, 0.0
    for p in paths:
        t, c = transcript_usage(p)
        tokens, cost = tokens + t, cost + c
    return {
        "human_turns": len(human),
        "words_typed": sum(len(str(x.get("text", "")).split()) for x in human),
        "feedback_rounds": sum(1 for x in human if x.get("kind") == "feedback"),
        "agent_replies": reply,
        "agent_tokens": tokens,
        "agent_cost_usd": cost,
        "transcripts": [str(p.relative_to(d)) for p in paths],
        "transcripts_complete": len(transcripts) >= reply,
    }


# --- points -------------------------------------------------------------------------------------


def points(d: Path, branch: str = "main") -> list[Point]:
    """Grading points of one branch of the unit dir `d` (module docstring)."""
    bd = _branch_dir(d, branch)
    work = bd / "work"
    lines, r0, transcripts = _branch_turns(d, branch)
    commits = snapshot_commits(work)
    agent_at = [i for i, x in enumerate(lines) if x.get("role") == "agent"]
    if not agent_at or not commits:
        return []
    wt = _worktree_branches(work)
    s = _Scratch(work)
    try:
        baseline = s.git("rev-list", "--max-parents=0", "HEAD").split()[-1]
        prev_key = _code_key(s, baseline)
        out: list[Point] = []
        first_done = False
        n_replies = len(agent_at)
        for reply, li in enumerate(agent_at, 1):
            if reply not in commits:
                continue
            sha, ct = commits[reply]
            tips, notes = [], []
            for b in wt:
                tip = _tip_at(work, b, ct)
                if tip is None:
                    continue
                notes.append(f"worktree {b}: uncommitted changes at the snapshot are not recorded")
                ancestor = subprocess.run(
                    ["git", "-C", str(work), "merge-base", "--is-ancestor", tip, sha],
                    check=False,
                    env=s.env,
                    capture_output=True,
                )
                if ancestor.returncode == 0:
                    continue  # already in the snapshot
                tips.append([b, tip])
            merged, conflicts = _merged(s, sha, tips)
            notes += [f"worktree {b}: merge conflicts, left out" for b in conflicts]
            key = _code_key(s, merged)
            nxt = next((x.get("kind") for x in lines[li + 1 :] if x.get("role") == "user"), None)
            end = reply == n_replies
            changed = key != prev_key
            pick = changed and (not first_done or nxt == "feedback" or end)
            is_first = changed and not first_done
            if changed:
                first_done = True
            if not pick:
                continue
            prev_key = key
            if reply <= r0:
                continue  # a main-branch point
            out.append(
                Point(
                    branch=branch,
                    reply=reply,
                    sha=sha,
                    tips=[t for t in tips if t[0] not in conflicts],
                    notes=notes,
                    first_code=is_first,
                    next_kind=nxt,
                    final=end,
                    state=key,
                    effort=_effort(lines, li, transcripts, reply, d),
                )
            )
    finally:
        s.close()
    # the last point (the end, or the last code change when later replies left the code alone)
    if out:
        tag = "k5" if branch == "main" else "k10"
        res = _result(d)
        g = ((res or {}).get("grade") or {}).get(tag)
        if isinstance(g, dict) and "graded_tree" not in g and _graded_key(work) == out[-1].state:
            out[-1].reuse_tag = tag
    return out


def _result(d: Path) -> dict | None:
    f = d / "result.json"
    try:
        return json.loads(f.read_text()) if f.exists() else None
    except json.JSONDecodeError:
        return None


def point_dir(d: Path, p: Point) -> Path:
    name = f"reply-{p.reply}" if p.branch == "main" else f"{p.branch}-reply-{p.reply}"
    return d / SNAP_DIR / name


def plan(out_root: Path, arms: tuple[str, ...] = ("vibe",)) -> list[tuple[Path, list[Point]]]:
    """(unit dir, its points over every branch) for each finished unit (result.json) of `arms`."""
    out = []
    for res in sorted(out_root.glob("runs/*/*/*/r*/result.json")):
        d = res.parent
        if d.parts[-2] not in arms:
            continue
        out.append((d, [p for b in branches(d) for p in points(d, b)]))
    return out


# --- export and grading -------------------------------------------------------------------------


def export(d: Path, p: Point, dest: Path) -> Path:
    """A checkout of the point's tree at `dest`, the worktree tips merged in (a clone sharing the
    run's objects: nothing is written into the run's repo)."""
    src = _branch_dir(d, p.branch) / "work"
    shutil.rmtree(dest, ignore_errors=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    _git(dest.parent, "clone", "-q", "--shared", "--no-checkout", str(src), str(dest))
    _git(dest, "checkout", "-q", "--detach", p.sha)
    for name, tip in p.tips:
        try:
            _git(dest, *ID, "merge", "-q", "--no-ff", "--no-edit", "-m", f"b3: merge {name}", tip)
        except subprocess.CalledProcessError:
            _git(dest, "merge", "--abort", check=False)
            p.notes.append(f"worktree {name}: merge conflicts in the export, left out")
    return dest


def _drop_deps(tree: Path) -> None:
    for rel in DEPS:
        target = tree / rel
        if target.is_symlink():
            target.unlink()
        else:
            shutil.rmtree(target, ignore_errors=True)


def _meta(p: Point) -> dict:
    m = asdict(p)
    m.pop("state", None)
    return m


GradeFn = Callable[..., dict]


def grade_point(
    d: Path,
    p: Point,
    *,
    grade: GradeFn,
    prepare: Callable[[Path], None],
    g_root: Path,
) -> dict:
    """Grade one point into point_dir(d, p)/grade.json (idempotent). grade(unit, work, tag,
    g_out) -> grade dict; prepare(tree) installs its dependencies."""
    out = point_dir(d, p)
    f = out / "grade.json"
    if f.exists():
        try:
            old = json.loads(f.read_text())
            if old.get("sha") == p.sha and old.get("tips") == p.tips:
                return {"status": "done", "dir": str(out)}
        except json.JSONDecodeError:
            pass
    out.mkdir(parents=True, exist_ok=True)
    res = _result(d) or {}
    if p.reuse_tag is not None:
        g, source = res["grade"][p.reuse_tag], f"result.json:{p.reuse_tag}"
        status = "reused"
    else:
        tag = f"snap-r{p.reply}" if p.branch == "main" else f"snap-{p.branch}-r{p.reply}"
        work = export(d, p, out / "work")
        try:
            prepare(work)
            # the judges see g_out: it must not name the arm
            g_out = g_root / _neutral(d, p)
            g = grade(res.get("unit"), work, tag, g_out)
        finally:
            _drop_deps(work)
        source, status = "graded", "graded"
    doc = {
        "label": "exploratory (not preregistered)",
        "sha": p.sha,
        "tips": p.tips,
        "source": source,
        "grade": g,
        "meta": _meta(p),
    }
    (out / "meta.json").write_text(json.dumps(_meta(p), ensure_ascii=False, indent=2))
    tmp = out / "grade.json.tmp"
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2, default=str))
    tmp.replace(f)
    return {"status": status, "dir": str(out)}


def _neutral(d: Path, p: Point) -> str:
    """A judge output dir name that does not name the arm (hash of the unit and point)."""
    key = f"{d.resolve()}|{p.branch}|{p.reply}".encode()
    return hashlib.sha256(key).hexdigest()[:16]


def real_grader(out_root: Path) -> tuple[GradeFn, Callable[[Path], None]]:
    """The real K=5 grading pipeline (wiring.grade_snapshot) and host dependency install."""
    from sdlc_harness.b3 import quality, regression, wiring
    from sdlc_harness.b3.cli import DEFAULT_TASKS, DEFAULT_VIPHARMIND, load_cohorts
    from sdlc_harness.b3.protocol import B3Unit

    cfg = wiring.Config(
        vipharmind=DEFAULT_VIPHARMIND,
        tasks_dir=DEFAULT_TASKS,
        out_root=out_root,
        cohorts=load_cohorts(),
    )

    def prepare(tree: Path) -> None:
        regression.prepare_deps(tree, npm_cache=regression.NPM_CACHE)
        quality.assert_deps(tree)

    def grade(unit: dict, work: Path, tag: str, g_out: Path) -> dict:
        u = B3Unit(**unit)
        d = work.parents[2]  # <unit>/snapshots/<point>/work; k10 shares the unit's base
        return wiring.grade_snapshot(cfg, u, work, d / "base", tag, g_out)

    return grade, prepare


def default_g_root(out_root: Path) -> Path:
    return out_root.parent / "snapshot-grading" / out_root.name
