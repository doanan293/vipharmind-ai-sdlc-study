"""Two claude subscriptions: tokens per account, preferred-first choice with a cooldown."""

import logging
import threading

import pytest

from sdlc_harness import claude_accounts as ca
from sdlc_harness.workspace import (
    MissingTokenError,
    claude_accounts,
    claude_token,
    claude_token_files,
)


class Clock:
    def __init__(self):
        self.t = 1000.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.slept.append(s)
        self.t += s


def _state(clock: Clock, cooldown_s: float = 1800.0) -> ca.Cooldowns:
    return ca.Cooldowns(cooldown_s=cooldown_s, clock=clock, sleep=clock.sleep)


def test_token_per_account_from_env_mapping(two_tokens):
    assert claude_accounts() == [1, 2]
    assert claude_token(1) == two_tokens[1]
    assert claude_token(2) == two_tokens[2]
    assert claude_token() == two_tokens[1]  # the preferred account


def test_missing_account_file_is_skipped(two_tokens, tmp_path):
    claude_token_files()[1].unlink()
    assert claude_accounts() == [2]
    assert claude_token() == two_tokens[2]
    with pytest.raises(MissingTokenError) as e:
        claude_token(1)
    assert two_tokens[2] not in str(e.value)
    with pytest.raises(MissingTokenError):
        claude_token(3)  # not configured


def test_default_files_bao_thinh_teams_then_max(tmp_path, monkeypatch):
    monkeypatch.delenv("SDLC_CLAUDE_TOKEN_FILE")
    monkeypatch.setenv("HOME", str(tmp_path))
    cfg = tmp_path / ".config" / "claude"
    cfg.mkdir(parents=True)
    (cfg / "oauth-token").write_text("max-tok\n")
    assert claude_token_files() == {
        1: cfg / "oauth-token-bao",
        2: cfg / "oauth-token-thinh",
        3: cfg / "oauth-token-sun",
        4: cfg / "oauth-token",
    }
    assert claude_accounts() == [4] and claude_token() == "max-tok"  # Max only: as before
    (cfg / "oauth-token-sun").write_text("teams-tok\n")
    assert claude_accounts() == [3, 4] and claude_token() == "teams-tok"
    (cfg / "oauth-token-thinh").write_text("thinh-tok\n")
    assert claude_accounts() == [2, 3, 4] and claude_token() == "thinh-tok"
    (cfg / "oauth-token-bao").write_text("bao-tok\n")
    assert claude_accounts() == [1, 2, 3, 4] and claude_token() == "bao-tok"


def test_token_files_env_expands_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("SDLC_CLAUDE_TOKEN_FILES", "2=~/b, 1=~/a")
    assert claude_token_files() == {1: tmp_path / "a", 2: tmp_path / "b"}


def test_prepare_config_uses_the_accounts_token(two_tokens, tmp_path, monkeypatch):
    from sdlc_harness import workspace

    monkeypatch.setattr(workspace, "host_uv_dirs", dict)
    assert (
        workspace.prepare_config("claude", tmp_path / "a", 2)["CLAUDE_CODE_OAUTH_TOKEN"]
        == (two_tokens[2])
    )
    assert (
        workspace.prepare_config("claude", tmp_path / "b", 1)["CLAUDE_CODE_OAUTH_TOKEN"]
        == (two_tokens[1])
    )


def test_preferred_first_with_cooldown(two_tokens):
    clock = Clock()
    st = _state(clock)
    acc = ca.PreferredAccounts([1, 2], st)
    assert acc.current() == 1
    acc.hit(1)
    assert acc.current() == 2
    clock.t += 1799
    assert acc.current() == 2
    clock.t += 2
    assert acc.current() == 1  # Teams retried once its cooldown is over
    assert clock.slept == []


def test_all_cooling_down_sleeps_until_the_earliest_ends(two_tokens):
    clock = Clock()
    st = _state(clock, cooldown_s=100)
    acc = ca.PreferredAccounts([1, 2], st)
    acc.hit(1)
    clock.t += 30
    acc.hit(2)
    assert acc.current() == 1
    assert clock.slept == [pytest.approx(70)]


def test_cooldown_is_configurable_by_env(monkeypatch):
    monkeypatch.setenv("SDLC_CLAUDE_COOLDOWN_S", "5")
    clock = Clock()
    st = ca.Cooldowns(clock=clock, sleep=clock.sleep)
    st.hit(1)
    assert st.pick([1, 2]) == 2
    clock.t += 6
    assert st.pick([1, 2]) == 1


def test_no_fixed_cooldown_by_default(monkeypatch):
    monkeypatch.delenv("SDLC_CLAUDE_COOLDOWN_S", raising=False)
    assert ca.Cooldowns().cooldown() is None  # the reset is probed instead


