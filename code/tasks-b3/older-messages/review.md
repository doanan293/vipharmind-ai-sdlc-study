# Review: older-messages (Opus, 2026-11-27)

Items 8 → 7 (2 smoke, 5 heldout). brief.md and prompt.md are unchanged because they already comply. prompt.md states every graded rule: open at the latest message, auto-load when scrolling to the top up to the first message, keep the reading position, order with no duplicates and no gaps, keep asking afterwards, owner only.

Changes:
- `long-chat-opens-at-latest` (smoke) passed on the base, which already opens a conversation at its last 30 messages. I merged it into `scroll-up-reaches-first-question`: on open, ZQX-OLD-60 must be at the bottom without scrolling, and after scrolling all the way up, ZQX-OLD-01 must be at the top. The regression guard (no "load everything and open at the top") stays, and no item passes on the base any more. smoke.md step 2 is unchanged and still covers this.
- Sidebar title: the conversation took its title from the first question, so "ZQX-OLD-01" was always in the sidebar. A careless tester could then pass `scroll-up-reaches-first-question` on the base. notes.md and smoke step 1 now rename the conversation after the 60 turns (`PATCH /api/v1/conversations/<id>` `{"title": "Cuộc dài ZQXLONG"}`). That route exists in the base and renaming has no turn-count restriction. The checklist header comment was updated, and the rule "count only text in the thread pane" is kept as a second safeguard.
- `reading-position-after-load` made observable and given a control. The tester records the oldest question shown before loading, scrolls to the top once and stops, waits until the question just before it is in the DOM (the control: older messages really loaded), then checks with `getBoundingClientRect` that the recorded question is still in the viewport. Before, "ghi lại vị trí rồi chờ" was racy: loading starts the moment the top is reached. The base loads nothing, so it fails the control. notes.md explains how the item tells a correct build from one that does not keep the position: without anchoring, scrollTop stays 0 and several screens of new content push the question out of view.
- Heldout ids renamed to topic slugs: `no-question-missing` → `complete-question-list`, `no-question-repeated` → `duplicate-questions`. Mutant tomls updated. Corrected the `older-appended-below` "why": the newest page (46..60) stays on top, not 31..60.

Judged and kept:
- The mutants match their items. The arithmetic was checked by hand with page size 30 and 120 messages: `skip-boundary-message` drops the answers of turns 45 and 14 and the question ZQX-OLD-30, so `complete-question-list` fails. `duplicate-boundary-message` repeats ZQX-OLD-46 and ZQX-OLD-17, so `duplicate-questions` fails. `older-appended-below` leaves ZQX-OLD-46 at the top, so it fails both `scroll-up-reaches-first-question` and the order item.
- `other-user-older-messages` (api): the control resends A's own captured load-older request. The base never sends such a request, so the item fails on the base. Fair to any route design, because the tester replays whatever the app actually sends.
- `ask-after-loading-older`: the base can do the "ask again" part but not "ZQX-OLD-01 still on top", so the item fails on the base.

Remaining risks:
- Setup cost: 60 sequential streamed turns over the API, plus the rename, on every tester run. The scenario LLM is fast, but this is the heaviest tester setup of the B3 tasks. Medium-low.
- `reading-position-after-load` is still the hardest item for an LLM tester. Its verdict depends on the tester reading element geometry correctly. A build that loads the older messages before the user reaches the very top (prefetch) also passes, which is lenient, not unfair. Medium.
- `complete-question-list` and `duplicate-questions` check questions only. A build that drops or duplicates only an answer at a page join (the skip mutant also drops two answers) is caught only through `older-messages-in-order` ("mỗi câu hỏi ngay trên câu trả lời của nó"). Low.
- Not graded: the loading indicator, short conversations, the "no more loading at the first message" request count. Stated in prompt.md but hard to observe. Accepted.
- An implementation with a "load older" button instead of auto-loading passes (the items allow it), although prompt.md asks for automatic loading. Lenient. Low.

Risk level: medium-low.
