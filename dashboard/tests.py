"""Tests for dashboard statistics/charts scoping and admin PDF reports."""

import datetime

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from achievements.models import Achievement
from core.constants import ACTION_EXPORT, STATUS_PENDING, STATUS_REJECTED, STATUS_VERIFIED
from core.models import ActivityLog
from students.models import StudentProfile


class DashboardAndReportTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="dash_admin", password="Pass12345!", is_staff=True, is_superuser=True
        )
        self.user_a = User.objects.create_user(username="dash_a", password="Pass12345!")
        self.student_a = StudentProfile.objects.create(
            user=self.user_a,
            full_name="Dewi Sartika",
            nim="21103001",
            prodi="kimia",
            email="dewi@example.com",
        )
        self.user_b = User.objects.create_user(username="dash_b", password="Pass12345!")
        self.student_b = StudentProfile.objects.create(
            user=self.user_b,
            full_name="Eko Prasetyo",
            nim="21103002",
            prodi="biologi",
            email="eko@example.com",
        )

        Achievement.objects.create(
            student=self.student_a,
            name="Prestasi Kimia A",
            category="penelitian",
            level="nasional",
            organizer="LIPI",
            event_date=datetime.date(2024, 5, 10),
            year=2024,
            status=STATUS_VERIFIED,
        )
        Achievement.objects.create(
            student=self.student_a,
            name="Prestasi Pending A",
            category="akademik",
            level="kampus",
            organizer="FST",
            event_date=datetime.date(2023, 3, 12),
            year=2023,
            status=STATUS_PENDING,
        )
        Achievement.objects.create(
            student=self.student_b,
            name="Prestasi Biologi B",
            category="kompetisi",
            level="provinsi",
            organizer="UGM",
            event_date=datetime.date(2024, 9, 1),
            year=2024,
            status=STATUS_REJECTED,
        )

    def test_dashboard_metrics_scoped_by_role(self):
        self.client.login(username="dash_a", password="Pass12345!")
        res_student = self.client.get(reverse("dashboard:home"))
        self.assertEqual(res_student.status_code, 200)
        self.assertFalse(res_student.context["is_admin"])
        self.assertEqual(res_student.context["total_achievements"], 2)
        self.assertEqual(res_student.context["verified_count"], 1)
        self.assertEqual(res_student.context["pending_count"], 1)
        self.assertEqual(res_student.context["rejected_count"], 0)
        self.assertEqual(res_student.context["year_chart_data"]["labels"], ["2023", "2024"])

        self.client.login(username="dash_admin", password="Pass12345!")
        res_admin = self.client.get(reverse("dashboard:home"))
        self.assertEqual(res_admin.status_code, 200)
        self.assertTrue(res_admin.context["is_admin"])
        self.assertEqual(res_admin.context["total_students"], 2)
        self.assertEqual(res_admin.context["total_achievements"], 3)
        self.assertEqual(res_admin.context["verified_count"], 1)
        self.assertEqual(res_admin.context["pending_count"], 1)
        self.assertEqual(res_admin.context["rejected_count"], 1)

    def test_admin_reports_access_filter_and_pdf(self):
        # Student cannot access reports
        self.client.login(username="dash_a", password="Pass12345!")
        self.assertEqual(self.client.get(reverse("dashboard:reports")).status_code, 403)

        # Admin can preview filtered results
        self.client.login(username="dash_admin", password="Pass12345!")
        res_preview = self.client.get(
            reverse("dashboard:reports"),
            {"prodi": "kimia", "date_from": "2024-01-01", "date_to": "2024-12-31"},
        )
        self.assertEqual(res_preview.status_code, 200)
        self.assertContains(res_preview, "Prestasi Kimia A")
        self.assertNotContains(res_preview, "Prestasi Pending A")
        self.assertNotContains(res_preview, "Prestasi Biologi B")

        # Invalid date range shows validation error
        bad_res = self.client.get(
            reverse("dashboard:reports"),
            {"date_from": "2024-12-31", "date_to": "2024-01-01", "download": "pdf"},
        )
        self.assertEqual(bad_res.status_code, 200)
        self.assertTrue(bad_res.context["form"].errors.get("date_to"))

        # Valid PDF download
        pdf_res = self.client.get(
            reverse("dashboard:reports"),
            {"prodi": "kimia", "download": "pdf"},
        )
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res["Content-Type"], "application/pdf")
        self.assertTrue(pdf_res.content.startswith(b"%PDF"))
        self.assertTrue(ActivityLog.objects.filter(user=self.admin, action=ACTION_EXPORT).exists())
