"""Template tags that render translated labels for choice fields
(category, level, prodi, training type, status, activity action).

Choice values in the DB stay stable codes ("akademik"); the dictionary maps
them to display text in the active language.
"""

from django import template

from core.i18n import get_language, translate

register = template.Library()


def _lookup(context, prefix, value):
    lang = get_language(context.get("request")) if context.get("request") else "id"
    return translate(f"{prefix}{value}", lang)


@register.simple_tag(takes_context=True)
def category_label(context, value):
    return _lookup(context, "cat_", value)


@register.simple_tag(takes_context=True)
def level_label(context, value):
    return _lookup(context, "level_", value)


@register.simple_tag(takes_context=True)
def prodi_label(context, value):
    return _lookup(context, "prodi_", value)


@register.simple_tag(takes_context=True)
def training_type_label(context, value):
    return _lookup(context, "type_", value)


@register.simple_tag(takes_context=True)
def status_label(context, value):
    return _lookup(context, "status_", value)


@register.simple_tag(takes_context=True)
def action_label(context, value):
    return _lookup(context, "act_", value)
