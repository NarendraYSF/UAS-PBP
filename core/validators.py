"""Shared upload validation and filename sanitization helpers.

Server-side validation is authoritative; any client-side JS check is a UX
convenience only. Extensions are checked as well as size, and filenames are
sanitized before storage.
"""

import os

from django.core.exceptions import ValidationError
from django.utils.text import slugify

from core.i18n import translate


def validate_upload(file, allowed_extensions, max_size_mb=5, lang="id"):
    """Validate an uploaded file's extension and size in the active language."""
    extension = os.path.splitext(file.name)[1].lower().lstrip(".")
    if extension not in allowed_extensions:
        raise ValidationError(
            translate(
                "err_invalid_file_type",
                lang,
                exts=", ".join(allowed_extensions).upper(),
            )
        )
    max_bytes = max_size_mb * 1024 * 1024
    if file.size > max_bytes:
        raise ValidationError(
            translate("err_file_too_large", lang, max_mb=max_size_mb)
        )


def sanitize_filename(filename):
    """Strip directories and unsafe characters; keep a lowercase extension.

    Django's storage layer also sanitizes names, but doing it explicitly
    keeps stored names predictable and avoids surprises on any backend.
    """
    base = os.path.basename(filename)
    stem, extension = os.path.splitext(base)
    stem = slugify(stem) or "file"
    return f"{stem}{extension.lower()}"
