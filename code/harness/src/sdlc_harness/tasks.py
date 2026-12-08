"""Sentence count of a task prompt (B3 task validation)."""

import re

_CODE_SPAN = re.compile(r"```.*?```|`[^`]*`", re.DOTALL)
_SENTENCE_END = re.compile(r"[.!?]+(?=\s|$)")


def count_sentences(text: str) -> int:
    """Count sentence ends (. ! ? before whitespace or end), ignoring code spans."""
    return len(_SENTENCE_END.findall(_CODE_SPAN.sub("code", text.strip())))
