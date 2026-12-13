"""Tests for Achievement CRUD, uploads, IDOR, search/filters, verification, notifications, and Excel export."""

import io
import shutil
import tempfile

from PIL import Image
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from openpyxl import load_workbook

from achievements.models import Achievement, AchievementDocument, AchievementPhoto
from core.constants import (
    ACTION_EXPORT,
    ACTION_REJECT,
    ACTION_VERIFY,
    NOTIF_REJECTED,
    NOTIF_VERIFIED,
    STATUS_PENDING,
    STATUS_REJECTED,
    STATUS_VERIFIED,
)
from core.models import ActivityLog, Notification
from students.models import StudentProfile


def make_png_bytes():
    img = Image.new("RGB", (40, 40), (47, 111, 78))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class AchievementTestBase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._tmp_media = tempfile.mkdtemp()
        cls._media_override = override_settings(MEDIA_ROOT=cls._tmp_media)
        cls._media_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls._media_override.disable()
        shutil.rmtree(cls._tmp_media, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_ach", password="Pass12345!", is_staff=True, is_superuser=True
        )
        self.user_a = User.objects.create_user(username="ach_mhs_a", password="Pass12345!")
        self.student_a = StudentProfile.objects.create(
            user=self.user_a,
            full_name="Siti Aminah",
            nim="21101001",
            prodi="teknik_informatika",
            email="siti@example.com",
        )
        self.user_b = User.objects.create_user(username="ach_mhs_b", password="Pass12345!")
        self.student_b = StudentProfile.objects.create(
            user=self.user_b,
            full_name="Budi Santoso",
            nim="21101002",
            prodi="sistem_informasi",
            email="budi@example.com",
        )


class AchievementCRUDAndUploadTests(AchievementTestBase):
    def test_student_crud_and_reverify_on_edit(self):
        self.client.login(username="ach_mhs_a", password="Pass12345!")
        pdf = SimpleUploadedFile("bukti.pdf", b"%PDF-1.4\n%ok", content_type="application/pdf")
        res = self.client.post(
            reverse("achievements:achievement_create"),
            {
                "name": "Juara 1 Hackathon",
                "category": "kompetisi",
                "level": "nasional",
                "organizer": "Kemdikbud",
                "event_date": "2024-08-17",
                "year": 2024,
                "rank": "1",
                "description": "Tim FST",
                "initial_document": pdf,
            },
        )
        ach = Achievement.objects.get(student=self.student_a)
        self.assertRedirects(res, reverse("achievements:achievement_detail", kwargs={"pk": ach.pk}))
        self.assertEqual(ach.status, STATUS_PENDING)
        self.assertEqual(ach.documents.count(), 1)

        # Simulate admin verified, then student edits -> resets to pending
        ach.status = STATUS_VERIFIED
        ach.save()
        edit_res = self.client.post(
            reverse("achievements:achievement_update", kwargs={"pk": ach.pk}),
            {
                "name": "Juara 1 Hackathon Nasional",
                "category": "kompetisi",
                "level": "nasional",
                "organizer": "Kemdikbud",
                "event_date": "2024-08-17",
                "year": 2024,
                "rank": "1",
                "description": "Updated desc",
            },
        )
        self.assertRedirects(edit_res, reverse("achievements:achievement_detail", kwargs={"pk": ach.pk}))
        ach.refresh_from_db()
        self.assertEqual(ach.status, STATUS_PENDING)

    def test_upload_validation_and_multi_photo(self):
        self.client.login(username="ach_mhs_a", password="Pass12345!")
        ach = Achievement.objects.create(
            student=self.student_a,
            name="Penelitian AI",
            category="penelitian",
            level="provinsi",
            organizer="LPPM",
            year=2024,
        )

        # Reject invalid extension
        bad_doc = SimpleUploadedFile("virus.exe", b"MZ", content_type="application/octet-stream")
        self.client.post(
            reverse("achievements:document_add", kwargs={"pk": ach.pk}),
            {"file": bad_doc, "caption": "Bad"},
        )
        self.assertEqual(AchievementDocument.objects.filter(achievement=ach).count(), 0)

        # Reject >5MB file
        oversize = SimpleUploadedFile("huge.pdf", b"0" * (5 * 1024 * 1024 + 10), content_type="application/pdf")
        self.client.post(
            reverse("achievements:document_add", kwargs={"pk": ach.pk}),
            {"file": oversize, "caption": "Too big"},
        )
        self.assertEqual(AchievementDocument.objects.filter(achievement=ach).count(), 0)

        # Accept multi-photo upload
        img1 = SimpleUploadedFile("p1.png", make_png_bytes(), content_type="image/png")
        img2 = SimpleUploadedFile("p2.png", make_png_bytes(), content_type="image/png")
        self.client.post(
            reverse("achievements:photo_add", kwargs={"pk": ach.pk}),
            {"images": [img1, img2], "caption": "Dokumentasi"},
        )
        self.assertEqual(AchievementPhoto.objects.filter(achievement=ach).count(), 2)

    def test_idor_blocks_other_student(self):
        ach_a = Achievement.objects.create(
            student=self.student_a,
            name="Private Achievement",
            category="akademik",
            level="kampus",
            organizer="FST",
            year=2024,
        )
        self.client.login(username="ach_mhs_b", password="Pass12345!")
        self.assertEqual(
            self.client.get(reverse("achievements:achievement_detail", kwargs={"pk": ach_a.pk})).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("achievements:achievement_update", kwargs={"pk": ach_a.pk})).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("achievements:achievement_delete", kwargs={"pk": ach_a.pk})).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("achievements:document_add", kwargs={"pk": ach_a.pk}),
                {"file": SimpleUploadedFile("a.pdf", b"%PDF", content_type="application/pdf")},
            ).status_code,
            404,
        )


