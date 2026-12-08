"""Which claude subscription a session uses (owner, 2026-11-28): preferred first.

Account 1 (Teams, a 5-hour usage window) is used whenever it has quota; account 2 (Max) is the
fallback. An account that ran out of quota is probed (the 1-token call below) for the reset that
restores it: 5-hour reset if only that window is full, 7-day reset if the weekly one is; it cools
down until then + 30 s (clamped to 1 min..15 min, then probed again: a reported reset was seen hours late), or 5 min when the probe fails or says allowed (a
transient 429). Concurrent hits on one account probe once. A rejected login cools down 30 min.
`SDLC_CLAUDE_COOLDOWN_S` set: a fixed cooldown of that many seconds instead (no probe). The cooldowns are
process-wide (`POOL`): agent turns and judge sessions of one process share them, since they
draw on the same subscriptions. Accounts are only ever named by index, never by token.

Weekly cap: a capped account (`SDLC_CLAUDE_WEEKLY_CAPS`, e.g. "4=0.70"; default none: the owner
lifted Max's 70% cap on 2026-12-04, it had been kept for the owner's own work since 2026-11-28) is
probed before it is chosen
(a 1-token call; its rate-limit headers give the 7-day utilization; cached 5 min). At or over
the cap it is unavailable until its weekly reset, re-probed every 30 min; a failed probe holds
it 5 min (fail safe). A session already running is never stopped: the cap applies to the
next choice.
"""

import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from sdlc_harness.workspace import claude_accounts, claude_token, claude_token_files

log = logging.getLogger(__name__)

COOLDOWN_ENV = "SDLC_CLAUDE_COOLDOWN_S"
DEFAULT_COOLDOWN_S = 1800.0
WEEKLY_CAPS_ENV = "SDLC_CLAUDE_WEEKLY_CAPS"
DEFAULT_WEEKLY_CAPS: dict[int, float] = {}  # owner 2026-12-04: Max (4) no longer capped at 0.70
PROBE_CACHE_S = 300.0  # a probe below the cap is trusted this long
OVER_CAP_RECHECK_S = 1800.0  # over the cap: re-probe this often until the weekly reset
PROBE_FAIL_HOLD_S = 300.0  # a failed probe holds the capped account this long
RESET_MARGIN_S = 30.0  # out of quota: wake this long after the reported reset
MIN_WAKE_S = 60.0
MAX_WAKE_S = (
    15 * 60.0
)  # re-probe at least every 15 min: reported resets can be late (B3 2026-11-28)
UNKNOWN_RESET_S = 300.0  # out of quota but the probe failed or said allowed
PROBE_URL = "https://api.anthropic.com/v1/messages"
PROBE_MODEL = "claude-haiku-5-5"
_H = "anthropic-ratelimit-unified-"


def weekly_caps() -> dict[int, float]:
    """account -> weekly utilization cap (0..1) from SDLC_CLAUDE_WEEKLY_CAPS ("2=0.70");
    unset: the default (none since 2026-12-04); empty: no caps."""
    spec = os.environ.get(WEEKLY_CAPS_ENV)
    if spec is None:
        return dict(DEFAULT_WEEKLY_CAPS)
    caps = {}
    for part in spec.split(","):
        if part.strip():
            k, _, v = part.partition("=")
            caps[int(k)] = float(v)
    return dict(sorted(caps.items()))


@dataclass(frozen=True)
class Usage:
    weekly: float  # 7-day utilization, 0..1
    weekly_reset: float | None  # unix time
    five_hour: float | None
    five_hour_reset: float | None
    status: str | None
    reset: float | None = None  # anthropic-ratelimit-unified-reset (unix time)
    claim: str | None = None  # representative-claim: "five_hour" / "seven_day" / ...


class ProbeError(RuntimeError):
    """The usage probe gave no weekly utilization (the message never holds the token)."""


def _num(headers, name: str) -> float | None:
    v = headers.get(_H + name)
    try:
        return float(v) if v is not None else None
    except ValueError:
        return None


