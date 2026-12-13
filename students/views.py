"""Views for student profiles, organizational experiences, and trainings/seminars.

All views enforce role and ownership checks via AdminRequiredMixin or
OwnerRequiredMixin (IDOR-safe), keep queries free of N+1 patterns, and log
mutations to ActivityLog.
"""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.constants import (
    ACTION_CREATE,
    ACTION_DELETE,
    ACTION_UPDATE,
    PRODI_CHOICES,
    TRAINING_TYPE_CHOICES,
)
from core.i18n import get_language, translate
from core.mixins import AdminRequiredMixin, OwnerRequiredMixin
from core.utils import diff_summary, log_activity
from students.forms import (
    AdminStudentCreateForm,
    OrganizationForm,
    StudentProfileForm,
    TrainingForm,
)
from students.models import Organization, StudentProfile, Training
from students.services import (
    get_filtered_students,
    get_visible_organizations,
    get_visible_trainings,
)


def _require_student_profile(user):
    """Return the user's StudentProfile or raise PermissionDenied if absent."""
    profile = getattr(user, "student_profile", None)
    if profile is None:
        raise PermissionDenied("Student profile required.")
    return profile


# ---------------------------------------------------------------------------
# Student Profile CRUD
# ---------------------------------------------------------------------------


class StudentListView(AdminRequiredMixin, ListView):
    """Admin-only paginated directory of student profiles."""

    template_name = "students/student_list.html"
    context_object_name = "students"
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        self.q = self.request.GET.get("q", "").strip()
        self.prodi = self.request.GET.get("prodi", "").strip()
        return get_filtered_students(query=self.q, prodi=self.prodi)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "q": self.q,
                "selected_prodi": self.prodi,
                "prodis": PRODI_CHOICES,
                "total_count": StudentProfile.objects.count(),
            }
        )
        return context


class StudentDetailView(OwnerRequiredMixin, DetailView):
    """View a student's profile, achievements summary, organizations, and trainings."""

    model = StudentProfile
    template_name = "students/student_detail.html"
    context_object_name = "student"

    def get_queryset(self):
        return StudentProfile.objects.select_related("user").prefetch_related(
            "achievements", "organizations", "trainings"
        )

    def get_owner_user(self, obj):
        return obj.user


class MyProfileView(LoginRequiredMixin, DetailView):
    """Logged-in student's own profile page (admins without a profile redirect to directory)."""

    model = StudentProfile
    template_name = "students/student_detail.html"
    context_object_name = "student"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.is_staff:
            if not hasattr(request.user, "student_profile"):
                return redirect("students:student_list")
        return super().dispatch(request, *args, **kwargs)

    def get_object(self, queryset=None):
        profile = _require_student_profile(self.request.user)
        return get_object_or_404(
            StudentProfile.objects.select_related("user").prefetch_related(
                "achievements", "organizations", "trainings"
            ),
            pk=profile.pk,
        )


class MyProfileUpdateView(LoginRequiredMixin, UpdateView):
    """Allow a student to edit their own profile (NIM remains immutable)."""

    model = StudentProfile
    form_class = StudentProfileForm
    template_name = "students/student_form.html"
    success_url = reverse_lazy("students:my_profile")

    def get_object(self, queryset=None):
        return _require_student_profile(self.request.user)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["lang"] = get_language(self.request)
        return kwargs

    def form_valid(self, form):
        old_values = self.object.as_log_dict()
        response = super().form_valid(form)
        if self.object.email != self.object.user.email or self.object.full_name != self.object.user.first_name:
            self.object.user.email = self.object.email
            self.object.user.first_name = self.object.full_name
            self.object.user.save(update_fields=["email", "first_name"])
        summary = diff_summary(old_values, self.object.as_log_dict())
        log_activity(
            self.request.user,
            ACTION_UPDATE,
            self.object,
            summary=f"Updated profile '{self.object.full_name}': {summary}",
        )
        messages.success(
            self.request, translate("profile_updated", get_language(self.request))
        )
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title_key"] = "student_edit_title"
        context["cancel_url"] = reverse_lazy("students:my_profile")
        return context