def test_fallback_retries_the_next_account_at_once_and_shares_the_cooldown(two_tokens):
    clock = Clock()
    st = _state(clock)
    calls = []

    def call(a: int) -> str:
        calls.append(a)
        if a == 1:
            raise RuntimeError("quota")
        return f"ok{a}"

    def kind(e: BaseException) -> str | None:
        return "quota" if str(e) == "quota" else None

    assert ca.with_claude_account(call, kind=kind, down=lambda: KeyError, state=st) == "ok2"
    assert calls == [1, 2]
    calls.clear()
    assert ca.with_claude_account(call, kind=kind, down=lambda: KeyError, state=st) == "ok2"
    assert calls == [2]  # account 1 still cooling down: not tried again
    assert st.usage() == {2: 2}
    assert clock.slept == []


def test_fallback_raises_only_when_every_account_is_out(two_tokens):
    clock = Clock()
    st = _state(clock)

    def call(a: int) -> str:
        raise RuntimeError(f"quota {a}")

    with pytest.raises(RuntimeError, match="quota 2"):
        ca.with_claude_account(call, kind=lambda e: "quota", down=lambda: KeyError(), state=st)
    # every account cooling down: the caller's own "down" error, nothing is started
    with pytest.raises(KeyError):
        ca.with_claude_account(call, kind=lambda e: "quota", down=lambda: KeyError(), state=st)
    assert clock.slept == []


def test_other_errors_are_not_retried(two_tokens):
    st = _state(Clock())
    calls = []

    def call(a: int) -> str:
        calls.append(a)
        raise ValueError("boom")

    with pytest.raises(ValueError):
        ca.with_claude_account(call, kind=lambda e: None, down=lambda: KeyError(), state=st)
    assert calls == [1]


def test_auth_error_falls_back_and_logs_the_index_only(two_tokens, caplog):
    st = _state(Clock())

    def call(a: int) -> str:
        if a == 1:
            raise RuntimeError("auth")
        return claude_token(a)

    with caplog.at_level(logging.WARNING):
        out = ca.with_claude_account(
            call, kind=lambda e: "auth", down=lambda: KeyError(), state=st, what="checker"
        )
    assert out == two_tokens[2]
    assert "account 1" in caplog.text and "auth" in caplog.text
    assert two_tokens[1] not in caplog.text and two_tokens[2] not in caplog.text


def test_default_candidates_are_the_accounts_with_a_token(two_tokens):
    claude_token_files()[1].unlink()
    seen = []
    ca.with_claude_account(lambda a: seen.append(a), kind=lambda e: None, down=KeyError)
    assert seen == [2]


