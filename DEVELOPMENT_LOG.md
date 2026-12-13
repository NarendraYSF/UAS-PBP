# DEVELOPMENT_LOG

Build log for the Student Achievement & Portfolio System (FST) — records each
milestone, commands run, files created, and design decisions made along the way.

---

## Milestone 1 — Setup, auth, roles

### Commands run

```
python -m venv venv
venv/Scripts/python -m pip install "django>=5.0,<6.0" pillow openpyxl qrcode[pil] reportlab python-decouple
django-admin startproject config .
django-admin startapp accounts|students|achievements|portfolio|dashboard|core
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py test
```

Installed versions pinned to `requirements.txt` (Django 5.2.19, Python 3.13.5).

### Files created

- `config/settings.py` — env-based config via python-decouple (`SECRET_KEY`,
  `DEBUG`, `ALLOWED_HOSTS`, DB settings switchable SQLite→MySQL), logging
  (console when DEBUG, rotating `logs/app.log` otherwise), custom i18n
  settings, media/static config, upload constants, pagination size.
- `.env.example`, `.env`
- `config/urls.py` — routes every app namespace; media served only in DEBUG;
  custom 404/403 handlers.
- `core/constants.py` — fixed choice constants (actions, statuses, categories,
  levels, prodi, training types, languages). All cross-app code imports these
  instead of string literals.
- `core/models.py` — `ActivityLog`, `Notification`, `Bookmark`.
- `core/i18n.py` — dictionary-based translation (`get_language`,
  `set_language`, `translate`) with fallback-to-Indonesian + missing-key logging.
- `core/translations/{id,en}.py` — 179 keys each, verified identical by test.
- `core/middleware.py` — `LanguageMiddleware` seeds session language.
- `core/context_processors.py` — language + unread notification count.
- `core/templatetags/i18n_tags.py` — `{% trans "key" %}` template tag.
- `core/templatetags/query_tags.py` — `{% url_replace page=n %}` keeps filters
  in pagination links.
- `core/mixins.py` — `AdminRequiredMixin`, `OwnerRequiredMixin`,
  `admin_required` decorator (role + IDOR enforcement).
- `core/utils.py` — `log_activity`, `create_notification` (best-effort
  try/except + `logger.warning`, failure never blocks the main action),
  `diff_summary` for old→new update logs.
- `core/views.py`, `core/urls.py` — language switch (POST), notification list,
  mark read, custom 404/403 handlers.
- `students/models.py` — `StudentProfile` (unique NIM, auto-unique slug).
- `accounts/forms.py` — `RegisterForm` (unique username/email/NIM, NIM format
  8–15 digits, password validators) creating User + StudentProfile atomically.
- `accounts/views.py`, `accounts/urls.py` — register (students only),
  login (records ActivityLog), logout (POST only, records ActivityLog).
- `dashboard/views.py`, `dashboard/urls.py` — login-required landing page
  (expanded in Milestone 5).
- Templates: `templates/base.html` (Academic Ledger CSS variables, Fraunces /
  Source Sans 3, navbar, sidebar slot, flash messages), `_sidebar.html`,
  `_pagination.html`, `core/404.html`, `core/403.html`,
  `core/notification_list.html`, `accounts/login.html`,
  `accounts/register.html`, `dashboard/home.html`.
- `static/core/css/ledger.css` — full design system (ledger tables, stamp
  badges, stat cards, portfolio header, motion rules).
- `core/management/commands/seed_demo.py` — admin + 12 students + ~60
  achievements + organizations/trainings/notifications (usable once
  achievement/organization/training models land in later milestones).
- `accounts/tests.py` — 10 tests (registration rules, role flags, login/logout,
  405 on GET logout, language switch, translation key parity).

### Decisions (simplest option that meets the spec)

- **Role model**: Django's built-in `is_staff`/`is_superuser` distinguishes
  Admin from Mahasiswa; no custom Role table.