def probe_usage(account: int, timeout_s: float = 30.0) -> Usage:
    """The account's subscription usage from the headers of a 1-token Haiku call."""
    body = {
        "model": PROBE_MODEL,
        "max_tokens": 1,
        "system": "You are Claude Code, Anthropic's official CLI for Claude.",
        "messages": [{"role": "user", "content": "hi"}],
    }
    req = urllib.request.Request(
        PROBE_URL,
        data=json.dumps(body).encode(),
        method="POST",
        headers={
            "Authorization": f"Bearer {claude_token(account)}",
            "anthropic-beta": "oauth-2025-04-20",
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            headers = resp.headers
            resp.read()
    except urllib.error.HTTPError as e:  # a rejected call (429) still reports the usage
        headers = e.headers
        code: int | None = e.code
    else:
        code = None
    weekly = _num(headers, "7d-utilization")
    if weekly is None:
        raise ProbeError(f"no weekly utilization in the response (HTTP {code or 200})")
    return Usage(
        weekly,
        _num(headers, "7d-reset"),
        _num(headers, "5h-utilization"),
        _num(headers, "5h-reset"),
        headers.get(_H + "status"),
        _num(headers, "reset"),
        headers.get(_H + "representative-claim"),
    )


def restoring_reset(u: Usage) -> float | None:
    """The unix time the earliest reset that restores an out-of-quota account happens, or None
    when the probe says it still has quota (or names no reset)."""
    weekly_full = u.weekly >= 1.0
    five_full = u.five_hour is not None and u.five_hour >= 1.0
    if not (u.status == "rejected" or weekly_full or five_full):
        return None
    if weekly_full:
        return u.weekly_reset or u.reset
    if five_full:
        return u.five_hour_reset or u.reset
    by_claim = {"five_hour": u.five_hour_reset, "seven_day": u.weekly_reset}
    return by_claim.get(u.claim or "") or u.reset


class Cooldowns:
    """Thread-safe out-of-quota marks per account, and how many sessions each account ran."""

    def __init__(
        self,
        cooldown_s: float | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        wall: Callable[[], float] = time.time,
        probe: Callable[[int], Usage] = probe_usage,
        caps: Mapping[int, float] | None = None,
    ):
        self.cooldown_s = cooldown_s
        self.clock = clock
        self.sleep = sleep
        self.wall = wall
        self.probe = probe
        self.caps = caps
        self.lock = threading.Lock()
        self._until: dict[int, float] = {}  # out of quota / logged out until (clock)
        self._held: dict[int, float] = {}  # over the weekly cap or probe failed until (clock)
        self._cap_ok: dict[int, float] = {}  # under the weekly cap, trusted until (clock)
        self._probe_locks: dict[int, threading.Lock] = {}
        self._usage: Counter[int] = Counter()

    def reset(self) -> None:
        with self.lock:
            self._until.clear()
            self._held.clear()
            self._cap_ok.clear()
            self._usage.clear()

    def _caps(self) -> Mapping[int, float]:
        return self.caps if self.caps is not None else weekly_caps()

    def _within_cap(self, account: int) -> bool:
        """An uncapped account, or a capped one whose weekly usage (probed, cached) is under
        its cap. One probe per account at a time; other threads wait for its answer."""
        cap = self._caps().get(account)
        if cap is None:
            return True
        with self.lock:
            plock = self._probe_locks.setdefault(account, threading.Lock())
        with plock:
            with self.lock:
                now = self.clock()
                if self._held.get(account, 0.0) > now:
                    return False
                if self._cap_ok.get(account, 0.0) > now:
                    return True
            try:
                u = self.probe(account)
            except Exception as e:  # noqa: BLE001 - fail safe: never overspend the capped account
                with self.lock:
                    self._held[account] = self.clock() + PROBE_FAIL_HOLD_S
                log.warning(
                    "claude account %d: usage probe failed (%s); unavailable for %.0fs",
                    account,
                    type(e).__name__,
                    PROBE_FAIL_HOLD_S,
                )
                return False
            log.info(
                "claude account %d: weekly usage %.2f (cap %.2f), 5-hour %s, status %s",
                account,
                u.weekly,
                cap,
                "?" if u.five_hour is None else f"{u.five_hour:.2f}",
                u.status,
            )
            with self.lock:
                now = self.clock()
                if u.weekly < cap:
                    self._cap_ok[account] = now + PROBE_CACHE_S
                    return True
                to_reset = (u.weekly_reset - self.wall()) if u.weekly_reset else 0.0
                hold = min(OVER_CAP_RECHECK_S, to_reset) if to_reset > 0 else OVER_CAP_RECHECK_S
                self._held[account] = now + hold
                self._cap_ok.pop(account, None)
            log.warning(
                "claude account %d: weekly usage %.2f >= cap %.2f; not used (re-probe in %.0fs)",
                account,
                u.weekly,
                cap,
                hold,
            )
            return False

    def cooldown(self) -> float | None:
        """A fixed out-of-quota cooldown (the argument or SDLC_CLAUDE_COOLDOWN_S), or None: the
        account's reset is probed."""
        if self.cooldown_s is not None:
            return self.cooldown_s
        env = os.environ.get(COOLDOWN_ENV)
        return float(env) if env else None

    def _wake_after(self, account: int) -> tuple[float, str]:
        """Seconds until a probed out-of-quota account has quota again, and the probe status."""
        try:
            u = self.probe(account)
        except Exception as e:  # noqa: BLE001 - unknown reset: retry soon
            return UNKNOWN_RESET_S, f"probe failed ({type(e).__name__})"
        reset = restoring_reset(u)
        if reset is None:
            return UNKNOWN_RESET_S, str(u.status)
        wake = reset + RESET_MARGIN_S - self.wall()
        return min(MAX_WAKE_S, max(MIN_WAKE_S, wake)), str(u.status)

    def pick(self, accounts: Sequence[int], exclude: Sequence[int] = ()) -> int | None:
        """The first account (in index order) not in `exclude`, not cooling down and within
        its weekly cap."""
        for a in sorted(accounts):
            if a in exclude:
                continue
            with self.lock:
                if self._until.get(a, 0.0) > self.clock():
                    continue
            if self._within_cap(a):
                return a
        return None

    def wait_for(self, accounts: Sequence[int]) -> int:
        """pick(), sleeping until the earliest cooldown ends when every account is cooling."""
        while True:
            a = self.pick(accounts)
            if a is not None:
                return a
            with self.lock:
                wait = (
                    min(max(self._until.get(a, 0.0), self._held.get(a, 0.0)) for a in accounts)
                    - self.clock()
                )
            if wait > 0:
                log.warning("every claude account is unavailable; waiting %.0fs", wait)
                self.sleep(wait)

    def hit(self, account: int, why: str = "quota") -> None:
        """Mark `account` out of quota (or logged out) until its probed reset (see the module
        doc), a fixed cooldown when one is set, or 30 min for a rejected login."""
        cool = self.cooldown()
        if cool is None and why != "quota":
            cool = DEFAULT_COOLDOWN_S
        if cool is not None:
            with self.lock:
                self._until[account] = self.clock() + cool
            log.warning("claude account %d: %s; cooling down for %.0fs", account, why, cool)
            return
        with self.lock:
            plock = self._probe_locks.setdefault(account, threading.Lock())
        with plock:  # one probe per account; concurrent hits reuse its answer
            with self.lock:
                if self._until.get(account, 0.0) > self.clock():
                    return
            wait, status = self._wake_after(account)
            with self.lock:
                self._until[account] = self.clock() + wait
            wake = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.wall() + wait))
            log.info(
                "claude account %d: out of quota, status %s; cooling down until %s (%.0fs)",
                account,
                status,
                wake,
                wait,
            )

    def record(self, account: int) -> None:
        """Count one session that ran on `account` (the audit of quota use per account)."""
        with self.lock:
            self._usage[account] += 1

    def usage(self) -> dict[int, int]:
        with self.lock:
            return dict(self._usage)


