"""Achievement views: list/search/filter, detail, CRUD, document/photo uploads,
admin verification queue & actions, and Excel export.

All ownership and role checks are enforced server-side (no IDOR).
"""

import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView
from django.contrib.auth.mixins import LoginRequiredMixin

from achievements.forms import (
    AchievementDocumentForm,
    AchievementForm,
    PhotoMultiUploadForm,
)
from achievements.models import Achievement, AchievementDocument, AchievementPhoto
from achievements.services import export_achievements_to_excel, verify_achievement_record
from core.constants import (
    ACHIEVEMENT_CATEGORY_CHOICES,
    ACHIEVEMENT_STATUS_CHOICES,
    ACTION_CREATE,
    ACTION_DELETE,
    ACTION_EXPORT,
    ACTION_UPDATE,
    PRODI_CHOICES,
    STATUS_PENDING,
    STATUS_REJECTED,
    STATUS_VERIFIED,
)
from core.i18n import get_language, translate
from core.mixins import AdminRequiredMixin, OwnerRequiredMixin, admin_required
from core.utils import diff_summary, log_activity

logger = logging.getLogger(__name__)


def _visible_achievements(user):
    """Base queryset: admins see all, students only their own."""
    return Achievement.objects.visible_to(user)


def _owned_achievement(request, pk):
    """Fetch an achievement the user may manage, or raise 404.

    Scoping the queryset (instead of fetching then checking) guarantees a
    student cannot reach another student's achievement by URL manipulation.
    """
    return get_object_or_404(_visible_achievements(request.user), pk=pk)


def _list_context(request):
    """Shared filter context for list + export (same filters, same rows)."""
    q = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    year = request.GET.get("year", "").strip()
    prodi = request.GET.get("prodi", "").strip() if request.user.is_staff else ""
    status = request.GET.get("status", "").strip()

    year_val = int(year) if year.isdigit() else None
    qs = (
        _visible_achievements(request.user)
        .with_related()
        .search(q)
        .apply_filters(
            category=category or None,
            year=year_val,
            prodi=prodi or None,
            status=status or None,
        )
    )
    return qs, {"q": q, "category": category, "year": year, "prodi": prodi, "status": status}


def _first_form_error(form):
    for errors in form.errors.values():
        if errors:
            return errors[0]
    return ""


