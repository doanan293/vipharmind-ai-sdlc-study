# Review (Opus, 2026-11-26): conversation-history

Changes:
- brief.md: dropped the parenthesised list; now "Làm chức năng lịch sử hội thoại ở thanh bên, cho xem lại, đổi tên và
  xóa giúp tôi." (still one sentence, no identifiers).
- `other-users-sidebar` (was `other-user-never-sees-my-chats`): as written it was a text_absent item the no-agent
  baseline passes (the base app has no list at all, so A's chat is trivially absent). B now asks a question first and
  the expect requires B's own chat to be in the sidebar while A's is not.
- `old-conversation-listed-in-sidebar`: the question text is also on screen in the open thread; action now moves to a
  fresh chat screen and uses a short question (titles are cut at some length), expect says the thread text does not
  count.
- Heldout ids renamed to topics instead of rules: `cancel-a-delete`, `old-link-after-delete`, `other-users-sidebar`,
  `other-user-delete-or-rename`, `blank-rename`, `new-user-empty-sidebar`.
- smoke.md step 5 no longer says "app hỏi xác nhận" (hinted at the heldout cancel item).
- prompt.md unchanged.

Final: 10 items, 4 smoke / 6 heldout, all intent; count unchanged.

Remaining risks:
- (low) `new-user-empty-sidebar` checks the exact text "Chưa có cuộc trò chuyện nào"; allowed because prompt.md says the
  user wants that message, but it is the one constant-text item.
- (low) `other-user-delete-or-rename` (api): tester must find the delete and rename calls in the build; "or" means
  both should be refused, checker should read it that way.
- Infinite scroll and "newest first" have no item (cost / ordering is hard to assert reliably); fine.
