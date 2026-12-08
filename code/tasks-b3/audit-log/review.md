# Opus review: audit-log

Changes:
- Replaced the placeholder values ("tên bộ tài liệu X do tester đặt") with concrete test data: ZQXORGCOL, ZQXBINH, zqxinvitee@example.com, ZQXMINE, ZQXTHEIRS, ZQXGONE. text_present and text_absent now have literal strings to look for.
- `org-log-lists-role-change`: Bình's name also appears on the "joined" line, so text_present alone passed even with no role-change entry. The expect now asks for the role-change line itself.
- `my-activity-others-changes`: C is now stated to share no organization with A.
- Renamed the heldout ids: my-activity-others-changes, plain-member-org-log, outsider-org-log, regular-user-global-log, superadmin-global-log, log-after-org-deletion.
- smoke.md: aligned with the concrete names. It still covers only the 4 smoke items.

Remaining risks (med):
- Large feature (L). Grading touches only collection, role, invite and org-delete events. Many other logged events in prompt.md (publish, rollback, quota, lock) are not graded, so partial logging can still pass.
- The heldout items depend on the base admin page and on superadmin via `/__e2e/superadmin`. The global log tab has to be added to an existing page.
