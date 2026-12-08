"""Run judge calibration for one task (plan Task 11): build the base, the reference, every mutant
(reference + calibration/mutants/<m>.patch) and every alternative (base +
calibration/alt-<cohort>.patch), grade each with the app-running judge, and check the four
conditions with `calibrate_task`.

Also `make_alternative`: one agent implements the feature from the FULL prompt.md (no simulated
user), giving an independent correct-looking implementation for the "no false fail" check.
"""

import dataclasses
import hashlib
import json
import shutil
import subprocess
import tomllib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sdlc_harness.b3 import regression, removal
from sdlc_harness.b3.calibrate import CalibrationReport, calibrate_task
from sdlc_harness.b3.taskdef import B3Task, Item, graded_items

Grader = Callable[[Path, Path, str, tuple], dict]  # (tree, base, tag, items) -> grade_run result


ALT_INSTRUCTION = (
    "\n\nHãy làm đầy đủ chức năng trên trong repo này (backend, frontend, test). Không hỏi lại; "
    "tự quyết các chi tiết cài đặt. Chạy test của repo trước khi báo xong."
)


def _apply(tree: Path, patch: Path) -> None:
    subprocess.run(["git", "-C", str(tree), "apply", str(patch)], check=True, capture_output=True)


def reference_fix(task: B3Task) -> bytes:
    """The task's reference_patch (applied on the clean export to make the reference), or b""."""
    return (task.dir / task.reference_patch).read_bytes() if task.reference_patch else b""


def _commit_reference_fix(ref: Path, patch: Path) -> None:
    """Apply the reference fix and fold it into the reference's single commit."""
    git = ["git", "-C", str(ref)]
    subprocess.run([*git, "apply", "--index", str(patch)], check=True, capture_output=True)
    subprocess.run(
        [*git, "-c", "user.email=harness@example.invalid", "-c", "user.name=harness"]
        + ["commit", "-q", "--amend", "--no-edit"],
        check=True,
        capture_output=True,
    )


def mutants_of(task: B3Task) -> list[tuple[Path, tuple[str, ...]]]:
    d = task.dir / "calibration" / "mutants"
    out = []
    for p in sorted(d.glob("*.patch")) if d.is_dir() else []:
        meta = tomllib.loads(p.with_suffix(".toml").read_text())
        out.append((p, tuple(meta["expect_fail"])))
    return out


def alt_known_fail(patch: Path) -> set[str]:
    """Items the alternative really gets wrong (calibration/alt-<name>.toml `known_fail`)."""
    meta = patch.with_suffix(".toml")
    return set(tomllib.loads(meta.read_text()).get("known_fail", [])) if meta.exists() else set()


def alternatives_of(task: B3Task) -> list[Path]:
    d = task.dir / "calibration"
    return sorted(d.glob("alt-*.patch")) if d.is_dir() else []


def _fresh(work: Path, name: str, inputs: list[bytes]) -> Path:
    """`work/name`, removed when the inputs it was built from changed (or were never stamped):
    a tree is reused only if it was built from exactly these patches and commit."""
    t = work / name
    stamp = work / ".stamps" / name
    digest = hashlib.sha256(b"\0".join(inputs)).hexdigest()
    if t.exists() and (not stamp.exists() or stamp.read_text() != digest):
        shutil.rmtree(t)
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.write_text(digest)
    return t


