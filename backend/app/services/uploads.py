"""Evidence-file validation. Files are identified by their content (magic bytes), not by name or client type.

Allowed: PNG, JPEG, WebP, PDF, plain text and Markdown. Everything else (HTML, SVG, scripts, archives,
Office files) is refused. Files are only ever served as downloads with ``nosniff`` and a sandboxing CSP.
"""

from __future__ import annotations

import re
import unicodedata

ALLOWED = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "pdf": "application/pdf",
    "txt": "text/plain",
    "md": "text/markdown",
}


class UploadRejected(ValueError):
    pass


def safe_filename(name: str) -> str:
    name = unicodedata.normalize("NFKC", name or "").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[\x00-\x1f\x7f\"<>:|?*]", "", name).strip(" .")
    if not name:
        raise UploadRejected("The file needs a name.")
    stem, dot, ext = name.rpartition(".")
    if not dot:
        raise UploadRejected("The file name needs an extension (png, jpg, webp, pdf, txt or md).")
    return f"{stem[:150]}.{ext.lower()[:10]}"


def sniff(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if len(data) > 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data.startswith(b"%PDF-"):
        return "pdf"
    if b"\x00" in data:
        return None
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    head = text[:1024].lstrip().lower()
    if head.startswith(("<!doctype", "<html", "<svg", "<?xml", "<script")):
        return None
    return "text"


def validate(filename: str, data: bytes) -> tuple[str, str]:
    """Return (safe file name, content type) or raise UploadRejected."""
    name = safe_filename(filename)
    ext = name.rsplit(".", 1)[1]
    if ext not in ALLOWED:
        raise UploadRejected("Only PNG, JPEG, WebP, PDF, TXT and MD files can be uploaded.")
    if not data:
        raise UploadRejected("The file is empty.")
    kind = sniff(data)
    if kind is None:
        raise UploadRejected("The file content is not an allowed type.")
    expected = {"jpeg": "jpg", "txt": "text", "md": "text"}.get(ext, ext)
    if kind != expected:
        raise UploadRejected("The file extension does not match its content.")
    content_type = ALLOWED[ext]
    if content_type.startswith("text/"):
        content_type += "; charset=utf-8"
    return name, content_type
