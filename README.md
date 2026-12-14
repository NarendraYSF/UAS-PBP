# Student Achievement & Portfolio System (FST)

Web application built with **Django 5** for the **Faculty of Science and Technology (FST)** to record, verify, analyze, and showcase student academic and non-academic achievements as official digital portfolios.

---

## Tech Stack

- **Backend**: Python 3.11+ (tested on 3.13.5), Django 5.2, Gunicorn, WhiteNoise
- **Database**: SQLite (local dev), Neon Lakebase Postgres (`DATABASE_URL` / `DATABASE_URL_UNPOOLED` via `psycopg` + `dj-database-url`), or MySQL via `.env`
- **Media Storage**: Local filesystem (`FileSystemStorage`) or Neon Object Storage (`django-storages` + `boto3` S3-compatible bucket)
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

This project is pre-configured for **Neon.com** (Lakebase Postgres + S3-compatible Neon Object Storage) paired with a Python host (**Vercel** Hobby, **Railway**, **Render**, or **Fly.io**).

> **Note on Neon hosting:** Neon provides the cloud backend primitives (**Lakebase Postgres** and **Neon Object Storage**, plus Node.js Functions) and does not natively run a Python/Django WSGI web server. To host the Django web app for **free with no credit card required**, deploy to **Vercel** (Hobby plan, zero-config Django preset in Singapore `sin1`) or **Railway** (no-card trial/Free plan).

### Deployment Files Included

- `vercel.json` & `.vercelignore` — Vercel zero-config Django deployment (`sin1` Singapore region, excludes local dev files)
- `railway.toml` — Railway Railpack deploy config (`migrate`, `collectstatic`, `gunicorn`, `/health/`)
- `Procfile` — `release` migration command + `web` Gunicorn process
- `build.sh` — Render build script (`pip install`, `collectstatic`, `migrate`)
- `render.yaml` — Render Blueprint (`free` web service wired for external Neon Postgres & Neon Object Storage)
- `.python-version` — Pins Python `3.13`
- `.gitignore` — Excludes `venv/`, `.env`, `.env.*`, `.neon`, `.vercel/`, `db.sqlite3`, `media/`, `logs/`, and `staticfiles/`

### 1. Prepare Git Repository (Windows)

If this folder is not yet a Git repository, initialize it and ensure `build.sh` keeps its Linux executable permission bit before pushing:

```powershell
git init
git add .
git update-index --chmod=+x build.sh
git commit -m "Prepare project for PaaS deployment"
```

### 2. Provision Database & Media Storage on Neon.com (No Credit Card)

Create a Neon project in a region supporting both Lakebase Postgres and Object Storage (e.g., `aws-ap-southeast-1` Singapore), link the repo, create a private bucket, and pull credentials into `.env`:

```powershell
neon projects create --name fst-portfolio --region-id aws-ap-southeast-1 --no-secrets
neon link --no-config
neon buckets create fst-portfolio-media --access-level private
neon env pull
```

Add `AWS_STORAGE_BUCKET_NAME=fst-portfolio-media` to `.env`, then run migrations (`manage.py migrate` automatically uses `DATABASE_URL_UNPOOLED` when set) and seed demo data if desired:

```powershell
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py seed_demo
```

### 3. Deploy the Django Web Server on Vercel (Recommended — No Credit Card Required)

Vercel's **Hobby plan** is free with no credit card required, supports Django natively (`vercel.json` is included and pinned to `sin1` Singapore next to Neon `aws-ap-southeast-1`), and automatically runs `collectstatic` and configures `ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS` from `VERCEL_*` system variables.

