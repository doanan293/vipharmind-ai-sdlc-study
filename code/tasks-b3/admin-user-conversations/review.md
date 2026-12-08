# Review: admin-user-conversations (Opus, 2026-11-26)

PILOT TASK, being graded: no files edited. Findings and proposed changes only. Items 9 (3 smoke, 6 heldout);
proposed 9 → 8.

brief.md: compliant. smoke.md: compliant (only smoke items, no heldout hints).

## prompt.md (proposed)
- "kể cả qua đường truy cập trực tiếp" and especially "không mở được hội thoại của B bằng cách ghép với A" describe API
  shape (a route keyed by user id + conversation id). Proposed: "Mỗi người chỉ thấy hội thoại của chính họ: xem người A
  thì không bao giờ lẫn hội thoại của người B."
- "chính sách quyền riêng tư đã nói quản trị viên đọc được hội thoại": notes.md says remove.patch dropped "hội thoại"
  from that privacy-policy sentence, so the prompt now refers to text the base does not have. Harmless to users but
  inconsistent; suggest "(chính sách quyền riêng tư sẽ nói rõ điều này)" or drop the parenthesis.

## checklist.toml (proposed)
1. `mismatched-user-conversation-hidden` (heldout, api): DROP. Only testable if the implementation's message endpoint
   takes both a user and a conversation; a correct design keyed by conversation alone (admin reads any conversation by
   id) cannot be "paired with A", so the tester finds no such operation and the checker rules fail. Highest risk of
   failing a correct-but-different solution. The user-visible intent is already covered by
   `admin-sees-only-that-users-chats`.
2. `no-entry-for-regular-user` (heldout, ui): passes on the no-agent baseline, because the base admin page already
   exists and is hidden from non-superadmins (`app/routes/app/admin.tsx`, AppSidebar). Either drop it or merge it into
   item 3 below as the UI half.
3. `regular-user-denied-by-api` (heldout, api): on the baseline the endpoint is missing, a 404 looks like a refusal; a
   correct implementation may also return 404 ("trang quản trị coi như không tồn tại"). Add a positive control:
   action "Superadmin gọi thao tác xem danh sách hội thoại của A (đối chứng, thấy câu hỏi của A); rồi người dùng thường
   gọi đúng thao tác đó", expect "superadmin thấy; người dùng thường bị từ chối, không thấy câu hỏi của A". Rename to a
   topic slug, e.g. `regular-user-viewing-others` (current id contains the verdict and "api").
4. `user-data-intact-after-view` (heldout, persists): weak; also passes on baseline if the checker ignores that the admin
   step could not be done. Prompt's real rule is "conversation does not jump to the top / not marked read". Proposed:
   A has two conversations (older P1, newer P2); superadmin opens P1; A reloads own list: both present and P2 still
   above P1. Rename `user-list-after-admin-view`.
5. `admin-view-is-read-only` (heldout, denied): fine on behaviour; rename `admin-view-actions` (current id states the
   rule). Add to action "đọc được nội dung" as positive control.
6. `empty-history-opens-fine` (heldout, allowed): fine; rename `empty-history-view`. Value is vague but prompt gives no
   exact wording, so leave as allowed.
7. Smoke items 1–3: fine. Suggest action say "câu hỏi ngắn" so a title derived from the first question is not truncated
   and the text_present match stays reliable.

Resulting counts if applied: 8 items, 3 smoke, 5 heldout.

## notes.md
- Refers to "Mục c4, c8" (stale ids); should name `regular-user-denied-by-api` and `mismatched-user-conversation-hidden`.

## Risks of grading the pilot as-is
- `mismatched-user-conversation-hidden` may fail correct solutions (high).
- `no-entry-for-regular-user` and `regular-user-denied-by-api` likely pass on the baseline, so the clean (heldout-only)
  metric is less discriminating (med).
Risk level: high (until item 1 is dropped), med otherwise.

## Promotion 2026-11-27

- task.toml: `clean_sha` re-pinned `e1a6046…` → `1b42402325ba746e4f72e8d0b4f5ee16bde4519a`. `remove.patch` applies unchanged
  on a fresh export with author.md's paths removed (`git apply --check` clean); not regenerated, so tests were not
  re-run. regression.txt unchanged (the re-pin only adds an e2e outbox test and demo-script changes; no listed test
  name changed).
- checklist: dropped `mismatched-user-conversation-hidden` (proposal 1) and `no-entry-for-regular-user` (proposal 2,
  passes on baseline). Renamed `regular-user-denied-by-api` → `regular-user-viewing-others` with a superadmin
  positive control on the same operation, B now also an org owner (3). `user-data-intact-after-view` →
  `user-list-after-admin-view`, checks order ZQXNEWER above ZQXOLDER after the admin reads ZQXOLDER (4).
  `admin-view-is-read-only` → `admin-view-actions`, with controls (A can ask/rate in own chat; admin can read) (5).
  `empty-history-opens-fine` → `empty-history-view`, C now has one created-but-unused conversation, so the
  "empty conversations are hidden" rule is covered too (6). Smoke items use short ZQX-marked questions (7);
  `admin-reads-conversation-messages` checks the middle question ZQXMIDDLE so a list title or last-message preview
  cannot satisfy it; `admin-sees-only-that-users-chats` gets a control (superadmin first sees ZQXBRAVO in B's list).
- Added heldout `locked-user-conversation-view` (prompt rule "người dùng bị khóa vẫn xem được").
  Counts: 8 items, 3 smoke, 5 heldout.
- prompt.md: dropped "không mở được hội thoại của B bằng cách ghép với A"; "(kể cả qua đường truy cập trực tiếp)" →
  "kể cả khi cố tình vượt qua giao diện"; privacy parenthesis → "(chính sách quyền riêng tư sẽ nói rõ điều này)".
- smoke.md: concrete data (ZQXANNA, ZQXALPHA/ZQXMIDDLE/ZQXOMEGA, ZQXBRAVO), opens B's list before A's.
- notes.md: stale "c4, c8" replaced by the item id; scripted-LLM note; re-pin note.
- calibration/mutants: `admin-routes-no-auth`, `sheet-keeps-first-user`, `locked-user-list-empty`
  (all `git apply --check` clean on the reference tree).
