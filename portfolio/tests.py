"""Tests for public portfolio (verified-only), QR code PNG, ReportLab PDF, ranking, and bookmarks."""

import io
import shutil
import tempfile

from PIL import Image
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from achievements.models import Achievement, AchievementPhoto
from core.constants import STATUS_PENDING, STATUS_REJECTED, STATUS_VERIFIED
from core.models import Bookmark
from students.models import Organization, StudentProfile, Training


def make_png_bytes():
    img = Image.new("RGB", (40, 40), (47, 111, 78))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class PortfolioFeatureTests(TestCase):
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
        self.user_a = User.objects.create_user(username="port_a", password="Pass12345!")
        self.student_a = StudentProfile.objects.create(
            user=self.user_a,
            full_name="Alya Putri",
            nim="21102001",
            prodi="teknik_informatika",
            email="alya@example.com",
            bio="Mahasiswa TI aktif riset.",
        )
        self.student_a.photo.save(
            "alya.png", SimpleUploadedFile("alya.png", make_png_bytes(), content_type="image/png")
        )

        self.user_b = User.objects.create_user(username="port_b", password="Pass12345!")
        self.student_b = StudentProfile.objects.create(
            user=self.user_b,
            full_name="Bagas Pratama",
            nim="21102002",
            prodi="matematika",
            email="bagas@example.com",
        )

        self.ach_verified = Achievement.objects.create(
            student=self.student_a,
            name="Juara 1 Lomba KTI",
            category="penelitian",
            level="nasional",
            organizer="BRIN",
            year=2024,
            rank="1",
            status=STATUS_VERIFIED,
        )
        self.ach_verified_2 = Achievement.objects.create(
            student=self.student_a,
            name="Finalis Gemastik",
            category="kompetisi",
            level="nasional",
            organizer="Puspresnas",
            year=2023,
            status=STATUS_VERIFIED,
        )
        self.ach_pending = Achievement.objects.create(
            student=self.student_a,
            name="Prestasi Belum Verifikasi",
            category="akademik",
            level="kampus",
            organizer="FST",
            year=2024,
            status=STATUS_PENDING,
        )
        self.ach_rejected = Achievement.objects.create(
            student=self.student_a,
            name="Prestasi Ditolak",
            category="akademik",
            level="kampus",
            organizer="FST",
            year=2024,
            status=STATUS_REJECTED,
        )
        Achievement.objects.create(
            student=self.student_b,
            name="Olimpiade Matematika B",
            category="akademik",
            level="provinsi",
            organizer="Dikti",
            year=2024,
            status=STATUS_VERIFIED,
        )
        Organization.objects.create(
            student=self.student_a,
            name="HIMATIF",
            position="Ketua",
            period_start="2023-01-01",
        )
        Training.objects.create(
            student=self.student_a,
            name="Pelatihan Cloud",
            jenis="pelatihan",
            organizer="Dicoding",
            date="2024-02-10",
        )
        AchievementPhoto.objects.create(
            achievement=self.ach_verified,
            image=SimpleUploadedFile("doc.png", make_png_bytes(), content_type="image/png"),
            caption="Penyerahan piala",
        )

    def test_public_portfolio_accessible_anonymously_and_verified_only(self):
        res = self.client.get(reverse("portfolio:public_portfolio", kwargs={"slug": self.student_a.slug}))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Alya Putri")
        self.assertContains(res, "Juara 1 Lomba KTI")
        self.assertContains(res, "Finalis Gemastik")
        self.assertContains(res, "HIMATIF")
        self.assertContains(res, "Pelatihan Cloud")
        self.assertContains(res, "Penyerahan piala")
        self.assertNotContains(res, "Prestasi Belum Verifikasi")
        self.assertNotContains(res, "Prestasi Ditolak")

        # Category tab filter works on public portfolio
        cat_res = self.client.get(
            reverse("portfolio:public_portfolio", kwargs={"slug": self.student_a.slug}),
            {"category": "penelitian"},
        )
        self.assertContains(cat_res, "Juara 1 Lomba KTI")
        self.assertNotContains(cat_res, "Finalis Gemastik")

    def test_qr_and_pdf_generation(self):
        qr_res = self.client.get(reverse("portfolio:portfolio_qr", kwargs={"slug": self.student_a.slug}))
        self.assertEqual(qr_res.status_code, 200)
        self.assertEqual(qr_res["Content-Type"], "image/png")
        self.assertTrue(qr_res.content.startswith(b"\x89PNG"))

        pdf_res = self.client.get(reverse("portfolio:portfolio_pdf", kwargs={"slug": self.student_a.slug}))
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res["Content-Type"], "application/pdf")
        self.assertTrue(pdf_res.content.startswith(b"%PDF"))

    def test_ranking_ordering_and_filters(self):
        self.client.login(username="port_a", password="Pass12345!")
        res = self.client.get(reverse("portfolio:ranking"))
        self.assertEqual(res.status_code, 200)
        students = list(res.context["students"])
        # Alya has 2 verified, Bagas has 1 verified
        self.assertEqual(students[0].pk, self.student_a.pk)
        self.assertEqual(students[0].verified_count, 2)
        self.assertEqual(students[1].pk, self.student_b.pk)
        self.assertEqual(students[1].verified_count, 1)

        # Year filter 2024 -> Alya 1, Bagas 1 (ordered by full_name)
        yr_res = self.client.get(reverse("portfolio:ranking"), {"year": "2024", "prodi": "matematika"})
        yr_students = list(yr_res.context["students"])
        self.assertEqual(len(yr_students), 1)
        self.assertEqual(yr_students[0].pk, self.student_b.pk)
        self.assertEqual(yr_students[0].verified_count, 1)

    def test_bookmark_toggle_and_list(self):
        self.client.login(username="port_b", password="Pass12345!")
        toggle_url = reverse("portfolio:toggle_bookmark", kwargs={"slug": self.student_a.slug})

        # AJAX add
        res_add = self.client.post(toggle_url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(res_add.status_code, 200)
        self.assertTrue(res_add.json()["bookmarked"])
        self.assertTrue(Bookmark.objects.filter(user=self.user_b, student=self.student_a).exists())

        # List shows bookmarked student
        list_res = self.client.get(reverse("portfolio:bookmark_list"))
        self.assertContains(list_res, "Alya Putri")

        # Toggle again removes
        res_rem = self.client.post(toggle_url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertFalse(res_rem.json()["bookmarked"])
        self.assertFalse(Bookmark.objects.filter(user=self.user_b, student=self.student_a).exists())
