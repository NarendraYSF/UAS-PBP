"""Services for digital portfolios: public portfolio queries, QR code
generation, ReportLab PDF transcript generation, and student ranking queries.
"""

import io
import logging
from xml.sax.saxutils import escape

import qrcode
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from achievements.models import AchievementPhoto
from core.constants import STATUS_VERIFIED
from core.i18n import translate
from students.models import StudentProfile

logger = logging.getLogger(__name__)

INK_HEX = "#1B2E23"
ACCENT_HEX = "#2F6F4E"
LINE_HEX = "#D8CFB8"
PARCHMENT_HEX = "#F6F1E6"
SEAL_HEX = "#A8322D"


def get_portfolio_data(slug: str, *, category: str = ""):
    """Load public portfolio data for a student (verified achievements ONLY)."""
    student = get_object_or_404(StudentProfile.objects.select_related("user"), slug=slug)
    verified_all = student.achievements.verified().prefetch_related("photos").order_by("-year", "-created_at")
    achievements = verified_all.filter(category=category) if category else verified_all

    photos_qs = (
        AchievementPhoto.objects.filter(
            achievement__student=student,
            achievement__status=STATUS_VERIFIED,
        )
        .select_related("achievement")
        .order_by("-uploaded_at")
    )
    if category:
        photos_qs = photos_qs.filter(achievement__category=category)

    return {
        "student": student,
        "achievements": achievements,
        "verified_total": verified_all.count(),
        "organizations": student.organizations.all(),
        "trainings": student.trainings.all(),
        "photos": photos_qs,
    }