POOL = Cooldowns()


def candidates(accounts: Sequence[int] | None = None) -> list[int]:
    """`accounts` (default: every configured one) that have a token file. None has one: the
    configured accounts, so the session fails naming the missing file as before."""
    wanted = sorted(accounts) if accounts else list(claude_token_files())
    present = set(claude_accounts())
    return [a for a in wanted if a in present] or wanted


class PreferredAccounts:
    """The orchestrator's account choice for claude agents (same interface as the round-robin
    used for agy/codex): current() is the first account not cooling down, waiting when all are."""

    def __init__(self, accounts: Sequence[int], state: Cooldowns | None = None):
        self.accounts = list(accounts) or [1]
        self.state = state or POOL

    def current(self) -> int:
        a = self.state.wait_for(candidates(self.accounts))
        self.state.record(a)
        return a

    def hit(self, account: int) -> None:
        self.state.hit(account)

    def ok(self) -> None:
        pass


def with_claude_account[T](
    call: Callable[[int], T],
    *,
    kind: Callable[[BaseException], str | None],
    down: Callable[[], BaseException],
    accounts: Sequence[int] | None = None,
    state: Cooldowns | None = None,
    what: str = "session",
) -> T:
    """Run `call(account)` on the preferred account; on an error `kind` names ("quota" or
    "auth") cool that account down and retry at once on the next one. Raises the last such
    error when every account failed, or `down()` when every account was already cooling."""
    state = state or POOL
    cands = candidates(accounts)
    tried: list[int] = []
    last: BaseException | None = None
    while True:
        a = state.pick(cands, exclude=tried)
        if a is None:
            if last is not None:
                raise last
            raise down()
        try:
            out = call(a)
        except Exception as e:
            why = kind(e)
            if why is None:
                raise
            log.warning(
                "%s on claude account %d failed (%s); trying the next account", what, a, why
            )
            state.hit(a, why)
            tried.append(a)
            last = e
            continue
        state.record(a)
        return out
