"""Tests for ActivityLog scoping, notifications (no IDOR), bilingual coverage, and pagination."""

from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.test import TestCase, override_settings
from django.urls import clear_url_caches, reverse

from achievements.models import Achievement
from core.constants import ACTION_CREATE, ACTION_LOGIN, NOTIF_GENERAL, STATUS_VERIFIED
from core.models import ActivityLog, Notification
from core.translations.en import TRANSLATIONS_EN
from core.translations.id import TRANSLATIONS_ID
from students.models import Organization, StudentProfile, Training


class CoreActivityAndNotificationTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="core_admin", password="Pass12345!", is_staff=True, is_superuser=True
        )
        self.user_a = User.objects.create_user(username="core_a", password="Pass12345!")
        self.student_a = StudentProfile.objects.create(
            user=self.user_a,
            full_name="Core Student A",
            nim="21104001",
            prodi="teknik_informatika",
            email="core_a@example.com",
        )
        self.user_b = User.objects.create_user(username="core_b", password="Pass12345!")
        self.student_b = StudentProfile.objects.create(
            user=self.user_b,
            full_name="Core Student B",
            nim="21104002",
            prodi="sistem_informasi",
            email="core_b@example.com",
        )

        ActivityLog.objects.create(user=self.user_a, action=ACTION_CREATE, object_repr="Log A", summary="Created A")
        ActivityLog.objects.create(user=self.user_b, action=ACTION_LOGIN, object_repr="Log B", summary="Login B")

        self.notif_a = Notification.objects.create(
            user=self.user_a, message="Notif A", type=NOTIF_GENERAL, link="/achievements/"
        )
        self.notif_b = Notification.objects.create(
            user=self.user_b, message="Notif B", type=NOTIF_GENERAL
        )

    def test_activity_log_scoping_by_role_and_filter(self):
        # Student sees only own logs
        self.client.login(username="core_a", password="Pass12345!")
        res_a = self.client.get(reverse("core:activity_log_list"))
        self.assertEqual(res_a.status_code, 200)
        self.assertContains(res_a, "Log A")
        self.assertNotContains(res_a, "Log B")

        # Admin sees all logs and can filter by action
        self.client.login(username="core_admin", password="Pass12345!")
        res_admin = self.client.get(reverse("core:activity_log_list"))
        self.assertContains(res_admin, "Log A")
        self.assertContains(res_admin, "Log B")

        res_filter = self.client.get(reverse("core:activity_log_list"), {"action": ACTION_LOGIN})
        self.assertNotContains(res_filter, "Log A")
        self.assertContains(res_filter, "Log B")

    def test_notifications_mark_read_no_idor(self):
        self.client.login(username="core_a", password="Pass12345!")
        # Trying to mark user_b's notification read does not affect notif_b
        self.client.post(reverse("core:notification_read", kwargs={"pk": self.notif_b.pk}))
        self.notif_b.refresh_from_db()
        self.assertFalse(self.notif_b.is_read)

        # Marking own notification read works
        self.client.post(reverse("core:notification_read", kwargs={"pk": self.notif_a.pk}))
        self.notif_a.refresh_from_db()
        self.assertTrue(self.notif_a.is_read)

        # Mark all read
        Notification.objects.create(user=self.user_a, message="Notif A2", type=NOTIF_GENERAL)
        self.client.post(reverse("core:notification_read_all"))
        self.assertEqual(Notification.objects.filter(user=self.user_a, is_read=False).count(), 0)

    def test_pagination_preserves_query_filters(self):
        for idx in range(12):
            Achievement.objects.create(
                student=self.student_a,
                name=f"Batch Achievement {idx:02d}",
                category="akademik",
                level="nasional",
                organizer="FST",
                year=2024,
                status=STATUS_VERIFIED,
            )
        self.client.login(username="core_a", password="Pass12345!")
        res_p1 = self.client.get(reverse("achievements:achievement_list"), {"category": "akademik", "year": "2024"})
        self.assertEqual(res_p1.status_code, 200)
        self.assertTrue(res_p1.context["is_paginated"])
        self.assertContains(res_p1, "page=2")
        self.assertContains(res_p1, "category=akademik")

        res_p2 = self.client.get(
            reverse("achievements:achievement_list"),
            {"category": "akademik", "year": "2024", "page": "2"},
        )
        self.assertEqual(res_p2.status_code, 200)
        self.assertEqual(len(res_p2.context["achievements"]), 2)

    def test_english_translation_coverage_across_pages_without_missing_keys(self):
        self.assertEqual(set(TRANSLATIONS_ID.keys()), set(TRANSLATIONS_EN.keys()))
        ach = Achievement.objects.create(
            student=self.student_a,
            name="English Audit Achievement",
            category="penelitian",
            level="internasional",
            organizer="IEEE",
            year=2024,
            status=STATUS_VERIFIED,
        )
        Organization.objects.create(
            student=self.student_a, name="IEEE Student", position="Chair", period_start="2023-01-01"
        )
        Training.objects.create(
            student=self.student_a, name="Data Workshop", jenis="pelatihan", organizer="FST", date="2024-01-10"
        )

        # Public & auth pages in English
        self.client.post(reverse("core:switch_language"), {"language": "en", "next": reverse("accounts:login")})

        with self.assertNoLogs("core.i18n", level="WARNING"):
            for url in [
                reverse("accounts:login"),
                reverse("accounts:register"),
                reverse("portfolio:public_portfolio", kwargs={"slug": self.student_a.slug}),
            ]:
                self.assertEqual(self.client.get(url).status_code, 200)

            self.client.login(username="core_a", password="Pass12345!")
            for url in [
                reverse("dashboard:home"),
                reverse("students:my_profile"),
                reverse("students:my_profile_edit"),
                reverse("students:organization_list"),
                reverse("students:organization_create"),
                reverse("students:training_list"),
                reverse("students:training_create"),
                reverse("achievements:achievement_list"),
                reverse("achievements:achievement_create"),
                reverse("achievements:achievement_detail", kwargs={"pk": ach.pk}),
                reverse("portfolio:ranking"),
                reverse("portfolio:bookmark_list"),
                reverse("core:notification_list"),
                reverse("core:activity_log_list"),
            ]:
                res = self.client.get(url)
                self.assertEqual(res.status_code, 200, f"Failed for {url}")

            self.client.login(username="core_admin", password="Pass12345!")
            for url in [
                reverse("dashboard:home"),
                reverse("dashboard:reports"),
                reverse("students:student_list"),
                reverse("students:student_create"),
                reverse("achievements:verification_queue"),
                reverse("core:activity_log_list"),
            ]:
                res = self.client.get(url)
                self.assertEqual(res.status_code, 200, f"Failed for admin {url}")


