from sdlc_harness.tasks import count_sentences


def test_count_sentences_ignores_dots_inside_code_and_paths():
    text = "Call `a.b.c()` on version 1.5 of /api/v1/x.json. Then stop! Why? Done."
    assert count_sentences(text) == 4
