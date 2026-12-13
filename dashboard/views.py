"""Dashboard views: statistics + Chart.js overview and admin PDF report builder."""

import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render

from core.constants import ACTION_EXPORT
from core.i18n import get_language, translate
from core.mixins import admin_required
from core.utils import log_activity
from dashboard.forms import ReportFilterForm
from dashboard.services import (
    generate_report_pdf,
    get_dashboard_metrics,
    get_report_achievements,
)

logger = logging.getLogger(__name__)


@login_required
def dashboard_home(request):
    """Role-aware statistics dashboard (admin: global FST, student: personal)."""
    lang = get_language(request)
    context = get_dashboard_metrics(request.user, lang=lang)
    return render(request, "dashboard/home.html", context)


@admin_required
def reports_view(request):
    """Admin-only achievement report preview and PDF generator."""
    lang = get_language(request)
    form = ReportFilterForm(request.GET or None, lang=lang)
    filters = {"prodi": "", "status": "", "date_from": None, "date_to": None}

    if request.GET and form.is_valid():
        filters = {
            "prodi": form.cleaned_data.get("prodi") or "",
            "status": form.cleaned_data.get("status") or "",
            "date_from": form.cleaned_data.get("date_from"),
            "date_to": form.cleaned_data.get("date_to"),
        }

    qs = get_report_achievements(**filters)

    if request.GET.get("download") == "pdf" and form.is_valid():
        try:
            pdf_bytes = generate_report_pdf(qs, **filters, lang=lang)
        except Exception:
            logger.exception("Failed to generate admin report PDF with filters=%s", filters)
            messages.error(request, translate("form_error_generic", lang))
        else:
            log_activity(
                request.user,
                ACTION_EXPORT,
                summary=f"Generated achievement report PDF ({qs.count()} records, filters={filters}).",
            )
            response = HttpResponse(pdf_bytes, content_type="application/pdf")
            response["Content-Disposition"] = 'attachment; filename="achievement_report.pdf"'
            return response

    paginator = Paginator(qs, settings.PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "dashboard/reports.html",
        {
            "form": form,
            "page_obj": page_obj,
            "total_records": paginator.count,
        },
    )