class StudentCreateView(AdminRequiredMixin, CreateView):
    """Admin creates a new student account + profile."""

    model = StudentProfile
    form_class = AdminStudentCreateForm
    template_name = "students/student_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["lang"] = get_language(self.request)
        return kwargs

    def form_valid(self, form):
        response = super().form_valid(form)
        log_activity(
            self.request.user,
            ACTION_CREATE,
            self.object,
            summary=f"Admin created student '{self.object.full_name}' ({self.object.nim}).",
        )
        messages.success(
            self.request, translate("student_created", get_language(self.request))
        )
        return response

    def get_success_url(self):
        return reverse_lazy("students:student_detail", kwargs={"pk": self.object.pk})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title_key"] = "student_add_title"
        context["cancel_url"] = reverse_lazy("students:student_list")
        return context


class StudentUpdateView(AdminRequiredMixin, UpdateView):
    """Admin edits any student's profile."""

    model = StudentProfile
    form_class = StudentProfileForm
    template_name = "students/student_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["lang"] = get_language(self.request)
        kwargs["allow_nim_edit"] = False
        return kwargs

    def form_valid(self, form):
        old_values = self.object.as_log_dict()
        response = super().form_valid(form)
        if self.object.email != self.object.user.email or self.object.full_name != self.object.user.first_name:
            self.object.user.email = self.object.email
            self.object.user.first_name = self.object.full_name
            self.object.user.save(update_fields=["email", "first_name"])
        summary = diff_summary(old_values, self.object.as_log_dict())
        log_activity(
            self.request.user,
            ACTION_UPDATE,
            self.object,
            summary=f"Admin updated profile '{self.object.full_name}': {summary}",
        )
        messages.success(
            self.request, translate("profile_updated", get_language(self.request))
        )
        return response

    def get_success_url(self):
        return reverse_lazy("students:student_detail", kwargs={"pk": self.object.pk})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title_key"] = "student_edit_title"
        context["cancel_url"] = reverse_lazy("students:student_detail", kwargs={"pk": self.object.pk})
        return context


class StudentDeleteView(AdminRequiredMixin, DeleteView):
    """Admin deletes a student profile and its owning User account."""

    model = StudentProfile
    template_name = "students/student_confirm_delete.html"
    success_url = reverse_lazy("students:student_list")

    def form_valid(self, form):
        self.object = self.get_object()
        user_to_delete = self.object.user
        log_activity(
            self.request.user,
            ACTION_DELETE,
            self.object,
            summary=f"Admin deleted student '{self.object.full_name}' ({self.object.nim}).",
        )
        with transaction.atomic():
            if user_to_delete and not user_to_delete.is_staff:
                user_to_delete.delete()
            else:
                self.object.delete()
        messages.success(
            self.request, translate("student_deleted", get_language(self.request))
        )
        return redirect(self.success_url)


# ---------------------------------------------------------------------------
# Organization CRUD
# ---------------------------------------------------------------------------


class OrganizationListView(LoginRequiredMixin, ListView):
    template_name = "students/organization_list.html"
    context_object_name = "organizations"
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        self.q = self.request.GET.get("q", "").strip()
        return get_visible_organizations(self.request.user, query=self.q)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["q"] = self.q
        context["is_admin"] = self.request.user.is_staff
        return context


