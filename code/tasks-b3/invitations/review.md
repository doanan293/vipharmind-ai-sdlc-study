# Review: invitations (Opus, 2026-11-26)

Items 10 → 10 (4 smoke, 6 heldout). brief.md, prompt.md, smoke.md unchanged (already compliant; smoke covers only the
4 smoke items).

Changes (checklist.toml only):
- Heldout ids renamed to topic slugs: `member-invite-waits-for-approval` → `member-invite-approval`,
  `wrong-account-cannot-accept` → `wrong-account-acceptance`, `duplicate-open-invite-blocked` → `duplicate-open-invite`,
  `existing-member-not-invitable` → `inviting-existing-member`, `editor-cannot-invite-owner` → `editor-inviting-owner`,
  `outsider-cannot-list-invitations` → `outsider-invitation-list`. notes.md still names the old id
  `outsider-cannot-list-invitations` (not in my edit scope; coordinator may update).
- `outsider-invitation-list`: added a positive control (O sees the list through the same operation). Without it a
  missing endpoint (404) on the no-agent baseline looks the same as a correct "org does not exist for you" 404.
- `editor-inviting-owner`: added positive control (P can still invite an editor) so the baseline (no invite UI at all)
  cannot pass by absence.
- `accept-joins-with-invited-role`: role is now checked in the Members tab as well as the org list, so it does not hinge
  on where an implementation shows the role.
- `duplicate-open-invite`, `member-invite-approval`: spelled out the outbox checks (one mail; no mail before approval).

Remaining risks:
- The invitation link shape: `/__e2e/outbox/messages` reads any link, so links of other shapes still work; only the
  `/invitation` helper needs `/invitations/<token>`. Tester prompt already says prefer messages. Low.
- `member-invite-approval` value "Chờ duyệt" is exact wording quoted in prompt.md; an agent writing e.g. "Đang chờ phê
  duyệt" would fail this heldout item. Wording is in the prompt, so the simulated user can give it if asked. Med.
- Setup is heavy (O, M, P, B, C, D, E, F, G accounts, each joining via invitation). Tester flakiness risk. Med.
- Expiry and rate limit not checked (time/constant not stated). Accepted.
Risk level: med.
