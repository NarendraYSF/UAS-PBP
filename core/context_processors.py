"""Context processors making language, notification, and analytics state available
in every template without each view having to pass them explicitly."""

import logging

from django.conf import settings

from core.i18n import get_language

logger = logging.getLogger(__name__)


def i18n_context(request):
    """Expose the current language code to all templates."""
    return {"current_language": get_language(request)}


def notifications_context(request):
    """Expose the unread notification count for the navbar bell badge."""
    if not request.user.is_authenticated:
        return {"unread_notification_count": 0}
    try:
        count = request.user.notifications.filter(is_read=False).count()
    except Exception:
        # Observability: never let a notification-count failure break page
        # rendering; log it and degrade to zero.
        logger.warning("Failed to compute unread notification count for user %s", request.user.pk)
        count = 0
    return {"unread_notification_count": count}


def analytics_context(request):
    """Expose whether Vercel Web Analytics should be injected into templates."""
    return {
        "vercel_analytics_enabled": bool(
            getattr(settings, "VERCEL_ANALYTICS_ENABLED", False)
        )
    }
