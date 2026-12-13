# Student Achievement & Portfolio System (FST)

Web application built with **Django 5** for the **Faculty of Science and Technology (FST)** to record, verify, analyze, and showcase student academic and non-academic achievements as official digital portfolios.

---

## Tech Stack

- **Backend**: Python 3.11+ (tested on 3.13.5), Django 5.2, Gunicorn, WhiteNoise
- **Database**: SQLite (local dev), PostgreSQL via `DATABASE_URL` (`psycopg` + `dj-database-url`), or MySQL via `.env`
- **Frontend**: Django Templates, Bootstrap 5.3 + Bootstrap Icons (CDN), Chart.js 4 (CDN), Vanilla JS
- **Libraries**: `Pillow`, `openpyxl` (Excel export), `qrcode[pil]` (QR codes), `reportlab` (PDF generation), `python-decouple`

---

## Windows Setup Instructions

1. **Create and activate virtual environment**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

2. **Install dependencies**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Configure environment variables**
   Copy `.env.example` to `.env` (already present for local development):
   ```powershell
   Copy-Item .env.example .env
   ```

4. **Run database migrations**
   ```powershell
   python manage.py migrate
   ```

5. **Seed demo data**
   Creates 1 admin, 12 students across all 8 FST study programs, 60 achievements with documents & documentation photos, organizations, trainings/seminars, bookmarks, and notifications:
   ```powershell
   python manage.py seed_demo
   ```
   To reset and re-seed demo student accounts:
   ```powershell
   python manage.py seed_demo --flush-demo
   ```

6. **Run the development server**
   ```powershell
   python manage.py runserver
   ```
   Open `http://127.0.0.1:8000/` in your browser.

---

## Demo Credentials

| Role | Username | Password | Notes |
| --- | --- | --- | --- |
| **Admin** | `admin` | `Admin12345!` | Global dashboard, verification queue, student CRUD, PDF reports |
| **Mahasiswa** | `mahasiswa01` .. `mahasiswa12` | `Mahasiswa123!` | Personal profile, achievements, organizations, trainings, public portfolio |

---

## Running Automated Tests

```powershell
python manage.py check
python manage.py test
```

---

## Project Structure

- `config/` — Project settings, root URL routing, WSGI/ASGI entrypoints
- `core/` — Constants, `ActivityLog`, `Notification`, `Bookmark`, custom ID/EN translation dictionary (`core/translations/`), permissions mixins (`core/mixins.py`), upload validators, `/health/` readiness endpoint, shared partials (`templates/core/partials/`)
- `accounts/` — Student-only registration, login, POST-only logout
- `students/` — `StudentProfile`, `Organization`, `Training` models, services, forms, CRUD views, templates
- `achievements/` — `Achievement`, `AchievementDocument`, `AchievementPhoto` models, combined search/filters, admin verification workflow, formatted `.xlsx` export
- `portfolio/` — Public slug portfolio (verified achievements only, category tabs), QR code PNG, ReportLab PDF export, student ranking, bookmark toggle & list
- `dashboard/` — Role-scoped statistics & Chart.js dashboard, Admin PDF report builder

---

## Production Deployment (PaaS)

This project is pre-configured for PaaS deployment (**Render**, **Railway**, **Fly.io**, or Heroku-compatible hosts) using **Gunicorn**, **WhiteNoise** (`CompressedManifestStaticFilesStorage`), **PostgreSQL** (`DATABASE_URL`), and a `/health/` readiness endpoint.

### Deployment Files Included

- `Procfile` — `release` migration command + `web` Gunicorn process
- `build.sh` — Render build script (`pip install`, `collectstatic`, `migrate`)
- `render.yaml` — Render Blueprint (web service, managed PostgreSQL, persistent disk at `/var/data/media`)
- `railway.toml` — Railway Railpack deploy config (`migrate`, `collectstatic`, `gunicorn`, `/health/`)
- `.python-version` — Pins Python `3.13.5`
- `.gitignore` — Excludes `venv/`, `.env`, `db.sqlite3`, `media/`, `logs/`, and `staticfiles/`

### 1. Prepare Git Repository (Windows)

If this folder is not yet a Git repository, initialize it and ensure `build.sh` keeps its Linux executable permission bit before pushing:

```powershell
git init
git add .
git update-index --chmod=+x build.sh
git commit -m "Prepare project for PaaS deployment"
```

### 2. Deploy on Render

1. Push the repository to GitHub or GitLab.
2. In Render, choose **New + -> Blueprint** and select the repository (`render.yaml` is detected automatically).
3. Note on `render.yaml` plans:
   - The `disk:` mount (`/var/data/media` with `MEDIA_ROOT=/var/data/media` and `SERVE_MEDIA=True`) preserves uploaded photos/certificates across redeploys and requires a `starter` or higher web service plan.
   - If you only want to test on Render's **free** web plan without persistent storage, remove the `disk:` block from `render.yaml` and set `SERVE_MEDIA=False` (or attach S3-compatible storage).
   - Render's `free` PostgreSQL plan expires after 30 days; upgrade to `starter`+ for long-term use.
4. `SECRET_KEY`, `DATABASE_URL`, and `RENDER_EXTERNAL_HOSTNAME` (`ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS`) are wired automatically.

### 3. Deploy on Railway

1. Push the repository to GitHub and create a new Railway project from the repo (`railway.toml` is detected automatically).
2. Add a **PostgreSQL** service to the project and link `DATABASE_URL` to the web service.
3. For persistent uploads, attach a Railway **Volume** (e.g. mounted at `/var/data/media`) and set:
   - `MEDIA_ROOT=/var/data/media`
   - `SERVE_MEDIA=True`
   - Keep replicas at `1` when using a local persistent volume.
4. Set required environment variables in Railway Variables:
   - `DEBUG=False`
   - `SECRET_KEY=<long-random-50+-char-string>`
   - `ALLOWED_HOSTS=<your-custom-domain-if-any>` (`RAILWAY_PUBLIC_DOMAIN` and `healthcheck.railway.app` are added automatically)

### 4. Production Environment Variables Reference

Generate a production `SECRET_KEY`:

```powershell
.\venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

| Variable | Production Value | Notes |
| --- | --- | --- |
| `SECRET_KEY` | 50+ char random string | Required when `DEBUG=False` (app refuses insecure default) |
| `DEBUG` | `False` | Defaults to `False` if omitted |
| `DATABASE_URL` | `postgres://...` | Provided by Render/Railway Postgres; `DB_SSL_REQUIRE` defaults to `True` unless `sslmode=` is in URL |
| `ALLOWED_HOSTS` | `yourdomain.com` | Comma-separated; Render/Railway/Fly public hostnames are appended automatically |
| `CSRF_TRUSTED_ORIGINS` | `https://yourdomain.com` | Comma-separated; Render/Railway/Fly `https://` origins are appended automatically |
| `MEDIA_ROOT` | `/var/data/media` | Mount path of your persistent disk/volume |
| `SERVE_MEDIA` | `True` | Serves `MEDIA_URL` via Django when no Nginx/object storage proxy sits in front |
| `SECURE_HSTS_PRELOAD` | `False` | Optional; set `True` only if submitting domain to HSTS preload list |

### 5. Post-Deploy Admin Setup

Run once in the PaaS web shell after the first deploy to create an administrator account:

```bash
python manage.py createsuperuser
```

Only run `python manage.py seed_demo` in staging/demo environments, as it creates demo accounts with documented sample passwords.
