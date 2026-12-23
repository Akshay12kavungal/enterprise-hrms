"""Shared security utilities for exports and PII handling."""

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value):
    """Neutralize CSV/XLSX formula injection while preserving numeric types."""
    if value is None or isinstance(value, (int, float, bool)):
        return value
    text = str(value)
    if text.startswith(_FORMULA_PREFIXES) or text.lstrip().startswith(("=", "+", "-", "@")):
        return f"'{text}"
    return text


def mask_pii(value: str | None, visible_tail: int = 4) -> str:
    """Mask a sensitive identifier string, keeping only the trailing characters."""
    if not value:
        return ""
    text = str(value)
    if len(text) <= visible_tail:
        return "*" * len(text)
    return ("*" * (len(text) - visible_tail)) + text[-visible_tail:]