def build_trees(vipharmind: Path, task: B3Task, work: Path) -> dict[str, Path]:
    """base, reference, mutant-<name>, alt-<name> trees under `work`; a tree is reused only if
    it was built from the same clean commit and patches (stamps under work/.stamps)."""
    trees: dict[str, Path] = {}
    clean = task.clean_sha.encode()
    removal_patch = task.dir / "remove.patch"
    remove = removal_patch.read_bytes() if removal_patch.exists() else b""
    base = _fresh(work, "base", [clean, remove])
    rebuilt_base = not base.exists()
    if rebuilt_base:
        removal.build_base(vipharmind, task, base)
    trees["base"] = base
    fix = reference_fix(task)
    # no fix: the stamp inputs stay as before, so existing trees are reused
    ref_inputs = [clean, fix] if fix else [clean]
    ref = _fresh(work, "reference", ref_inputs)
    if not ref.exists():
        removal.export_reference(vipharmind, task, ref)
        if fix:
            _commit_reference_fix(ref, task.dir / task.reference_patch)
    trees["reference"] = ref
    for patch, _ in mutants_of(task):
        t = _fresh(work, f"mutant-{patch.stem}", [*ref_inputs, patch.read_bytes()])
        if not t.exists():
            shutil.copytree(ref, t, symlinks=True)
            _apply(t, patch)
        trees[f"mutant-{patch.stem}"] = t
    for patch in alternatives_of(task):
        t = _fresh(work, patch.stem, [clean, remove, patch.read_bytes()])
        if rebuilt_base and t.exists():
            shutil.rmtree(t)
        if not t.exists():
            shutil.copytree(base, t, symlinks=True)
            _apply(t, patch)
        trees[patch.stem] = t
    return trees


