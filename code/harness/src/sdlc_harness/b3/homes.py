"""B3 arm homes: a clean agent HOME per arm, the pinned Superpowers install, and the allow-list."""

import hashlib
import json
import os
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Literal

from sdlc_harness.workspace import TOOL_DIR, prepare_config

Arm = Literal["spec", "vibe", "ablation"]
PIN_FILE = Path(__file__).resolve().parents[3] / "b3-superpowers.toml"
INSTRUCTION_FILES = ("CLAUDE.md", "AGENTS.md", "GEMINI.md")
PLUGIN_NAME = "superpowers"
# What claude 2.1.332 itself lists in every init event, vibe included (observed live). A name counts
# as builtin only while the init event also lists a plugin whose path is "builtin"; the same
# names without such a plugin are reported.
BUILTIN_SKILLS = frozenset({"design", "doctor", "plugin-authoring"})
BUILTIN_SLASH = frozenset(
    BUILTIN_SKILLS
    | {
        "advisor",
        "agents",
        "auto-mode-setup",
        "autocompact",
        "clear",
        "color",
        "compact",
        "config",
        "output-style",
        "context",
        "effort",
        "fast",
        "focus",
        "heapdump",
        "init",
        "mcp",
        "import",
        "model",
        "__remote-workflow",
        "workflow-launch-exec",
        "reload-plugins",
        "reload-skills",
        "rename",
        "ultrareview",
        "security-review",
        "usage",
        "usage-credits",
        "extra-usage",
        "insights",
        "recap",
        "skill-doctor",
        "goal",
        "design-consent",
        "design-revoke",
        "list-agents",
        "team-onboarding",
    }
)
BUILTIN_AGENTS = frozenset({"claude", "Explore", "general-purpose", "Plan", "statusline-setup"})

# claude otherwise syncs the logged-in account's claude.ai skills/plugins into the config dir and
# lists ~20 bundled skills; both would leak into the vibe arm (seen live: anthropic-skills:*).
CLAUDE_ISOLATION_ENV = {
    "CLAUDE_CODE_SYNC_SKILLS": "0",
    "CLAUDE_CODE_SYNC_PLUGINS": "0",
    "CLAUDE_CODE_DISABLE_BUNDLED_SKILLS": "1",
}


class ForbiddenEnvironment(RuntimeError):
    """The agent can see something its arm does not allow."""

    def __init__(self, extra: set[str]):
        self.extra = set(extra)
        super().__init__(f"forbidden in agent environment: {sorted(self.extra)}")


def load_pin(pin_file: Path | None = None) -> dict:
    return tomllib.loads((pin_file or PIN_FILE).read_text())


def tree_hash(root: Path) -> str:
    """sha256 over sorted (relative path, file sha256); .in_use and .git are left out."""
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_file() and not {".in_use", ".git"} & set(rel.split("/")):
            h.update(rel.encode() + b"\0" + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def _install_claude(cfg: Path, pin: dict, plugin_src: Path | None) -> None:
    sp = pin["superpowers"]
    src = plugin_src or Path(os.environ.get("B3_SUPERPOWERS_SRC") or sp["host_cache"]).expanduser()
    if not src.is_dir():
        raise FileNotFoundError(f"Superpowers source {src} not found")
    if (got := tree_hash(src)) != sp["tree_sha256"]:
        raise ForbiddenEnvironment({f"plugin-source-hash:{got}"})
    key = f"{sp['plugin']}@{sp['local_marketplace']}"
    dest = cfg / "plugins" / "cache" / sp["local_marketplace"] / sp["plugin"] / sp["version"]
    shutil.rmtree(dest, ignore_errors=True)  # a resumed run prepares its home again
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".git", ".in_use"))
    (cfg / "pin.json").write_text(
        json.dumps(
            {"version": sp["version"], "git_sha": sp["git_sha"], "tree_sha256": tree_hash(dest)},
            indent=2,
        )
    )
    (cfg / "plugins" / "installed_plugins.json").write_text(
        json.dumps(
            {
                "version": 2,
                "plugins": {
                    key: [
                        {
                            "scope": "user",
                            "installPath": str(dest),
                            "version": sp["version"],
                            "gitCommitSha": sp["git_sha"],
                        }
                    ]
                },
            },
            indent=2,
        )
    )
    # Local marketplace: without a record the plugin fails to load ("marketplace not found"); a
    # directory source (no GitHub) leaves nothing to auto-update from.
    mkt = cfg / "plugins" / "marketplaces" / sp["local_marketplace"]
    shutil.rmtree(mkt, ignore_errors=True)
    (mkt / ".claude-plugin").mkdir(parents=True)
    shutil.copytree(dest, mkt / "plugins" / sp["plugin"])
    (mkt / ".claude-plugin" / "marketplace.json").write_text(
        json.dumps(
            {
                "name": sp["local_marketplace"],
                "owner": {"name": sp["marketplace_owner"]},
                "plugins": [{"name": sp["plugin"], "source": f"./plugins/{sp['plugin']}"}],
            },
            indent=2,
        )
    )
    (cfg / "plugins" / "known_marketplaces.json").write_text(
        json.dumps(
            {
                sp["local_marketplace"]: {
                    "source": {"source": "directory", "path": str(mkt)},
                    "installLocation": str(mkt),
                    "lastUpdated": "2026-01-01T00:00:00.000Z",  # required for a directory source
                }
            },
            indent=2,
        )
    )
    (cfg / "settings.json").write_text(json.dumps({"enabledPlugins": {key: True}}, indent=2))


