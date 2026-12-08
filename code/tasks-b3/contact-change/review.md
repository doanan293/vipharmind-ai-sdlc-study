# Review (Opus): contact-change

brief.md, prompt.md, smoke.md: no change.

checklist.toml (9 → 9, 3 smoke / 6 heldout):
- `wrong-email-change-code` (was wrong-code-keeps-old-email): this was `text_absent` for "a2" after a reload. A correct solution that shows a pending change ("đang chờ xác nhận a2" or "mã đã gửi tới a2") would have failed. Now it is `allowed`: after a wrong code, A can still sign in with a1.
- Renamed the other heldout ids to topic-only: `email-of-another-account`, `phone-of-another-account`, `sign-in-with-new-email`, `sign-in-with-old-email`, `code-used-by-another-account`.

Remaining risks:
- `code-used-by-another-account` (api) requires the tester to find the confirm endpoint in the run's code. Designs where confirm takes only a code, or an address plus a code, can both be checked, and a correct design rejects the request in either case.
- The notice email sent to the old address has no item, because the outbox exposes only codes. That rule goes ungraded.
- Phone numbers may be shown normalised (+84...), so the phone item stays `allowed`, not a string match.
Risk: low–med (only because of the API item).
