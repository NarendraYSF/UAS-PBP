"""Public helper functions other apps call instead of writing to core's
models directly. This is the sanctioned cross-app boundary: achievements,
students, accounts, etc. import `log_activity` / `create_notification`
from here rather than importing core.models internals ad hoc.
"""

import logging

from core.models import ActivityLog, Notification

logger = logging.getLogger(__name__)


def log_activity(user, action, obj=None, summary=""):
    """Record an ActivityLog entry.

    Wrapped in try/except: a logging failure must never roll back or block
    the caller's main action (e.g. a verification must still succeed even
    if writing the log entry fails). The failure itself is reported via
    logger.warning so it isn't silently swallowed.
    """
    try:
        object_type = obj.__class__.__name__ if obj is not None else ""
        object_id = str(obj.pk) if obj is not None else ""
        object_repr = str(obj) if obj is not None else ""
        ActivityLog.objects.create(
            user=user if getattr(user, "is_authenticated", False) else None,
            action=action,
            object_type=object_type,
            object_id=object_id,
            object_repr=object_repr,
            summary=summary,
        )
    except Exception:
        logger.warning(
            "Failed to write ActivityLog for action=%s object=%r user=%r",
            action,
            obj,
            user,
            exc_info=True,
        )


def create_notification(user, message, notif_type, link=""):
    """Create an in-app notification. Same best-effort guarantee as
    log_activity: failure to notify must not break the triggering action."""
    try:
        return Notification.objects.create(
            user=user, message=message, type=notif_type, link=link
        )
    except Exception:
        logger.warning(
            "Failed to create notification for user=%r message=%r",
            user,
            message,
            exc_info=True,
        )
        return None


def diff_summary(old_values: dict, new_values: dict) -> str:
    """Build a human-readable 'field: old -> new' summary for update logs."""
    lines = []
    for field, new_val in new_values.items():
        old_val = old_values.get(field)
        if old_val != new_val:
            lines.append(f"{field}: '{old_val}' -> '{new_val}'")
    return "; ".join(lines) if lines else "No field changes detected."
