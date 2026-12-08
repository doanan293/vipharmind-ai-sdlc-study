"""Cold-restart bench for the B3 human-effort model (owner 2026-12-03, design doc end section).

What a developer does after the agent changed the code, timed on this machine on copies of
finished vibe units' K=5 work trees (no node_modules/.venv copied; the experiment's grading
caches and sandbox are not used). The repo's own documented daily workflow (README "Chạy local"):

    docker compose up -d postgres qdrant
    uv run --directory backend pharma-agent migrate
    uv run --directory backend pharma-agent serve      # http://127.0.0.1:8000
    npm --prefix frontend run dev                      # http://localhost:3000

Per unit, two runs; each run:
  reset (untimed): compose down -v and up (data services, timed apart as `data_up_s`), check out
    the baseline commit, `uv sync`, migrate the baseline schema, check out the K=5 commit;
  install (b): `uv sync` and `npm ci` (normal uv and npm caches) after the lockfiles changed;
  restart after install: stop (if running), migrate (applies the agent's migrations: (c)) then
    serve, and in parallel `npm run dev`; ready when both answer HTTP (any status);
  restart only (a): stop both servers, migrate (no-op), serve and dev again.
Servers run in their own process group and are stopped by that explicit PGID; the compose
project is `b3rb-<n>` and removed with its volumes at the end.

Usage: python code/analysis/scripts/b3_restart_bench.py /var/tmp/b3/main /var/tmp/b3/restart-bench \
       claude-sonnet/active-sessions/vibe/r0 ... --out code/analysis/src/sdlc_analysis/b3_restart_bench.json
"""

import argparse
import contextlib
import json
import os
import platform
import secrets
import shutil
import signal
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

BACKEND_URL = "http://127.0.0.1:8000/health"
FRONTEND_URL = "http://localhost:3000/"
COMMANDS = {
    "data_up": "docker compose -p <project> up -d --wait postgres qdrant",
    "uv_sync": "uv sync",
    "npm_ci": "npm --prefix frontend ci",
    "migrate": "uv run --directory backend pharma-agent migrate",
    "serve": "uv run --directory backend pharma-agent serve",
    "dev": "npm --prefix frontend run dev",
    "stop": "SIGTERM to the server's process group (explicit PGID), wait for exit",
}


def sh(cmd: list[str], cwd: Path, log: Path) -> float:
    t = time.monotonic()
    with log.open("a") as f:
        f.write(f"$ {' '.join(cmd)}\n")
        f.flush()
        subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, check=True)
    return time.monotonic() - t


def answers(url: str) -> bool:
    try:
        urllib.request.urlopen(url, timeout=5)
    except urllib.error.HTTPError:
        return True  # any HTTP status: the server is up
    except (urllib.error.URLError, OSError):
        return False
    return True


class Servers:
    def __init__(self, tree: Path, log: Path):
        self.tree, self.log, self.procs = tree, log, {}

    def start(self, name: str, cmd: list[str]) -> None:
        f = self.log.open("a")
        self.procs[name] = subprocess.Popen(
            cmd, cwd=self.tree, stdout=f, stderr=subprocess.STDOUT, start_new_session=True
        )

    def stop(self) -> float:
        t = time.monotonic()
        for p in self.procs.values():
            with contextlib.suppress(ProcessLookupError):
                os.killpg(p.pid, signal.SIGTERM)  # the group this script started, by PGID
        for p in self.procs.values():
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(p.pid, signal.SIGKILL)
                p.wait()
        self.procs = {}
        return time.monotonic() - t

    def restart(self) -> dict:
        """Stop, then (migrate; serve) and dev in parallel; seconds until both answer."""
        stop_s = self.stop()
        t0 = time.monotonic()
        self.start("dev", ["npm", "--prefix", "frontend", "run", "dev"])
        migrate_s = sh(["uv", "run", "--directory", "backend", "pharma-agent", "migrate"],
                       self.tree, self.log)  # fmt: skip
        self.start("serve", ["uv", "run", "--directory", "backend", "pharma-agent", "serve"])
        ready: dict[str, float] = {}
        while len(ready) < 2:
            if time.monotonic() - t0 > 600:
                raise TimeoutError("servers not ready in 600 s")
            for name, url in (("backend", BACKEND_URL), ("frontend", FRONTEND_URL)):
                if name not in ready and answers(url):
                    ready[name] = time.monotonic() - t0
            for name, p in self.procs.items():
                if p.poll() is not None:
                    raise RuntimeError(f"{name} exited with {p.returncode}")
            time.sleep(0.2)
        start_s = max(ready.values())
        return {"stop_s": stop_s, "migrate_s": migrate_s, "backend_ready_s": ready["backend"],
                "frontend_ready_s": ready["frontend"], "start_s": start_s,
                "total_s": stop_s + start_s}  # fmt: skip


def git(tree: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(tree), *args], check=True, capture_output=True,
                          text=True).stdout.strip()  # fmt: skip


def prepare(src: Path, tree: Path) -> None:
    if tree.exists():
        shutil.rmtree(tree)
    tree.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["rsync", "-a", "--exclude", "node_modules", "--exclude", ".venv",
                    f"{src}/", f"{tree}/"], check=True)  # fmt: skip
    env = (tree / "backend" / ".env.example").read_text().splitlines()
    out = []
    for ln in env:
        key = ln.split("=", 1)[0]
        if key.endswith(("_SECRET",)):
            ln = f"{key}={secrets.token_hex(24)}"
        elif key.endswith("_API_KEY"):
            ln = f"{key}=bench-not-a-key"
        out.append(ln)
    (tree / "backend" / ".env").write_text("\n".join(out) + "\n")


