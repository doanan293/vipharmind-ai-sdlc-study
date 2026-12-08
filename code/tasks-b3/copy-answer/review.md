# Review: copy-answer (Opus, 2026-11-27)

Items 8 → 8 (3 smoke, 5 heldout). brief.md, prompt.md and smoke.md are unchanged because they already comply. The brief is one sentence with no identifiers. prompt.md states every rule that an item grades: the copied state, that it resets, that [n] markers are kept, no source list, no question, finished answers only, and reopened conversations.

Changes:
- Renamed the heldout ids to topic slugs so they no longer state the verdict: `copy-leaves-out-source-list` → `copied-text-source-list`, `copy-leaves-out-question` → `copied-text-question`, `copy-button-resets-after-moment` → `copy-button-reset`, `no-copy-on-failed-answer` → `copy-on-unfinished-answers`. Updated the mutant tomls and notes.md to match.
- `copy-button-reset`: the tester waited "about 5 s". Now the button must return to normal within 10 s. prompt.md says only "vài giây" and the reference uses 2 s, so an alternative that uses 3 to 5 s is no longer at risk of a borderline fail.
- `copy-on-unfinished-answers`: now also accepts a copy button that is shown but disabled (clicking it copies nothing) on the pending or timed-out answer. The user cares that nothing half-written gets copied, and hiding the button versus disabling it is an implementation choice. The control step (a normal answer has a working button) stays, so the base still fails.

Judged and kept:
- `copy-keeps-citation-number` (smoke, text_present "[1]"): the authors were worried this item is specific to the reference. It is not. prompt.md explicitly asks to keep the [1], [2] markers "như chatbot viết", so a user asked about it can answer, and smoke step 3 shows it during the trial. On screen the marker is drawn as a numbered button, so "[1]" only reaches the clipboard if the solution copies the answer's source text rather than the rendered DOM text. That is exactly the stated wish. The `copy-strips-citation-markers` mutant fails it as intended.
- `copied-text-source-list` and `copied-text-question` carry their own positive control (the clipboard holds "tối đa 4 g mỗi ngày"). The e2e scenario LLM always rephrases to the same adult-dose query, so the source "Dược thư Quốc gia Việt Nam 2022" also appears for the ZQXCOPY question.
- Checked the mutants against the reference: no reset timer → `copy-button-reset`; appending the sources → `copied-text-source-list`; stripping `[n]` → `copy-keeps-citation-number`. Each breaks only the item it names.

Remaining risks:
- Every item needs clipboard reads (`grant_permissions(["clipboard-read","clipboard-write"])` in Chromium) and a decoy string written before each copy. notes.md covers this. If the tester skips the decoy, a stale clipboard could pass `copy-in-reopened-conversation`. Low-medium.
- The feature is very small (about 35 lines), so the smoke trial covers most of what is graded, and the differences between arms will come mostly from the 5 heldout content and state rules. Low.
- `copy-shows-it-was-copied` accepts either a check mark or the text "Đã sao chép". Both are in prompt.md. Low.
- Copy failures (clipboard denied) are not graded, as noted.

Risk level: low.
