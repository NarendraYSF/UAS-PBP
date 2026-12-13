"""Template tags for preserving query strings across pagination/filter links."""

from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def url_replace(context, **kwargs):
    """Return the current querystring with the given keys replaced.

    Used by the pagination partial so active filters survive page changes,
    e.g. ?q=foo&page=2 keeps q while moving to page 3.
    """
    query = context["request"].GET.copy()
    for key, value in kwargs.items():
        query[key] = value
    return query.urlencode()
