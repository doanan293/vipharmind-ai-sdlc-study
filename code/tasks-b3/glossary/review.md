# Opus review: glossary

Changes:
- `empty-glossary-says-so`: was text_present "Chưa có thuật ngữ nào", which is the reference's wording. prompt.md only says "a line saying there are no terms yet". Changed to `allowed`, accepting any wording, so a correct solution with different text is not failed.
- Renamed the heldout ids to topic-only slugs: blank-term-rows, duplicate-terms, table-after-failed-save, glossary-size-limit, plain-member-glossary-view, plain-member-glossary-save, outsider-glossary-read.
- brief, prompt and smoke: no change.

Remaining risks (low-med):
- 7 of the 10 items are heldout and 4 of those are permission or limit checks. The clean metric for this task is dominated by authorization.
- `glossary-size-limit` uses 2001 terms over the API. The tester must build a large payload in whatever shape the agent chose. A solution with a lower cap also passes, which is acceptable.
- `blank-term-rows` also passes when the UI blocks saving a row with no term. That is lenient, not unfair.
- Publish enrichment and the audit line are not graded (they cannot be observed or depend on another feature), as stated in notes.md.
