"""Shared fixtures: a tiny git repo shaped like ViPharmind's backend."""

import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

BACKEND_PYPROJECT = """[project]
name = "pkg-backend"
version = "0.0.0"
requires-python = ">=3.12"

[tool.pytest.ini_options]
testpaths = ["tests"]
markers = ["integration: needs Docker (run with -m integration)"]
addopts = ["-m", "not integration"]
"""

BASE_FILES = {
    "backend/pyproject.toml": BACKEND_PYPROJECT,
    "backend/src/pharma_agent/__init__.py": "",
    "backend/src/pharma_agent/api/__init__.py": "",
    "backend/src/pharma_agent/application/__init__.py": "",
    "backend/src/pharma_agent/domain/__init__.py": "",
    "backend/src/pharma_agent/infrastructure/__init__.py": "",
    "backend/tests/__init__.py": "",
}


@dataclass
class ToyRepo:
    path: Path

    def git(self, *args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(self.path), *args], check=True, text=True, capture_output=True
        )
        return result.stdout.strip()

    def commit(self, message: str, files: dict[str, str | None]) -> str:
        """Write (or delete, when the value is None) files and commit; return the sha."""
        for rel, content in files.items():
            target = self.path / rel
            if content is None:
                target.unlink()
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")


@pytest.fixture
def toy_repo(tmp_path: Path) -> ToyRepo:
    path = tmp_path / "toy"
    path.mkdir()
    repo = ToyRepo(path)
    repo.git("init", "-q", "-b", "main")
    repo.git("config", "user.email", "toy@example.com")
    repo.git("config", "user.name", "Toy")
    repo.git("config", "commit.gpgsign", "false")
    repo.commit("chore: scaffold", BASE_FILES)
    return repo


FAKE_CLAUDE_TOKEN = "sk-ant-oat01-test-token-not-real"


@pytest.fixture(autouse=True)
def fake_claude_token(tmp_path_factory, monkeypatch) -> str:
    """No test reads the owner's claude token: SDLC_CLAUDE_TOKEN_FILE points at a fake one."""
    path = tmp_path_factory.mktemp("claude-token") / "oauth-token"
    path.write_text(FAKE_CLAUDE_TOKEN + "\n")
    monkeypatch.setenv("SDLC_CLAUDE_TOKEN_FILE", str(path))
    monkeypatch.delenv("SDLC_CLAUDE_TOKEN_FILES", raising=False)
    monkeypatch.setenv(
        "SDLC_CLAUDE_WEEKLY_CAPS", ""
    )  # no usage probe (network) unless a test sets one
    from sdlc_harness import claude_accounts

    claude_accounts.POOL.reset()  # no cooldown leaks from one test into the next
    return FAKE_CLAUDE_TOKEN


TEAMS_TOKEN = "sk-ant-oat01-fake-teams"
MAX_TOKEN = "sk-ant-oat01-fake-max"


@pytest.fixture
def two_tokens(tmp_path, monkeypatch) -> dict[int, str]:
    """Two fake claude accounts: 1 = Teams (preferred), 2 = Max (fallback)."""
    d = tmp_path / "claude-tokens"
    d.mkdir()
    (d / "teams").write_text(TEAMS_TOKEN + "\n")
    (d / "max").write_text(MAX_TOKEN + "\n")
    monkeypatch.setenv("SDLC_CLAUDE_TOKEN_FILES", f"1={d / 'teams'},2={d / 'max'}")
    return {1: TEAMS_TOKEN, 2: MAX_TOKEN}