class AchievementListView(LoginRequiredMixin, ListView):
    template_name = "achievements/achievement_list.html"
    context_object_name = "achievements"
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        self._filters = None
        qs, filters = _list_context(self.request)
        self._filters = filters
        return qs.order_by("-year", "-created_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        base = _visible_achievements(self.request.user)
        context.update(
            {
                "filters": self._filters,
                "categories": ACHIEVEMENT_CATEGORY_CHOICES,
                "statuses": ACHIEVEMENT_STATUS_CHOICES,
                "years": base.years_in_use(),
                "is_admin": self.request.user.is_staff,
                "total_count": base.count(),
            }
        )
        if self.request.user.is_staff:
            context["prodis"] = PRODI_CHOICES
        return context


class AchievementDetailView(OwnerRequiredMixin, DetailView):
    model = Achievement
    template_name = "achievements/achievement_detail.html"
    context_object_name = "achievement"

    def get_queryset(self):
        return Achievement.objects.with_related()

    def get_owner_user(self, obj):
        return obj.student.user

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        lang = get_language(self.request)
        context.update(
            {
                "document_form": AchievementDocumentForm(lang=lang),
                "photo_form": PhotoMultiUploadForm(lang=lang),
                "can_manage": self.request.user.is_staff
                or self.object.student.user == self.request.user,
            }
        )
        return context


class AchievementCreateView(LoginRequiredMixin, CreateView):
    model = Achievement
    form_class = AchievementForm
    template_name = "achievements/achievement_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["lang"] = get_language(self.request)
        kwargs["is_admin"] = self.request.user.is_staff
        return kwargs

    def form_valid(self, form):
        if self.request.user.is_staff:
            form.instance.student = form.cleaned_data["student"]
        else:
            profile = getattr(self.request.user, "student_profile", None)
            if profile is None:
                raise PermissionDenied("Student profile required.")
            form.instance.student = profile
        form.instance.status = STATUS_PENDING
        response = super().form_valid(form)
        initial_doc = form.cleaned_data.get("initial_document")
        if initial_doc:
            AchievementDocument.objects.create(
                achievement=self.object, file=initial_doc
            )
        log_activity(
            self.request.user,
            ACTION_CREATE,
            self.object,
            summary=f"Created achievement '{self.object.name}'.",
        )
        messages.success(
            self.request, translate("achievement_created", get_language(self.request))
        )
        return response

    def get_success_url(self):
        return reverse_lazy("achievements:achievement_detail", kwargs={"pk": self.object.pk})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["is_edit"] = False
        return context


class AchievementUpdateView(OwnerRequiredMixin, UpdateView):
    model = Achievement
    form_class = AchievementForm
    template_name = "achievements/achievement_form.html"

    def get_owner_user(self, obj):
        return obj.student.user

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["lang"] = get_language(self.request)
        kwargs["is_admin"] = self.request.user.is_staff
        return kwargs

    def form_valid(self, form):
        old_values = self.object.as_log_dict()
        if self.request.user.is_staff and "student" in form.cleaned_data:
            form.instance.student = form.cleaned_data["student"]
        # A verified/rejected achievement that is edited needs re-verification.
        if self.object.status in (STATUS_VERIFIED, STATUS_REJECTED):
            form.instance.status = STATUS_PENDING
            form.instance.admin_note = ""
            form.instance.verified_by = None
            form.instance.verified_at = None
        response = super().form_valid(form)
        initial_doc = form.cleaned_data.get("initial_document")
        if initial_doc:
            AchievementDocument.objects.create(
                achievement=self.object, file=initial_doc
            )
        summary = diff_summary(old_values, self.object.as_log_dict())
        log_activity(
            self.request.user,
            ACTION_UPDATE,
            self.object,
            summary=f"Updated achievement '{self.object.name}': {summary}",
        )
        messages.success(
            self.request, translate("achievement_updated", get_language(self.request))
        )
        return response

    def get_success_url(self):
        return reverse_lazy("achievements:achievement_detail", kwargs={"pk": self.object.pk})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["is_edit"] = True
        return context


class AchievementDeleteView(OwnerRequiredMixin, DeleteView):
    model = Achievement
    template_name = "achievements/achievement_confirm_delete.html"
    success_url = reverse_lazy("achievements:achievement_list")

    def get_owner_user(self, obj):
        return obj.student.user

    def form_valid(self, form):
        self.object = self.get_object()
        log_activity(
            self.request.user,
            ACTION_DELETE,
            self.object,
            summary=f"Deleted achievement '{self.object.name}'.",
        )
        messages.success(
            self.request, translate("achievement_deleted", get_language(self.request))
        )
        return super().form_valid(form)


@login_required
@require_POST
def document_add(request, pk):
    """Attach a supporting document (PDF/JPG/PNG, max 5 MB)."""
    achievement = _owned_achievement(request, pk)
    lang = get_language(request)
    form = AchievementDocumentForm(request.POST, request.FILES, lang=lang)
    if form.is_valid():
        document = form.save(commit=False)
        document.achievement = achievement
        document.save()
        log_activity(
            request.user,
            ACTION_CREATE,
            document,
            summary=f"Uploaded document for '{achievement.name}'.",
        )
        messages.success(request, translate("document_uploaded", lang))
    else:
        logger.warning("Document upload rejected for achievement %s: %s", pk, form.errors.as_json())
        messages.error(request, _first_form_error(form) or translate("form_error_generic", lang))
    return redirect("achievements:achievement_detail", pk=pk)


@login_required
@require_POST
def document_delete(request, pk, doc_pk):
    achievement = _owned_achievement(request, pk)
    document = get_object_or_404(AchievementDocument, pk=doc_pk, achievement=achievement)
    log_activity(
        request.user,
        ACTION_DELETE,
        document,
        summary=f"Deleted document for '{achievement.name}'.",
    )
    document.delete()
    messages.success(request, translate("document_deleted", get_language(request)))
    return redirect("achievements:achievement_detail", pk=pk)


@login_required
@require_POST
def photo_add(request, pk):
    """Upload one or more documentation photos in a single request."""
    achievement = _owned_achievement(request, pk)
    lang = get_language(request)
    form = PhotoMultiUploadForm(request.POST, request.FILES, lang=lang)
    if form.is_valid():
        caption = request.POST.get("caption", "").strip()
        created = 0
        for image in form.cleaned_data.get("images") or []:
            AchievementPhoto.objects.create(
                achievement=achievement, image=image, caption=caption
            )
            created += 1
        if created:
            log_activity(
                request.user,
                ACTION_CREATE,
                achievement,
                summary=f"Uploaded {created} documentation photo(s) for '{achievement.name}'.",
            )
            messages.success(request, translate("photo_uploaded", lang))
        else:
            messages.error(request, translate("form_error_generic", lang))
    else:
        logger.warning("Photo upload rejected for achievement %s: %s", pk, form.errors.as_json())
        messages.error(request, _first_form_error(form) or translate("form_error_generic", lang))
    return redirect("achievements:achievement_detail", pk=pk)


@login_required
@require_POST
def photo_delete(request, pk, photo_pk):
    achievement = _owned_achievement(request, pk)
    photo = get_object_or_404(AchievementPhoto, pk=photo_pk, achievement=achievement)
    log_activity(
        request.user,
        ACTION_DELETE,
        photo,
        summary=f"Deleted documentation photo for '{achievement.name}'.",
    )
    photo.delete()
    messages.success(request, translate("photo_deleted", get_language(request)))
    return redirect("achievements:achievement_detail", pk=pk)


# ---------------------------------------------------------------------------
# Admin Verification Queue & Actions
# ---------------------------------------------------------------------------


class VerificationQueueView(AdminRequiredMixin, ListView):
    """Admin-only queue of pending achievements (with search & prodi/category filters)."""

    template_name = "achievements/verification_queue.html"
    context_object_name = "achievements"
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        q = self.request.GET.get("q", "").strip()
        category = self.request.GET.get("category", "").strip()
        prodi = self.request.GET.get("prodi", "").strip()
        status = self.request.GET.get("status", STATUS_PENDING).strip()
        self.filters = {"q": q, "category": category, "prodi": prodi, "status": status}

        return (
            Achievement.objects.with_related()
            .search(q)
            .apply_filters(
                category=category or None,
                prodi=prodi or None,
                status=status if status != "all" else None,
            )
            .order_by("created_at")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "filters": self.filters,
                "categories": ACHIEVEMENT_CATEGORY_CHOICES,
                "statuses": ACHIEVEMENT_STATUS_CHOICES,
                "prodis": PRODI_CHOICES,
                "pending_count": Achievement.objects.filter(status=STATUS_PENDING).count(),
            }
        )
        return context


