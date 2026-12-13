"""
Django settings for the Student Achievement and Portfolio System (FST).

Secrets and environment-dependent values are read via python-decouple from
a `.env` file (see `.env.example`). Database defaults to SQLite but can be
switched to MySQL by changing DB_ENGINE and the related DB_* values.
"""

import logging.config
import sys
from pathlib import Path

import dj_database_url
from decouple import Csv, config
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

TESTING = (len(sys.argv) > 1 and sys.argv[1] == "test") or ("pytest" in sys.modules)
_COLLECTSTATIC = len(sys.argv) > 1 and sys.argv[1] == "collectstatic"

DEBUG = config("DEBUG", default=False, cast=bool)

_DEV_INSECURE_SECRET_KEY = "django-insecure-change-this-in-production"
SECRET_KEY = config(
    "SECRET_KEY",
    default=_DEV_INSECURE_SECRET_KEY if (DEBUG or TESTING or _COLLECTSTATIC) else "",
)
if not DEBUG and not TESTING and not _COLLECTSTATIC and (
    not SECRET_KEY or SECRET_KEY.startswith("django-insecure-")
):
    raise ImproperlyConfigured(
        "SECRET_KEY must be set to a strong, non-insecure value when DEBUG=False."
    )

ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="127.0.0.1,localhost", cast=Csv())
CSRF_TRUSTED_ORIGINS = config("CSRF_TRUSTED_ORIGINS", default="", cast=Csv())

# Automatically allow PaaS-assigned public hostnames (Render, Railway, Fly.io).
for _env_var, _suffix in (
    ("RENDER_EXTERNAL_HOSTNAME", ""),
    ("RAILWAY_PUBLIC_DOMAIN", ""),
    ("FLY_APP_NAME", ".fly.dev"),
):
    _raw_host = config(_env_var, default="").strip()
    if _raw_host:
        _host = f"{_raw_host}{_suffix}"
        if _host not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(_host)
        _origin = f"https://{_host}"
        if _origin not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(_origin)

if config("RAILWAY_ENVIRONMENT", default="").strip() and "healthcheck.railway.app" not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append("healthcheck.railway.app")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Local apps
    "core",
    "accounts",
    "students",
    "achievements",
    "portfolio",
    "dashboard",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.LanguageMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.i18n_context",
                "core.context_processors.notifications_context",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases
# Uses DATABASE_URL (PostgreSQL on Render/Railway/Fly) when provided;
# otherwise falls back to DB_ENGINE (SQLite by default for local dev).

DATABASE_URL = config("DATABASE_URL", default="").strip()
if DATABASE_URL:
    _is_postgres = DATABASE_URL.startswith(("postgres://", "postgresql://"))
    _has_sslmode = "sslmode=" in DATABASE_URL
    _ssl_require = config(
        "DB_SSL_REQUIRE",
        default=(not DEBUG and _is_postgres and not _has_sslmode),
        cast=bool,
    )
    DATABASES = {
        "default": dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=config("DB_CONN_MAX_AGE", default=600, cast=int),
            conn_health_checks=True,
            ssl_require=_ssl_require,
        )
    }
else:
    DB_ENGINE = config("DB_ENGINE", default="django.db.backends.sqlite3")
    if DB_ENGINE == "django.db.backends.sqlite3":
        DATABASES = {
            "default": {
                "ENGINE": DB_ENGINE,
                "NAME": BASE_DIR / config("DB_NAME", default="db.sqlite3"),
            }
        }
    else:
        DATABASES = {
            "default": {
                "ENGINE": DB_ENGINE,
                "NAME": config("DB_NAME", default=""),
                "USER": config("DB_USER", default=""),
                "PASSWORD": config("DB_PASSWORD", default=""),
                "HOST": config("DB_HOST", default=""),
                "PORT": config("DB_PORT", default=""),
                "CONN_MAX_AGE": config("DB_CONN_MAX_AGE", default=600, cast=int),
                "CONN_HEALTH_CHECKS": True,
            }
        }


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# Internationalization
# Note: this project implements its OWN translation system (core/i18n.py +
# template tags), not Django's gettext, per project requirements. USE_I18N
# is left True only so Django's own date/number formatting still localizes;
# no .po/.mo files are used.

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

# Session key used by the custom language switcher (core app).
LANGUAGE_SESSION_KEY = "app_language"
DEFAULT_APP_LANGUAGE = "id"


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = Path(config("STATIC_ROOT", default=str(BASE_DIR / "staticfiles")))

# Media files (user uploads). In production, configure MEDIA_ROOT to point to
# a persistent disk/volume and set SERVE_MEDIA=True if no separate proxy serves it.
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(config("MEDIA_ROOT", default=str(BASE_DIR / "media")))
SERVE_MEDIA = config("SERVE_MEDIA", default=False, cast=bool)

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": (
            "whitenoise.storage.CompressedManifestStaticFilesStorage"
            if not DEBUG and not TESTING
            else "django.contrib.staticfiles.storage.StaticFilesStorage"
        ),
    },
}

# Upload validation constants (also referenced by forms for consistency).
MAX_UPLOAD_SIZE_MB = 5
ALLOWED_DOCUMENT_EXTENSIONS = ["pdf", "jpg", "jpeg", "png"]
ALLOWED_IMAGE_EXTENSIONS = ["jpg", "jpeg", "png"]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Authentication redirects
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "dashboard:home"
LOGOUT_REDIRECT_URL = "accounts:login"

# Pagination default used across list views.
PAGE_SIZE = 10

# Production security & reverse-proxy TLS configuration
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

SECURE_SSL_REDIRECT = config(
    "SECURE_SSL_REDIRECT", default=(not DEBUG and not TESTING), cast=bool
)
SECURE_REDIRECT_EXEMPT = [r"^health/$"]
SESSION_COOKIE_SECURE = config(
    "SESSION_COOKIE_SECURE", default=(not DEBUG and not TESTING), cast=bool
)
CSRF_COOKIE_SECURE = config(
    "CSRF_COOKIE_SECURE", default=(not DEBUG and not TESTING), cast=bool
)
SESSION_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_HSTS_SECONDS = config(
    "SECURE_HSTS_SECONDS",
    default=31536000 if (not DEBUG and not TESTING) else 0,
    cast=int,
)
SECURE_HSTS_INCLUDE_SUBDOMAINS = config(
    "SECURE_HSTS_INCLUDE_SUBDOMAINS",
    default=(not DEBUG and not TESTING),
    cast=bool,
)
SECURE_HSTS_PRELOAD = config("SECURE_HSTS_PRELOAD", default=False, cast=bool)


# Logging: console (stdout/stderr for PaaS log collectors) + rotating file in
# production. Used throughout the project for observability.
LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(exist_ok=True)
LOG_LEVEL = config("LOG_LEVEL", default="DEBUG" if DEBUG else "INFO")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{asctime}] {levelname} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "level": LOG_LEVEL,
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
        **(
            {
                "file": {
                    "level": "WARNING",
                    "class": "logging.handlers.RotatingFileHandler",
                    "filename": LOGS_DIR / "app.log",
                    "maxBytes": 5 * 1024 * 1024,
                    "backupCount": 3,
                    "delay": True,
                    "formatter": "verbose",
                }
            }
            if not DEBUG
            else {}
        ),
    },
    "root": {
        "handlers": ["console"] if DEBUG else ["console", "file"],
        "level": LOG_LEVEL,
    },
    "loggers": {
        "django": {
            "handlers": ["console"] if DEBUG else ["console", "file"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
    },
}

