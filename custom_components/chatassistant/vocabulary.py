"""Names and terms that the AI evaluation of transcripts should spell correctly."""

from __future__ import annotations

from collections.abc import Callable

from homeassistant.core import HomeAssistant

from .texts import home_text

MAX_TERMS = 100
MAX_TERM_LENGTH = 60


def clean_terms(raw: object) -> list[str]:
    """Return the terms in their order, without blanks and repeated entries."""
    if not isinstance(raw, list):
        return []
    terms = (" ".join(str(term).split()) for term in raw)
    # Two spellings that differ only in case contradict each other: first one wins
    unique: dict[str, str] = {}
    for term in filter(None, terms):
        unique.setdefault(term.casefold(), term)
    return list(unique.values())


def terms_fit(terms: list[str]) -> bool:
    """Every request carries the list, so it has to stay short."""
    return len(terms) <= MAX_TERMS and all(
        len(term) <= MAX_TERM_LENGTH for term in terms
    )


def with_vocabulary(hass: HomeAssistant, terms: list[str], text: str) -> str:
    """Put the word list in front of a request; without terms it stays as it is."""
    if not terms:
        return text
    listed = "\n".join(f"- {term}" for term in terms)
    return f"{home_text(hass, 'ai_vocabulary', terms=listed)}\n\n{text}"


def vocabulary_request(
    hass: HomeAssistant, terms: list[str], build: Callable[[str], str]
) -> Callable[[str], str]:
    """Wrap a request builder so that every part and the merge get the list."""

    def request(transcript: str) -> str:
        return with_vocabulary(hass, terms, build(transcript))

    return request
