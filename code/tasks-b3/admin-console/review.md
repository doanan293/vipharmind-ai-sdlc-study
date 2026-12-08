# Opus review: admin-console

Changes:
- brief.md: "Làm trang quản trị cho superadmin giúp tôi." -> "Làm trang quản trị hệ thống giúp tôi." (dropped the English jargon "superadmin").
- Concrete test data: users ZQXANNA and ZQXBAO, organization ZQXORGX. The search uses lowercase "zqxanna" to exercise case-insensitive search, which prompt.md asks for. smoke.md is updated to match.
- `regular-user-admin-page`: now accepts "trang không tìm thấy" or a redirect away, provided no admin data is shown. Before, it required exactly a not-found page, and a redirect, which still hides the page, would have failed.
- `user-collection-quota`: uses a fresh user D with no personal collections. Before, A had already made collections in earlier items, so "the first one succeeds" could fail for state reasons.
- Renamed the heldout ids: regular-user-admin-page, regular-user-admin-data, lock-and-open-session, lock-own-account, user-collection-quota.

Remaining risks (med):
- This is an L task that also carries #27 (viewing user conversations) in remove.patch, with no checklist item for it. Stats, collections and jobs sections are not graded either.
- `lock-and-open-session` needs two browser contexts. Session revocation has to be built by the agent.
- `locked-user-cannot-sign-in` accepts any refusal message, since the tester checks only "cannot get in".
