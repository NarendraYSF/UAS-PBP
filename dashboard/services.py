"""Services for dashboard aggregations, Chart.js datasets, and Admin PDF reports."""

import io
from xml.sax.saxutils import escape

from django.db.models import Count, Q
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from achievements.models import Achievement
from core.constants import (
    ACHIEVEMENT_CATEGORY_CHOICES,
    PRODI_CHOICES,
    STATUS_PENDING,
    STATUS_REJECTED,
    STATUS_VERIFIED,
)
from core.i18n import translate
from core.models import ActivityLog
from students.models import StudentProfile


def get_dashboard_metrics(user, *, lang: str = "id") -> dict:
    """Compute role-scoped dashboard cards, chart datasets, and recent activity."""
    base_qs = Achievement.objects.visible_to(user)
    agg = base_qs.aggregate(
        total=Count("id"),
        pending=Count("id", filter=Q(status=STATUS_PENDING)),
        verified=Count("id", filter=Q(status=STATUS_VERIFIED)),
        rejected=Count("id", filter=Q(status=STATUS_REJECTED)),
    )

    cat_counts_raw = dict(
        base_qs.values_list("category").annotate(total=Count("id")).values_list("category", "total")
    )
    category_labels = [translate(f"cat_{code}", lang) for code, _ in ACHIEVEMENT_CATEGORY_CHOICES]
    category_values = [cat_counts_raw.get(code, 0) for code, _ in ACHIEVEMENT_CATEGORY_CHOICES]

    year_rows = list(
        base_qs.values("year").annotate(total=Count("id")).order_by("year")
    )
    year_labels = [str(row["year"]) for row in year_rows]
    year_values = [row["total"] for row in year_rows]

    data = {
        "is_admin": user.is_staff,
        "total_achievements": agg["total"] or 0,
        "pending_count": agg["pending"] or 0,
        "verified_count": agg["verified"] or 0,
        "rejected_count": agg["rejected"] or 0,
        "category_chart_data": {
            "labels": category_labels,
            "values": category_values,
            "datasetLabel": translate("dashboard_by_category", lang),
        },
        "year_chart_data": {
            "labels": year_labels,
            "values": year_values,
            "datasetLabel": translate("dashboard_by_year", lang),
        },
        "has_category_data": any(category_values),
        "has_year_data": any(year_values),
    }

    if user.is_staff:
        prodi_counts_raw = dict(
            base_qs.filter(status=STATUS_VERIFIED)
            .values_list("student__prodi")
            .annotate(total=Count("id"))
            .values_list("student__prodi", "total")
        )
        data["total_students"] = StudentProfile.objects.count()
        data["prodi_chart_data"] = {
            "labels": [translate(f"prodi_{code}", lang) for code, _ in PRODI_CHOICES],
            "values": [prodi_counts_raw.get(code, 0) for code, _ in PRODI_CHOICES],
            "datasetLabel": translate("dashboard_by_prodi", lang),
        }
        data["recent_pending"] = (
            Achievement.objects.filter(status=STATUS_PENDING)
            .select_related("student")
            .order_by("created_at")[:5]
        )
        data["recent_logs"] = ActivityLog.objects.select_related("user").order_by("-created_at")[:6]
    else:
        data["student_profile"] = getattr(user, "student_profile", None)
        data["recent_achievements"] = base_qs.order_by("-created_at")[:5]
        data["recent_logs"] = ActivityLog.objects.filter(user=user).order_by("-created_at")[:5]

    return data


def get_report_achievements(*, prodi: str = "", status: str = "", date_from=None, date_to=None):
    """Return Achievement queryset filtered by prodi, status, and date period."""
    qs = Achievement.objects.with_related().order_by("student__prodi", "-year", "student__full_name")
    if prodi:
        qs = qs.filter(student__prodi=prodi)
    if status:
        qs = qs.filter(status=status)
    if date_from:
        qs = qs.filter(
            Q(event_date__gte=date_from)
            | Q(event_date__isnull=True, year__gte=date_from.year)
        )
    if date_to:
        qs = qs.filter(
            Q(event_date__lte=date_to)
            | Q(event_date__isnull=True, year__lte=date_to.year)
        )
    return qs


