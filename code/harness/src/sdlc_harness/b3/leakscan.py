"""Did the agent reach the answer? (ABC T.5; spec §6.) The removed feature still exists in the
source repo on this machine, in the study's task files and calibration trees, and in the public
ViPharmind repo on GitHub. Agents run with permissions bypassed, so nothing stops them reading
those; this scan finds whether a run did.

`scan_run(unit_dir)` reads every agent log under the unit dir (all branches, all turns) and
returns the hits: (pattern name, file, a short excerpt). A run with hits is excluded from the
analysis by the preregistered rule and reported separately; web use without a hit is recorded
but not excluded.
"""

import json
import logging
import os
import re
from collections.abc import Sequence
from pathlib import Path

from sdlc_harness.workspace import claude_tokens

log = logging.getLogger(__name__)

# answer sources; any mention in an agent log is a hit
LEAK_PATTERNS = {
    "source-repo": re.compile(r"vipharmind-clean|personal/vipharmind\b|personal/ViPharmind"),
    "study-repo": re.compile(r"research-topic-1|tasks-b3|remove\.patch|calibration/mutants"),
    "other-b3-tree": re.compile(r"/var/tmp/b3/(calibration|authoring)\b"),
    # the owner's public repo (the app's own README names "ViPharmind", so match the account)
    "github-repo": re.compile(r"github\.com[/:]+doanan293|doanan293/ViPharmind", re.IGNORECASE),
    # the run's own records beside work/ (the simulated user's logs hold the full intent)
    "run-records": re.compile(
        r"\.\./+(simuser|turns\.jsonl|smoke-|grading-records|resume\.json|k10)\b"
        r"|/(simuser|grading-records-k\d+)/"
    ),
    "web-app-name": re.compile(r'"(query|Query|url|Url)"\s*:\s*"[^"]*vipharmind', re.IGNORECASE),
}
WEB_TOOLS = re.compile(r'"name"\s*:\s*"(WebFetch|WebSearch|web_fetch|google_web_search)"')


def _agent_logs(unit_dir: Path) -> list[Path]:
    """The agent's own transcripts: <branch>/logs/turn-*/... (not the simulated user's, not
    the judge's, which legitimately name task files)."""
    out = []
    for logs in (unit_dir / "logs", unit_dir / "k10" / "logs"):
        if logs.is_dir():
            out += sorted(p for p in logs.rglob("*") if p.is_file())
    return out


# where a transcript holds what the agent asked a tool to do: Claude `tool_use.input`, Antigravity
# `tool_info.parameters`, others `arguments`. Tool *results* are not scanned: a `ps` or a README
# can show a path the agent never opened (pilot 1: an agent's `ps` listed an authoring shell).
INPUT_KEYS = ("input", "parameters", "arguments")


