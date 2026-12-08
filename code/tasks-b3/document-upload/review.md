# Review: document-upload (Opus, 2026-11-27)

Items 8 → 8 (3 smoke, 5 heldout). brief.md, prompt.md and smoke.md are unchanged because they already comply. The brief is one sentence and "Markdown" is a file format, not a code identifier. prompt.md states every graded rule: file types, where the title comes from, keep the text as-is, UTF-8 only, too-large files refused at once, ask before replacing, and upload is not save. The ids are already topic slugs.

Changes:
- `very-large-files`: the test file goes from ~5 MB (5.8 MB in fact) to ~10 MB. prompt.md gives no number ("cỡ vài MB trở lên"). The reference limit is 1 MB and the Sonnet alternative uses 2 MB. A correct solution could reasonably choose 5 MB, and 5.8 MB was too close to that. 10 MB is clearly "vài MB trở lên", so any limit up to about 8 MB passes, while the `no-size-limit` mutant, which loads the whole file into the editor, still fails. Updated the recipe in notes.md (`* 300000`, 34 bytes per sentence, about 10.2 MB). No proxy or server body limit exists that could refuse the file on its own: `api-proxy.ts` has none, and Starlette spools file parts.
- `upload-over-typed-content`: the action now says the confirmation can be an in-page dialog or the browser's own confirm. notes.md now tells the tester to register a Playwright `dialog` handler, and what to do if selecting the same file again fires no change event. Before this, a correct solution that uses `window.confirm` could have been auto-dismissed or left hanging by the tester harness.

Judged and kept:
- `non-utf8-files`: the strictness is fair. prompt.md explicitly asks to refuse non-UTF-8 files with a message and no garbled text. The cp1252 file ("Liêu dùng ZQXWIN", bytes 0xEA 0x75) is invalid UTF-8 with no NUL bytes, so it tests the encoding rule alone. A solution that auto-detects the encoding and converts the file would fail, but that goes against the stated wish. The item has its control: a UTF-8 .txt file is accepted first. The `lenient-decoding` mutant (U+FFFD replacement) fails it.
- `unsupported-file-type`, `upload-without-save` and `very-large-files` each have a positive control, and the base has no upload control at all, so it fails all 8 items.
- Mutants: each breaks exactly its named item: no size check → `very-large-files`, replacement decoding → `non-utf8-files`, replace without asking → `upload-over-typed-content`.

Remaining risks:
- Not graded: empty files, `.markdown`, uploading from the edit-existing-document screen, error language, and permissions. They are listed in notes.md and are acceptable gaps, but two prompt rules (empty file, upload while editing) have no item. Low.
- The tester must create the files, including a real PDF and a 10 MB file, and feed them in with `setInputFiles`. notes.md has a recipe for each. Low-medium.
- `text-file-title-from-filename` expects the filename stem exactly ("ghi-chu-zqxtxt"). A solution that prettifies the stem (spaces for dashes) would fail. prompt.md says "lấy tên tệp bỏ phần đuôi", so this is stated, but it is a little strict. Low.
- If the no-limit mutant loads 10 MB into the editor, the browser may slow down. For the mutant that still yields a fail; it does not affect correct solutions.

Risk level: low-medium.