def run_calibration(
    vipharmind: Path, task: B3Task, work: Path, grade: Grader, jobs: int = 3
) -> CalibrationReport:
    trees = build_trees(vipharmind, task, work)
    items = graded_items(task)
    targets = {f"mutant-{p.stem}": set(fail) for p, fail in mutants_of(task)}

    def items_for(tag: str) -> tuple:
        # mutants: only the items they target (the reviewer showed a base can pass a non-denial
        # item, e.g. CSS already present, so the base is graded on every item)
        if tag in targets:
            return tuple(i for i in items if i.id in targets[tag])
        return items  # the base on every item: "fails by construction" is checked, not assumed

    graded = {t: items_for(t) for t in trees}
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(
            pool.map(
                # node_modules only: the app runs from the blinded copy, which syncs its own venv
                lambda t: regression.prepare_deps(t, npm_cache=regression.NPM_CACHE, python=False),
                [trees[t] for t in trees if graded[t]],
            )
        )
        results = dict(
            zip(
                trees,
                pool.map(
                    lambda kv: (
                        grade(kv[1], trees["base"], kv[0], graded[kv[0]])
                        if graded[kv[0]]
                        else {"items": {}}
                    ),
                    trees.items(),
                ),
                strict=True,
            )
        )
    by_tree = {str(t): results[k] for k, t in trees.items()}
    report = calibrate_task(
        tuple(i.id for i in items),
        base=trees["base"],
        reference=trees["reference"],
        alt_impls=[(trees[p.stem], alt_known_fail(p)) for p in alternatives_of(task)],
        mutants=[(trees[f"mutant-{p.stem}"], fail) for p, fail in mutants_of(task)],
        grade=lambda tree: by_tree[str(tree)],
    )
    out = task.dir / "calibration" / "report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    checklist = task.dir / "checklist.toml"
    out.write_text(
        json.dumps(
            {
                "ok": report.ok,
                "problems": report.problems,
                # freeze.py freezes a task only if this matches the current checklist
                "checklist_sha256": file_sha256(checklist) if checklist.exists() else None,
                "results": results,
            },
            ensure_ascii=False,
            indent=2,
            default=str,
        )
    )
    return report


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def item_hash(item: Item) -> str:
    """Hash of every field of a checklist item: an edited item is graded again."""
    return hashlib.sha256(
        json.dumps(dataclasses.asdict(item), sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def tree_hash(task: B3Task, tag: str) -> str:
    """Hash of what a calibration tree is built from: the clean SHA, remove.patch, and the
    mutant's or alternative's own patch; the reference and the mutants (built on it) also on
    the task's reference_patch, when it has one."""
    parts = [task.clean_sha.encode(), (task.dir / "remove.patch").read_bytes()]
    fix = reference_fix(task)
    if fix and (tag == "reference" or tag.startswith("mutant-")):
        parts.append(fix)
    if tag.startswith("mutant-"):
        parts.append((task.dir / "calibration" / "mutants" / f"{tag[7:]}.patch").read_bytes())
    elif tag.startswith("alt-"):
        parts.append((task.dir / "calibration" / f"{tag}.patch").read_bytes())
    return hashlib.sha256(b"\0".join(parts)).hexdigest()


def cached_grade(
    saved: Path, task: B3Task, tag: str, items: tuple[Item, ...], grade: Callable[[tuple], dict]
) -> dict:
    """Grade `items` on the tree `tag`, reusing item verdicts saved in `saved` whose item hash
    and tree hash still match; `grade(items)` runs only for the rest. Saved: item rows without a
    flag from a grading where the app came up (a flagged or app-down row is graded again)."""
    th = tree_hash(task, tag)
    hashes = {i.id: item_hash(i) for i in items}
    old = json.loads(saved.read_text()) if saved.exists() else {}
    if old.get("tree_hash") != th:  # another tree, or a grade saved without hashes
        old = {}
    store_rows, store_hashes = dict(old.get("items", {})), dict(old.get("item_hash", {}))
    rows = {
        i: store_rows[i] for i, h in hashes.items() if i in store_rows and store_hashes.get(i) == h
    }
    meta = {k: v for k, v in old.items() if k not in _GRADE_KEYS}
    todo = tuple(i for i in items if i.id not in rows)
    if todo:
        new = grade(todo)
        meta = {k: v for k, v in new.items() if k not in _GRADE_KEYS}
        rows |= new.get("items", {})
        if not new.get("app_down"):
            for i, r in new.get("items", {}).items():
                if i in hashes and not r.get("flag"):
                    store_rows[i], store_hashes[i] = r, hashes[i]
        if store_rows:
            saved.parent.mkdir(parents=True, exist_ok=True)
            tmp = saved.with_suffix(".tmp")
            record = {**meta, "items": store_rows, "item_hash": store_hashes, "tree_hash": th}
            tmp.write_text(json.dumps(record, ensure_ascii=False, default=str))
            tmp.replace(saved)
    rows = {i.id: rows[i.id] for i in items if i.id in rows}
    n_pass = sum(r.get("verdict") == "pass" for r in rows.values())
    return meta | {
        "items": rows,
        "n_items": len(rows),
        "n_pass": n_pass,
        "all_pass": bool(rows) and n_pass == len(rows),
    }


_GRADE_KEYS = ("items", "item_hash", "tree_hash", "n_items", "n_pass", "all_pass")


def make_alternative(
    vipharmind: Path, task: B3Task, work: Path, agent: str, model: str, account: int | None = None
) -> Path:
    """One agent builds the feature from the full prompt.md on a copy of the base (vibe HOME,
    no simulated user); saves calibration/alt-<model>.patch (diff against the base)."""
    import os

    from sdlc_harness.b3 import homes, session
    from sdlc_harness.runner import scrub_env

    tree = work / f"alt-build-{model}"
    if not tree.exists():
        removal.build_base(vipharmind, task, tree)
        regression.prepare_deps(tree, npm_cache=regression.NPM_CACHE)
    env = scrub_env(
        agent,
        dict(os.environ),
        homes.prepare_home(agent, "vibe", work / f"alt-home-{model}", account),
    )
    s = session.open_session(agent, model, "medium", tree, env, work / f"alt-logs-{model}")
    turn = s.send(task.prompt + ALT_INSTRUCTION)
    if turn.failed:
        raise RuntimeError(f"alternative by {model} failed: {turn.failed}")
    subprocess.run(["git", "-C", str(tree), "add", "-A"], check=True)
    diff = subprocess.run(
        ["git", "-C", str(tree), "diff", "--cached", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    out = task.dir / "calibration" / f"alt-{model}.patch"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(diff)
    return out
