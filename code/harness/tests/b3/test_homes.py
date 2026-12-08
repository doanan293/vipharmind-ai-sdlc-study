import json
import os
from pathlib import Path

import pytest

import sdlc_harness.workspace as ws
from sdlc_harness.agents import b3_claude_settings, build_command
from sdlc_harness.b3.homes import (
    ForbiddenEnvironment,
    assert_allowed,
    assert_outside_home,
    assert_pinned,
    inventory,
    prepare_home,
    tree_hash,
)

DATA = Path(__file__).parent / "data"


@pytest.fixture
def accounts(tmp_path, monkeypatch):
    monkeypatch.setattr(ws, "host_uv_dirs", dict)
    cred = tmp_path / "cred.json"
    cred.write_text('{"t": 1}')
    f = tmp_path / "accounts.toml"
    f.write_text(f'[claude]\n1 = "{cred}"\n[codex]\n1 = "{cred}"\n')
    return f


@pytest.fixture
def pin_file(tmp_path, plugin_src):
    import re

    text = (Path(__file__).parents[2] / "b3-superpowers.toml").read_text()
    out = tmp_path / "pin.toml"
    out.write_text(re.sub(r'tree_sha256 = ".*"', f'tree_sha256 = "{tree_hash(plugin_src)}"', text))
    return out


@pytest.fixture
def plugin_src(tmp_path):
    p = tmp_path / "sp"
    (p / "skills" / "brainstorming").mkdir(parents=True)
    (p / "skills" / "brainstorming" / "SKILL.md").write_text("---\nname: brainstorming\n---\n")
    return p


def files(root: Path) -> set[str]:
    return {x.relative_to(root).as_posix() for x in root.rglob("*") if x.is_file()}


def test_vibe_home_is_empty(tmp_path, accounts):
    env = prepare_home("claude", "vibe", tmp_path / "run", 1, accounts_file=accounts)
    assert env["CLAUDE_CODE_SYNC_SKILLS"] == "0"
    assert not os.access(Path(env["CLAUDE_CONFIG_DIR"]) / "skills" / "synced", os.W_OK)
    cfg = Path(env["CLAUDE_CONFIG_DIR"])
    assert files(cfg) == set()  # no login file: claude gets its token from the env
    assert env["CLAUDE_CODE_OAUTH_TOKEN"]
    assert inventory("claude", None, Path(env["HOME"])) == set()


def test_spec_home_has_only_superpowers(tmp_path, accounts, plugin_src, pin_file):
    env = prepare_home(
        "claude",
        "spec",
        tmp_path / "run",
        1,
        accounts_file=accounts,
        plugin_src=plugin_src,
        pin_file=pin_file,
    )
    cfg = Path(env["CLAUDE_CONFIG_DIR"])
    settings = json.loads((cfg / "settings.json").read_text())
    assert settings["enabledPlugins"] == {"superpowers@b3-local": True}
    installed = json.loads((cfg / "plugins" / "installed_plugins.json").read_text())
    entry = installed["plugins"]["superpowers@b3-local"][0]
    assert entry["version"] == "7.0.2"
    assert entry["gitCommitSha"] == "22f0b463e7a5e579904dd6211a520321035526f7"
    assert Path(entry["installPath"]).is_relative_to(cfg)
    assert (Path(entry["installPath"]) / "skills/brainstorming/SKILL.md").is_file()
    found = inventory("claude", None, Path(env["HOME"]))  # no init event: files only
    assert found == set()
    assert_allowed("spec", found)


def test_ablation_installs_too(tmp_path, accounts, plugin_src, pin_file):
    env = prepare_home(
        "claude",
        "ablation",
        tmp_path / "run",
        1,
        accounts_file=accounts,
        plugin_src=plugin_src,
        pin_file=pin_file,
    )
    assert (Path(env["CLAUDE_CONFIG_DIR"]) / "settings.json").is_file()


