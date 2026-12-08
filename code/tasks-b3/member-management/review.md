# Review: member-management (Opus, 2026-11-26)

Items 9 → 9 (3 smoke, 6 heldout). brief.md, prompt.md, smoke.md unchanged (already compliant).

Changes (checklist.toml only):
- Heldout ids renamed to topic slugs so they no longer state the verdict: `last-owner-cannot-leave` → `last-owner-leaving`,
  `last-owner-cannot-be-demoted` → `last-owner-demotion`, `non-owner-cannot-manage-members` → `non-owner-member-management`,
  `removed-member-loses-access` → `removed-member-access`, `owner-can-leave-with-another-owner` → `co-owner-leaving`,
  `other-owner-can-be-demoted` → `co-owner-demotion`. (notes.md does not reference ids.)
- `last-owner-leaving` / `last-owner-demotion`: expectation now accepts both valid designs (control hidden for the last
  owner, or shown and blocked with a message) and checks owner role after reload. Before, a correct implementation that
  hides the leave button / own role selector risked a "no such control → fail" verdict.
- `non-owner-member-management`: added "B's role unchanged after reload" so a 4xx alone is not the only evidence.
- `removed-member-access`: made explicit that B does not log in again (the "takes effect immediately" rule).
- `co-owner-demotion`: surface api → ui (a user does this in the members tab; nothing needed the API).
- `owner-removes-member-after-confirm`: reload before checking the name is gone.

Remaining risks:
- Pure-denial heldout items (`last-owner-leaving`, `last-owner-demotion`, `non-owner-member-management`) can pass on the
  no-agent baseline (no leave/role controls exist there; a missing endpoint returns 4xx). The baseline still fails the
  clean metric through the two `allowed` heldout items and `removed-member-access`. Medium.
- Second owner setup depends on invitations with owner role (present in the base). Low.
- Audit-log and "member not found" rules have no item (hard to observe reliably). Accepted.
Risk level: low-med.
