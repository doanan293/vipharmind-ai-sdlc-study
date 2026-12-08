# Review (Opus, 2026-11-26): conversation-source-scope

Changes:
- Dropped `empty-choice-rejected` (9 -> 8 items) and the matching prompt.md rule "Chọn hẳn một danh sách rỗng thì không
  được chấp nhận". It only exists at the API level (empty list vs. no choice is a data-shape decision); a real user
  cannot make it in the UI, and a correct build that treats an empty list as "everything" would fail unfairly.
- `no-choice-searches-everything` (smoke): as written the no-agent baseline passes it (the base app already searches
  everything). The action now first opens the source chooser and sees nothing selected, so a build without a chooser
  cannot be operated.
- Heldout ids reworded to name topics, not rules: `followup-questions`, `clearing-the-choice`,
  `deleted-collection-in-choice`, `others-private-collection`.
- brief.md and smoke.md unchanged (smoke covers the 3 smoke items only).

Final: 8 items, 3 smoke / 5 heldout, all intent.

Remaining risks:
- (med) `narrow-to-chosen-collection`, `choice-survives-reload`, `followup-questions`, `choice-is-per-conversation`,
  `clearing-the-choice` and `others-private-collection` select "Ghi chú X", an empty, unpublished personal collection.
  The reference chooser lists every viewable collection, and prompt.md says the list is "những bộ tôi được xem", but a
  build that hides collections with nothing published would make these items "could not operate". Check with the
  alternative implementations in the judge check; fallback is to publish one document into "Ghi chú X" and assert
  that the formulary source is absent from the answer's sources.
- (med) The whole task observes scope only through whether the scripted answer keeps its [1] marker (markers survive
  only when retrieval returns evidence). This is base-app behaviour and should hold for any build, but it is indirect.
- (low) `deleted-collection-in-choice` needs publish + job drain + delete; heavy for the tester.
- "Others cannot change my choice" and "failed save is reported" have no item (API-shape dependent / need fault
  injection).