def test_codex_spec_is_pending(tmp_path, accounts):
    with pytest.raises(NotImplementedError):
        prepare_home("codex", "spec", tmp_path / "run", 1, accounts_file=accounts)
    prepare_home("codex", "vibe", tmp_path / "run2", 1, accounts_file=accounts)


def test_inventory_reads_claude_init_event():
    event = json.loads((DATA / "claude_init.json").read_text())
    found = inventory("claude", event, Path("/nonexistent"))
    assert "plugin:superpowers" in found
    assert any(x.startswith("skill:superpowers:") for x in found)
    assert_allowed("spec", found)
    with pytest.raises(ForbiddenEnvironment):
        assert_allowed("vibe", found)


def test_extra_skill_is_rejected():
    event = {"plugins": [{"name": "superpowers"}], "skills": ["superpowers:tdd", "my-skill"]}
    found = inventory("claude", event, Path("/nonexistent"))
    with pytest.raises(ForbiddenEnvironment) as e:
        assert_allowed("spec", found)
    assert "skill:my-skill" in str(e.value)


def test_extra_mcp_and_plugin_rejected():
    event = {"plugins": [{"name": "other"}], "skills": [], "mcp_servers": [{"name": "x"}]}
    found = inventory("claude", event, Path("/nonexistent"))
    assert found == {"plugin:other", "mcp:x"}
    with pytest.raises(ForbiddenEnvironment):
        assert_allowed("ablation", found)


def test_global_instruction_file_is_rejected(tmp_path):
    cfg = tmp_path / "home" / ".claude"
    cfg.mkdir(parents=True)
    (cfg / "CLAUDE.md").write_text("be nice")
    found = inventory("claude", None, tmp_path / "home")
    assert found == {"file:CLAUDE.md"}
    with pytest.raises(ForbiddenEnvironment):
        assert_allowed("vibe", found)
    with pytest.raises(ForbiddenEnvironment):
        assert_allowed("spec", found)


def test_vibe_rejects_anything():
    with pytest.raises(ForbiddenEnvironment):
        assert_allowed("vibe", {"plugin:superpowers"})
    assert_allowed("vibe", set())


def test_build_command_b3_flags():
    base = build_command("claude", "m", "medium", Path("p"))
    b3 = build_command("claude", "m", "medium", Path("p"), b3=True)
    assert "--safe-mode" in base and "--no-session-persistence" in base
    for flag in ("--safe-mode", "--no-session-persistence", "--setting-sources"):
        assert flag not in b3
    assert "" not in b3
    assert "--disable-slash-commands" not in b3 and "--strict-mcp-config" in b3
    # the b3 list is the base list with exactly those arguments removed, order kept, and the
    # settings value replaced by the cohort-model pin
    gone = {"--safe-mode", "--no-session-persistence", "--disable-slash-commands"}
    expect, it = [], iter(base)
    for a in it:
        if a == "--setting-sources":
            next(it)
        elif a == "--settings":
            next(it)
            expect += ["--settings", b3_claude_settings("m")]
        elif a not in gone:
            expect.append(a)
    assert b3 == expect
    assert build_command("codex", "m", "medium", Path("p"), b3=True) == build_command(
        "codex", "m", "medium", Path("p")
    )


def _init(**kw):
    ev = {
        "plugins": [
            {"name": "cc-plugin-privacy", "path": "builtin"},
            {"name": "superpowers", "path": "/x", "version": "7.0.2"},
        ],
        "skills": ["superpowers:tdd", "design"],
        "slash_commands": ["superpowers:tdd", "clear", "design"],
        "agents": ["Explore"],
        "mcp_servers": [],
    }
    ev.update(kw)
    return ev


def test_builtins_are_recorded_not_dropped():
    found = inventory("claude", _init(), Path("/nonexistent"))
    assert {"builtin:skill:design", "builtin:slash:clear", "builtin:agent:Explore"} <= found
    assert "builtin:plugin:cc-plugin-privacy" in found
    assert_allowed("spec", found)
    assert_allowed(
        "vibe", found - {"plugin:superpowers", "skill:superpowers:tdd", "slash:superpowers:tdd"}
    )


