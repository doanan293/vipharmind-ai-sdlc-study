# Opus review: rate-limiting

brief.md, prompt.md: no change. The prompt gives exact numbers (about a minute, 5 per hour, 20 per hour per machine, about 10 failures in 15 minutes), so behaviour checks that use those numbers are user intent.

**This task must be graded with a single tester session, running the items in file order.** All tester requests come from one IP, and the per-IP limits (20 codes per hour, and the per-IP sign-in lockout) are shared by the whole test app. Two parallel sessions, or a different order, can exhaust the IP budget early or lock sign-in for 15 minutes. notes.md has the order and the reasons.

checklist.toml (9 → 9 items; smoke 3 → 4, heldout 6 → 5):
- Reordered the items into a safe order. One account (A) now does most of the flow, so code sends from the IP stay around 12 before the last item. Before, about 5 accounts were each registered (S, A, B, C, D, plus the owner), so the per-address and invitation items could hit the 20-per-IP cap partway through and fail a correct solution.
- `resend-code-needs-a-wait`: added a positive control (the first code arrives). The check is now "the count of code mails does not grow after the immediate resend", not "only the first mail". Base RegisterForm already sends two mails on registration, so the old wording could not be checked.
- Added smoke `resend-button-shows-wait` (allowed): the countdown on the resend button is asked for in prompt.md and was not graded. Any format is accepted.
- `resend-allowed-after-the-wait`: the base passed this (it never blocks). It now first sees the immediate resend refused, then the resend after about 70 s succeeds.
- `few-typos-still-sign-in` dropped. The base passes it, since there is no lockout. It cannot become a second lockout item either, because the first lockout also locks the IP for 15 minutes. The lockout item now has its own positive control: a correct sign-in before the wrong attempts.
- `lockout-message-says-try-later`: was text_present "thử lại sau", which is wording from the reference. prompt.md only describes the message. It is now `allowed` with any wording, as long as the message differs from the plain wrong-password one.
- `hourly-cap-per-address` → `address-code-cap` (the id named the exact rule). It reuses A and no longer requires exactly five successful sends before the refusal. It only checks that a later request is refused and that A never gets more than 5 code mails in the hour. This works whether a solution counts refused attempts or only delivered mails.
- `unknown-address-limited-too`: explicit control (the first request is accepted).
- `invitation-resend-capped`: the control is that the first 5 sends arrive. The tester waits if a solution adds a short wait between invites (the prompt does not forbid one).
- `one-machine-cap-on-codes`: the old version expected refusal "around the 21st request". The earlier items have already used part of the IP budget, so a correct solution refuses sooner. It now expects refusal no later than about the 21st, with only fresh addresses, which isolates the per-IP rule.
- notes.md tester section rewritten for the new ids and order (the stale `few-typos-still-sign-in` and `hourly-cap-per-address` references are gone).

Remaining risks (med):
- Timing-heavy: about 6–7 minutes of waits. A judge that runs items in a different order or in parallel will produce false fails. This is the main risk.
- A solution that applies the per-IP lockout differently (account only) still passes. One that also blocks invitations or forgot-password under the sign-in lockout does not matter, because those items run before the lockout.
- No item covers the "provider failure gives the send back" rule or the daily cleanup. Neither is observable on the e2e app.
- `resend-button-shows-wait` is judged by eye (the number decreasing). Low risk.
