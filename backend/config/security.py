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


_MAGIC_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".docx": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
    ".doc": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
}


def validate_file_signature(uploaded_file, ext: str) -> tuple[bool, str]:
    """Verify an uploaded file's leading magic bytes match its extension.

    TXT files are checked to reject null bytes (binary payloads disguised as .txt).
    """
    ext = (ext or "").lower()
    if not ext.startswith("."):
        ext = f".{ext}"

    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    try:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(0)
        header = uploaded_file.read(16) or b""
    finally:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(pos)

    if ext == ".txt":
        if b"\x00" in header:
            return False, "File content does not appear to be plain text."
        return True, ""

    signatures = _MAGIC_SIGNATURES.get(ext)
    if not signatures:
        return True, ""
    if not any(header.startswith(sig) for sig in signatures):
        return False, f"File signature does not match {ext} format."
    return True, ""