def test_builtin_name_without_builtin_plugin_is_reported():
    ev = _init(plugins=[], skills=["design"], slash_commands=[], agents=[])
    found = inventory("claude", ev, Path("/nonexistent"))
    assert found == {"skill:design"}
    with pytest.raises(ForbiddenEnvironment):
        assert_allowed("spec", found)


def test_extra_slash_command_and_agent_rejected():
    ev = _init(slash_commands=["clear", "my-cmd"], agents=["Explore", "evil"])
    found = inventory("claude", ev, Path("/nonexistent"))
    with pytest.raises(ForbiddenEnvironment) as e:
        assert_allowed("spec", found)
    assert {"slash:my-cmd", "agent:evil"} <= e.value.extra


def test_unknown_arm_is_value_error():
    with pytest.raises(ValueError):
        assert_allowed("sepc", set())


def test_assert_outside_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "h"))
    (tmp_path / "h" / "proj").mkdir(parents=True)
    with pytest.raises(ForbiddenEnvironment):
        assert_outside_home(tmp_path / "h" / "proj")
    assert_outside_home(tmp_path / "elsewhere")


def test_pinned_install_passes_and_checks_version_and_hash(
    tmp_path, accounts, plugin_src, pin_file
):
    env = prepare_home(
        "claude",
        "spec",
        tmp_path / "run",
        1,
        accounts_file=accounts,
        plugin_src=plugin_src,
        pin_file=pin_file,
    )
    home = Path(env["HOME"])
    cfg = Path(env["CLAUDE_CONFIG_DIR"])
    assert json.loads((cfg / "pin.json").read_text())["tree_sha256"] == tree_hash(plugin_src)
    assert_pinned(_init(), home, pin_file)
    with pytest.raises(ForbiddenEnvironment):  # version drift in the init event
        assert_pinned(
            _init(plugins=[{"name": "superpowers", "path": "/x", "version": "7.0.3"}]),
            home,
            pin_file,
        )
    inst = next((cfg / "plugins" / "cache").rglob("SKILL.md"))
    inst.write_text("tampered")  # copied tree changed after install
    with pytest.raises(ForbiddenEnvironment):
        assert_pinned(_init(), home, pin_file)


def test_install_refuses_source_that_does_not_match_the_pin(tmp_path, accounts, plugin_src):
    with pytest.raises(ForbiddenEnvironment):
        prepare_home(
            "claude", "spec", tmp_path / "run", 1, accounts_file=accounts, plugin_src=plugin_src
        )  # default pin hash is the real plugin's


def test_marketplace_points_at_local_dir_not_github(tmp_path, accounts, plugin_src, pin_file):
    env = prepare_home(
        "claude",
        "spec",
        tmp_path / "run",
        1,
        accounts_file=accounts,
        plugin_src=plugin_src,
        pin_file=pin_file,
    )
    plugins = Path(env["CLAUDE_CONFIG_DIR"]) / "plugins"
    text = (plugins / "known_marketplaces.json").read_text()
    assert "github" not in text and '"directory"' in text
    mkt = next((plugins / "marketplaces").iterdir())
    assert "github.com" not in (mkt / ".claude-plugin" / "marketplace.json").read_text()


