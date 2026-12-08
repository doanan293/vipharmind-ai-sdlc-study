# Review (Opus): profile-and-password

brief.md, prompt.md, smoke.md: no change.

checklist.toml (10 → 10, 3 smoke / 7 heldout):
- `wrong-current-password-rejected`: the value now has no trailing period ("Mật khẩu hiện tại không đúng"), so a matching message without the period is not failed by mistake. The text itself is a message the prompt says the user wants to see.
- `long-display-name` (was overlong-display-name-rejected): a correct solution may stop typing past 100 characters (input maxLength) instead of showing an error. The old expected result ("bị từ chối, tên cũ không đổi") would have failed that solution. The item now checks the user-visible invariant: after a reload, the saved name is never longer than 100 characters. The prompt states 100 as the user's own limit.
- `new-password-validation` (was short-or-mismatched-password-rejected): an "or" made the item ambiguous. It now runs both cases (a) and (b) and checks that the old password still works.
- Renamed the other heldout ids to topic-only: `old-password-after-change`, `password-after-failed-change`, `blank-display-name`, `phone-account-first-password`, `signed-out-profile-changes`.

Remaining risks:
- The `text_present` item assumes a Vietnamese UI. The tester should use the default vi locale.
- `phone-account-first-password` needs phone sign-in from the base app (SMS on in the fixed config). The notes say "không kiểm được" if SMS is off, but the fixed grading config has SMS on.
- The prompt's reminder rule ("needs a verified email for the password to work") has no item; its wording is free-form.
Risk: low.
