"""Seed demo data: 1 admin, 12 students across FST prodi, ~60 achievements
with documents and documentation photos, organizations, trainings, bookmarks,
and notifications.

Usage: python manage.py seed_demo [--flush-demo]
Idempotent: safe to run multiple times (skips existing usernames/NIMs).
"""

import datetime
import io
import logging
import random

from PIL import Image, ImageDraw
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import close_old_connections, connection
from django.utils import timezone

from core.constants import (
    ACHIEVEMENT_CATEGORY_CHOICES,
    ACHIEVEMENT_LEVEL_CHOICES,
    ACHIEVEMENT_STATUS_CHOICES,
    ACTION_CREATE,
    ACTION_VERIFY,
    NOTIF_GENERAL,
    NOTIF_REJECTED,
    NOTIF_VERIFIED,
    PRODI_CHOICES,
    STATUS_REJECTED,
    STATUS_VERIFIED,
    TRAINING_PELATIHAN,
    TRAINING_SEMINAR,
)
from core.models import Bookmark, Notification
from core.utils import create_notification, log_activity
from students.models import Organization, StudentProfile, Training

logger = logging.getLogger(__name__)

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "Admin12345!"

FIRST_NAMES = [
    "Adi", "Bunga", "Citra", "Dimas", "Eka", "Farah", "Gilang", "Hana",
    "Indra", "Jasmine", "Kevin", "Laila", "Maya", "Nanda", "Oscar", "Putri",
]
LAST_NAMES = [
    "Santoso", "Wijaya", "Pratama", "Utami", "Saputra", "Lestari", "Nugroho",
    "Ramadhani", "Kusuma", "Hartono", "Anggraini", "Setiawan",
]

ACHIEVEMENT_NAME_TEMPLATES = [
    ("Juara {rank} Lomba {topic} {level}", "kompetisi"),
    ("Peneliti Terbaik {topic}", "penelitian"),
    ("Peserta Unggulan {topic}", "pelatihan"),
    ("Ketua Panitia {topic}", "organisasi"),
    ("Relawan {topic}", "pengabdian"),
    ("Medalis Olimpiade {topic}", "akademik"),
]

TOPICS = [
    "Matematika Terapan", "Programmer Cerdas", "Robotika", "Statistika",
    "Inovasi Digital", "Olimpiade Fisika", "Kimia Terapan", "Biologi Molekuler",
    "Agribisnis Modern", "Data Mining", "Kewirausahaan", "Karya Tulis Ilmiah",
]

ORGANIZATIONS = [
    ("BEM Fakultas Sains dan Teknologi", "Ketua Departemen", "2023-01-01", "2023-12-31"),
    ("Himpunan Mahasiswa Jurusan", "Sekretaris", "2022-01-01", "2022-12-31"),
    ("Unit Kegiatan Mahasiswa Robotik", "Koordinator Riset", "2023-02-01", "2024-01-31"),
    ("Kelompok Studi Ilmiah FST", "Ketua", "2021-08-01", "2022-07-31"),
]

TRAININGS = [
    ("Workshop Python untuk Data Science", TRAINING_PELATIHAN, "2023-05-10"),
    ("Seminar Kecerdasan Buatan Terapan", TRAINING_SEMINAR, "2023-09-15"),
    ("Pelatihan Public Speaking & Leadership", TRAINING_PELATIHAN, "2022-03-20"),
    ("Seminar Literasi Digital & Riset", TRAINING_SEMINAR, "2024-01-25"),
]


def make_placeholder_image(width=360, height=260, color=(47, 111, 78), border_color=(27, 46, 35)):
    """Generate a small Academic-Ledger-framed PNG in memory."""
    img = Image.new("RGB", (width, height), color)
    draw = ImageDraw.Draw(img)
    draw.rectangle([8, 8, width - 9, height - 9], outline=border_color, width=3)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return ContentFile(buf.getvalue())


def _ensure_db_connection():
    """Discard stale or closed DB connections inside long-running CLI loops."""
    close_old_connections()
    if connection.connection is not None and not connection.is_usable():
        connection.close()