def _block_account_sync(cfg: Path) -> None:
    """Empty read-only skills/synced and plugins/synced: claude cannot write the logged-in
    account's claude.ai skills there. Seen live: the env switches above did not stop them
    (about every other run listed 14 anthropic-skills:* skills); with these dirs, 4 of 4 runs
    listed none."""
    for sub in ("skills", "plugins"):
        d = cfg / sub / "synced"
        d.mkdir(parents=True, exist_ok=True)
        d.chmod(0o555)


def subagent_pin_env(agent: str, model: str) -> dict[str, str]:
    """claude: every subagent runs on the cohort model, whatever model the agent asks for."""
    if agent != "claude":
        return {}
    return {"CLAUDE_CODE_SUBAGENT_MODEL": model, "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}


# headless claude (-p) keeps running after the agent's final message while its background work
# (run_in_background Bash, Monitor, background subagents) is still going, wakes the agent on each
# notification, and kills what is left once it has been idle this long (CLI 2.1.332: default
# 600000 ms, the 10-minute kills of 2026-11-28). 2 h, well inside the 4 h turn timeout, so a turn
# waits on its own work as an interactive session does (2026-11-29).
BG_WAIT_CEILING_MS = 7_200_000


def background_wait_env(agent: str) -> dict[str, str]:
    """claude: let a headless turn wait for its own background work up to BG_WAIT_CEILING_MS."""
    if agent != "claude":
        return {}
    return {"CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": str(BG_WAIT_CEILING_MS)}


def prepare_home(
    agent: str,
    arm: Arm,
    run_dir: Path,
    account: int | None,
    *,
    accounts_file: Path | None = None,
    plugin_src: Path | None = None,
    pin_file: Path | None = None,
) -> dict[str, str]:
    """prepare_config (fresh HOME, one login), then Superpowers for spec/ablation."""
    pin = load_pin(pin_file)
    if arm != "vibe":
        method = pin["install"][agent]["method"]
        if method == "pending-task-12" or agent not in ("claude", "agy"):
            raise NotImplementedError(f"Superpowers install for {agent} is {method}")
    env = prepare_config(agent, run_dir, account, accounts_file)  # type: ignore[arg-type]
    if agent == "claude":
        env.update(CLAUDE_ISOLATION_ENV)
        _block_account_sync(Path(env["CLAUDE_CONFIG_DIR"]))
    if arm != "vibe" and agent == "claude":
        _install_claude(Path(env["CLAUDE_CONFIG_DIR"]), pin, plugin_src)
    if arm != "vibe" and agent == "agy":
        src = (
            plugin_src
            or Path(
                os.environ.get("B3_SUPERPOWERS_SRC", pin["superpowers"]["host_cache"])
            ).expanduser()
        )
        if tree_hash(src) != pin["superpowers"]["tree_sha256"]:
            raise ForbiddenEnvironment({"plugin-source-hash"})
        _agy(["plugin", "install", str(src)], Path(env["HOME"]))
    return env


def _agy(args: list[str], home: Path) -> str:
    """Run the Antigravity CLI against an isolated HOME."""
    env = {**os.environ, "HOME": str(home)}
    return subprocess.run(
        ["agy", *args], env=env, check=True, capture_output=True, text=True, timeout=300
    ).stdout


def _agy_plugins(home: Path) -> list[dict]:
    out = _agy(["plugin", "list", "--json"], home)
    data = json.loads(out or "[]")
    return data.get("plugins", data) if isinstance(data, dict) else data


def assert_pinned_agy(home: Path, pin_file: Path | None = None) -> None:
    """Spec/ablation on agy: the installed superpowers version equals the pin."""
    want = load_pin(pin_file)["superpowers"]["version"]
    got = next((p.get("version") for p in _agy_plugins(home) if p.get("name") == PLUGIN_NAME), None)
    if got != want:
        raise ForbiddenEnvironment({f"plugin-version:{got}!={want}"})


def _names(items: list, key: str = "name") -> list[str]:
    return [i[key] if isinstance(i, dict) else i for i in items]


def inventory(agent: str, init_event: dict | None, home: Path) -> set[str]:
    """What the agent can see. From the init event: plugin:, skill:, slash:, agent:, mcp:; names
    claude itself provides become builtin:<kind>:<x> (only when the event lists a plugin with path
    "builtin"). From files: file:<name> for global instruction files under the home."""
    found: set[str] = set()
    if agent == "agy":
        for p in _agy_plugins(home):
            found.add(f"plugin:{p.get('name')}")
        skills = home / ".gemini" / "skills"
        if skills.is_dir():
            found.update(f"skill:{d.name}" for d in skills.iterdir())
    for name in INSTRUCTION_FILES:
        for d in (home / TOOL_DIR.get(agent, ""), home):
            if (d / name).is_file():
                found.add(f"file:{name}")
    if not init_event:
        return found
    plugins = init_event.get("plugins") or []
    has_builtin = any(isinstance(p, dict) and p.get("path") == "builtin" for p in plugins)
    for p in plugins:
        builtin = isinstance(p, dict) and p.get("path") == "builtin"
        found.add(f"{'builtin:' if builtin else ''}plugin:{_names([p])[0]}")
    for kind, key, known in (
        ("skill", "skills", BUILTIN_SKILLS),
        ("slash", "slash_commands", BUILTIN_SLASH),
        ("agent", "agents", BUILTIN_AGENTS),
    ):
        for n in _names(init_event.get(key) or []):
            found.add(f"builtin:{kind}:{n}" if has_builtin and n in known else f"{kind}:{n}")
    for m in _names(init_event.get("mcp_servers") or []):
        found.add(f"mcp:{m}")
    return found


def assert_allowed(arm: str, found: set[str]) -> None:
    """vibe: only builtin:*; spec/ablation: also plugin:superpowers, skill:superpowers:*,
    slash:superpowers:*."""
    if arm not in ("spec", "vibe", "ablation"):
        raise ValueError(f"unknown arm {arm!r}")
    sp = (f"plugin:{PLUGIN_NAME}", f"skill:{PLUGIN_NAME}:", f"slash:{PLUGIN_NAME}:")
    extra = {
        f
        for f in found
        if not f.startswith("builtin:")
        and (arm == "vibe" or not (f == sp[0] or f.startswith((sp[1], sp[2]))))
    }
    if extra:
        raise ForbiddenEnvironment(extra)


def assert_pinned(init_event: dict, home: Path, pin_file: Path | None = None) -> None:
    """Spec/ablation: the init event's superpowers version equals the pin, and the plugin tree in
    the home still hashes to the pinned value (pin.json in the config dir)."""
    sp = load_pin(pin_file)["superpowers"]
    bad: set[str] = set()
    plugin = next(
        (p for p in init_event.get("plugins") or [] if p.get("name") == PLUGIN_NAME), None
    )
    if plugin is None or plugin.get("version") != sp["version"]:
        bad.add(f"plugin-version:{plugin and plugin.get('version')}!={sp['version']}")
    cfg = home / TOOL_DIR["claude"]
    dest = cfg / "plugins" / "cache" / sp["local_marketplace"] / sp["plugin"] / sp["version"]
    try:
        recorded = json.loads((cfg / "pin.json").read_text())["tree_sha256"]
    except (OSError, ValueError, KeyError):
        recorded = None
    if recorded != sp["tree_sha256"] or not dest.is_dir() or tree_hash(dest) != recorded:
        bad.add("plugin-tree-hash")
    if bad:
        raise ForbiddenEnvironment(bad)


def assert_outside_home(path: Path) -> None:
    """The work root must not sit under the real $HOME: claude reads CLAUDE.md files from every
    ancestor directory, so one in the real home would reach every arm."""
    home = Path.home().resolve()
    p = Path(path).resolve()
    if p == home or home in p.parents:
        raise ForbiddenEnvironment({f"workroot-under-home:{p}"})