def generate_qr_png_bytes(url: str) -> bytes:
    """Generate a crisp Academic-Ledger-ink PNG QR code for `url`."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=6,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color=INK_HEX, back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def generate_portfolio_pdf(student, *, portfolio_url: str, lang: str = "id") -> bytes:
    """Render an official Academic Ledger digital portfolio PDF with ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"{translate('portfolio_title', lang)} - {student.full_name}",
    )

    styles = getSampleStyleSheet()
    ink = colors.HexColor(INK_HEX)
    accent = colors.HexColor(ACCENT_HEX)
    line_col = colors.HexColor(LINE_HEX)
    parchment = colors.HexColor(PARCHMENT_HEX)

    style_kicker = ParagraphStyle(
        "LedgerKicker", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=accent, leading=11
    )
    style_title = ParagraphStyle(
        "LedgerTitle", parent=styles["Title"], fontName="Times-Bold", fontSize=20, textColor=ink, alignment=0, spaceAfter=2, leading=24
    )
    style_section = ParagraphStyle(
        "LedgerSection", parent=styles["Heading2"], fontName="Times-Bold", fontSize=12, textColor=ink, spaceBefore=10, spaceAfter=4
    )
    style_cell = ParagraphStyle(
        "LedgerCell", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=ink, leading=11
    )
    style_cell_bold = ParagraphStyle(
        "LedgerCellBold", parent=style_cell, fontName="Helvetica-Bold"
    )
    style_header_cell = ParagraphStyle(
        "LedgerHeaderCell", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=parchment, leading=10
    )
    style_meta = ParagraphStyle(
        "LedgerMeta", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=ink, leading=12
    )
    style_qr_label = ParagraphStyle(
        "LedgerQRLabel", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=6.5, textColor=ink, alignment=1, leading=8
    )

    story = []
    story.append(Paragraph(escape(translate("portfolio_issued_by", lang).upper()), style_kicker))
    story.append(Paragraph(escape(translate("portfolio_transcript_label", lang)), style_title))
    story.append(HRFlowable(width="100%", thickness=1.5, color=accent, spaceAfter=8))

    # --- Header block: Photo + Identity + QR code ---
    photo_flowable = Paragraph("", style_meta)
    if student.photo:
        try:
            with student.photo.open("rb") as photo_file:
                photo_bytes = photo_file.read()
            if photo_bytes:
                photo_flowable = Image(io.BytesIO(photo_bytes), width=26 * mm, height=26 * mm)
        except Exception:
            logger.warning("Could not embed profile photo for student pk=%s", student.pk, exc_info=True)

    info_lines = [
        f"<b>{escape(student.full_name)}</b>",
        f"{escape(translate('student_nim', lang))}: {escape(student.nim)}",
        f"{escape(translate('student_prodi', lang))}: {escape(translate(f'prodi_{student.prodi}', lang))}",
        f"{escape(translate('student_faculty', lang))}: {escape(student.fakultas)}",
        f"{escape(translate('student_email', lang))}: {escape(student.email)}",
    ]
    if student.phone:
        info_lines.append(f"{escape(translate('student_phone', lang))}: {escape(student.phone)}")
    if student.bio:
        info_lines.append(f"<i>{escape(student.bio)}</i>")
    info_para = Paragraph("<br/>".join(info_lines), style_meta)

    qr_bytes = generate_qr_png_bytes(portfolio_url)
    qr_img = Image(io.BytesIO(qr_bytes), width=23 * mm, height=23 * mm)
    qr_box = Table(
        [[qr_img], [Paragraph(escape(translate("portfolio_scan_to_verify", lang).upper()), style_qr_label)]],
        colWidths=[27 * mm],
    )
    qr_box.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.8, ink),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )

    if isinstance(photo_flowable, Image):
        header_row = [[photo_flowable, info_para, qr_box]]
        col_widths = [29 * mm, 118 * mm, 31 * mm]
    else:
        header_row = [[info_para, qr_box]]
        col_widths = [147 * mm, 31 * mm]

    header_table = Table(header_row, colWidths=col_widths)
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, -1), parchment),
                ("BOX", (0, 0), (-1, -1), 0.75, line_col),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(header_table)
    story.append(Spacer(1, 8))

    def build_ledger_table(headers, rows, col_widths_mm):
        data = [[Paragraph(escape(h.upper()), style_header_cell) for h in headers]]
        for r in rows:
            data.append([Paragraph(escape(str(c)), style_cell) for c in r])
        tbl = Table(data, colWidths=[w * mm for w in col_widths_mm], repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), ink),
                    ("LINEBELOW", (0, 0), (-1, 0), 1.2, accent),
                    ("LINEBELOW", (0, 1), (-1, -1), 0.5, line_col),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        return tbl

    # --- Section 1: Verified Achievements ---
    verified_achievements = student.achievements.verified().order_by("-year", "-created_at")
    story.append(Paragraph(escape(translate("portfolio_achievements", lang)), style_section))
    if verified_achievements.exists():
        ach_rows = [
            [
                idx,
                ach.name,
                translate(f"cat_{ach.category}", lang),
                translate(f"level_{ach.level}", lang),
                ach.organizer,
                ach.year,
                ach.rank or "-",
            ]
            for idx, ach in enumerate(verified_achievements, start=1)
        ]
        story.append(
            build_ledger_table(
                [
                    translate("excel_col_no", lang),
                    translate("achievement_name", lang),
                    translate("achievement_category", lang),
                    translate("achievement_level", lang),
                    translate("achievement_organizer", lang),
                    translate("achievement_year", lang),
                    translate("achievement_rank", lang),
                ],
                ach_rows,
                [10, 48, 25, 22, 41, 14, 18],
            )
        )
    else:
        story.append(Paragraph(escape(translate("portfolio_empty_achievement", lang)), style_meta))

    # --- Section 2: Organizations ---
    orgs = student.organizations.all()
    story.append(Paragraph(escape(translate("portfolio_organizations", lang)), style_section))
    if orgs.exists():
        org_rows = [
            [
                idx,
                org.name,
                org.position,
                f"{org.period_start.strftime('%Y-%m-%d')} — {org.period_end.strftime('%Y-%m-%d') if org.period_end else translate('organization_present', lang)}",
            ]
            for idx, org in enumerate(orgs, start=1)
        ]
        story.append(
            build_ledger_table(
                [
                    translate("excel_col_no", lang),
                    translate("organization_name", lang),
                    translate("organization_position", lang),
                    f"{translate('organization_period_start', lang)} / {translate('organization_period_end', lang)}",
                ],
                org_rows,
                [10, 68, 52, 48],
            )
        )
    else:
        story.append(Paragraph(escape(translate("portfolio_empty_org", lang)), style_meta))

    # --- Section 3: Trainings & Seminars ---
    trainings = student.trainings.all()
    story.append(Paragraph(escape(translate("portfolio_trainings", lang)), style_section))
    if trainings.exists():
        tr_rows = [
            [
                idx,
                tr.name,
                translate(f"type_{tr.jenis}", lang),
                tr.organizer,
                tr.date.strftime("%Y-%m-%d"),
            ]
            for idx, tr in enumerate(trainings, start=1)
        ]
        story.append(
            build_ledger_table(
                [
                    translate("excel_col_no", lang),
                    translate("training_name", lang),
                    translate("training_type", lang),
                    translate("training_organizer", lang),
                    translate("training_date", lang),
                ],
                tr_rows,
                [10, 64, 24, 54, 26],
            )
        )
    else:
        story.append(Paragraph(escape(translate("portfolio_empty_training", lang)), style_meta))

    story.append(Spacer(1, 12))
    story.append(HRFlowable(width="100%", thickness=0.5, color=line_col, spaceAfter=4))
    stamp = timezone.localtime().strftime("%Y-%m-%d %H:%M")
    story.append(
        Paragraph(
            f"{escape(translate('pdf_generated_by', lang))} &middot; {escape(stamp)}",
            style_cell_bold,
        )
    )

    doc.build(story)
    return buf.getvalue()


def get_ranked_students(*, prodi: str = "", year: int | None = None, query: str = ""):
    """Return StudentProfiles ordered by verified achievement count descending."""
    ach_filter = Q(achievements__status=STATUS_VERIFIED)
    if year is not None:
        ach_filter &= Q(achievements__year=year)

    qs = StudentProfile.objects.select_related("user").annotate(
        verified_count=Count("achievements", filter=ach_filter, distinct=True)
    )
    if prodi:
        qs = qs.filter(prodi=prodi)
    if query:
        qs = qs.filter(Q(full_name__icontains=query) | Q(nim__icontains=query))
    return qs.order_by("-verified_count", "full_name")