class VerificationSearchAndExportTests(AchievementTestBase):
    def setUp(self):
        super().setUp()
        self.ach_a = Achievement.objects.create(
            student=self.student_a,
            name="Olimpiade Matematika",
            category="akademik",
            level="nasional",
            organizer="UI",
            year=2024,
            status=STATUS_PENDING,
        )
        self.ach_b = Achievement.objects.create(
            student=self.student_b,
            name="Seminar Cyber Security",
            category="pelatihan",
            level="kota",
            organizer="Kominfo",
            year=2023,
            status=STATUS_VERIFIED,
        )

    def test_student_blocked_from_verification(self):
        self.client.login(username="ach_mhs_a", password="Pass12345!")
        self.assertEqual(self.client.get(reverse("achievements:verification_queue")).status_code, 403)
        self.assertEqual(
            self.client.post(
                reverse("achievements:achievement_verify", kwargs={"pk": self.ach_a.pk}),
                {"action": "approve"},
            ).status_code,
            403,
        )

    def test_admin_verify_approve_and_reject_creates_notification_and_log(self):
        self.client.login(username="admin_ach", password="Pass12345!")
        res = self.client.post(
            reverse("achievements:achievement_verify", kwargs={"pk": self.ach_a.pk}),
            {"action": "approve", "admin_note": "Dokumen lengkap"},
        )
        self.assertRedirects(res, reverse("achievements:verification_queue"))
        self.ach_a.refresh_from_db()
        self.assertEqual(self.ach_a.status, STATUS_VERIFIED)
        self.assertEqual(self.ach_a.verified_by, self.admin)
        self.assertIsNotNone(self.ach_a.verified_at)
        self.assertTrue(
            Notification.objects.filter(user=self.user_a, type=NOTIF_VERIFIED).exists()
        )
        self.assertTrue(
            ActivityLog.objects.filter(user=self.admin, action=ACTION_VERIFY, object_id=str(self.ach_a.pk)).exists()
        )

        # Reject test
        res_rej = self.client.post(
            reverse("achievements:achievement_verify", kwargs={"pk": self.ach_b.pk}),
            {"action": "reject", "admin_note": "Sertifikat buram"},
        )
        self.assertRedirects(res_rej, reverse("achievements:verification_queue"))
        self.ach_b.refresh_from_db()
        self.assertEqual(self.ach_b.status, STATUS_REJECTED)
        self.assertEqual(self.ach_b.admin_note, "Sertifikat buram")
        self.assertTrue(
            Notification.objects.filter(user=self.user_b, type=NOTIF_REJECTED).exists()
        )
        self.assertTrue(
            ActivityLog.objects.filter(user=self.admin, action=ACTION_REJECT, object_id=str(self.ach_b.pk)).exists()
        )

    def test_combined_search_filter_and_excel_export(self):
        self.client.login(username="admin_ach", password="Pass12345!")
        list_res = self.client.get(
            reverse("achievements:achievement_list"),
            {"prodi": "teknik_informatika", "category": "akademik", "year": "2024", "q": "21101001"},
        )
        self.assertEqual(list_res.status_code, 200)
        self.assertContains(list_res, "Olimpiade Matematika")
        self.assertNotContains(list_res, "Seminar Cyber Security")

        export_res = self.client.get(
            reverse("achievements:export_excel"),
            {"prodi": "teknik_informatika", "category": "akademik"},
        )
        self.assertEqual(export_res.status_code, 200)
        self.assertEqual(
            export_res["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        wb = load_workbook(io.BytesIO(export_res.content))
        ws = wb.active
        # 1 header row + 1 matching row
        self.assertEqual(ws.max_row, 2)
        self.assertEqual(ws.cell(row=2, column=5).value, "Olimpiade Matematika")
        self.assertTrue(ActivityLog.objects.filter(user=self.admin, action=ACTION_EXPORT).exists())
