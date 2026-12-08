"""Account 2 (Max) stops being chosen once its weekly usage reaches the cap (owner 2026-11-28)."""

import io
import json
import logging
import urllib.error

import pytest

from sdlc_harness import claude_accounts as ca


class Clock:
    def __init__(self):
        self.t = 1000.0
        self.wall = 1_800_000_000.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.t

    def now(self) -> float:
        return self.wall

    def advance(self, s: float) -> None:
        self.t += s
        self.wall += s

    def sleep(self, s: float) -> None:
        self.slept.append(s)
        self.advance(s)


class Probe:
    def __init__(self, clock: Clock, util: float = 0.5, reset_in: float = 86400):
        self.clock = clock
        self.util = util
        self.reset_in = reset_in
        self.fail = False
        self.calls: list[int] = []

    def __call__(self, account: int) -> ca.Usage:
        self.calls.append(account)
        if self.fail:
            raise OSError("network down")
        return ca.Usage(self.util, self.clock.wall + self.reset_in, 0.1, None, "allowed")


def _state(clock, probe, caps=None):
    return ca.Cooldowns(
        cooldown_s=1800,
        clock=clock,
        sleep=clock.sleep,
        wall=clock.now,
        probe=probe,
        caps={2: 0.70} if caps is None else caps,
    )


def test_caps_from_env(monkeypatch):
    monkeypatch.delenv("SDLC_CLAUDE_WEEKLY_CAPS")
    assert ca.weekly_caps() == {}  # default: no cap (owner lifted Max's 0.70 on 2026-12-04)
    monkeypatch.setenv("SDLC_CLAUDE_WEEKLY_CAPS", "2=0.5, 1=0.9")
    assert ca.weekly_caps() == {1: 0.9, 2: 0.5}
    monkeypatch.setenv("SDLC_CLAUDE_WEEKLY_CAPS", "")
    assert ca.weekly_caps() == {}


def test_uncapped_account_is_never_probed(two_tokens):
    clock = Clock()
    probe = Probe(clock)
    st = _state(clock, probe)
    assert st.pick([1, 2]) == 1
    assert probe.calls == []


def test_capped_account_below_the_cap_is_used_and_the_probe_cached_5_min(two_tokens):
    clock = Clock()
    probe = Probe(clock, util=0.61)
    st = _state(clock, probe)
    st.hit(1)
    assert st.pick([1, 2]) == 2
    clock.advance(299)
    assert st.pick([1, 2]) == 2
    assert probe.calls == [2]
    clock.advance(2)
    assert st.pick([1, 2]) == 2
    assert probe.calls == [2, 2]


def test_capped_account_at_the_cap_is_unavailable_until_reset_rechecked_every_30_min(two_tokens):
    clock = Clock()
    probe = Probe(clock, util=0.70, reset_in=3 * 3600)
    st = _state(clock, probe)
    st.hit(1)
    assert st.pick([1, 2]) is None
    clock.advance(1799)
    assert st.pick([2]) is None and probe.calls == [2]  # held, not re-probed
    clock.advance(2)
    assert st.pick([2]) is None and probe.calls == [2, 2]  # re-probed after 30 min
    probe.util = 0.10  # the week reset
    clock.advance(1801)
    assert st.pick([2]) == 2


def test_hold_ends_at_the_weekly_reset_when_that_is_sooner(two_tokens):
    clock = Clock()
    probe = Probe(clock, util=0.95, reset_in=600)
    st = _state(clock, probe)
    assert st.pick([2]) is None
    probe.util = 0.0
    clock.advance(601)
    assert st.pick([2]) == 2


def test_probe_failure_holds_the_capped_account_5_min(two_tokens):
    clock = Clock()
    probe = Probe(clock)
    probe.fail = True
    st = _state(clock, probe)
    assert st.pick([2]) is None
    probe.fail = False
    clock.advance(299)
    assert st.pick([2]) is None and probe.calls == [2]
    clock.advance(2)
    assert st.pick([2]) == 2


def test_agents_wait_until_the_earliest_account_is_available(two_tokens):
    clock = Clock()
    probe = Probe(clock, util=0.9, reset_in=10 * 86400)
    st = _state(clock, probe)
    st.hit(1)  # Teams cooling 30 min, Max over its cap
    acc = ca.PreferredAccounts([1, 2], st)
    assert acc.current() == 1
    assert clock.slept == [pytest.approx(1800)]


def test_judges_raise_down_when_every_account_is_unavailable(two_tokens):
    clock = Clock()
    probe = Probe(clock, util=0.9)
    st = _state(clock, probe)
    st.hit(1)
    calls = []
    with pytest.raises(KeyError):
        ca.with_claude_account(
            calls.append, kind=lambda e: None, down=lambda: KeyError("down"), state=st
        )
    assert calls == []


def test_probe_is_logged_with_index_and_utilization_only(two_tokens, caplog):
    clock = Clock()
    st = _state(clock, Probe(clock, util=0.61))
    with caplog.at_level(logging.INFO):
        st.pick([2])
    assert "account 2" in caplog.text and "0.61" in caplog.text
    assert two_tokens[2] not in caplog.text


class _Resp:
    def __init__(self, headers):
        self.headers = headers

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return b"{}"


HEADERS = {
    "anthropic-ratelimit-unified-7d-utilization": "0.61",
    "anthropic-ratelimit-unified-7d-reset": "1800000000",
    "anthropic-ratelimit-unified-5h-utilization": "0.2",
    "anthropic-ratelimit-unified-5h-reset": "1799990000",
    "anthropic-ratelimit-unified-status": "allowed",
}


def test_probe_reads_the_rate_limit_headers_of_a_one_token_call(two_tokens, monkeypatch):
    seen = {}

    def urlopen(req, timeout):
        seen["auth"] = req.get_header("Authorization")
        seen["beta"] = req.get_header("Anthropic-beta")
        seen["body"] = json.loads(req.data)
        return _Resp(HEADERS)

    monkeypatch.setattr(ca.urllib.request, "urlopen", urlopen)
    u = ca.probe_usage(2)
    assert u == ca.Usage(0.61, 1800000000.0, 0.2, 1799990000.0, "allowed")
    assert seen["auth"] == f"Bearer {two_tokens[2]}"
    assert seen["beta"] == "oauth-2025-04-20"
    assert seen["body"]["max_tokens"] == 1


def test_probe_reads_headers_of_a_rejected_call_too(two_tokens, monkeypatch):
    def urlopen(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 429, "limited", HEADERS, io.BytesIO(b""))

    monkeypatch.setattr(ca.urllib.request, "urlopen", urlopen)
    assert ca.probe_usage(2).weekly == 0.61


def test_probe_without_the_weekly_header_fails(two_tokens, monkeypatch):
    monkeypatch.setattr(ca.urllib.request, "urlopen", lambda req, timeout: _Resp({}))
    with pytest.raises(ca.ProbeError) as e:
        ca.probe_usage(2)
    assert two_tokens[2] not in str(e.value)


def test_probe_reads_the_overall_reset_and_representative_claim(two_tokens, monkeypatch):
    headers = dict(HEADERS)
    headers["anthropic-ratelimit-unified-status"] = "rejected"
    headers["anthropic-ratelimit-unified-reset"] = "1799990000"
    headers["anthropic-ratelimit-unified-representative-claim"] = "five_hour"

    def urlopen(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 429, "limited", headers, io.BytesIO(b""))

    monkeypatch.setattr(ca.urllib.request, "urlopen", urlopen)
    u = ca.probe_usage(2)
    assert (u.status, u.reset, u.claim) == ("rejected", 1799990000.0, "five_hour")
