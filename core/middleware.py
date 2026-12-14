"""Middleware that ensures every request's session has a language set."""

from django.conf import settings

from core.constants import LANGUAGE_ID


class LanguageMiddleware:
    """Defaults session language to Indonesian on first visit.

    This runs once per request before the view, so templates and views can
    always rely on `request.session[settings.LANGUAGE_SESSION_KEY]` existing.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.rstrip("/") != "/health" and settings.LANGUAGE_SESSION_KEY not in request.session:
            request.session[settings.LANGUAGE_SESSION_KEY] = LANGUAGE_ID
        return self.get_response(request)