@pytest.mark.live
@pytest.mark.parametrize("arm", ["spec", "vibe"])
def test_live_init_matches_arm(tmp_path, arm):
    """The production command (build_command b3=True) in a prepared home: allow-list + pin."""
    import subprocess

    src = Path(os.environ.get("B3_ACCOUNTS", ws.ACCOUNTS_FILE))
    if not src.is_file():
        pytest.skip("no accounts file (set B3_ACCOUNTS)")
    run = tmp_path / "run"
    env = prepare_home("claude", arm, run, 1, accounts_file=src)
    work = tmp_path / "work"
    work.mkdir()
    prompt = tmp_path / "prompt.txt"
    prompt.write_text("hi")
    cmd = build_command("claude", "claude-haiku-5-5", "low", prompt, b3=True)
    out = subprocess.run(
        [*cmd, "--max-turns", "1"],
        input="hi",
        check=False,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        cwd=work,
        timeout=300,
    ).stdout
    init = next(json.loads(x) for x in out.splitlines() if '"subtype":"init"' in x.replace(" ", ""))
    home = Path(env["HOME"])
    found = inventory("claude", init, home)
    assert_allowed(arm, found)
    if arm == "spec":
        assert "plugin:superpowers" in found
        assert any(x.startswith("skill:superpowers:") for x in found)
        assert_pinned(init, home)
    else:
        assert not any("superpowers" in x for x in found)


def test_agy_spec_home_installs_pinned_superpowers(tmp_path, monkeypatch):
    from sdlc_harness.b3 import homes

    calls = []
    monkeypatch.setattr(homes, "prepare_config", lambda *a, **k: {"HOME": str(tmp_path / "h")})
    monkeypatch.setattr(homes, "_agy", lambda args, home: calls.append(args) or "")
    monkeypatch.setattr(
        homes, "tree_hash", lambda p: homes.load_pin()["superpowers"]["tree_sha256"]
    )
    homes.prepare_home("agy", "spec", tmp_path, 1)
    assert calls and calls[0][:2] == ["plugin", "install"]
    assert calls[0][2].endswith(homes.load_pin()["superpowers"]["version"])


def test_agy_vibe_home_installs_nothing(tmp_path, monkeypatch):
    from sdlc_harness.b3 import homes

    calls = []
    monkeypatch.setattr(homes, "prepare_config", lambda *a, **k: {"HOME": str(tmp_path / "h")})
    monkeypatch.setattr(homes, "_agy", lambda args, home: calls.append(args) or "")
    homes.prepare_home("agy", "vibe", tmp_path, 1)
    assert calls == []


def test_agy_inventory_reads_plugin_list_and_skills(tmp_path, monkeypatch):
    import json

    from sdlc_harness.b3 import homes

    (tmp_path / ".gemini" / "skills" / "hf-cli").mkdir(parents=True)
    listing = [{"name": "superpowers", "version": "7.0.2", "enabled": True}]
    monkeypatch.setattr(homes, "_agy", lambda args, home: json.dumps(listing))
    found = homes.inventory("agy", None, tmp_path)
    assert "plugin:superpowers" in found and "skill:hf-cli" in found
    with pytest.raises(homes.ForbiddenEnvironment):
        homes.assert_allowed("spec", found)


def test_agy_pin_checked_from_plugin_list(tmp_path, monkeypatch):
    import json

    from sdlc_harness.b3 import homes

    monkeypatch.setattr(
        homes, "_agy", lambda args, home: json.dumps([{"name": "superpowers", "version": "6.4.2"}])
    )
    with pytest.raises(homes.ForbiddenEnvironment):
        homes.assert_pinned_agy(tmp_path)


def test_prepare_home_twice_is_safe_on_resume(tmp_path, monkeypatch):
    from sdlc_harness.b3 import homes

    monkeypatch.setattr(
        homes,
        "prepare_config",
        lambda *a, **k: {
            "HOME": str(tmp_path / "h"),
            "CLAUDE_CONFIG_DIR": str(tmp_path / "h" / ".claude"),
        },
    )
    src = tmp_path / "src"
    (src / "skills" / "x").mkdir(parents=True)
    (src / "skills" / "x" / "SKILL.md").write_text("x")
    monkeypatch.setattr(
        homes, "tree_hash", lambda p: homes.load_pin()["superpowers"]["tree_sha256"]
    )
    homes.prepare_home("claude", "spec", tmp_path, 1, plugin_src=src)
    homes.prepare_home("claude", "spec", tmp_path, 1, plugin_src=src)
