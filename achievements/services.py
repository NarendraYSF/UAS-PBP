"""Business services for achievements: admin verification workflow and
formatted Excel export using openpyxl.
"""

import io
import logging

from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from core.constants import (
    ACTION_REJECT,
    ACTION_VERIFY,
    NOTIF_REJECTED,
    NOTIF_VERIFIED,
    STATUS_REJECTED,
    STATUS_VERIFIED,
)
from core.i18n import translate
from core.utils import create_notification, log_activity

logger = logging.getLogger(__name__)


def verify_achievement_record(
    achievement,
    admin_user,
    *,
    approve: bool,
    admin_note: str = "",
    lang: str = "id",
    detail_url: str = "",
):
    """Approve or reject an achievement, write ActivityLog, and notify the student."""
    new_status = STATUS_VERIFIED if approve else STATUS_REJECTED
    action = ACTION_VERIFY if approve else ACTION_REJECT
    notif_type = NOTIF_VERIFIED if approve else NOTIF_REJECTED

    with transaction.atomic():
        achievement.status = new_status
        achievement.admin_note = admin_note.strip()
        achievement.verified_by = admin_user
        achievement.verified_at = timezone.now()
        achievement.save(update_fields=["status", "admin_note", "verified_by", "verified_at", "updated_at"])

    summary_note = f" Note: {achievement.admin_note}" if achievement.admin_note else ""
    log_activity(
        admin_user,
        action,
        achievement,
        summary=f"{'Approved' if approve else 'Rejected'} achievement '{achievement.name}'.{summary_note}",
    )

    if approve:
        msg = translate("notif_achievement_verified_msg", lang, name=achievement.name)
    elif achievement.admin_note:
        msg = translate(
            "notif_achievement_rejected_msg",
            lang,
            name=achievement.name,
            note=achievement.admin_note,
        )
    else:
        msg = translate("notif_achievement_rejected_no_note_msg", lang, name=achievement.name)

    create_notification(
        achievement.student.user,
        msg[:255],
        notif_type,
        link=detail_url,
    )
    return achievement


def export_achievements_to_excel(queryset, *, lang: str = "id") -> bytes:
    """Build a styled .xlsx workbook for the given Achievement queryset."""
    wb = Workbook()
    ws = wb.active
    ws.title = translate("achievement_list_title", lang)[:31]

    headers = [
        translate("excel_col_no", lang),
        translate("excel_col_student", lang),
        translate("excel_col_nim", lang),
        translate("excel_col_prodi", lang),
        translate("excel_col_name", lang),
        translate("excel_col_category", lang),
        translate("excel_col_level", lang),
        translate("excel_col_organizer", lang),
        translate("excel_col_date", lang),
        translate("excel_col_year", lang),
        translate("excel_col_rank", lang),
        translate("excel_col_status", lang),
        translate("excel_col_note", lang),
    ]
    ws.append(headers)

    header_fill = PatternFill(start_color="1B2E23", end_color="1B2E23", fill_type="solid")
    header_font = Font(bold=True, color="F6F1E6")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for idx, ach in enumerate(queryset, start=1):
        ws.append(
            [
                idx,
                ach.student.full_name,
                ach.student.nim,
                translate(f"prodi_{ach.student.prodi}", lang),
                ach.name,
                translate(f"cat_{ach.category}", lang),
                translate(f"level_{ach.level}", lang),
                ach.organizer,
                ach.event_date.strftime("%Y-%m-%d") if ach.event_date else "",
                ach.year,
                ach.rank,
                translate(f"status_{ach.status}", lang),
                ach.admin_note,
            ]
        )

    ws.freeze_panes = "A2"
    for col_idx in range(1, len(headers) + 1):
        column_letter = get_column_letter(col_idx)
        max_len = max(
            (len(str(ws.cell(row=r, column=col_idx).value or "")) for r in range(1, ws.max_row + 1)),
            default=10,
        )
        ws.column_dimensions[column_letter].width = min(max_len + 4, 42)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
