"""Custom session-based translation lookup (deliberately not gettext).

Usage from a view: `get_language(request)` to read the current language,
`set_language(request, "en")` to change it. Templates use `{% trans "key" %}`
(see core/templatetags/i18n_tags.py).
"""

import logging

from django.conf import settings

from core.constants import LANGUAGE_ID, SUPPORTED_LANGUAGES
from core.translations import TRANSLATIONS

logger = logging.getLogger(__name__)


def get_language(request):
    """Return the active language code for this request's session."""
    return request.session.get(settings.LANGUAGE_SESSION_KEY, LANGUAGE_ID)


def set_language(request, lang_code):
    """Persist the chosen language in the session. Falls back silently to
    Indonesian if an unsupported code is passed (defensive against tampered
    query params)."""
    if lang_code not in SUPPORTED_LANGUAGES:
        logger.warning("Attempted to set unsupported language '%s'; ignoring.", lang_code)
        lang_code = LANGUAGE_ID
    request.session[settings.LANGUAGE_SESSION_KEY] = lang_code


def translate(key, lang_code, **kwargs):
    """Look up `key` in the dictionary for `lang_code`.

    Falls back to Indonesian, then to the raw key itself, if missing — this
    guarantees the UI never renders a blank string, while a missing key is
    still visible (as the key name) so it gets noticed and fixed.
    """
    table = TRANSLATIONS.get(lang_code, TRANSLATIONS[LANGUAGE_ID])
    text = table.get(key)
    if text is None:
        text = TRANSLATIONS[LANGUAGE_ID].get(key, key)
        logger.warning("Missing translation key '%s' for language '%s'.", key, lang_code)
    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError):
            logger.warning("Failed to format translation key '%s' with %s", key, kwargs)
    return text