class DeploymentReadinessTests(TestCase):
    def test_health_check_get_head_and_no_session_created(self):
        before_sessions = Session.objects.count()
        res_get = self.client.get("/health/")
        self.assertEqual(res_get.status_code, 200)
        self.assertEqual(res_get.json(), {"status": "ok", "database": "ok"})
        self.assertNotIn("sessionid", res_get.cookies)
        self.assertEqual(Session.objects.count(), before_sessions)

        res_head = self.client.head("/health/")
        self.assertEqual(res_head.status_code, 200)

        res_no_slash = self.client.get("/health")
        self.assertEqual(res_no_slash.status_code, 301)
        self.assertTrue(res_no_slash["Location"].endswith("/health/"))
        self.assertNotIn("sessionid", res_no_slash.cookies)
        self.assertEqual(Session.objects.count(), before_sessions)

    @override_settings(SECURE_SSL_REDIRECT=True)
    def test_health_check_exempt_from_ssl_redirect(self):
        res = self.client.get("/health/")
        self.assertEqual(res.status_code, 200)
        res_no_slash = self.client.get("/health")
        self.assertEqual(res_no_slash.status_code, 301)
        self.assertTrue(res_no_slash["Location"].endswith("/health/"))

    def test_serve_media_when_debug_false_and_serve_media_true(self):
        import importlib
        import os
        import shutil
        import tempfile
        import config.urls as root_urls

        tmp_media = tempfile.mkdtemp()
        try:
            sample_path = os.path.join(tmp_media, "sample.txt")
            with open(sample_path, "wb") as fh:
                fh.write(b"fst-media-ok")

            with override_settings(DEBUG=False, SERVE_MEDIA=True, MEDIA_ROOT=tmp_media):
                importlib.reload(root_urls)
                clear_url_caches()
                res = self.client.get("/media/sample.txt")
                self.assertEqual(res.status_code, 200)
                self.assertEqual(b"".join(res.streaming_content), b"fst-media-ok")
        finally:
            importlib.reload(root_urls)
            clear_url_caches()
            shutil.rmtree(tmp_media, ignore_errors=True)

    def test_resolve_paas_hosts_and_origins_supports_vercel_and_paas_envs(self):
        from config.settings import resolve_paas_hosts_and_origins

        env = {
            "VERCEL": "1",
            "VERCEL_URL": "fst-portfolio-abc123.vercel.app",
            "VERCEL_BRANCH_URL": "fst-portfolio-git-main.vercel.app",
            "VERCEL_PROJECT_PRODUCTION_URL": "https://fst-portfolio.vercel.app/",
            "RENDER_EXTERNAL_HOSTNAME": "fst-portfolio.onrender.com",
            "RAILWAY_PUBLIC_DOMAIN": "fst-portfolio.up.railway.app",
            "RAILWAY_ENVIRONMENT": "production",
            "FLY_APP_NAME": "fst-portfolio",
        }
        hosts, origins = resolve_paas_hosts_and_origins(["127.0.0.1"], [], env_getter=env.get)

        for expected_host in (
            "127.0.0.1",
            "fst-portfolio-abc123.vercel.app",
            "fst-portfolio-git-main.vercel.app",
            "fst-portfolio.vercel.app",
            ".vercel.app",
            "fst-portfolio.onrender.com",
            "fst-portfolio.up.railway.app",
            "healthcheck.railway.app",
            "fst-portfolio.fly.dev",
        ):
            self.assertIn(expected_host, hosts)

        for expected_origin in (
            "https://fst-portfolio-abc123.vercel.app",
            "https://fst-portfolio-git-main.vercel.app",
            "https://fst-portfolio.vercel.app",
            "https://fst-portfolio.onrender.com",
            "https://fst-portfolio.up.railway.app",
            "https://fst-portfolio.fly.dev",
        ):
            self.assertIn(expected_origin, origins)
        self.assertNotIn("https://.vercel.app", origins)

    def test_configure_file_logging_handles_disabled_and_readonly_fs(self):
        import shutil
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from config.settings import configure_file_logging

        tmp_dir = Path(tempfile.mkdtemp())
        try:
            target = tmp_dir / "logs"
            self.assertFalse(configure_file_logging(target, want_file_logging=False))
            self.assertFalse(target.exists())

            self.assertTrue(configure_file_logging(target, want_file_logging=True))
            self.assertTrue(target.is_dir())

            with patch.object(Path, "mkdir", side_effect=OSError(30, "Read-only file system")):
                self.assertFalse(configure_file_logging(tmp_dir / "ro_logs", want_file_logging=True))
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_vercel_production_env_loads_wsgi_and_health_without_local_log_dir(self):
        import json
        import os
        import subprocess
        import sys
        from django.conf import settings as dj_settings

        env = os.environ.copy()
        env.pop("VERCEL_ANALYTICS_ENABLED", None)
        env.update(
            {
                "DEBUG": "False",
                "SECRET_KEY": "",
                "DJANGO_SECRET_KEY": "vercel-test-secret-key-at-least-fifty-characters-long-123456",
                "VERCEL": "1",
                "VERCEL_URL": "fst-portfolio-preview.vercel.app",
                "VERCEL_PROJECT_PRODUCTION_URL": "fst-portfolio.vercel.app",
                "DATABASE_URL": "",
                "DATABASE_URL_UNPOOLED": "",
                "DB_ENGINE": "django.db.backends.sqlite3",
                "DB_NAME": "db.sqlite3",
                "AWS_STORAGE_BUCKET_NAME": "",
            }
        )
        script = (
            "import json; "
            "from django.conf import settings; "
            "import config.wsgi as wsgi; "
            "print(json.dumps({"
            "'has_app': callable(wsgi.app), "
            "'hosts': settings.ALLOWED_HOSTS, "
            "'origins': settings.CSRF_TRUSTED_ORIGINS, "
            "'handlers': list(settings.LOGGING['handlers'].keys()), "
            "'analytics_enabled': settings.VERCEL_ANALYTICS_ENABLED"
            "}))"
        )
        proc = subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(dj_settings.BASE_DIR),
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertTrue(payload["has_app"])
        self.assertIn("fst-portfolio-preview.vercel.app", payload["hosts"])
        self.assertIn(".vercel.app", payload["hosts"])
        self.assertIn("https://fst-portfolio.vercel.app", payload["origins"])
        self.assertEqual(payload["handlers"], ["console"])
        self.assertTrue(payload["analytics_enabled"])

    def test_resolve_database_url_supports_vercel_postgres_vars_and_strips_quotes(self):
        from config.settings import resolve_database_url

        env_postgres = {
            "POSTGRES_URL": "postgresql://user:pass@ep-pooler.neon.tech/neondb?sslmode=require",
            "POSTGRES_URL_NON_POOLING": "postgresql://user:pass@ep-direct.neon.tech/neondb?sslmode=require",
        }
        self.assertEqual(
            resolve_database_url(is_migration=False, env_getter=env_postgres.get),
            "postgresql://user:pass@ep-pooler.neon.tech/neondb?sslmode=require",
        )
        self.assertEqual(
            resolve_database_url(is_migration=True, env_getter=env_postgres.get),
            "postgresql://user:pass@ep-direct.neon.tech/neondb?sslmode=require",
        )

        env_pasted = {
            "DATABASE_URL": "psql 'postgresql://user:pass@ep-pooler.neon.tech/neondb?sslmode=require'",
            "DATABASE_URL_UNPOOLED": '"psql \'postgresql://user:pass@ep-direct.neon.tech/neondb?sslmode=require\'"',
        }
        self.assertEqual(
            resolve_database_url(is_migration=False, env_getter=env_pasted.get),
            "postgresql://user:pass@ep-pooler.neon.tech/neondb?sslmode=require",
        )
        self.assertEqual(
            resolve_database_url(is_migration=True, env_getter=env_pasted.get),
            "postgresql://user:pass@ep-direct.neon.tech/neondb?sslmode=require",
        )

        env_unpooled_only = {
            "POSTGRES_URL_NON_POOLING": "postgresql://user:pass@ep-direct.neon.tech/neondb?sslmode=require",
        }
        self.assertEqual(
            resolve_database_url(is_migration=False, env_getter=env_unpooled_only.get),
            "postgresql://user:pass@ep-direct.neon.tech/neondb?sslmode=require",
        )

        env_granular = {
            "PGHOST": "ep-pooler.neon.tech",
            "PGUSER": "neondb_owner",
            "PGPASSWORD": "p@ss/word#1",
            "PGDATABASE": "neondb",
            "PGPORT": "5432",
        }
        self.assertEqual(
            resolve_database_url(is_migration=False, env_getter=env_granular.get),
            "postgresql://neondb_owner:p%40ss%2Fword%231@ep-pooler.neon.tech:5432/neondb?sslmode=require",
        )

    def test_health_check_returns_503_when_database_fails(self):
        from unittest.mock import patch
        from django.db import OperationalError

        with patch("core.views.connection.cursor", side_effect=OperationalError("db down")):
            with self.assertLogs("core.views", level="ERROR") as logs:
                res = self.client.get("/health/")
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.json(), {"status": "error", "database": "unavailable"})
        self.assertIn("engine=", logs.output[0])

    def test_vercel_analytics_script_only_renders_when_enabled(self):
        url = reverse("accounts:login")

        with override_settings(VERCEL_ANALYTICS_ENABLED=False):
            res_disabled = self.client.get(url)
        self.assertEqual(res_disabled.status_code, 200)
        self.assertNotContains(res_disabled, "/_vercel/insights/script.js")
        self.assertNotContains(res_disabled, "window.vaq")

        with override_settings(VERCEL_ANALYTICS_ENABLED=True):
            res_enabled = self.client.get(url)
        self.assertEqual(res_enabled.status_code, 200)
        self.assertContains(res_enabled, '<script defer src="/_vercel/insights/script.js"></script>', html=True)
        self.assertContains(res_enabled, "window.vaq")