1. Push the repository to GitHub (`git push origin main`).
2. Sign up / log in at [vercel.com](https://vercel.com) with GitHub (**Hobby** plan, no credit card needed).
3. Click **Add New... -> Project** and import your GitHub repository (`vercel.json` sets framework `django` and region `sin1`).
4. Before clicking **Deploy**, expand **Environment Variables** and add the values from your `.env` (plus a generated `SECRET_KEY`):
   - `SECRET_KEY` — 50+ char random string (see command in Section 6)
   - `DEBUG` — `False`
   - `DATABASE_URL` — Neon **pooled** connection string (`-pooler` hostname; `POSTGRES_URL` from Vercel's Neon integration is also supported)
   - `DATABASE_URL_UNPOOLED` — Neon **direct** connection string (no `-pooler`; `POSTGRES_URL_NON_POOLING` is also supported)
   - `AWS_STORAGE_BUCKET_NAME` — `fst-portfolio-media`
   - `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION` — from `.env` / `neon env pull`
   - `SERVE_MEDIA` — `False`
5. Click **Deploy**. After deploy completes, open `/health/` on your `*.vercel.app` URL to verify Neon Postgres connectivity (`{"status": "ok", "database": "ok"}`; if it returns `503 {"status": "error", "database": "unavailable"}`, check that `DATABASE_URL`/`POSTGRES_URL` is set for the active Vercel environment and redeploy).

*(Note: Vercel executes serverless functions instead of running `migrate` during builds, so whenever you add new Django migrations in the future, run `.\venv\Scripts\python.exe manage.py migrate` locally against `DATABASE_URL_UNPOOLED` before or after pushing.)*

### 4. Deploy on Railway (Alternative — No Credit Card Trial / Free Plan)

1. Push the repository to GitHub and create a new Railway project from the repo (`railway.toml` is detected automatically).
2. Set the Neon Postgres (`DATABASE_URL`, `DATABASE_URL_UNPOOLED`) and Neon Object Storage (`AWS_STORAGE_BUCKET_NAME`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`) variables in Railway Variables.
3. Set required Django variables in Railway Variables:
   - `DEBUG=False`
   - `SECRET_KEY=<long-random-50+-char-string>`
   - `SERVE_MEDIA=False` (when using Neon Object Storage)
   - `ALLOWED_HOSTS=<your-custom-domain-if-any>` (`RAILWAY_PUBLIC_DOMAIN` and `healthcheck.railway.app` are added automatically)

### 5. Deploy on Render (Alternative — Requires Account Verification in Some Regions)

1. Push the repository to GitHub or GitLab.
2. In Render, choose **New + -> Blueprint** and select the repository (`render.yaml` is detected automatically).
3. Enter the prompted Neon environment variables (`DATABASE_URL`, `DATABASE_URL_UNPOOLED`, `AWS_STORAGE_BUCKET_NAME`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`).
4. `SECRET_KEY` and `RENDER_EXTERNAL_HOSTNAME` (`ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS`) are wired automatically.

### 6. Production Environment Variables Reference

Generate a production `SECRET_KEY`:

```powershell
.\venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

| Variable | Production Value | Notes |
| --- | --- | --- |
| `SECRET_KEY` | 50+ char random string | Required when `DEBUG=False` (app refuses insecure default) |
| `DEBUG` | `False` | Defaults to `False` if omitted |
| `DATABASE_URL` | `postgresql://...-pooler...` | Neon pooled connection string; `DB_SSL_REQUIRE` defaults to `True` unless `sslmode=` is in URL |
| `DATABASE_URL_UNPOOLED` | `postgresql://...` | Neon direct connection string; used automatically for `migrate` commands |
| `AWS_STORAGE_BUCKET_NAME` | `fst-portfolio-media` | Enables S3-compatible Neon Object Storage for uploaded media |
| `AWS_ACCESS_KEY_ID` | `nak_live_...` | Neon storage credential key ID (`neon env pull`) |
| `AWS_SECRET_ACCESS_KEY` | `nsk_live_...` | Neon storage credential secret (`neon env pull`) |
| `AWS_ENDPOINT_URL_S3` | `https://<branch-id>.storage...neon.tech` | Neon branch S3 endpoint URL |
| `AWS_REGION` | `ap-southeast-1` | Neon project region |
| `ALLOWED_HOSTS` | `yourdomain.com` | Comma-separated; Render/Railway/Fly/Vercel public hostnames are appended automatically |
| `CSRF_TRUSTED_ORIGINS` | `https://yourdomain.com` | Comma-separated; Render/Railway/Fly/Vercel `https://` origins are appended automatically |
| `MEDIA_ROOT` | `/var/data/media` | Only needed when using local/disk storage instead of Neon Object Storage |
| `SERVE_MEDIA` | `False` | Keep `False` when using Neon Object Storage; set `True` only for local/disk media serving |
| `SECURE_HSTS_PRELOAD` | `False` | Optional; set `True` only if submitting domain to HSTS preload list |

### 7. Post-Deploy Admin Setup

Run once in the PaaS web shell after the first deploy to create an administrator account:

```bash
python manage.py createsuperuser
```

Only run `python manage.py seed_demo` in staging/demo environments, as it creates demo accounts with documented sample passwords.
