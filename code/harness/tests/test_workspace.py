import tomllib
from pathlib import Path

import pytest

from sdlc_harness.workspace import (
    find_contaminants,
    prepare_config,
    strip_contaminants,
    write_back_credentials,
)

HIDDEN_NEW = "backend/tests/test_new.py"
HIDDEN_MOD = "backend/tests/test_old.py"


def _tree(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


@pytest.fixture
def host_uv(monkeypatch):
    monkeypatch.setattr(
        "sdlc_harness.workspace.host_uv_dirs",
        lambda: {"UV_CACHE_DIR": "/uv/cache", "UV_PYTHON_INSTALL_DIR": "/uv/python"},
    )


def test_prepare_config_claude_copies_nothing_and_carries_the_token(
    tmp_path, host_uv, fake_claude_token
):
    accounts = tmp_path / "accounts.toml"
    accounts.write_text("[claude]\n")  # the owner's login file is never read
    env = prepare_config("claude", tmp_path / "run", 1, accounts)
    home = tmp_path / "run" / "config" / "home"
    assert env == {
        "HOME": str(home),
        "UV_CACHE_DIR": "/uv/cache",
        "UV_PYTHON_INSTALL_DIR": "/uv/python",
        "CLAUDE_CONFIG_DIR": str(home / ".claude"),
        "CLAUDE_CODE_OAUTH_TOKEN": fake_claude_token,
    }
    assert _tree(tmp_path / "run" / "config") == []
    assert write_back_credentials("claude", tmp_path / "run", 1, accounts) is False


def test_claude_token_path_is_configurable_and_never_in_errors(tmp_path, monkeypatch):
    from sdlc_harness.workspace import MissingTokenError, claude_token

    tok = tmp_path / "tok"
    tok.write_text("  abc-123\n")
    monkeypatch.setenv("SDLC_CLAUDE_TOKEN_FILE", str(tok))
    assert claude_token() == "abc-123"
    tok.write_text("\n")
    with pytest.raises(MissingTokenError, match="empty"):
        claude_token()
    monkeypatch.setenv("SDLC_CLAUDE_TOKEN_FILE", str(tmp_path / "nope"))
    with pytest.raises(MissingTokenError, match="not readable"):
        claude_token()


def test_prepare_config_agy_copies_only_the_token(tmp_path, host_uv):
    src = tmp_path / "antigravity-cli"
    (src / "brain").mkdir(parents=True)
    (src / "antigravity-oauth-token").write_text("tok")
    (src / "settings.json").write_text("{}")
    accounts = tmp_path / "accounts.toml"
    accounts.write_text(f'[agy]\n1 = "{src}"\n')
    env = prepare_config("agy", tmp_path / "run", 1, accounts)
    config = tmp_path / "run" / "config"
    assert env["HOME"] == str(config / "home")
    assert _tree(config) == [
        "home/.gemini/antigravity-cli/antigravity-oauth-token",
    ]


def test_prepare_config_codex_direct_copies_only_auth_json(tmp_path, host_uv):
    src = tmp_path / "codex"
    (src / "sessions").mkdir(parents=True)
    for name in ("auth.json", "config.toml", "history.jsonl", "AGENTS.md"):
        (src / name).write_text("x")
    accounts = tmp_path / "accounts.toml"
    accounts.write_text(f'[codex]\n2 = "{src}"\n')
    prepare_config("codex", tmp_path / "run", 2, accounts)
    assert _tree(tmp_path / "run" / "config") == [
        "home/.codex/auth.json",
        "home/.codex/config.toml",
    ]
    config = tomllib.loads((tmp_path / "run/config/home/.codex/config.toml").read_text())
    assert "model_provider" not in config and "web_search" not in config
    assert config["project_doc_max_bytes"] == 0
    assert config["skills"] == {"bundled": {"enabled": False}, "include_instructions": False}
    features = config["features"]
    assert features["memories"] is False and features["plugins"] is False
    assert features["apps"] is False
    for stock in ("browser_use", "computer_use", "in_app_browser", "image_generation"):
        assert stock not in features  # stock tools stay as shipped (ruling R11)
    assert "model_reasoning_effort" not in config  # only the command line sets it


def test_prepare_config_is_identical_for_two_attempts(tmp_path, host_uv):
    src = tmp_path / "antigravity-cli"
    src.mkdir()
    (src / "antigravity-oauth-token").write_text("tok")
    accounts = tmp_path / "accounts.toml"
    accounts.write_text(f'[agy]\n1 = "{src}"\n')
    for agent_runs in ("r1", "r2"):
        prepare_config("agy", tmp_path / agent_runs, 1, accounts)
    one, two = tmp_path / "r1" / "config", tmp_path / "r2" / "config"
    assert _tree(one) == _tree(two)
    assert all((one / f).read_bytes() == (two / f).read_bytes() for f in _tree(one))


def test_prepare_config_file_sources(tmp_path, host_uv):
    (tmp_path / "creds-acct1.json").write_text("{}")
    (tmp_path / "auth-acct2.json").write_text("{}")
    (tmp_path / "tok").write_text("t")
    accounts = tmp_path / "accounts.toml"
    accounts.write_text(
        f'[codex]\n2 = "{tmp_path / "auth-acct2.json"}"\n[agy]\n3 = "{tmp_path / "tok"}"\n'
    )
    prepare_config("codex", tmp_path / "r2", 2, accounts)
    prepare_config("agy", tmp_path / "r3", 3, accounts)
    assert "home/.codex/auth.json" in _tree(tmp_path / "r2/config")
    assert "home/.gemini/antigravity-cli/antigravity-oauth-token" in _tree(tmp_path / "r3/config")


def test_unknown_account_is_an_error(tmp_path, host_uv):
    accounts = tmp_path / "accounts.toml"
    accounts.write_text("[codex]\n")
    with pytest.raises(KeyError, match="no codex account 7"):
        prepare_config("codex", tmp_path / "run", 7, accounts)


CONTAMINANTS = {
    "docs/superpowers/specs/2026-01-01-thing-design.md": "spec",
    "backend/docs/superpowers/plans/2026-01-02-thing.md": "plan",
    "frontend/docs/superpowers/notes.md": "x",
    "skills-lock.json": "{}",
    "backend/skills-lock.json": "{}",
    "AGENTS.md": "a",
    "backend/CLAUDE.md": "c",
    "frontend/GEMINI.md": "g",
    ".claude/settings.json": "{}",
    ".agents/skills/x/SKILL.md": "s",
    "backend/.codex/config.toml": "",
    ".gemini/settings.json": "{}",
}
KEPT = {
    "docs/specs/keep.md": "k",
    "backend/src/pharma_agent/domain/superpowersish.py": "Z = 1\n",
}


def test_find_contaminants_ignores_git_and_venv(tmp_path):
    (tmp_path / ".venv/lib/superpowers").mkdir(parents=True)
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git/CLAUDE.md").write_text("x")
    assert find_contaminants(tmp_path) == []
    (tmp_path / "x/superpowers/plans").mkdir(parents=True)
    assert find_contaminants(tmp_path) == ["x/superpowers"]


def test_prepare_config_rejects_non_path_accounts(tmp_path, host_uv):
    accounts = tmp_path / "accounts.toml"
    accounts.write_text('[codex]\n1 = { base_url = "http://localhost:8317/v1" }\n')
    with pytest.raises(TypeError):
        prepare_config("codex", tmp_path / "run", 1, accounts)


def test_strip_contaminants_is_case_insensitive_and_covers_editor_files(tmp_path):
    for rel in (
        "Agents.md",
        "sub/claude.MD",
        "gemini.md",
        ".cursorrules",
        ".windsurfrules",
        ".Cursor/rules/x.mdc",
        ".windsurf/rules.md",
        ".github/copilot-instructions.md",
        "a/Docs/SuperPowers/plans/p.md",
        "Skills-Lock.json",
        ".Claude/settings.json",
        "keep/readme.md",
        ".github/workflows/ci.yml",
    ):
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x")
    removed = strip_contaminants(tmp_path)
    assert find_contaminants(tmp_path) == []
    assert len(removed) == 11
    assert (tmp_path / "keep/readme.md").exists()
    assert (tmp_path / ".github/workflows/ci.yml").exists()
    assert not (tmp_path / ".github/copilot-instructions.md").exists()


def _creds_world(tmp_path, agent="codex"):
    name = {"codex": "auth.json", "agy": "antigravity-oauth-token"}
    src = tmp_path / "src"
    src.mkdir()
    (src / name[agent]).write_text("old")
    (src / name[agent]).chmod(0o600)
    accounts = tmp_path / "accounts.toml"
    accounts.write_text(f'[{agent}]\n1 = "{src}"\n')
    return src / name[agent], accounts


@pytest.mark.parametrize("agent", ["codex", "agy"])
def test_write_back_copies_a_rotated_token(tmp_path, host_uv, agent):
    source, accounts = _creds_world(tmp_path, agent)
    prepare_config(agent, tmp_path / "run", 1, accounts)
    (tmp_path / "run").glob("config/home/**/*")
    cred = next(p for p in (tmp_path / "run/config/home").rglob(source.name))
    cred.write_text('{"t": "new"}')
    assert write_back_credentials(agent, tmp_path / "run", 1, accounts) is True
    assert source.read_text() == '{"t": "new"}'
    assert source.stat().st_mode & 0o777 == 0o600
    assert [p.name for p in source.parent.iterdir()] == [source.name]  # no temp file left


def test_write_back_skips_unchanged_and_missing(tmp_path, host_uv):
    source, accounts = _creds_world(tmp_path)
    prepare_config("codex", tmp_path / "run", 1, accounts)
    assert write_back_credentials("codex", tmp_path / "run", 1, accounts) is False
    source.write_text("someone else rotated")  # unchanged copy must not clobber a newer source
    assert write_back_credentials("codex", tmp_path / "run", 1, accounts) is False
    assert source.read_text() == "someone else rotated"
    assert write_back_credentials("codex", tmp_path / "never", 1, accounts) is False


def _run_cred(tmp_path):
    return next((tmp_path / "run/config/home").rglob("auth.json"))


def test_write_back_is_compare_and_swap(tmp_path, host_uv, caplog):
    source, accounts = _creds_world(tmp_path)
    prepare_config("codex", tmp_path / "run", 1, accounts)
    _run_cred(tmp_path).write_text('{"t": "mine"}')
    source.write_text('{"t": "theirs"}')  # another unit already wrote back a newer token
    assert write_back_credentials("codex", tmp_path / "run", 1, accounts) is False
    assert source.read_text() == '{"t": "theirs"}'
    assert "mine" not in caplog.text and "theirs" not in caplog.text


@pytest.mark.parametrize("bad", ["", "  \n", "not json"])
def test_write_back_needs_non_empty_json(tmp_path, host_uv, bad):
    source, accounts = _creds_world(tmp_path)
    prepare_config("codex", tmp_path / "run", 1, accounts)
    _run_cred(tmp_path).write_text(bad)
    assert write_back_credentials("codex", tmp_path / "run", 1, accounts) is False
    assert source.read_text() == "old"


def test_write_back_follows_a_symlinked_source(tmp_path, host_uv):
    real = tmp_path / "real.json"
    real.write_text("old")
    real.chmod(0o600)
    link = tmp_path / "link.json"
    link.symlink_to(real)
    accounts = tmp_path / "accounts.toml"
    accounts.write_text(f'[codex]\n1 = "{link}"\n')
    prepare_config("codex", tmp_path / "run", 1, accounts)
    _run_cred(tmp_path).write_text('{"t": 1}')
    assert write_back_credentials("codex", tmp_path / "run", 1, accounts) is True
    assert link.is_symlink() and real.read_text() == '{"t": 1}'


def test_agents_md_is_stripped_only_at_root(tmp_path):
    for rel in ("agents.md", "docs/agents.md", "docs/AGENTS.md", "CLAUDE.md", "docs/Claude.md"):
        f = tmp_path / rel
        f.parent.mkdir(exist_ok=True)
        f.write_text("x")
    assert find_contaminants(tmp_path) == ["CLAUDE.md", "agents.md", "docs/Claude.md"]