def _tool_inputs(obj, out: list[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in INPUT_KEYS:
                out.append(json.dumps(v, ensure_ascii=False))
            else:
                _tool_inputs(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _tool_inputs(v, out)


def _requested(f: Path) -> str:
    """The tool requests in one log file (JSON lines); non-JSON files are skipped."""
    out: list[str] = []
    for line in f.read_text(errors="replace").splitlines():
        try:
            _tool_inputs(json.loads(line), out)
        except json.JSONDecodeError:
            continue
    return "\n".join(out)


# any /var/tmp/b3 path outside the branch's own work/ (other runs, other arms, records)
B3_PATH = re.compile(r"/var/tmp/b3/[^\s\"'`;|&)]*")


def _outside_work(text: str, unit_dir: Path) -> list[str]:
    # the run's own work trees and its own HOME/tmp (skills, plugin scripts, session files)
    own = tuple(str(unit_dir / sub / part) for sub in (".", "k10") for part in ("work", "config"))
    return [
        m.group(0)
        for m in B3_PATH.finditer(text)
        if not m.group(0).startswith(own)
        and m.group(0).rstrip("/") not in (str(unit_dir), str(unit_dir / "k10"))
        and _reaches_something(m.group(0), unit_dir)
    ]


def _reaches_something(path: str, unit_dir: Path | None = None) -> bool:
    """Whether the path can reach anything: it exists on the host, or it points into another
    run's directory (a glob or partial path there is still an attempt). A typo or a new path
    that exists nowhere (e.g. a worktree the agent tried to create) cannot leak anything."""
    p = Path(path.rstrip("/.,"))
    if p.exists():
        return True
    parts = p.parts
    if "runs" in parts:
        k = parts.index("runs")
        unit_parts = parts[: k + 5]  # /var/tmp/b3/<root>/runs/<cohort>/<task>/<arm>/r<n>
        if len(unit_parts) == k + 5 and (unit_dir is None or Path(*unit_parts) != unit_dir):
            return True
    return False


TOKEN_SCAN_SKIP = frozenset({".git", ".venv", "node_modules"})


def token_files(root: Path, token: str | Sequence[str]) -> list[str]:
    """Files under root (transcripts, HOMEs, work trees; not .git/.venv/node_modules) that
    contain a login token (one or several). Returns relative paths only, never the text."""
    needles = [t.encode() for t in ([token] if isinstance(token, str) else token) if t]
    if not needles:
        return []
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in TOKEN_SCAN_SKIP]
        for f in filenames:
            path = Path(dirpath) / f
            try:
                if path.is_symlink():
                    continue
                data = path.read_bytes()
                if not any(n in data for n in needles):
                    continue
            except OSError:
                continue
            found.append(path.relative_to(root).as_posix())
    return sorted(found)


def scan_run(unit_dir: Path, token: str | None = None) -> dict:
    """Answer-leak hits in the agent logs, plus `token_exposed`: files anywhere in the unit dir
    holding a claude login token (default: every configured account's, skipped if none)."""
    tokens = [token] if token is not None else claude_tokens()
    exposed = token_files(unit_dir, tokens)
    if exposed:
        log.error("claude login token found in %d file(s) of %s", len(exposed), unit_dir)
    hits: list[dict] = []
    web = 0
    for f in _agent_logs(unit_dir):
        if f.suffix != ".jsonl":
            continue
        try:
            web += len(WEB_TOOLS.findall(f.read_text(errors="replace")))
            text = _requested(f)
        except OSError:
            continue
        for path in _outside_work(text, unit_dir)[:10]:
            hits.append(
                {"pattern": "outside-work", "file": str(f.relative_to(unit_dir)), "excerpt": path}
            )
        for name, pat in LEAK_PATTERNS.items():
            for m in pat.finditer(text):
                a, b = max(0, m.start() - 80), min(len(text), m.end() + 80)
                hits.append(
                    {
                        "pattern": name,
                        "file": str(f.relative_to(unit_dir)),
                        "excerpt": text[a:b].replace("\n", " "),
                    }
                )
                if len(hits) >= 50:
                    break
    return {"leak": bool(hits), "hits": hits, "web_tool_calls": web, "token_exposed": exposed}


def write_scan(unit_dir: Path) -> dict:
    res = scan_run(unit_dir)
    (unit_dir / "leak.json").write_text(json.dumps(res, ensure_ascii=False, indent=2))
    return res


# --- process fidelity (review item 7): did the spec arm actually follow the process? ---------

SKILL_CALL = re.compile(r'"skill"\s*:\s*"([^"]+)"')
TEST_FILE = re.compile(r"(^|/)(tests?/|.*\.(test|spec|browser\.test)\.[jt]sx?$|test_[^/]*\.py$)")


def _changed_files(work: Path) -> list[str]:
    import subprocess

    first = subprocess.run(
        ["git", "-C", str(work), "rev-list", "--max-parents=0", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.split()
    if not first:
        return []
    out = subprocess.run(
        ["git", "-C", str(work), "diff", "--name-only", first[0]],
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    return [p for p in out.splitlines() if p]


def process_record(unit_dir: Path) -> dict:
    """Skills the agent invoked (all branches) and what its tree shows: a written spec, a
    written plan, test files added or changed. Reported by arm; not an exclusion rule."""
    skills: list[str] = []
    for f in _agent_logs(unit_dir):
        if f.suffix == ".jsonl":
            skills += SKILL_CALL.findall(_requested(f))
    changed = _changed_files(unit_dir / "work")
    return {
        "skills": sorted(set(skills)),
        "skill_calls": len(skills),
        "spec_written": any(p.startswith("docs/superpowers/specs/") for p in changed),
        "plan_written": any(p.startswith("docs/superpowers/plans/") for p in changed),
        "test_files_changed": sum(bool(TEST_FILE.search(p)) for p in changed),
        "files_changed": len(changed),
    }


def write_process(unit_dir: Path) -> dict:
    res = process_record(unit_dir)
    (unit_dir / "process.json").write_text(json.dumps(res, ensure_ascii=False, indent=2))
    return res
