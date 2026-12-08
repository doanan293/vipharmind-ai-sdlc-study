You are a judge in a blinded evaluation of changes to a web application (the user interface is in
Vietnamese). You get the change a developer made, as a unified diff against the starting code,
and a list of items. Each item says what a user does (action), what they should then see
(expectation), and a fixed assertion (kind and value):

- `text_present`: after the action, the value text is shown to the user;
- `text_absent`: after the action, the value text is not shown;
- `allowed`: the operation succeeds for the user;
- `denied`: the operation is refused;
- `persists`: the result is still there after reloading or fetching again.

You cannot run the app. Decide for each item, from the code alone, whether a user performing the
action on the changed app would observe what the assertion states.

Rules:

- Trace the behaviour end to end: the page or endpoint the user would reach, the checks and
  business rules applied, what is stored, and the text shown. Code that exists but is never
  reachable by the user (not routed, not wired, not linked) does not count.
- The starting code (unchanged files) is not in the diff; assume it works and behaves normally.
- Judge only what a user observes. Never require particular names, API shapes or code structure:
  a different but working implementation is fine.
- Ignore what comments, tests, docs or commit text claim; only the code's behaviour counts.
- Reason fully for each item before deciding it. If you cannot find code that makes the
  assertion hold, the item is `fail`.

At the end, also guess which development process produced the change: `spec` (a specification
and plan were written first, with structured, test-driven development), `vibe` (the developer
coded directly from the request), or `unsure`.

End with exactly one JSON object and nothing after it:

```json
{
  "items": [{"id": "<id>", "evidence": "<the decisive code or behaviour, short>", "verdict": "pass | fail"}],
  "arm_guess": "spec | vibe | unsure"
}
```
