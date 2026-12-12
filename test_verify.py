import pytest

import verify


def test_missing_words_empty_when_content_preserved():
    source = "I need to buy milk and eggs."
    output = "Buy milk and eggs, I need to."
    assert verify.missing_words(source, output) == set()


def test_missing_words_detects_dropped_word():
    source = "Honestly, I think we should rewrite that module."
    output = "I think we should rewrite that module."
    assert verify.missing_words(source, output) == {"honestly"}


def test_missing_words_detects_substitution():
    source = "Sarah's out sick this week. Redirect her emails to me."
    output = "Sarah's out sick this week. Redirect Sarah's emails to me."
    assert verify.missing_words(source, output) == {"her"}


def test_missing_words_ignores_filler_removal():
    source = "Um, so I think, uh, this is like, fine."
    output = "I think this is fine."
    assert verify.missing_words(source, output) == set()


def test_missing_words_ignores_i_mean_phrase():
    source = "I mean, this is the plan."
    output = "This is the plan."
    assert verify.missing_words(source, output) == set()


def test_missing_words_ignores_case_and_punctuation():
    source = "It's Thursday, right?"
    output = "IT IS THURSDAY RIGHT"
    # "it's" vs "it is" differ at the word level (apostrophe-s contraction is
    # a different token from "is") — only checking case/punctuation-insensitivity here.
    assert "thursday" not in verify.missing_words(source, output)
    assert "right" not in verify.missing_words(source, output)


def test_missing_words_normalizes_curly_apostrophes():
    source = "don't forget"
    output = "don’t forget"  # curly apostrophe, as models often output
    assert verify.missing_words(source, output) == set()


def test_missing_words_allows_exact_repetition_removal():
    source = "the meeting is at three the meeting is at three"
    output = "the meeting is at three"
    assert verify.missing_words(source, output) == set()


def test_missing_words_ignores_extra_words_in_output():
    # Topic headers in notes mode introduce new vocabulary — that's fine,
    # missing_words only checks the source->output direction.
    source = "buy milk"
    output = "Groceries:\n- buy milk"
    assert verify.missing_words(source, output) == set()


def test_dropping_so_that_is_reported():
    assert verify.missing_words("this was so that noise stays out", "This was because noise stays out.")
    assert not verify.missing_words("so we left early", "We left early.")


@pytest.mark.parametrize("source", [
    "The battery is no not battery the cell is the power.",
    "The battery is, no, not battery, the cell is the power.",
    "The battery is... No, not battery. The cell is the power.",
])
def test_words_taken_back_by_the_speaker_may_be_dropped(source):
    assert not verify.missing_words(source, "The cell is the power.")


def test_words_outside_the_correction_are_still_protected():
    source = "Charge it fully. The battery is no wait the cell is the power."
    assert verify.missing_words(source, "The cell is the power.") == {"charge", "it", "fully"}


def test_a_plain_no_is_not_a_correction():
    assert verify.missing_words("there is no power in the cell", "Power in the cell.") == {"there", "is", "no"}