def test_pool_is_thread_safe():
    clock = Clock()
    st = _state(clock)
    errors = []

    def work():
        try:
            for _ in range(200):
                st.hit(1)
                assert st.pick([1, 2]) == 2
                st.record(2)
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    ts = [threading.Thread(target=work) for _ in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert errors == [] and st.usage() == {2: 1600}


# Out of quota: probe the account's reset instead of a fixed 30 min (no network: a fake probe).

WALL0 = 1_800_000_000.0


class WallClock(Clock):
    def wall(self) -> float:
        return WALL0 + self.t - 1000.0


class ResetProbe:
    def __init__(self, usage=None, fail=False, delay=0.0):
        self.usage = usage
        self.fail = fail
        self.delay = delay
        self.calls: list[int] = []

    def __call__(self, account: int) -> ca.Usage:
        self.calls.append(account)
        if self.delay:
            import time

            time.sleep(self.delay)
        if self.fail:
            raise ca.ProbeError("no weekly utilization in the response (HTTP 500)")
        return self.usage


def _probed(clock: WallClock, probe) -> ca.Cooldowns:
    return ca.Cooldowns(clock=clock, sleep=clock.sleep, wall=clock.wall, probe=probe, caps={})


def _wake(st: ca.Cooldowns, account: int) -> float:
    return st._until[account] - st.clock()


@pytest.fixture
def no_fixed_cooldown(monkeypatch):
    monkeypatch.delenv("SDLC_CLAUDE_COOLDOWN_S", raising=False)


def test_five_hour_window_full_waits_until_the_5h_reset(no_fixed_cooldown, caplog, monkeypatch):
    monkeypatch.setattr(
        ca, "MAX_WAKE_S", 6 * 3600.0
    )  # the reset logic, without the 15-min re-probe cap
    clock = WallClock()
    u = ca.Usage(
        0.4, WALL0 + 3 * 86400, 1.0, WALL0 + 2 * 3600, "rejected", WALL0 + 2 * 3600, "five_hour"
    )
    st = _probed(clock, ResetProbe(u))
    with caplog.at_level(logging.INFO):
        st.hit(1)
    assert _wake(st, 1) == pytest.approx(2 * 3600 + 30)
    assert "account 1" in caplog.text and "rejected" in caplog.text
    assert st.pick([1, 2]) == 2
    clock.t += 2 * 3600 + 31
    assert st.pick([1, 2]) == 1


def test_weekly_window_full_waits_until_the_7d_reset(no_fixed_cooldown, monkeypatch):
    monkeypatch.setattr(
        ca, "MAX_WAKE_S", 6 * 3600.0
    )  # the reset logic, without the 15-min re-probe cap
    clock = WallClock()
    u = ca.Usage(
        1.0, WALL0 + 4 * 3600, 0.3, WALL0 + 1800, "rejected", WALL0 + 4 * 3600, "seven_day"
    )
    st = _probed(clock, ResetProbe(u))
    st.hit(1)
    assert _wake(st, 1) == pytest.approx(4 * 3600 + 30)


def test_both_windows_full_waits_for_the_weekly_one(no_fixed_cooldown, monkeypatch):
    monkeypatch.setattr(
        ca, "MAX_WAKE_S", 6 * 3600.0
    )  # the reset logic, without the 15-min re-probe cap
    clock = WallClock()
    u = ca.Usage(1.0, WALL0 + 5 * 3600, 1.0, WALL0 + 3600, "rejected")
    st = _probed(clock, ResetProbe(u))
    st.hit(1)
    assert _wake(st, 1) == pytest.approx(5 * 3600 + 30)


def test_rejected_without_full_window_uses_the_representative_claim(no_fixed_cooldown, monkeypatch):
    monkeypatch.setattr(
        ca, "MAX_WAKE_S", 6 * 3600.0
    )  # the reset logic, without the 15-min re-probe cap
    clock = WallClock()
    u = ca.Usage(0.5, WALL0 + 9000, 0.9, WALL0 + 3000, "rejected", WALL0 + 3000, "five_hour")
    st = _probed(clock, ResetProbe(u))
    st.hit(1)
    assert _wake(st, 1) == pytest.approx(3030)


def test_probe_failure_or_allowed_cools_down_5_min(no_fixed_cooldown):
    clock = WallClock()
    st = _probed(clock, ResetProbe(fail=True))
    st.hit(1)
    assert _wake(st, 1) == pytest.approx(300)
    allowed = ca.Usage(0.2, WALL0 + 86400, 0.5, WALL0 + 3600, "allowed")
    st = _probed(clock, ResetProbe(allowed))
    st.hit(1)  # a transient 429: the account still has quota
    assert _wake(st, 1) == pytest.approx(300)


def test_wake_is_clamped_to_1_min_and_6_hours(no_fixed_cooldown, monkeypatch):
    monkeypatch.setattr(
        ca, "MAX_WAKE_S", 6 * 3600.0
    )  # the reset logic, without the 15-min re-probe cap
    clock = WallClock()
    soon = ca.Usage(0.2, WALL0 + 86400, 1.0, WALL0 - 100, "rejected")  # reset already past
    st = _probed(clock, ResetProbe(soon))
    st.hit(1)
    assert _wake(st, 1) == pytest.approx(60)
    far = ca.Usage(1.0, WALL0 + 3 * 86400, 0.2, WALL0 + 3600, "rejected")
    st = _probed(clock, ResetProbe(far))
    st.hit(1)
    assert _wake(st, 1) == pytest.approx(6 * 3600)


def test_many_workers_out_of_quota_at_once_probe_once(no_fixed_cooldown, monkeypatch):
    monkeypatch.setattr(
        ca, "MAX_WAKE_S", 6 * 3600.0
    )  # the reset logic, without the 15-min re-probe cap
    clock = WallClock()
    u = ca.Usage(0.4, WALL0 + 86400, 1.0, WALL0 + 3600, "rejected")
    probe = ResetProbe(u, delay=0.05)
    st = _probed(clock, probe)
    ts = [threading.Thread(target=st.hit, args=(1,)) for _ in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert probe.calls == [1]
    assert _wake(st, 1) == pytest.approx(3630)


def test_waiting_for_every_account_wakes_at_the_earliest_reset(
    two_tokens, no_fixed_cooldown, monkeypatch
):
    monkeypatch.setattr(
        ca, "MAX_WAKE_S", 6 * 3600.0
    )  # the reset logic, without the 15-min re-probe cap
    clock = WallClock()
    resets = {1: 7200.0, 2: 3600.0}

    def probe(a):
        return ca.Usage(0.3, WALL0 + 86400, 1.0, WALL0 + resets[a], "rejected")

    st = _probed(clock, probe)
    st.hit(1)
    st.hit(2)
    assert ca.PreferredAccounts([1, 2], st).current() == 2
    assert clock.slept == [pytest.approx(3630)]


def test_reset_probe_never_logs_the_token(two_tokens, no_fixed_cooldown, caplog):
    clock = WallClock()
    st = _probed(clock, ResetProbe(fail=True))
    with caplog.at_level(logging.INFO):
        st.hit(1)
    assert "account 1" in caplog.text
    assert two_tokens[1] not in caplog.text


def test_a_reported_reset_hours_away_is_probed_again_after_15_minutes(no_fixed_cooldown):
    """Seen 2026-11-28: an account reported reset 21:30 at 17:09 but had quota again by 18:40."""
    clock = WallClock()
    u = ca.Usage(
        0.4, WALL0 + 3 * 86400, 1.0, WALL0 + 4 * 3600, "rejected", WALL0 + 4 * 3600, "five_hour"
    )
    st = _probed(clock, ResetProbe(u))
    st.hit(1)
    assert _wake(st, 1) == pytest.approx(15 * 60)
