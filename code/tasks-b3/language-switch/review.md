# Opus review: language-switch

Changes:
- brief.md: "tiếng Việt / tiếng Anh" -> "giữa tiếng Việt và tiếng Anh" (removed the slash so it reads like a typed sentence).
- Renamed the heldout ids to topic-only slugs: other-pages-follow-language -> language-on-other-pages, language-kept-on-login-page -> language-on-login-page, language-kept-after-login-again -> language-after-login-again, email-follows-chosen-language -> email-language.
- Checked the `value` strings: "Settings", "Cài đặt", "Sign out" and "Your ViPharmind verification code" all exist in the base code (en/vi common.json and settings.json, backend account/messages.py). None of them comes only from the reference, so any correct solution shows them.

Remaining risks (low):
- The tester must start with the browser language set to Vietnamese, or `switch-to-english-immediately` means nothing (see notes.md).
- `language-on-login-page` fails a design that stores the language only in the server profile. prompt.md asks for this explicitly (the login page follows the choice, and the choice is kept per browser), so the item is intent.
- "Sign out" may sit inside a closed sidebar menu. The tester has to open it.