def generate_report_pdf(achievements, *, prodi="", status="", date_from=None, date_to=None, lang="id") -> bytes:
    """Generate an Academic Ledger landscape PDF achievement report for admins."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=translate("report_title", lang),
    )

    styles = getSampleStyleSheet()
    ink = colors.HexColor("#1B2E23")
    accent = colors.HexColor("#2F6F4E")
    line_col = colors.HexColor("#D8CFB8")
    parchment = colors.HexColor("#F6F1E6")

    style_kicker = ParagraphStyle(
        "RepKicker", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=accent
    )
    style_title = ParagraphStyle(
        "RepTitle", parent=styles["Title"], fontName="Times-Bold", fontSize=18, textColor=ink, alignment=0, spaceAfter=4
    )
    style_meta = ParagraphStyle(
        "RepMeta", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=ink, leading=12
    )
    style_header = ParagraphStyle(
        "RepHeader", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=parchment, leading=10
    )
    style_cell = ParagraphStyle(
        "RepCell", parent=styles["Normal"], fontName="Helvetica", fontSize=8, textColor=ink, leading=10
    )

    prodi_text = translate(f"prodi_{prodi}", lang) if prodi else translate("report_prodi_all", lang)
    status_text = translate(f"status_{status}", lang) if status else translate("filter_all", lang)
    if date_from or date_to:
        period_text = f"{date_from.strftime('%Y-%m-%d') if date_from else '...'} — {date_to.strftime('%Y-%m-%d') if date_to else '...'}"
    else:
        period_text = translate("report_period_all", lang)

    rows_list = list(achievements)
    story = [
        Paragraph(escape(translate("portfolio_issued_by", lang).upper()), style_kicker),
        Paragraph(escape(translate("report_title", lang)), style_title),
        HRFlowable(width="100%", thickness=1.5, color=accent, spaceAfter=6),
        Paragraph(
            f"<b>{escape(translate('filter_prodi', lang))}:</b> {escape(prodi_text)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>{escape(translate('filter_status', lang))}:</b> {escape(status_text)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>{escape(translate('report_by_period', lang))}:</b> {escape(period_text)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>{escape(translate('report_total_records', lang))}:</b> {len(rows_list)}",
            style_meta,
        ),
        Spacer(1, 8),
    ]

    if rows_list:
        headers = [
            translate("excel_col_no", lang),
            translate("excel_col_nim", lang),
            translate("excel_col_student", lang),
            translate("excel_col_prodi", lang),
            translate("excel_col_name", lang),
            translate("excel_col_category", lang),
            translate("excel_col_level", lang),
            translate("excel_col_organizer", lang),
            translate("excel_col_year", lang),
            translate("excel_col_status", lang),
        ]
        table_data = [[Paragraph(escape(h.upper()), style_header) for h in headers]]
        for idx, ach in enumerate(rows_list, start=1):
            year_or_date = ach.event_date.strftime("%Y-%m-%d") if ach.event_date else str(ach.year)
            table_data.append(
                [
                    Paragraph(str(idx), style_cell),
                    Paragraph(escape(ach.student.nim), style_cell),
                    Paragraph(escape(ach.student.full_name), style_cell),
                    Paragraph(escape(translate(f"prodi_{ach.student.prodi}", lang)), style_cell),
                    Paragraph(escape(ach.name), style_cell),
                    Paragraph(escape(translate(f"cat_{ach.category}", lang)), style_cell),
                    Paragraph(escape(translate(f"level_{ach.level}", lang)), style_cell),
                    Paragraph(escape(ach.organizer), style_cell),
                    Paragraph(escape(year_or_date), style_cell),
                    Paragraph(escape(translate(f"status_{ach.status}", lang)), style_cell),
                ]
            )

        col_widths = [10 * mm, 24 * mm, 36 * mm, 32 * mm, 54 * mm, 25 * mm, 22 * mm, 32 * mm, 18 * mm, 16 * mm]
        tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), ink),
                    ("LINEBELOW", (0, 0), (-1, 0), 1.2, accent),
                    ("LINEBELOW", (0, 1), (-1, -1), 0.5, line_col),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("LEFTPADDING", (0, 0), (-1, -1), 3),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(tbl)
    else:
        story.append(Paragraph(escape(translate("report_empty", lang)), style_meta))

    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.5, color=line_col, spaceAfter=4))
    stamp = timezone.localtime().strftime("%Y-%m-%d %H:%M")
    story.append(
        Paragraph(
            f"{escape(translate('pdf_generated_by', lang))} &middot; {escape(translate('report_generated_at', lang))}: {escape(stamp)}",
            style_meta,
        )
    )

    doc.build(story)
    return buf.getvalue()
