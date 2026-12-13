"""Portfolio views: public student portfolio (no login required), QR code PNG,
PDF download, student ranking, and portfolio bookmarks.
"""

import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.generic import ListView

from achievements.models import Achievement
from core.constants import ACHIEVEMENT_CATEGORY_CHOICES, PRODI_CHOICES, STATUS_VERIFIED
from core.i18n import get_language, translate
from core.models import Bookmark
from portfolio.services import (
    generate_portfolio_pdf,
    generate_qr_png_bytes,
    get_portfolio_data,
    get_ranked_students,
)
from students.models import StudentProfile

logger = logging.getLogger(__name__)


def public_portfolio(request, slug):
    """Publicly accessible digital portfolio page (used by QR codes and sharing)."""
    category = request.GET.get("category", "").strip()
    data = get_portfolio_data(slug, category=category)
    student = data["student"]

    is_bookmarked = False
    if request.user.is_authenticated:
        is_bookmarked = Bookmark.objects.filter(user=request.user, student=student).exists()

    portfolio_url = request.build_absolute_uri(student.get_absolute_url())
    context = {
        **data,
        "selected_category": category,
        "categories": ACHIEVEMENT_CATEGORY_CHOICES,
        "is_bookmarked": is_bookmarked,
        "portfolio_url": portfolio_url,
    }
    return render(request, "portfolio/public_portfolio.html", context)


def portfolio_qr(request, slug):
    """Return QR Code PNG pointing to the student's public portfolio URL."""
    student = get_object_or_404(StudentProfile, slug=slug)
    portfolio_url = request.build_absolute_uri(student.get_absolute_url())
    png_bytes = generate_qr_png_bytes(portfolio_url)
    return HttpResponse(png_bytes, content_type="image/png")


def portfolio_pdf(request, slug):
    """Download the student's official digital portfolio as a ReportLab PDF."""
    student = get_object_or_404(StudentProfile.objects.select_related("user"), slug=slug)
    lang = get_language(request)
    portfolio_url = request.build_absolute_uri(student.get_absolute_url())
    try:
        pdf_bytes = generate_portfolio_pdf(student, portfolio_url=portfolio_url, lang=lang)
    except Exception:
        logger.exception("Failed to generate portfolio PDF for slug=%s", slug)
        messages.error(request, translate("form_error_generic", lang))
        return redirect("portfolio:public_portfolio", slug=slug)

    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="portfolio-{student.nim}.pdf"'
    return response


class RankingListView(LoginRequiredMixin, ListView):
    """Paginated student ranking by verified achievements count."""

    template_name = "portfolio/ranking.html"
    context_object_name = "students"
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        q = self.request.GET.get("q", "").strip()
        prodi = self.request.GET.get("prodi", "").strip()
        year_raw = self.request.GET.get("year", "").strip()
        year = int(year_raw) if year_raw.isdigit() else None
        self.filters = {"q": q, "prodi": prodi, "year": year_raw}
        return get_ranked_students(prodi=prodi, year=year, query=q)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        bookmarked_ids = set(
            Bookmark.objects.filter(user=self.request.user).values_list("student_id", flat=True)
        )
        context.update(
            {
                "filters": self.filters,
                "prodis": PRODI_CHOICES,
                "years": Achievement.objects.verified().years_in_use(),
                "bookmarked_ids": bookmarked_ids,
            }
        )
        return context


class BookmarkListView(LoginRequiredMixin, ListView):
    """Current user's saved/favorite student portfolios."""

    template_name = "portfolio/bookmark_list.html"
    context_object_name = "bookmarks"
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        return (
            Bookmark.objects.filter(user=self.request.user)
            .select_related("student", "student__user")
            .annotate(
                verified_count=Count(
                    "student__achievements",
                    filter=Q(student__achievements__status=STATUS_VERIFIED),
                    distinct=True,
                )
            )
            .order_by("-created_at")
        )


@login_required
@require_POST
def toggle_bookmark(request, slug):
    """Toggle a bookmark for `student` (supports JSON AJAX and standard POST)."""
    student = get_object_or_404(StudentProfile, slug=slug)
    lang = get_language(request)
    bookmark, created = Bookmark.objects.get_or_create(user=request.user, student=student)
    if not created:
        bookmark.delete()
        bookmarked = False
        msg = translate("bookmark_removed", lang)
    else:
        bookmarked = True
        msg = translate("bookmark_added", lang)

    wants_json = (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in request.headers.get("Accept", "")
    )
    if wants_json:
        return JsonResponse(
            {
                "bookmarked": bookmarked,
                "message": msg,
                "label": translate("action_unbookmark" if bookmarked else "action_bookmark", lang),
            }
        )

    messages.success(request, msg)
    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("portfolio:public_portfolio", slug=slug)
