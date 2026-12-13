"""Shared models used across the whole project: activity logging,
in-app notifications, and portfolio bookmarks.

These models intentionally avoid GenericForeignKey for simplicity (per the
project's "choose the simplest option" guidance) — ActivityLog stores a
plain text object type + id + repr instead of a generic relation.
"""

from django.conf import settings
from django.db import models

from core.constants import (
    ACTION_CHOICES,
    NOTIFICATION_TYPE_CHOICES,
    NOTIF_GENERAL,
)


class ActivityLog(models.Model):
    """Audit trail entry for create/update/delete/verify/reject/login/export actions."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activity_logs",
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    object_type = models.CharField(max_length=100, blank=True)
    object_id = models.CharField(max_length=50, blank=True)
    object_repr = models.CharField(max_length=255, blank=True)
    summary = models.TextField(
        blank=True,
        help_text="Human-readable summary of the change (old -> new values for updates).",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["-created_at"]),
            models.Index(fields=["action"]),
        ]

    def __str__(self):
        return f"{self.get_action_display()} {self.object_type} #{self.object_id} by {self.user}"


class Notification(models.Model):
    """In-app notification shown via the navbar bell icon."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    message = models.CharField(max_length=255)
    type = models.CharField(max_length=20, choices=NOTIFICATION_TYPE_CHOICES, default=NOTIF_GENERAL)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    link = models.CharField(max_length=255, blank=True, help_text="Optional URL to redirect to.")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_read"]),
            models.Index(fields=["-created_at"]),
        ]

    def __str__(self):
        return f"Notification for {self.user}: {self.message[:40]}"


class Bookmark(models.Model):
    """A user's saved/favorited student portfolio."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bookmarks",
    )
    student = models.ForeignKey(
        "students.StudentProfile",
        on_delete=models.CASCADE,
        related_name="bookmarked_by",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "student")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} bookmarked {self.student}"