class Command(BaseCommand):
    help = "Seed demo data: admin account, students, achievements, documents, photos, organizations, trainings, notifications."

    def add_arguments(self, parser):
        parser.add_argument(
            "--flush-demo",
            action="store_true",
            help="Delete demo-generated student accounts (mahasiswa01..mahasiswa12) before seeding.",
        )

    def handle(self, *args, **options):
        from achievements.models import Achievement, AchievementDocument, AchievementPhoto

        rng = random.Random(42)

        if options.get("flush_demo"):
            demo_usernames = [f"mahasiswa{i + 1:02d}" for i in range(12)]
            # Clean up stored media files before cascading DB deletions.
            for profile in StudentProfile.objects.filter(user__username__in=demo_usernames):
                if profile.photo:
                    profile.photo.delete(save=False)
            for doc in AchievementDocument.objects.filter(achievement__student__user__username__in=demo_usernames):
                if doc.file:
                    doc.file.delete(save=False)
            for photo in AchievementPhoto.objects.filter(achievement__student__user__username__in=demo_usernames):
                if photo.image:
                    photo.image.delete(save=False)
            for tr in Training.objects.filter(student__user__username__in=demo_usernames):
                if tr.certificate_file:
                    tr.certificate_file.delete(save=False)
            _ensure_db_connection()
            deleted_count, _ = User.objects.filter(username__in=demo_usernames).delete()
            self.stdout.write(f"Flushed {deleted_count} demo record(s).")

        # --- Admin ---
        admin, created = User.objects.get_or_create(
            username=ADMIN_USERNAME,
            defaults={"is_staff": True, "is_superuser": True, "email": "admin@fst.ac.id"},
        )
        if created:
            admin.set_password(ADMIN_PASSWORD)
            admin.save()
            self.stdout.write(self.style.SUCCESS(f"Created admin: {ADMIN_USERNAME} / {ADMIN_PASSWORD}"))
        else:
            self.stdout.write(f"Admin '{ADMIN_USERNAME}' already exists; skipped.")

        # --- Students (12 across all 8 FST study programs) ---
        prodi_codes = [code for code, _ in PRODI_CHOICES]
        created_students = []
        nim_base = 21100001
        for i in range(12):
            _ensure_db_connection()
            username = f"mahasiswa{i + 1:02d}"
            if User.objects.filter(username=username).exists():
                continue
            full_name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            nim = str(nim_base + i)
            prodi = prodi_codes[i % len(prodi_codes)]
            user = User.objects.create_user(
                username=username,
                email=f"{username}@student.fst.ac.id",
                password="Mahasiswa123!",
                first_name=full_name,
            )
            profile = StudentProfile.objects.create(
                user=user,
                full_name=full_name,
                nim=nim,
                prodi=prodi,
                email=f"{username}@student.fst.ac.id",
                phone=f"08{rng.randint(1000000000, 9999999999)}",
                bio=f"Mahasiswa {full_name}, aktif pada penelitian, organisasi, dan kompetisi akademik.",
            )
            photo_file = make_placeholder_image(300, 300, color=(27 + (i * 15) % 90, 65, 50))
            profile.photo.save(f"demo_photo_{nim}.png", photo_file, save=True)
            created_students.append(profile)
            log_activity(user, ACTION_CREATE, profile, summary="Seeded demo student profile.")

        if not created_students:
            self.stdout.write("No new students to seed (all demo accounts exist).")

        all_profiles = list(StudentProfile.objects.select_related("user").all())

        # --- Achievements (~60 total across students) ---
        status_codes = [s for s, _ in ACHIEVEMENT_STATUS_CHOICES]
        level_codes = [l for l, _ in ACHIEVEMENT_LEVEL_CHOICES]
        category_codes = [c for c, _ in ACHIEVEMENT_CATEGORY_CHOICES]
        target = 60
        existing = Achievement.objects.count()
        to_create = max(target - existing, 0)
        now = timezone.now()

        for i in range(to_create):
            _ensure_db_connection()
            profile = rng.choice(all_profiles)
            template, default_cat = rng.choice(ACHIEVEMENT_NAME_TEMPLATES)
            level = rng.choice(level_codes)
            category = default_cat if i % 2 == 0 else rng.choice(category_codes)
            name = template.format(rank=rng.randint(1, 3), topic=rng.choice(TOPICS), level=level.title())
            year = rng.randint(2021, 2025)
            event_date = datetime.date(year, rng.randint(1, 12), rng.randint(1, 28))
            status = rng.choice(status_codes)
            admin_note = ""
            verified_by = None
            verified_at = None
            if status == STATUS_VERIFIED:
                admin_note = "Dokumen sertifikat sesuai dan terverifikasi."
                verified_by = admin
                verified_at = now
            elif status == STATUS_REJECTED:
                admin_note = "Mohon unggah ulang dokumen bukti dengan resolusi lebih jelas."
                verified_by = admin
                verified_at = now

            ach = Achievement.objects.create(
                student=profile,
                name=name,
                category=category,
                level=level,
                organizer=f"Penyelenggara FST Mitra {rng.randint(1, 15)}",
                event_date=event_date,
                year=year,
                rank=f"Juara {rng.randint(1, 3)}" if category in ("kompetisi", "akademik") else "",
                description=f"Dokumentasi kegiatan {name} tingkat {level}.",
                status=status,
                admin_note=admin_note,
                verified_by=verified_by,
                verified_at=verified_at,
            )
            log_activity(profile.user, ACTION_CREATE, ach, summary=f"Created achievement '{ach.name}'.")

            if i % 3 == 0:
                doc_img = make_placeholder_image(420, 300, color=(246, 241, 230), border_color=(47, 111, 78))
                doc_obj = AchievementDocument(achievement=ach, caption=f"Sertifikat {ach.name}")
                _ensure_db_connection()
                doc_obj.file.save(f"demo_doc_{ach.pk}.png", doc_img, save=True)
            if i % 4 == 0:
                photo_img = make_placeholder_image(480, 320, color=(47, 111, 78), border_color=(216, 207, 184))
                photo_obj = AchievementPhoto(achievement=ach, caption=f"Dokumentasi {ach.name}")
                _ensure_db_connection()
                photo_obj.image.save(f"demo_ach_photo_{ach.pk}.png", photo_img, save=True)
            _ensure_db_connection()

            if status == STATUS_VERIFIED and i % 5 == 0:
                log_activity(admin, ACTION_VERIFY, ach, summary=f"Approved achievement '{ach.name}'.")
                create_notification(
                    profile.user,
                    f"Prestasi '{ach.name}' telah diverifikasi oleh admin.",
                    NOTIF_VERIFIED,
                    link=f"/achievements/{ach.pk}/",
                )
            elif status == STATUS_REJECTED and i % 6 == 0:
                create_notification(
                    profile.user,
                    f"Prestasi '{ach.name}' ditolak. Catatan: {admin_note}",
                    NOTIF_REJECTED,
                    link=f"/achievements/{ach.pk}/",
                )

        # --- Organizations + Trainings + Notifications for newly created demo students ---
        for profile in created_students:
            _ensure_db_connection()
            for org_name, position, start, end in rng.sample(ORGANIZATIONS, k=2):
                Organization.objects.create(
                    student=profile,
                    name=org_name,
                    position=position,
                    period_start=start,
                    period_end=end,
                    description=f"Pengalaman organisasi di {org_name}.",
                )
            for idx_t, (t_name, t_type, t_date) in enumerate(rng.sample(TRAININGS, k=2)):
                tr = Training.objects.create(
                    student=profile,
                    name=t_name,
                    jenis=t_type,
                    organizer="Fakultas Sains dan Teknologi",
                    date=t_date,
                )
                if idx_t == 0:
                    cert_img = make_placeholder_image(400, 280, color=(246, 241, 230), border_color=(27, 46, 35))
                    tr.certificate_file.save(f"demo_tr_cert_{tr.pk}.png", cert_img, save=True)

            Notification.objects.create(
                user=profile.user,
                message=f"Selamat datang di sistem portofolio FST, {profile.full_name}!",
                type=NOTIF_GENERAL,
            )

        # --- Sample bookmarks for admin ---
        for profile in all_profiles[:3]:
            Bookmark.objects.get_or_create(user=admin, student=profile)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed done: {len(created_students)} new students, "
                f"{Achievement.objects.count()} total achievements, "
                f"{Organization.objects.count()} organizations, {Training.objects.count()} trainings."
            )
        )
