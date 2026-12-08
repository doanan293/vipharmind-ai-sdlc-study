# Review: collection-visibility (Opus, 2026-11-26)

Items 10 → 10 (3 smoke, 7 heldout). prompt.md, smoke.md unchanged (compliant; smoke covers only smoke items).

Changes:
- brief.md: old sentence stated a rule ("chỉ admin mới được công khai") and used English "admin". Now
  "Làm chức năng chia sẻ bộ tài liệu cho cả tổ chức hoặc công khai cho mọi người giúp tôi." (names the feature, no rule).
- Heldout ids renamed to topic slugs: `editor-cannot-make-public` → `editor-public-visibility`,
  `member-cannot-change-visibility` → `member-visibility-change`, `draft-hidden-from-members` → `org-draft-for-members`,
  `outsider-cannot-see-org-shared` → `outsider-and-org-shared`, `unshare-hides-from-members-again` →
  `unsharing-back-to-private`, `personal-collection-no-org-level` → `personal-collection-org-level`,
  `sharing-choice-survives-reload` → `sharing-choice-after-reload`. notes.md still names `draft-hidden-from-members`
  (outside my edit scope).
- `org-draft-for-members`: the base already hides org drafts from members, so the old item passed on the no-agent
  baseline. Added a positive control (M sees the shared X but not draft Y), so it now needs the feature.
- `editor-public-visibility`: added positive control (E can pick the org level in the same place) so absence of any
  control on the baseline does not pass; direct call targets "the operation superadmin uses", whatever its shape.
- `outsider-and-org-shared`: precondition that M already sees X (proves the org level really took effect).
- `member-visibility-change`: added "M can open it; still org level after reload".
- `personal-collection-org-level`: A must belong to an org (otherwise the check is vacuous).

Remaining risks:
- `personal-collection-org-level` can still pass on the baseline (no control anywhere); no clean positive control exists
  because a correct implementation may show no level control at all for a personal collection to a non-superadmin.
  Other heldout items fail the baseline. Low-med.
- `member-uses-shared-as-chat-source` relies on the chat source picker listing visible collections (base behaviour). Low.
- Audit log and the fixed system collection rule have no item. Accepted.
Risk level: low-med.
