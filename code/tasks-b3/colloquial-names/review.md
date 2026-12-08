# Opus review: colloquial-names

Changes:
- `empty-list-says-so`: was text_present "Chưa có tên gọi dân gian nào." (exact text, trailing period included). It is now `allowed` and accepts that sentence or an equivalent one. prompt.md quotes the sentence, but failing a solution over its wording or a period is the kind of false fail the review exists to remove.
- `unknown-section-rejected` -> `section-from-other-collection`. The old item expected "lưu bị từ chối" for a made-up section id. A correct solution could instead silently drop the invalid link, which still meets the prompt's "không gắn được". The new item uses a real section from another of the same owner's collections (the case prompt.md names) and passes either when the save is rejected or when the link is absent after reload.
- Renamed the heldout ids to topic-only slugs: blank-name-rows, duplicate-names, plain-member-names-view, plain-member-names-save, outsider-names-read.
- brief, prompt and smoke: no change.

Remaining risks (low-med):
- `related-section-saved` (smoke) depends on the base document editor producing a section from a `## heading` with body text (see notes.md).
- `section-from-other-collection` asks the tester to find how the agent references a section (an id, or document plus heading) and to submit Q's section to P. This is doable from the code, but the action is harder.
- Heavy on permissions, as in glossary.