def lock_changed(tree: Path, base: str, head: str) -> dict:
    names = git(
        tree, "diff", "--name-only", base, head, "--", "uv.lock", "frontend/package-lock.json"
    )
    return {"uv_lock": "uv.lock" in names.split(),
            "package_lock": "frontend/package-lock.json" in names.split()}  # fmt: skip


def bench_unit(src: Path, tree: Path, project: str, runs: int) -> dict:
    prepare(src, tree)
    log = tree.parent / f"{tree.name}.log"
    head = git(tree, "rev-parse", "HEAD")
    base = git(tree, "rev-list", "--max-parents=0", "HEAD")
    compose = ["docker", "compose", "-p", project, "-f", "compose.yaml"]
    srv = Servers(tree, log)
    out = {"unit": str(src.parent.relative_to(src.parents[4])), "head": head, "baseline": base,
           **lock_changed(tree, base, head), "runs": []}  # fmt: skip
    try:
        for _ in range(runs):
            srv.stop()
            sh([*compose, "down", "-v"], tree, log)
            data_up_s = sh([*compose, "up", "-d", "--wait", "postgres", "qdrant"], tree, log)
            git(tree, "checkout", "-q", "--detach", base)
            sh(["uv", "sync"], tree, log)
            sh(["uv", "run", "--directory", "backend", "pharma-agent", "migrate"], tree, log)
            git(tree, "checkout", "-q", "--detach", head)
            uv_s = sh(["uv", "sync"], tree, log)
            npm_s = sh(["npm", "--prefix", "frontend", "ci"], tree, log)
            after_install = srv.restart()
            only = srv.restart()
            out["runs"].append({"data_up_s": data_up_s, "uv_sync_s": uv_s, "npm_ci_s": npm_s,
                                "restart_after_install": after_install,
                                "restart_only": only})  # fmt: skip
            print(json.dumps(out["runs"][-1]), flush=True)
    finally:
        srv.stop()
        subprocess.run([*compose, "down", "-v"], cwd=tree, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # fmt: skip
    return out


def summarize(units: list[dict]) -> dict:
    """Medians over every run of every unit; uv sync only over units whose uv.lock changed (else
    it is a no-op), npm ci over all (it always reinstalls)."""

    def med(xs: list[float]) -> float | None:
        return statistics.median(xs) if xs else None

    runs = [r for u in units for r in u["runs"]]
    uv = [r["uv_sync_s"] for u in units if u["uv_lock"] for r in u["runs"]]
    return {
        "restart_only_s": med([r["restart_only"]["total_s"] for r in runs]),
        "restart_only_migrate_s": med([r["restart_only"]["migrate_s"] for r in runs]),
        "restart_after_install_s": med([r["restart_after_install"]["total_s"] for r in runs]),
        "migrate_new_s": med([r["restart_after_install"]["migrate_s"] for r in runs]),
        "uv_sync_s": med(uv),
        "uv_sync_noop_s": med(
            [r["uv_sync_s"] for u in units if not u["uv_lock"] for r in u["runs"]]
        ),
        "npm_ci_s": med([r["npm_ci_s"] for r in runs]),
        "data_up_s": med([r["data_up_s"] for r in runs]),
        "n_runs": len(runs),
    }


def machine() -> dict:
    def out(cmd: list[str]) -> str:
        try:
            return subprocess.run(cmd, capture_output=True, text=True, check=False).stdout.strip()
        except OSError:
            return ""

    cpu = next((ln.split(":", 1)[1].strip() for ln in Path("/proc/cpuinfo").read_text().splitlines()
                if ln.startswith("model name")), platform.processor())  # fmt: skip
    mem = Path("/proc/meminfo").read_text().splitlines()[0].split()[1]
    return {"platform": platform.platform(), "cpu": cpu, "cpus": os.cpu_count(),
            "mem_gib": round(int(mem) / 2**20, 1), "python": sys.version.split()[0],
            "uv": out(["uv", "--version"]), "node": out(["node", "--version"]),
            "npm": out(["npm", "--version"]), "docker": out(["docker", "--version"])}  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out_root", type=Path)
    ap.add_argument("scratch", type=Path)
    ap.add_argument("units", nargs="+")
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    started = datetime.now(UTC).isoformat(timespec="seconds")
    units = []
    for i, u in enumerate(a.units):
        src = a.out_root / "runs" / u / "work"
        units.append(bench_unit(src, a.scratch / f"u{i}", f"b3rb-{i}", a.runs))
    doc = {
        "label": "Measured on this machine (owner 2026-12-03): cold restart of the dev servers "
        "after an agent change; copies of K=5 work trees, no experiment caches.",
        "started": started,
        "finished": datetime.now(UTC).isoformat(timespec="seconds"),
        "machine": machine(),
        "commands": COMMANDS,
        "method": __doc__.split("Per unit,", 1)[1].split("Usage:", 1)[0].strip(),
        "runs_per_unit": a.runs,
        "units": units,
        "summary": summarize(units),
    }
    a.out.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(doc["summary"], indent=2))


if __name__ == "__main__":
    main()
