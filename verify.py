"""Deterministic post-hoc check that a cleanup pass didn't drop or silently
substitute content it was supposed to preserve verbatim. This is what lets
groq_cleanup.clean() actually VERIFY and retry instead of just hoping the
prompt worked — a substituted word (e.g. "her" -> "Sarah's") shows up here as
the original word going missing, same as an outright dropped word.

Deliberately not perfect: it can't distinguish a wrongly-dropped word from a
correctly-dropped one inside an abandoned/restarted sentence (a real
disfluency-removal case the prompt allows). In practice that's rare relative
to the bugs this actually catches (dropped hedge words, silent substitutions),
so the trade-off favors catching more real issues over zero false positives.
"""

import re

_FILLER_RE = re.compile(r"\b(um+|uh+|erm+|like|so)\b", re.IGNORECASE)
_SO_THAT_RE = re.compile(r"\bso that\b", re.IGNORECASE)
_I_MEAN_RE = re.compile(r"\bi mean\b", re.IGNORECASE)
# Spoken cues that take back what was just said ("the battery, no, not battery,
# the cell"). A bare "no" is deliberately not one.
_CORRECTION_RE = re.compile(
    r"\b(?:no\W+not|no\W+no|no\W+wait|wait\W+no|no\W+sorry|sorry\W+not|(?:no|sorry)\W+i mean"
    r"|actually\W+no|no\W+actually|scratch that|or rather)\b",
    re.IGNORECASE,
)
_SENTENCE_END_RE = re.compile(r"[.!?]+\s")
_WORD_RE = re.compile(r"[a-z0-9']+")


def _normalize_quotes(text: str) -> str:
    return text.replace("’", "'").replace("‘", "'")


def _content_words(text: str) -> set[str]:
    text = _normalize_quotes(text)
    # "so that" is not a filler "so": losing it can reverse a sentence's meaning.
    text = _SO_THAT_RE.sub(" sothat ", text)
    text = _I_MEAN_RE.sub(" ", text)
    text = _FILLER_RE.sub(" ", text)
    return set(_WORD_RE.findall(text.lower()))


def _retracted_words(source: str) -> set[str]:
    """Words the speaker may have taken back: each correction cue plus what
    precedes it in the same sentence (the previous one if the cue starts a new
    sentence)."""
    words: set[str] = set()
    for cue in _CORRECTION_RE.finditer(source):
        before = source[:cue.start()].rstrip(" ,.!?;:-\u2013\u2014\u2026")
        words |= _content_words(_SENTENCE_END_RE.split(before)[-1] + " " + cue.group())
    return words


def missing_words(source: str, output: str, droppable: frozenset[str] = frozenset()) -> set[str]:
    """Content words present in `source` but absent anywhere in `output`,
    ignoring words the speaker explicitly took back."""
    return _content_words(source) - _content_words(output) - _retracted_words(source) - droppable


def added_words(source: str, output: str) -> set[str]:
    """Content words present in `output` but absent from `source`. A model that
    answers a dictated question instead of cleaning it up shows up here as a
    burst of new words. The "unclear" word from the [UNCLEAR] marker is ignored."""
    return _content_words(output) - _content_words(source) - {"unclear"}