class OrganizationCreateView(LoginRequiredMixin, CreateView):
    model = Organization
    form_class = OrganizationForm
    template_name = "students/organization_form.html"
    success_url = reverse_lazy("students:organization_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["lang"] = get_language(self.request)
        kwargs["is_admin"] = self.request.user.is_staff
        return kwargs

    def form_valid(self, form):
        if self.request.user.is_staff:
            form.instance.student = form.cleaned_data["student"]
        else:
            form.instance.student = _require_student_profile(self.request.user)
        response = super().form_valid(form)
        log_activity(
            self.request.user,
            ACTION_CREATE,
            self.object,
            summary=f"Created organization '{self.object.name}'.",
        )
        messages.success(
            self.request, translate("organization_created", get_language(self.request))
        )
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title_key"] = "organization_add_title"
        return context


class OrganizationUpdateView(OwnerRequiredMixin, UpdateView):
    model = Organization
    form_class = OrganizationForm
    template_name = "students/organization_form.html"
    success_url = reverse_lazy("students:organization_list")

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
        response = super().form_valid(form)
        summary = diff_summary(old_values, self.object.as_log_dict())
        log_activity(
            self.request.user,
            ACTION_UPDATE,
            self.object,
            summary=f"Updated organization '{self.object.name}': {summary}",
        )
        messages.success(
            self.request, translate("organization_updated", get_language(self.request))
        )
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title_key"] = "organization_edit_title"
        return context


class OrganizationDeleteView(OwnerRequiredMixin, DeleteView):
    model = Organization
    template_name = "students/organization_confirm_delete.html"
    success_url = reverse_lazy("students:organization_list")

    def get_owner_user(self, obj):
        return obj.student.user

    def form_valid(self, form):
        self.object = self.get_object()
        log_activity(
            self.request.user,
            ACTION_DELETE,
            self.object,
            summary=f"Deleted organization '{self.object.name}'.",
        )
        messages.success(
            self.request, translate("organization_deleted", get_language(self.request))
        )
        return super().form_valid(form)


# ---------------------------------------------------------------------------
# Training & Seminar CRUD
# ---------------------------------------------------------------------------


class TrainingListView(LoginRequiredMixin, ListView):
    template_name = "students/training_list.html"
    context_object_name = "trainings"
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        self.q = self.request.GET.get("q", "").strip()
        self.jenis = self.request.GET.get("jenis", "").strip()
        return get_visible_trainings(self.request.user, query=self.q, jenis=self.jenis)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "q": self.q,
                "selected_jenis": self.jenis,
                "training_types": TRAINING_TYPE_CHOICES,
                "is_admin": self.request.user.is_staff,
            }
        )
        return context


class TrainingCreateView(LoginRequiredMixin, CreateView):
    model = Training
    form_class = TrainingForm
    template_name = "students/training_form.html"
    success_url = reverse_lazy("students:training_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["lang"] = get_language(self.request)
        kwargs["is_admin"] = self.request.user.is_staff
        return kwargs

    def form_valid(self, form):
        if self.request.user.is_staff:
            form.instance.student = form.cleaned_data["student"]
        else:
            form.instance.student = _require_student_profile(self.request.user)
        response = super().form_valid(form)
        log_activity(
            self.request.user,
            ACTION_CREATE,
            self.object,
            summary=f"Created training '{self.object.name}'.",
        )
        messages.success(
            self.request, translate("training_created", get_language(self.request))
        )
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title_key"] = "training_add_title"
        return context


class TrainingUpdateView(OwnerRequiredMixin, UpdateView):
    model = Training
    form_class = TrainingForm
    template_name = "students/training_form.html"
    success_url = reverse_lazy("students:training_list")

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
        response = super().form_valid(form)
        summary = diff_summary(old_values, self.object.as_log_dict())
        log_activity(
            self.request.user,
            ACTION_UPDATE,
            self.object,
            summary=f"Updated training '{self.object.name}': {summary}",
        )
        messages.success(
            self.request, translate("training_updated", get_language(self.request))
        )
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title_key"] = "training_edit_title"
        return context


class TrainingDeleteView(OwnerRequiredMixin, DeleteView):
    model = Training
    template_name = "students/training_confirm_delete.html"
    success_url = reverse_lazy("students:training_list")

    def get_owner_user(self, obj):
        return obj.student.user

    def form_valid(self, form):
        self.object = self.get_object()
        log_activity(
            self.request.user,
            ACTION_DELETE,
            self.object,
            summary=f"Deleted training '{self.object.name}'.",
        )
        messages.success(
            self.request, translate("training_deleted", get_language(self.request))
        )
        return super().form_valid(form)
