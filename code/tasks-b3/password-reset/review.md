# Review (Opus): password-reset

brief.md, prompt.md, smoke.md: no change. Brief is one plain sentence; the prompt holds only rules a product owner knows; smoke covers only the 3 smoke items.

checklist.toml (10 → 10, 3 smoke / 7 heldout):
- Renamed the heldout ids so they name only the topic, not the rule: `old-password-after-reset`, `other-devices-after-reset`, `unregistered-email-request`, `invalid-new-password-retry`, `repeated-code-requests`, `locked-account-reset`, `unverified-account-reset`. The old ids said the expected result (for example "weak-password-keeps-code-usable").
- `locked-account-reset`: rewrote the steps so the code is requested before the lock. The old wording ("mã đã gửi trước khi khóa" after the lock) was self-contradictory. A correct solution may also refuse to send codes to locked accounts. The expected result is now observable: the reset is refused, and after unlocking only the old password works.

Remaining risks:
- `repeated-code-requests` uses up the rate limit by email and IP. The tester should run it last, or with a separate email, or other items may be blocked by mistake.
- `reset-with-emailed-code` expects a return to the login page. The prompt asks for this, but an agent that signs the user in automatically fails here; that counts as a real intent miss.
- `locked-account-reset` needs a superadmin (CLI grant) and the admin lock UI from the base app.
Risk: low.