- **Organization/Training placement**: models live in the `students` app
  (spec names only six apps; these are part of a student's profile domain).
- **Registration collects profile fields** (full name, NIM, prodi) so no
  half-empty StudentProfile is ever created; admin accounts remain
  createsuperuser/seed-only.
- **ActivityLog object reference** is plain text (`object_type`, `object_id`,
  `object_repr`) instead of GenericForeignKey.
- **Logout is POST-only** (Django 5 default) — navbar renders a form button.
- **Leave-one-out template links**: sidebar links are added milestone by
  milestone so `{% url %}` never raises NoReverseMatch mid-build.
- **i18n**: custom dictionary system; Django `USE_I18N` stays on only for
  Django's own formatting, no .po/.mo files are used.

### Verification

`python manage.py check` → 0 issues. `makemigrations` + `migrate` applied.
`python manage.py test` → 10 tests, OK.

---

## Milestone 2 & 3 — Students CRUD, Achievements CRUD, Uploads, Organizations, Trainings, and Verification

### Commands run

```powershell
venv\Scripts\python.exe manage.py makemigrations students achievements --dry-run -v 3
venv\Scripts\python.exe manage.py migrate
venv\Scripts\python.exe manage.py check
venv\Scripts\python.exe manage.py test
```

### Files created / updated

- **Migrations**: `students/migrations/0002_organization_training.py`, `achievements/migrations/0001_initial.py`
- **Core shared infrastructure**:
  - `core/forms.py` — updated `MultipleFileField.clean` to drop empty uploads cleanly; updated `TranslatedFormMixin` to translate coded select choices (`category`, `level`, `prodi`, `jenis`, `status`) dynamically per request language.
  - `core/validators.py` — localized upload extension & 5 MB size error messages via `core.i18n.translate`.
  - `core/mixins.py` — unified `admin_required` to raise `PermissionDenied` so custom 403 handler renders uniformly.
  - `templates/base.html` — added `--color-ochre` and `--color-surface` root tokens, mobile collapse navigation drawer, role badge, and shared delete modal script.
  - `static/core/css/ledger.css` — replaced hardcoded hex values with CSS custom properties, refined official double-border `.badge-stamp` verification stamps, added `.portfolio-sheet`, `.ledger-tabs`, and `.gallery-thumb`.
  - `templates/core/partials/` — `_status_badge.html`, `_stat_card.html`, `_form_fields.html`, `_delete_modal.html`, `_empty_state.html`, and `static/core/js/delete-modal.js`.
- **Students app**:
  - `students/services.py` — `get_filtered_students`, `get_visible_organizations`, `get_visible_trainings` (with `select_related` and verified count annotations).
  - `students/forms.py` — `StudentProfileForm`, `AdminStudentCreateForm` (atomic User + StudentProfile creation), `OrganizationForm`, `TrainingForm` (admin-aware student selector, `UploadedFile` validation).
  - `students/views.py`, `students/urls.py`, `students/admin.py` — full CRUD for student profiles (admin directory + student `my_profile` / `my_profile_edit`), organizations, and trainings with `OwnerRequiredMixin` / `AdminRequiredMixin` and `ActivityLog` diffs.
  - `students/templates/students/` — list, detail, form, and confirm-delete templates for students, organizations, and trainings.
  - `students/tests.py` — 6 tests covering profile editing, NIM immutability, upload validation, Admin CRUD, and IDOR blocking across profiles, organizations, and trainings.
- **Achievements app**:
  - `achievements/services.py` — `verify_achievement_record` (atomic approve/reject + `ActivityLog` + `Notification` creation) and `export_achievements_to_excel` (styled `openpyxl` workbook).
  - `achievements/views.py`, `achievements/urls.py`, `achievements/admin.py` — list with category tabs and combined search/filters (`q`, `prodi`, `category`, `year`, `status`), detail with document & multi-photo uploads, CRUD (editing verified/rejected resets status to `menunggu`), `VerificationQueueView`, `verify_achievement`, and `export_achievements_excel`.
  - `achievements/templates/achievements/` & `static/achievements/js/verify-modal.js` — list, detail, form, delete confirm, and admin verification queue with note modal.
  - `achievements/tests.py` — 6 tests covering CRUD, re-verification reset, multi-photo upload, invalid/oversize file rejection, IDOR blocking, verification + notification + activity log creation, and Excel export.

### Decisions

- **MRO on `OwnerRequiredMixin` views**: `OwnerRequiredMixin` already inherits `LoginRequiredMixin`, so CBVs inherit `(OwnerRequiredMixin, ...)` directly.
- **Upload cleaning guard**: Form `clean_<file>` methods check `isinstance(file, UploadedFile)` so editing an existing record without re-uploading never fails on stored `FieldFile` objects.
- **Shared modal deletion**: All list and detail pages trigger Bootstrap `#ledgerDeleteModal` via `data-delete-url` / `data-delete-name` while keeping `DeleteView` confirmation templates as progressive fallback.

---

## Milestone 4 — Digital Portfolio, QR Code, PDF, Ranking, and Bookmarks

### Files created / updated

- `portfolio/services.py` — `get_portfolio_data` (strictly `status=terverifikasi` achievements + verified documentation gallery), `generate_qr_png_bytes` (`qrcode`), `generate_portfolio_pdf` (`reportlab` A4 Academic Ledger transcript with photo + QR + achievements + organizations + trainings), `get_ranked_students` (verified count annotation with `prodi` & `year` filters).
- `portfolio/views.py`, `portfolio/urls.py` — public `public_portfolio`, `portfolio_qr` PNG endpoint, `portfolio_pdf` download, authenticated `RankingListView`, `BookmarkListView`, and `toggle_bookmark` (JSON AJAX + POST fallback).
- `portfolio/templates/portfolio/` — `public_portfolio.html` (printable `.portfolio-sheet`, top-right `.portfolio-qr-box`, category tabs, verified-only achievements), `ranking.html`, `bookmark_list.html`.
- `static/portfolio/js/bookmark-toggle.js`, `static/portfolio/js/portfolio-actions.js` — AJAX bookmark toggle with pulse animation, print & copy-link actions.
- `portfolio/tests.py` — 4 tests verifying anonymous portfolio access, verified-only filtering, category tabs, QR PNG, PDF output, ranking order/filters, and bookmark toggling.

---

## Milestone 5 — Dashboard Charts, Activity Logs, and Admin PDF Reports

### Files created / updated

- `dashboard/services.py` — `get_dashboard_metrics` (single-aggregate status counts, category/year/prodi Chart.js datasets, recent pending/activity), `get_report_achievements`, `generate_report_pdf` (landscape A4 ReportLab PDF).
- `dashboard/forms.py` — `ReportFilterForm` with date range validation (`date_to >= date_from`).
- `dashboard/views.py`, `dashboard/urls.py` — role-scoped `dashboard_home` and admin-only `reports_view` (paginated preview + PDF download + `ACTION_EXPORT` log).
- `dashboard/templates/dashboard/home.html`, `reports.html`, `static/dashboard/js/charts.js` — Chart.js doughnut & bar charts rendered safely via `json_script`.
- `core/views.py`, `core/urls.py`, `core/templates/core/activity_log_list.html` — `ActivityLogListView` (admin sees all, student sees own, filterable by action & keyword, paginated).
- `dashboard/tests.py`, `core/tests.py` — tests for role-scoped metrics, admin report permissions/filters/PDF, activity log scoping, notification IDOR protection, and filter-preserving pagination.

---

## Milestone 6 & 7 — Full i18n Audit, Demo Seeder, Documentation, and Final Verification

### Files created / updated

- `core/translations/id.py` & `core/translations/en.py` — expanded to full bilingual parity across all UI labels, select options, validation errors, notifications, Excel headers, and PDF transcripts.
- `accounts/forms.py` & `accounts/views.py` — integrated `TranslatedFormMixin` on `RegisterForm` and open-redirect protection on login `next` redirect.
- `core/management/commands/seed_demo.py` — implemented `--flush-demo`, 8-digit NIMs matching form validation, populated `event_date` / `verified_by` / `verified_at`, generated Pillow placeholder documents, photos, training certificates, bookmarks, and notifications.
- `core/tests.py` — added `test_english_translation_coverage_across_pages_without_missing_keys` asserting HTTP 200 and zero `core.i18n` missing-key warnings across all public, student, and admin views in English.
- `README.md` — setup instructions for Windows, demo credentials, and project layout.

### Verification

- `python manage.py check` → 0 issues.
- `python manage.py test` → all 32 tests passing (auth, students, achievements, portfolio, dashboard, core i18n/pagination).
- `python manage.py seed_demo --flush-demo` → seeded 1 admin, 12 students, 60 achievements, documents, photos, organizations, trainings, bookmarks, and notifications.
- Live server verification via `runserver` probing all features 1–12 and a–m.
