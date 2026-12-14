"""Core app views: health check, language switcher, notifications, activity logs, custom 404/403 pages."""

import logging

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Q
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST, require_http_methods
from django.views.generic import ListView

from core.constants import ACTION_CHOICES
from core.i18n import set_language
from core.models import ActivityLog, Notification

logger = logging.getLogger(__name__)


@require_http_methods(["GET", "HEAD"])
def health_check(request):
    """Liveness/readiness endpoint for PaaS load balancers."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception(
            "Health check database probe failed (engine=%s, has_database_url=%s).",
            connection.settings_dict.get("ENGINE"),
            bool(getattr(settings, "DATABASE_URL", "")),
        )
        return JsonResponse({"status": "error", "database": "unavailable"}, status=503)
    return JsonResponse({"status": "ok", "database": "ok"}, status=200)


@require_POST
def switch_language(request):
    """Switch the session language and redirect back to the referring page."""
    lang_code = request.POST.get("language", "id")
    set_language(request, lang_code)
    next_url = request.POST.get("next") or reverse("dashboard:home")
    return HttpResponseRedirect(next_url)


@login_required
def notification_list(request):
    """List the current user's notifications with pagination."""
    queryset = Notification.objects.filter(user=request.user).order_by("-created_at")
    paginator = Paginator(queryset, settings.PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(request, "core/notification_list.html", {"page_obj": page_obj})


@login_required
@require_POST
def mark_all_notifications_read(request):
    """Mark every unread notification of the current user as read."""
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return redirect("core:notification_list")


@login_required
@require_POST
def mark_notification_read(request, pk):
    """Mark one notification as read (scoped to the owner — no IDOR)."""
    Notification.objects.filter(pk=pk, user=request.user).update(is_read=True)
    return redirect("core:notification_list")


class ActivityLogListView(LoginRequiredMixin, ListView):
    """Activity history: admins see all logs, students only their own."""

    template_name = "core/activity_log_list.html"
    context_object_name = "logs"
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        qs = ActivityLog.objects.select_related("user").order_by("-created_at")
        if not self.request.user.is_staff:
            qs = qs.filter(user=self.request.user)
        action = self.request.GET.get("action", "").strip()
        q = self.request.GET.get("q", "").strip()
        self.filters = {"action": action, "q": q}
        if action:
            qs = qs.filter(action=action)
        if q:
            qs = qs.filter(
                Q(object_repr__icontains=q)
                | Q(summary__icontains=q)
                | Q(user__username__icontains=q)
            )
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "filters": self.filters,
                "actions": ACTION_CHOICES,
                "is_admin": self.request.user.is_staff,
            }
        )
        return context


def handler404(request, exception=None):
    return render(request, "core/404.html", status=404)


def handler403(request, exception=None):
    return render(request, "core/403.html", status=403)
