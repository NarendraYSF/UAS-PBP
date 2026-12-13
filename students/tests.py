"""Tests for StudentProfile, Organization, and Training CRUD, RBAC, IDOR, and upload validation."""

import io
import shutil
import tempfile

from PIL import Image
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from students.models import Organization, StudentProfile, Training


def make_png_bytes():
    img = Image.new("RGB", (40, 40), (47, 111, 78))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class StudentsBaseTestCase(TestCase):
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
            username="admin_test", password="Pass12345!", is_staff=True, is_superuser=True
        )
        self.user_a = User.objects.create_user(username="mhs_a", password="Pass12345!")
        self.student_a = StudentProfile.objects.create(
            user=self.user_a,
            full_name="Mahasiswa A",
            nim="21100001",
            prodi="teknik_informatika",
            email="a@example.com",
        )
        self.user_b = User.objects.create_user(username="mhs_b", password="Pass12345!")
        self.student_b = StudentProfile.objects.create(
            user=self.user_b,
            full_name="Mahasiswa B",
            nim="21100002",
            prodi="sistem_informasi",
            email="b@example.com",
        )


class StudentProfileTests(StudentsBaseTestCase):
    def test_student_can_view_and_update_own_profile(self):
        self.client.login(username="mhs_a", password="Pass12345!")
        res = self.client.get(reverse("students:my_profile"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "21100001")

        photo = SimpleUploadedFile("avatar.png", make_png_bytes(), content_type="image/png")
        update_res = self.client.post(
            reverse("students:my_profile_edit"),
            {
                "full_name": "Mahasiswa A Updated",
                "nim": "99999999",  # disabled field should remain unchanged
                "prodi": "matematika",
                "email": "a_new@example.com",
                "phone": "081234567890",
                "bio": "Updated bio",
                "photo": photo,
            },
        )
        self.assertRedirects(update_res, reverse("students:my_profile"))
        self.student_a.refresh_from_db()
        self.assertEqual(self.student_a.full_name, "Mahasiswa A Updated")
        self.assertEqual(self.student_a.nim, "21100001")
        self.assertTrue(bool(self.student_a.photo))

    def test_student_cannot_upload_invalid_profile_photo(self):
        self.client.login(username="mhs_a", password="Pass12345!")
        bad_file = SimpleUploadedFile("bad.exe", b"MZ...", content_type="application/octet-stream")
        res = self.client.post(
            reverse("students:my_profile_edit"),
            {
                "full_name": "Mahasiswa A",
                "prodi": "teknik_informatika",
                "email": "a@example.com",
                "photo": bad_file,
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.context["form"].errors.get("photo"))

    def test_student_cannot_access_other_student_detail_or_admin_list(self):
        self.client.login(username="mhs_a", password="Pass12345!")
        self.assertEqual(self.client.get(reverse("students:student_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("students:student_create")).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("students:student_detail", kwargs={"pk": self.student_b.pk})).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("students:student_edit", kwargs={"pk": self.student_b.pk})).status_code,
            403,
        )

    def test_admin_can_crud_students(self):
        self.client.login(username="admin_test", password="Pass12345!")
        list_res = self.client.get(reverse("students:student_list"))
        self.assertEqual(list_res.status_code, 200)
        self.assertContains(list_res, "Mahasiswa A")

        create_res = self.client.post(
            reverse("students:student_create"),
            {
                "username": "mhs_c",
                "password": "StrongPass123!",
                "full_name": "Mahasiswa C",
                "nim": "21100003",
                "prodi": "fisika",
                "email": "c@example.com",
                "phone": "0811111111",
                "bio": "Bio C",
            },
        )
        created = StudentProfile.objects.get(nim="21100003")
        self.assertRedirects(create_res, reverse("students:student_detail", kwargs={"pk": created.pk}))

        del_res = self.client.post(reverse("students:student_delete", kwargs={"pk": created.pk}))
        self.assertRedirects(del_res, reverse("students:student_list"))
        self.assertFalse(StudentProfile.objects.filter(pk=created.pk).exists())
        self.assertFalse(User.objects.filter(username="mhs_c").exists())


class OrganizationAndTrainingTests(StudentsBaseTestCase):
    def test_organization_crud_and_idor_block(self):
        self.client.login(username="mhs_a", password="Pass12345!")
        res = self.client.post(
            reverse("students:organization_create"),
            {
                "name": "HIMATIF",
                "position": "Ketua",
                "period_start": "2023-01-01",
                "period_end": "2023-12-31",
                "description": "Mengelola divisi",
            },
        )
        self.assertRedirects(res, reverse("students:organization_list"))
        org_a = Organization.objects.get(student=self.student_a)

        # Invalid period order rejected
        bad_res = self.client.post(
            reverse("students:organization_create"),
            {
                "name": "Bad Org",
                "position": "Staff",
                "period_start": "2024-05-01",
                "period_end": "2024-01-01",
            },
        )
        self.assertEqual(bad_res.status_code, 200)
        self.assertTrue(bad_res.context["form"].errors.get("period_end"))

        # Mahasiswa B cannot edit or delete Mahasiswa A's organization
        self.client.login(username="mhs_b", password="Pass12345!")
        self.assertEqual(
            self.client.get(reverse("students:organization_edit", kwargs={"pk": org_a.pk})).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("students:organization_delete", kwargs={"pk": org_a.pk})).status_code,
            403,
        )
        self.assertTrue(Organization.objects.filter(pk=org_a.pk).exists())

    def test_training_crud_upload_and_idor_block(self):
        self.client.login(username="mhs_a", password="Pass12345!")
        cert = SimpleUploadedFile("cert.pdf", b"%PDF-1.4\n%fake", content_type="application/pdf")
        res = self.client.post(
            reverse("students:training_create"),
            {
                "name": "Workshop Django",
                "jenis": "pelatihan",
                "organizer": "FST Lab",
                "date": "2024-06-15",
                "certificate_file": cert,
            },
        )
        self.assertRedirects(res, reverse("students:training_list"))
        tr_a = Training.objects.get(student=self.student_a)
        self.assertTrue(bool(tr_a.certificate_file))

        # Invalid certificate extension rejected
        bad_cert = SimpleUploadedFile("script.js", b"alert(1)", content_type="text/javascript")
        bad_res = self.client.post(
            reverse("students:training_create"),
            {
                "name": "Workshop Bad",
                "jenis": "seminar",
                "organizer": "FST",
                "date": "2024-06-16",
                "certificate_file": bad_cert,
            },
        )
        self.assertEqual(bad_res.status_code, 200)
        self.assertTrue(bad_res.context["form"].errors.get("certificate_file"))

        # IDOR check
        self.client.login(username="mhs_b", password="Pass12345!")
        self.assertEqual(
            self.client.get(reverse("students:training_edit", kwargs={"pk": tr_a.pk})).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("students:training_delete", kwargs={"pk": tr_a.pk})).status_code,
            403,
        )
