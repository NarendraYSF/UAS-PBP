"""Achievement domain models: achievements with supporting documents,
documentation photos, and a manager that owns the complex filter/search
queries so views stay thin.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from core.constants import (
    ACHIEVEMENT_CATEGORY_CHOICES,
    ACHIEVEMENT_LEVEL_CHOICES,
    ACHIEVEMENT_STATUS_CHOICES,
    STATUS_PENDING,
    STATUS_VERIFIED,
)


class AchievementQuerySet(models.QuerySet):
    """Query helpers shared by list views, dashboard and exports."""

    def visible_to(self, user):
        """Admin sees everything; a student only sees their own records."""
        if user.is_staff:
            return self
        return self.filter(student__user=user)

    def verified(self):
        return self.filter(status=STATUS_VERIFIED)

    def with_related(self):
        return self.select_related("student", "student__user", "verified_by").prefetch_related(
            "documents", "photos"
        )

    def search(self, keyword):
        """Free-text search over achievement name, organizer, student name/NIM."""
        if not keyword:
            return self
        return self.filter(
            Q(name__icontains=keyword)
            | Q(organizer__icontains=keyword)
            | Q(description__icontains=keyword)
            | Q(student__full_name__icontains=keyword)
            | Q(student__nim__icontains=keyword)
        )

    def apply_filters(self, *, category=None, year=None, prodi=None, status=None):
        """Combined filters used by list views, ranking-adjacent listings and
        the Excel export (same filters → same rows)."""
        qs = self
        if category:
            qs = qs.filter(category=category)
        if year:
            qs = qs.filter(year=year)
        if prodi:
            qs = qs.filter(student__prodi=prodi)
        if status:
            qs = qs.filter(status=status)
        return qs

    def years_in_use(self):
        return list(
            self.order_by("-year").values_list("year", flat=True).distinct()
        )


class AchievementManager(models.Manager.from_queryset(AchievementQuerySet)):
    pass


class Achievement(models.Model):
    student = models.ForeignKey(
        "students.StudentProfile", on_delete=models.CASCADE, related_name="achievements"
    )
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=ACHIEVEMENT_CATEGORY_CHOICES)
    level = models.CharField(max_length=20, choices=ACHIEVEMENT_LEVEL_CHOICES)
    organizer = models.CharField(max_length=200)
    event_date = models.DateField(null=True, blank=True)
    year = models.IntegerField(validators=[MinValueValidator(2000), MaxValueValidator(2100)])
    rank = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=ACHIEVEMENT_STATUS_CHOICES, default=STATUS_PENDING)
    admin_note = models.TextField(blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_achievements",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = AchievementManager()

    class Meta:
        ordering = ["-year", "-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["category"]),
            models.Index(fields=["year"]),
            models.Index(fields=["student", "status"]),
        ]

    def __str__(self):
        return self.name

    @property
    def is_verified(self):
        return self.status == "terverifikasi"

    def as_log_dict(self):
        """Field snapshot used to build update diffs in ActivityLog."""
        return {
            "name": self.name,
            "category": self.category,
            "level": self.level,
            "organizer": self.organizer,
            "year": self.year,
            "rank": self.rank,
            "status": self.status,
        }


class AchievementDocument(models.Model):
    achievement = models.ForeignKey(
        Achievement, on_delete=models.CASCADE, related_name="documents"
    )
    file = models.FileField(upload_to="achievement_documents/")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    caption = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return self.caption or self.file.name


class AchievementPhoto(models.Model):
    achievement = models.ForeignKey(
        Achievement, on_delete=models.CASCADE, related_name="photos"
    )
    image = models.ImageField(upload_to="achievement_photos/")
    caption = models.CharField(max_length=200, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return self.caption or self.image.name
