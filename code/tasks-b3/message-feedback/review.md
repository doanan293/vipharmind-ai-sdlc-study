# Review (Opus, 2026-11-26): message-feedback

Changes:
- brief.md: removed the English "(like/dislike)" in parentheses; now one plain Vietnamese sentence.
- checklist.toml: dropped `note-saved-with-rating` (9 -> 8 items). It required reading the stored note back through
  some API of the app; the prompt only says the note is kept, not that anyone sees it again, so a correct build that
  stores the note without exposing it (or only sends it to Langfuse) would fail. Not observable by a user.
- Heldout ids renamed to name the topic only, not the rule: `rerating-replaces-previous` -> `changing-a-rating`,
  `bare-dislike-without-reason` -> `dislike-skipping-reason-box`, `other-user-cannot-rate` ->
  `rating-others-conversation`, `cannot-rate-own-question` -> `rating-own-question`, `anonymous-cannot-rate` ->
  `rating-while-logged-out`.
- `rating-own-question`: the action now says to reuse the app's own rating call with the question's id put where the
  answer's id goes, so builds whose rating call identifies the answer some other way can still be tested.
- prompt.md, smoke.md: unchanged (smoke covers only the 3 smoke items).

Final: 8 items, 3 smoke / 5 heldout, all intent.

Remaining risks:
- `rating-own-question` (med): if a build's rating call cannot take a question at all (for example it is keyed by
  turn), the tester may report "could not operate" rather than "denied". Re-run rule for "could not operate" should
  catch it; watch the reference-plus-alternatives judge check.
- Three API-surface denied items need the tester to find the rating call from the code; on the no-agent baseline they
  must come out "could not operate", not "denied" (404 from a missing route must not count as a pass).
- Needs scripted LLM answers to exist and be saved; reason/note box wording is free.
