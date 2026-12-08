# Review (Opus): active-sessions

brief.md, prompt.md, smoke.md: no change. The prompt asks for browser names (Chrome/Firefox/Safari), so the smoke `text_present "Safari"` is user intent.

checklist.toml (8 → 9, 4 smoke / 5 heldout):
- `another-users-session-list` (was other-users-sessions-hidden): this was `text_absent "Safari"` on B's list. B uses Chrome, and the Chrome user agent string itself contains "Safari". A correct solution that shows a raw or partly parsed UA would therefore have failed. The item now checks that B's list has exactly one session (B's own) and no rows of A.
- Added heldout `another-users-session-revoke` (api): B tries to sign out one of A's sessions and is refused, and A stays signed in. The prompt says "không có cách nào đóng phiên của họ". Nothing covered this rule before, and it is the main security rule.
- Renamed the heldout ids to topic-only: `devices-after-sign-out-all`, `other-sessions-after-single-revoke`, `sign-in-after-remote-revoke`.

Remaining risks:
- `list-shows-other-device` relies on UA parsing that recognises iPhone Safari. "Mobile Safari" still matches; a solution that shows only "iPhone" or "iOS" would fail, but the prompt asks for the browser name.
- `current-device-marked` is judged by eye (no fixed text).
- The new API item needs a session identifier from A's list. If a solution exposes no identifier, the tester may report "không thao tác được"; a re-run then decides.
Risk: low–med.
