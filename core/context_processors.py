"""Context processors making language and notification state available in
every template without each view having to pass them explicitly."""

import logging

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
