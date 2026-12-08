# Opus review: theme-switch

Changes:
- Dropped `no-flash-on-first-paint` (9 -> 8 items). A tester cannot check "no flash" reliably: a screenshot at first paint is timing-dependent, and indirect checks (server HTML has the dark class, page with JS off) only pass a server-cookie design and fail a correct inline-script design. The rule stays in prompt.md, so it is still user intent, just not graded.
- Renamed the heldout ids to topic-only slugs: light-overrides-dark-system -> light-choice-on-dark-system, system-follows-os-mode -> system-option-os-change, back-to-system-clears-choice -> reselect-system-after-dark, dark-readable-on-main-screens -> dark-on-main-screens. notes.md still names the old id `no-flash-on-first-paint` in its tester hint. That hint is now stale.
- brief, prompt and smoke: no change needed.

Remaining risks (low):
- `dark-on-main-screens` ("chữ vẫn đọc rõ") is a judgment call for the checker. The base already ships `.dark` CSS and `dark:` classes, so it mostly tests that the class reaches every screen.
- `system-option-os-change` needs the tester to emulate `prefers-color-scheme` and change it while the page is open. Playwright supports this.
