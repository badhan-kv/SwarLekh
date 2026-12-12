from unittest.mock import MagicMock, patch

import pytest
import requests

import command_router as cr
import groq_cleanup


def _response(reply_text: str, finish_reason: str = "stop") -> MagicMock:
    response = MagicMock(ok=True, status_code=200)
    response.json.return_value = {
        "choices": [{"message": {"content": reply_text}, "finish_reason": finish_reason}]
    }
    return response


def _error(status: int, retry_after: str | None = None) -> MagicMock:
    headers = {} if retry_after is None else {"retry-after": retry_after}
    return MagicMock(ok=False, status_code=status, headers=headers, text='{"error":"nope"}')


@pytest.fixture
def post():
    with patch("groq_cleanup.requests.post") as mock_post:
        yield mock_post


def _clean(post, mode, text, **kwargs):
    return groq_cleanup.clean("key", mode, text, **kwargs)


def _sent(post) -> dict:
    return post.call_args.kwargs["json"]


def test_clean_uses_transcribe_prompt_for_transcribe_mode(post):
    post.return_value = _response("hello there")
    _clean(post, cr.MODE_TRANSCRIBE, "hello")
    kwargs = _sent(post)
    assert kwargs["include_reasoning"] is False
    assert post.call_args.kwargs["headers"] == {"Authorization": "Bearer key"}
    assert kwargs["messages"][0]["content"] == groq_cleanup.TRANSCRIBE_PROMPT
    assert kwargs["messages"][1]["content"] == "<transcript>\nhello\n</transcript>"
    assert kwargs["model"] == groq_cleanup.DEFAULT_MODEL


def test_clean_uses_notes_prompt_for_notes_mode(post):
    post.return_value = _response("hello there")
    _clean(post, cr.MODE_NOTES, "hello")
    kwargs = _sent(post)
    assert kwargs["messages"][0]["content"] == groq_cleanup.NOTES_PROMPT


def test_clean_does_not_retry_a_long_retry_after(post):
    post.return_value = _error(429, retry_after="3600")
    with pytest.raises(requests.HTTPError, match="429 from Groq"):
        _clean(post, cr.MODE_TRANSCRIBE, "hello")
    post.assert_called_once()


@patch("retry.time.sleep")
def test_clean_retries_then_succeeds(mock_sleep, post):
    post.side_effect = [_error(429, retry_after="1"), _response("hello recovered")]
    assert _clean(post, cr.MODE_TRANSCRIBE, "hello") == "hello recovered"
    assert post.call_count == 2


@pytest.mark.parametrize("reply, finish_reason", [("", "stop"), (None, "stop"), ("hello", "length")])
def test_clean_rejects_empty_or_cut_off_reply(post, reply, finish_reason):
    post.return_value = _response(reply, finish_reason)
    with pytest.raises(RuntimeError, match="empty or cut-off"):
        _clean(post, cr.MODE_TRANSCRIBE, "hello")


def test_has_unclear_segment_true_when_marker_present():
    assert groq_cleanup.has_unclear_segment("Some text [UNCLEAR] more text") is True


def test_has_unclear_segment_false_when_absent():
    assert groq_cleanup.has_unclear_segment("Perfectly clean text.") is False


def test_clean_retries_when_output_drops_a_word(post):
    post.side_effect = [
        _response("I think we should rewrite that module."),  # missing "Honestly"
        _response("Honestly, I think we should rewrite that module."),
    ]
    result = _clean(post, cr.MODE_TRANSCRIBE, "Honestly, I think we should rewrite that module.")
    assert result == "Honestly, I think we should rewrite that module."
    assert post.call_count == 2
    # the retry's follow-up message names the dropped word
    kwargs = _sent(post)
    assert "honestly" in kwargs["messages"][-1]["content"].lower()


def test_clean_stops_retrying_after_max_attempts_and_returns_last(post, capsys):
    post.return_value = _response("still missing it")
    result = _clean(post, cr.MODE_TRANSCRIBE, "Honestly, keep it.", max_verify_retries=2)
    assert result == "still missing it"
    assert post.call_count == 3  # 1 initial + 2 verify-retries
    assert "honestly" in capsys.readouterr().out.lower()


ANSWER = "The logged outcomes are success, failure, and timeout, each recorded per request."


def test_clean_retries_when_model_answers_the_question(post):
    post.side_effect = [_response(ANSWER), _response("What are the logged outcomes?")]
    result = _clean(post, cr.MODE_TRANSCRIBE, "what are the logged outcomes")
    assert result == "What are the logged outcomes?"
    assert post.call_count == 2
    kwargs = _sent(post)
    assert "not a question" in kwargs["messages"][-1]["content"].lower()


def test_clean_falls_back_to_transcript_when_model_keeps_answering(post, capsys):
    post.return_value = _response(ANSWER)
    result = _clean(post, cr.MODE_TRANSCRIBE, "what are the logged outcomes")
    assert result == "what are the logged outcomes"
    assert "answered instead" in capsys.readouterr().out


def test_notes_mode_may_add_topic_headers_without_triggering_guard(post):
    post.return_value = _response("Release Planning:\n- Ship the beta on Friday.")
    result = _clean(post, cr.MODE_NOTES, "ship the beta on Friday")
    assert result == "- Ship the beta on Friday."
    post.assert_called_once()


def test_clean_no_retry_when_output_already_preserves_everything(post):
    post.return_value = _response("Honestly, keep it exactly.")
    _clean(post, cr.MODE_TRANSCRIBE, "Honestly, keep it exactly.")
    post.assert_called_once()


def test_notes_drop_headings_over_single_points_and_blank_lines_between_bullets():
    text = "Call Priya:\n- Call Priya.\n\nData Sheet:\n- Sheet is missing.\n\nQuotation:\n- Include shipping."
    assert groq_cleanup.format_notes(text) == "- Call Priya.\n- Sheet is missing.\n- Include shipping."


def test_notes_keep_headings_that_group_several_points():
    text = "Report:\n- Send it.\n\nMount:\n- Needs a new one.\n\n- Must fit the table.\n\n- Book the lab."
    assert groq_cleanup.format_notes(text) == (
        "- Send it.\n\nMount:\n- Needs a new one.\n- Must fit the table.\n- Book the lab."
    )


def test_clean_formats_notes_but_not_transcriptions(post):
    post.return_value = _response("Shipping:\n- Add shipping.")
    assert _clean(post, cr.MODE_NOTES, "add shipping") == "- Add shipping."
    post.return_value = _response("Add this:\n- shipping")
    assert _clean(post, cr.MODE_TRANSCRIBE, "add this shipping") == "Add this:\n- shipping"


def test_clean_accepts_a_self_correction_without_retrying(post):
    post.return_value = _response("The cell is the power.")
    result = _clean(post, cr.MODE_TRANSCRIBE, "The battery is no not battery the cell is the power.")
    assert result == "The cell is the power."
    post.assert_called_once()


def test_notes_do_not_retry_over_a_dropped_and(post):
    post.return_value = _response("- Send the report.\n- Book the lab.")
    _clean(post, cr.MODE_NOTES, "send the report and book the lab")
    post.assert_called_once()
