# Opus review: publish-and-releases

brief.md and prompt.md are fine and were not changed. The brief is one sentence with no identifiers. The prompt names user-visible steps, messages and rules, but no routes or fields.

Checklist changes (10 → 9 items: 4 smoke, 5 heldout):
- Dropped `concurrent-publishes-are-refused`. Publishing with the fake embedding takes about 0.1 s, so 10 parallel requests may never overlap, and the old note said to mark that case "not testable". The 5.5-minute stale-lock rule cannot be waited out during grading either. Both rules remain only in prompt.md.
- Added a positive control inside every denied item:
  - `empty-collection-publish`: E first publishes a non-empty collection.
  - `viewer-release-permissions`: editor B publishes twice and rolls back.
  - `rollback-with-single-release`: E rolls back a two-release collection first.
  - Each says a failure because the publish feature does not exist does not count as a denial.
- `unchanged-republish` (text_absent "Bản 2"): it now first requires seeing Bản 1 in the release tab. Before, the base without a release tab passed it.
- `admin-publish-overview`: the collection name must appear in the publish list. The base admin collections table does not count, because that table still exists and shows collection names.
- Replaced placeholder values with concrete test data (ZQXLIEUDUNG, ZQXRONG, ZQXTOCHUC, ZQXMOTBAN, ZQXQUANTRI). The empty-collection item no longer needs exact wording.
- Renamed the heldout ids to topic-only slugs, as earlier batches did: `empty-collection-publish`, `viewer-release-permissions`, `unchanged-republish`, `rollback-with-single-release`, `admin-publish-overview`.
- smoke.md: names the document title ZQXLIEUDUNG. It still covers only the 4 smoke items.
- notes.md: updated the stale id. Replaced the concurrent-publish tester note with the reason the item was dropped.

Remaining risks (med):
- The smoke items rely on the exact messages "Đã xuất bản bản 1." / "Đã quay lại bản 1." and the label "Bản N". prompt.md asks for these exact texts, so this is allowed, but small wording differences will fail.
- Concurrency, the stale-job takeover, the progress bar, retries and audit-log entries are not graded. Implementations that skip them can still pass.
- `published-docs-are-citable` depends on citation hover in the base chat and on the scripted LLM always citing [1].
