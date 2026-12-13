"""Query and filtering services for the students app so views stay thin."""

from django.db.models import Count, Q

from core.constants import STATUS_VERIFIED
from students.models import Organization, StudentProfile, Training


def get_filtered_students(*, query="", prodi=""):
    """Return StudentProfile queryset filtered by keyword/prodi with verified counts."""
    qs = (
        StudentProfile.objects.select_related("user")
        .annotate(
            verified_achievement_count=Count(
                "achievements",
                filter=Q(achievements__status=STATUS_VERIFIED),
                distinct=True,
            )
        )
        .order_by("full_name")
    )
    if query:
        qs = qs.filter(
            Q(full_name__icontains=query)
            | Q(nim__icontains=query)
            | Q(email__icontains=query)
        )
    if prodi:
        qs = qs.filter(prodi=prodi)
    return qs


def get_visible_organizations(user, *, query=""):
    """Return organizations visible to `user` (all for admin, own for student)."""
    qs = Organization.objects.select_related("student", "student__user").order_by("-period_start", "name")
    if not user.is_staff:
        qs = qs.filter(student__user=user)
    if query:
        qs = qs.filter(
            Q(name__icontains=query)
            | Q(position__icontains=query)
            | Q(student__full_name__icontains=query)
            | Q(student__nim__icontains=query)
        )
    return qs


def get_visible_trainings(user, *, query="", jenis=""):
    """Return trainings/seminars visible to `user` (all for admin, own for student)."""
    qs = Training.objects.select_related("student", "student__user").order_by("-date", "name")
    if not user.is_staff:
        qs = qs.filter(student__user=user)
    if query:
        qs = qs.filter(
            Q(name__icontains=query)
            | Q(organizer__icontains=query)
            | Q(student__full_name__icontains=query)
            | Q(student__nim__icontains=query)
        )
    if jenis:
        qs = qs.filter(jenis=jenis)
    return qs
