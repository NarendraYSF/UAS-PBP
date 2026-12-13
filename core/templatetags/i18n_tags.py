"""Custom translation template tag: {% trans "key" %} or {% trans "key" name=value %}.

This is intentionally separate from Django's built-in {% translate %} tag
(which relies on gettext) — the project uses its own dictionary-based system.
"""

from django import template

from core.i18n import get_language, translate

register = template.Library()


@register.simple_tag(takes_context=True)
def trans(context, key, **kwargs):
    """Render the translated string for `key` in the current session language."""
    request = context.get("request")
    lang = get_language(request) if request else "id"
    return translate(key, lang, **kwargs)
