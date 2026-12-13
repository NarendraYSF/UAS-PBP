"""Student domain models.

`StudentProfile` is created for every registered student account. This app
also owns the student's organizational and training records (added in a
later milestone) since they are part of one student's profile domain.
"""

import logging

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from core.constants import PRODI_CHOICES, TRAINING_PELATIHAN, TRAINING_TYPE_CHOICES

logger = logging.getLogger(__name__)


class StudentProfile(models.Model):
    """Public profile data for a student account (role: mahasiswa)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="student_profile",
    )
    full_name = models.CharField(max_length=150)
    nim = models.CharField(max_length=20, unique=True, help_text="Nomor Induk Mahasiswa")
    prodi = models.CharField(max_length=50, choices=PRODI_CHOICES)
    fakultas = models.CharField(max_length=100, default="Sains dan Teknologi")
    email = models.EmailField()
    photo = models.ImageField(upload_to="profile_photos/", blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True)
    bio = models.TextField(blank=True, max_length=500)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["full_name"]
        indexes = [
            models.Index(fields=["prodi"]),
            models.Index(fields=["nim"]),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.nim})"

    def save(self, *args, **kwargs):
        """Generate a unique public slug on first save (used by portfolio URL)."""
        if not self.slug:
            base = slugify(f"{self.full_name}-{self.nim}") or f"student-{self.user_id}"
            slug = base
            counter = 1
            while StudentProfile.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("portfolio:public_portfolio", kwargs={"slug": self.slug})

    @property
    def prodi_display(self):
        return self.get_prodi_display()

    @property
    def is_admin_user(self):
        return self.user.is_staff

    def as_log_dict(self):
        return {
            "full_name": self.full_name,
            "nim": self.nim,
            "prodi": self.prodi,
            "email": self.email,
            "phone": self.phone,
            "bio": self.bio,
        }


class Organization(models.Model):
    """Student organizational experience record."""

    student = models.ForeignKey(
        StudentProfile, on_delete=models.CASCADE, related_name="organizations"
    )
    name = models.CharField(max_length=150)
    position = models.CharField(max_length=120)
    period_start = models.DateField()
    period_end = models.DateField(null=True, blank=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-period_start", "name"]

    def __str__(self):
        return f"{self.name} — {self.position}"

    def as_log_dict(self):
        return {
            "name": self.name,
            "position": self.position,
            "period_start": str(self.period_start),
            "period_end": str(self.period_end) if self.period_end else "",
            "description": self.description,
        }


class Training(models.Model):
    """Training or seminar attended by a student, with optional certificate."""

    student = models.ForeignKey(
        StudentProfile, on_delete=models.CASCADE, related_name="trainings"
    )
    name = models.CharField(max_length=200)
    jenis = models.CharField(
        max_length=20, choices=TRAINING_TYPE_CHOICES, default=TRAINING_PELATIHAN
    )
    organizer = models.CharField(max_length=150)
    date = models.DateField()
    certificate_file = models.FileField(
        upload_to="training_certificates/", blank=True, null=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "name"]

    def __str__(self):
        return self.name

    def as_log_dict(self):
        return {
            "name": self.name,
            "jenis": self.jenis,
            "organizer": self.organizer,
            "date": str(self.date),
        }
