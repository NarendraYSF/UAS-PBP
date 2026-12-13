"""Dictionary-based translation registry (custom i18n, not gettext).

`TRANSLATIONS[lang][key]` holds the string for that language. The `trans`
template tag (core/templatetags/i18n_tags.py) looks keys up here based on
the language stored in the session.
"""

from core.translations.id import TRANSLATIONS_ID
from core.translations.en import TRANSLATIONS_EN

TRANSLATIONS = {
    "id": TRANSLATIONS_ID,
    "en": TRANSLATIONS_EN,
}
