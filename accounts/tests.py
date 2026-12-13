"""Tests for authentication, registration, role assignment, and i18n."""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from students.models import StudentProfile


class RegistrationTests(TestCase):
    def test_register_creates_student_profile_not_staff(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "newstudent",
                "email": "newstudent@example.com",
                "full_name": "New Student",
                "nim": "21110099",
                "prodi": "teknik_informatika",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertRedirects(response, reverse("accounts:login"))
        user = User.objects.get(username="newstudent")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        profile = StudentProfile.objects.get(user=user)
        self.assertEqual(profile.nim, "21110099")
        self.assertTrue(profile.slug)  # slug auto-generated

    def test_register_rejects_duplicate_nim(self):
        user = User.objects.create_user(username="existing", password="x")
        StudentProfile.objects.create(
            user=user, full_name="Existing", nim="2110001",
            prodi="matematika", email="existing@example.com",
        )
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "another",
                "email": "another@example.com",
                "full_name": "Another",
                "nim": "2110001",
                "prodi": "fisika",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="another").exists())

    def test_register_rejects_non_numeric_nim(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "badnim",
                "email": "badnim@example.com",
                "full_name": "Bad NIM",
                "nim": "ABC12345",
                "prodi": "kimia",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="badnim").exists())


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="student1", password="Pass12345!")

    def test_login_valid_credentials(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "student1", "password": "Pass12345!"},
        )
        self.assertRedirects(response, reverse("dashboard:home"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_login_invalid_credentials_shows_error(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "student1", "password": "wrong"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requires_post_and_logs_out(self):
        self.client.login(username="student1", password="Pass12345!")
        get_response = self.client.get(reverse("accounts:logout"))
        self.assertEqual(get_response.status_code, 405)
        post_response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(post_response, reverse("accounts:login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class LanguageSwitchTests(TestCase):
    def test_switch_language_updates_session(self):
        response = self.client.post(
            reverse("core:switch_language"),
            {"language": "en", "next": reverse("accounts:login")},
        )
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertEqual(self.client.session["app_language"], "en")

    def test_invalid_language_falls_back_to_indonesian(self):
        self.client.post(
            reverse("core:switch_language"),
            {"language": "fr", "next": reverse("accounts:login")},
        )
        self.assertEqual(self.client.session["app_language"], "id")


class TranslationDictionaryTests(TestCase):
    def test_id_and_en_have_identical_keys(self):
        from core.translations.id import TRANSLATIONS_ID
        from core.translations.en import TRANSLATIONS_EN

        self.assertEqual(set(TRANSLATIONS_ID.keys()), set(TRANSLATIONS_EN.keys()))
