# Opus review: content-quotas

brief.md, prompt.md: no change. The prompt is user-level. "superadmin" and the admin-page layout are what the operator asks for.

checklist.toml (10 → 10 items; 4 smoke / 6 heldout, unchanged):
- Shared state removed. Every heldout item now uses its own fresh user (C, O, P, B, R, D, F). Before, one user A ran through all items, so text already saved in one item (40–60 characters) could push a later item over 100 for state reasons, and a correct solution failed. Titles are kept to 1–5 characters, because a solution may count the title as text.
- `usage-and-limit-visible-to-user`: was text_present "3". A bare digit matches dates and counters anywhere on the page. It is now `allowed`: the user sees "2" used next to a limit of 7, in any format. The raised limit changed from 3 to 7 to match.
- `text-over-limit-refused-on-save`: positive control added (a 40-character document saves first). smoke.md step 5 now matches this item. It used to describe the 60+60 case, which is close to a heldout item.
- `limit-for-one-user-spares-others` → `limits-of-other-users`: the base passed it (B creating two collections works with no feature). P being refused at limit 1 is now the control.
- `regular-user-cannot-raise-own-limit` → `regular-user-changes-limit`: on the base the admin route does not exist, so a 404 counted as "denied". Now the superadmin first sets R's limit through the admin UI (control), then R replays that same call. R must be refused, and R's usage bar must still show 2.
- `deleting-collection-frees-room` → `limit-after-deleting-collection`: the base passed it. Control added: the second collection is refused before the delete.
- `refused-save-keeps-existing-text` → `edits-near-the-text-limit`: kept the refused save and the "unchanged after reopen" check. Added the prompt rule "only the growth counts" (edit 60 → 90 under a limit of 100 must save). A naive old+new total would refuse it. This was the most likely bug and nothing graded it.
- Other heldout ids renamed to topic-only: `text-limit-two-collections`, `organization-collection-limit`.
- notes.md: stale id fixed, fresh-user and per-IP budget hints added (about 9 registrations, under the 20-per-hour IP code limit of the base).

Remaining risks (low–med):
- The items need the agent's admin UI to set a limit. If the agent builds only an API, the tester has to call it, so some UI items may become "không thao tác được" first.
- Not graded: the 100-documents-per-collection cap, the org usage shown in the editor, and the default numbers (the prompt says "khoảng").
- How characters are counted (bytes or characters, with or without the title) is left to the agent. Test text is ASCII with short titles, so the 60/90/100/150 margins tolerate either.
