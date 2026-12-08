# Opus review: authoring-and-publishing

brief.md, prompt.md: no change. The prompt is user-level. File types, the 1 MB size and the "# " heading rule are things the user states, and the publish step names are what the user sees.

checklist.toml (10 → 10 items; 4 smoke / 6 heldout, unchanged):
- `upload-fills-title-from-heading`: the file body itself contains "# Tiêu đề lấy từ tệp", so text_present matched even when only the body was loaded and the title field stayed empty. The expect now requires the title field to be filled, and the body to contain a second line from the file.
- `member-cannot-write-documents` → `member-adds-document`: on the base the document route does not exist, so a 404 counted as "denied". Positive control added: editor E adds a document first, then M replays the same call and is refused.
- `member-cannot-publish` → `member-publishes`: control added (E publishes successfully). M tries only after that publish finishes and after E edits a document. Otherwise a correct solution could refuse M because a publish is "in progress" or "nothing changed", and the item would pass for the wrong reason.
- `outsider-cannot-read-documents` → `outsider-reads-documents`: "refused as if the collection does not exist" is exactly what the base's missing route returns. Control added: E reads the list through the same call. The collection is now stated as org-visible, not public.
- `empty-content-is-refused` → `empty-document-content`: text_absent passed on the base, which has no documents at all. Control added: a valid document is in the same list.
- `empty-collection-cannot-publish` → `empty-collection-publish`: control added (publishing a non-empty collection succeeds). The reason text may be in any wording.
- `rollback-restores-earlier-answers` → `rollback-and-chat-answers`: the content now also changes between the versions, so a solution that ignores title-only changes when deciding "unchanged" still makes version 2. The tester also checks that "Bản hai" is cited before the rollback.
- smoke.md step 4 updated for the upload file content. notes.md: the stale `rollback-restores-earlier-answers` id is fixed, and the API-item hints now describe the control steps.

Remaining risks (med):
- An L task that merges three features. Not graded: upload error messages (wrong type, non-UTF-8, too large), "not created until saved", the per-document and per-collection caps, duplicate titles, the progress steps, the single-publish lock, the stale-publish takeover, the admin job list, the audit log, and the colloquial-name section picker. The overlapping publish rules are graded in the separate `publish-and-releases` task.
- The chat items rely on the scripted LLM always citing `[1]` and on the fake embedding. If the agent's publish pipeline writes to a different index or alias than the one chat reads, the smoke chat item fails. That would be a real bug, but it is hard to see during smoke.
- The `/__e2e/jobs/drain` hook may not work with the agent's job runner. The tester must wait for the UI to report done.
