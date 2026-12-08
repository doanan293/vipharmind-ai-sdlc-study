# Review (Opus): phone-sign-in

brief.md, prompt.md, smoke.md: no change. The prompt keeps the "SMS off hides the option" rule because it is real intent; it just has no checklist item.

checklist.toml (8 → 7, 3 smoke / 4 heldout):
- Dropped `sms-off-hides-phone-option`. It needs the server restarted with SMS turned off, which breaks the one-running-app, fixed-config rule. The grading server runs with SMS on, so this item could never be checked in the same run as the others.
- Renamed the heldout ids to topic-only: `foreign-number`, `malformed-number`, `used-code-again`, `locked-account-phone-sign-in`.

Remaining risks:
- The SMS-off behaviour is now ungraded. This is intended under the rules; note it as an untested intent in the report.
- `returning-number-same-account` depends on the scripted LLM answering in the e2e server. Only the user's own question text needs to persist, so the risk is low.
- The outbox needs the number in E.164 form (+84...). The tester has to convert the number typed in the UI.
Risk: low.