@admin_required
@require_POST
def verify_achievement(request, pk):
    """Approve or reject an achievement with optional admin note."""
    achievement = get_object_or_404(Achievement.objects.select_related("student", "student__user"), pk=pk)
    lang = get_language(request)
    action = request.POST.get("action", "").strip().lower()
    admin_note = request.POST.get("admin_note", "").strip()

    if action not in ("approve", "reject"):
        messages.error(request, translate("form_error_generic", lang))
        return redirect("achievements:achievement_detail", pk=pk)

    approve = action == "approve"
    try:
        detail_url = reverse("achievements:achievement_detail", kwargs={"pk": achievement.pk})
        verify_achievement_record(
            achievement,
            request.user,
            approve=approve,
            admin_note=admin_note,
            lang=lang,
            detail_url=detail_url,
        )
        messages.success(
            request,
            translate("verify_approved_msg" if approve else "verify_rejected_msg", lang),
        )
    except Exception:
        logger.exception("Verification failed for achievement pk=%s", pk)
        messages.error(request, translate("form_error_generic", lang))

    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("achievements:verification_queue")


# ---------------------------------------------------------------------------
# Excel Export
# ---------------------------------------------------------------------------


@login_required
def export_achievements_excel(request):
    """Export the user's filtered achievement list as a formatted .xlsx file."""
    lang = get_language(request)
    qs, filters = _list_context(request)
    try:
        xlsx_bytes = export_achievements_to_excel(qs.order_by("-year", "-created_at"), lang=lang)
    except Exception:
        logger.exception("Excel export failed for user=%s filters=%s", request.user.pk, filters)
        messages.error(request, translate("form_error_generic", lang))
        return redirect("achievements:achievement_list")

    log_activity(
        request.user,
        ACTION_EXPORT,
        summary=f"Exported {qs.count()} achievement(s) to Excel (filters={filters}).",
    )
    response = HttpResponse(
        xlsx_bytes,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="achievements_export.xlsx"'
    return response
