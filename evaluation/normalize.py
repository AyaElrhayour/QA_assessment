"""Term normalization for event matching."""
import unicodedata


def normalize_term(term: str | None) -> str | None:
    """NFC, strip, collapse whitespace, casefold. Punctuation is kept."""
    if term is None:
        return None
    return " ".join(unicodedata.normalize("NFC", term).split()).casefold()
