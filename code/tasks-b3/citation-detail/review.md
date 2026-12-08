# Review (Opus, 2026-11-26): citation-detail

Main problem found: the no-agent baseline would pass most UI items. In the base app the citation hover card already
shows the source name, section, pages and a ~200-character preview of the passage, and the evidence panel shows the
same preview. The adult-dose passage used before ("Liều paracetamol cho người lớn...") is about 180 characters, so its
preview is almost the whole text: `citation-opens-passage-text` ("Trẻ em: 10 đến 15 mg/kg..."),
`sources-list-opens-passage` and `phone-width-opens-passage` ("Người suy gan cần giảm liều") and
`citation-shows-source-name` could all be satisfied by the hover card that a Playwright click also opens.

Changes:
- checklist.toml: every UI item now uses "Trẻ em dùng paracetamol thế nào?", whose [1] is the long
  "Tương tác thuốc; Biệt dược" passage; values are text past the preview (brand list lines, last table row), so only a
  real full-text view shows them. `citation-shows-source-name` and `close-returns-to-answer` now require the full-text
  panel to be open first (no panel = could not operate).
- Dropped `unknown-citation-number-denied` (9 -> 8 items): it assumed the detail is fetched by citation number;
  a correct build that fetches by citation/passage id has no "number 7" to ask for, so it would fail unfairly.
- Merged old `full-block-beyond-preview` into the smoke item; added heldout `passage-table-readable` (table rows past
  the preview, from the prompt's "bảng và danh sách vẫn đọc được").
- `other-users-citation`: action now says to replay whatever request the app itself makes for A, with B's session,
  instead of assuming a "citation number" route.
- Heldout ids reworded to topics (`old-conversation-citation`, `other-users-citation`, `phone-width-citation`).
- smoke.md: uses the long-passage question; no heldout hints. brief.md, prompt.md unchanged.

Final: 8 items, 3 smoke / 5 heldout, all intent.

Remaining risks:
- (med) All values rely on the e2e fake retrieval returning the long passage as [1] for that exact question (notes say
  stable over two runs). If a build changes retrieval or chunking the passage may differ; check with the reference
  solution during the judge check.
- (low) `citation-shows-source-name` alone is weak: the source name is also in the hover card; the checker must see it
  in the same panel as the full text.
- The stale-release note and the logged-out rule have no item (need a new release / are covered by the B item).
