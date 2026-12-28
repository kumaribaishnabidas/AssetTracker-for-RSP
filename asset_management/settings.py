"""Settings for AssetTrack (RSP).

Configuration is read from environment variables so the same codebase can run on a
laptop, an office LAN server, or a hosted deployment without editing source files.
Copy `.env.example` to `.env` and fill in the values for your environment.
"""

import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv
except ImportError:  # optional; environment variables can be provided by the host instead
    load_dotenv = None
else:
    load_dotenv(BASE_DIR / ".env", override=False)


def env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


# ── Core ────────────────────────────────────────────────────────────────────
DEBUG = env_bool("DJANGO_DEBUG", True)

# A development fallback keeps `python manage.py runserver` working out of the box.
# Production (DEBUG=False) requires an explicit DJANGO_SECRET_KEY.
_env_secret_key = os.getenv("DJANGO_SECRET_KEY", "").strip()
if not _env_secret_key:
    if not DEBUG and not env_bool("DJANGO_ALLOW_INSECURE_SECRET", False):
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is False."
        )
    _env_secret_key = "django-insecure-dev-only-change-me-in-production"
SECRET_KEY = _env_secret_key

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

# Render (and similar PaaS hosts) expose the public hostname via env var.
RENDER_EXTERNAL_HOSTNAME = os.getenv("RENDER_EXTERNAL_HOSTNAME")
if RENDER_EXTERNAL_HOSTNAME:
    if RENDER_EXTERNAL_HOSTNAME not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)
    render_origin = f"https://{RENDER_EXTERNAL_HOSTNAME}"
    if render_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(render_origin)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "drf_spectacular",
    "corsheaders",
    "assets",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
if not DEBUG:
    # Serve collected static files (Django admin, DRF docs, built SPA) without a separate server.
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")

ROOT_URLCONF = "asset_management.urls"
WSGI_APPLICATION = "asset_management.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "assets.context_processors.notifications",
            ],
        },
    },
]

# SQLite by default (works out of the box). Set DB_ENGINE=postgresql or DATABASE_URL in production.
_database_url = os.getenv("DATABASE_URL", "").strip()
if _database_url:
    _db = urlparse(_database_url)
    _db_query = parse_qs(_db.query)
    _db_options = {}
    if "sslmode" in _db_query and _db_query["sslmode"]:
        _db_options["sslmode"] = _db_query["sslmode"][0]
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(_db.path.lstrip("/")),
            "USER": unquote(_db.username or ""),
            "PASSWORD": unquote(_db.password or ""),
            "HOST": _db.hostname or "localhost",
            "PORT": str(_db.port or 5432),
            "CONN_MAX_AGE": int(os.getenv("DB_CONN_MAX_AGE", "60")),
            "CONN_HEALTH_CHECKS": True,
            **({"OPTIONS": _db_options} if _db_options else {}),
        }
    }
elif os.getenv("DB_ENGINE", "sqlite").strip().lower() in {"postgres", "postgresql"}:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("DB_NAME", "assettrack"),
            "USER": os.getenv("DB_USER", "postgres"),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "localhost"),
            "PORT": os.getenv("DB_PORT", "5432"),
            "CONN_MAX_AGE": int(os.getenv("DB_CONN_MAX_AGE", "60")),
            "CONN_HEALTH_CHECKS": True,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.getenv("DJANGO_DB_NAME") or str(BASE_DIR / "db.sqlite3"),
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTHENTICATION_BACKENDS = [
    "assets.backends.EmployeeAuthBackend",
    "django.contrib.auth.backends.ModelBackend",
]

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
STATICFILES_DIRS = [FRONTEND_DIST] if FRONTEND_DIST.exists() else []
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}

# ── Security hardening ──────────────────────────────────────────────────────
# Honour TLS termination headers set by Render / reverse proxies.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = env_bool("DJANGO_USE_X_FORWARDED_HOST", not DEBUG)

SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", False)
# Keep internal health-check endpoint reachable even when SSL redirect is enabled.
SECURE_REDIRECT_EXEMPT = [r"^healthz/?$"]
SESSION_COOKIE_SECURE = env_bool("DJANGO_SESSION_COOKIE_SECURE", False)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = env_bool("DJANGO_CSRF_COOKIE_SECURE", False)
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_SECURE_HSTS_SECONDS", "0" if DEBUG else "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# ── AssetTrack behaviour ────────────────────────────────────────────────────
# Public base URL encoded into printed QR codes. Set this to the hostname or LAN
# address your team actually uses so scanned labels resolve on any device.
SITE_BASE_URL = os.getenv("ASSETTRACK_SITE_BASE_URL", "http://localhost:8000").rstrip("/")

# WebAuthn security origin and relying-party identifier. Configure these explicitly when
# the public application URL differs from SITE_BASE_URL (for example behind a proxy).
_webauthn_default_origin = (
    f"https://{RENDER_EXTERNAL_HOSTNAME}"
    if RENDER_EXTERNAL_HOSTNAME
    else SITE_BASE_URL
)
WEBAUTHN_ORIGIN = os.getenv("WEBAUTHN_ORIGIN", _webauthn_default_origin).rstrip("/")
_webauthn_origin_parts = urlparse(WEBAUTHN_ORIGIN)
if (
    _webauthn_origin_parts.scheme not in {"http", "https"}
    or not _webauthn_origin_parts.hostname
    or _webauthn_origin_parts.path not in {"", "/"}
    or _webauthn_origin_parts.query
    or _webauthn_origin_parts.fragment
):
    raise ImproperlyConfigured("WEBAUTHN_ORIGIN must be an HTTP(S) origin without a path.")
if not DEBUG and _webauthn_origin_parts.scheme != "https":
    raise ImproperlyConfigured("WEBAUTHN_ORIGIN must use HTTPS when DJANGO_DEBUG is False.")
WEBAUTHN_RP_ID = os.getenv("WEBAUTHN_RP_ID", _webauthn_origin_parts.hostname).strip().lower()
if not WEBAUTHN_RP_ID or "/" in WEBAUTHN_RP_ID or ":" in WEBAUTHN_RP_ID:
    raise ImproperlyConfigured("WEBAUTHN_RP_ID must be a hostname.")


# Email delivery. Console backend prints messages to the terminal for local setup;
# configure SMTP when you want reset links and login codes delivered to real inboxes.
EMAIL_BACKEND = os.getenv("DJANGO_EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.getenv("DJANGO_EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("DJANGO_EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("DJANGO_EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("DJANGO_EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("DJANGO_EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = os.getenv("DJANGO_DEFAULT_FROM_EMAIL", "AssetTrack <no-reply@assettrack.local>")

# Show the generated 6-digit code on screen only while using the console backend.
DEMO_OTP_DISPLAY = EMAIL_BACKEND.endswith("console.EmailBackend") and not env_bool("ASSETTRACK_HIDE_DEMO_OTP", False)

# Face-descriptor sign-in is a convenience feature and is disabled by default in production.
ALLOW_FACE_LOGIN = env_bool("ASSETTRACK_ALLOW_FACE_LOGIN", DEBUG)

# Optional email-based second factor at login.
ENABLE_2FA_OTP = env_bool("ASSETTRACK_ENABLE_2FA_OTP", True)
OTP_SESSION_SECONDS = 300

# "Remember me" session lifetime.
REMEMBER_ME_SESSION_SECONDS = int(os.getenv("ASSETTRACK_REMEMBER_DAYS", "100")) * 24 * 60 * 60
SESSION_COOKIE_AGE = REMEMBER_ME_SESSION_SECONDS

# Bulk CSV/XLSX upload ceiling and demonstration-data seeding.
BULK_UPLOAD_MAX_ROWS = int(os.getenv("ASSETTRACK_BULK_UPLOAD_MAX_ROWS", "5000"))
DAILY_SEED_COUNT = int(os.getenv("ASSETTRACK_DAILY_SEED_COUNT", "100"))

# Realtime SSE stream tuning (keep short on WSGI hosts with limited threads, e.g. Render free tier).
SSE_MAX_EVENTS = int(os.getenv("ASSETTRACK_SSE_MAX_EVENTS", "6"))
SSE_POLL_INTERVAL = float(os.getenv("ASSETTRACK_SSE_INTERVAL", "5"))

# ── REST Framework ──────────────────────────────────────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": os.getenv("DRF_THROTTLE_ANON", "60/min"),
        "user": os.getenv("DRF_THROTTLE_USER", "600/min"),
        "login": os.getenv("DRF_THROTTLE_LOGIN", "10/min"),
    },
}

SPECTACULAR_SETTINGS = {
    "TITLE": "AssetTrack RSP API",
    "DESCRIPTION": "Asset lifecycle, transfers, consumables, notifications and realtime events.",
    "VERSION": "1.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# ── CORS ────────────────────────────────────────────────────────────────────
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
)
CORS_ALLOW_CREDENTIALS = True

# ── Celery / Redis ──────────────────────────────────────────────────────────
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://127.0.0.1:6379/0")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://127.0.0.1:6379/1")
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)
CELERY_BEAT_SCHEDULE = {
    "generate-system-notifications-daily": {
        "task": "assets.tasks.generate_notifications_task",
        "schedule": 60 * 60 * 24,
    },
    "check-overdue-maintenance-hourly": {
        "task": "assets.tasks.check_maintenance_task",
        "schedule": 60 * 60,
    },
    "warranty-expiry-daily": {
        "task": "assets.tasks.check_warranty_task",
        "schedule": 60 * 60 * 24,
    },
    "maintenance-digest-daily": {
        "task": "assets.tasks.send_maintenance_digest_task",
        "schedule": 60 * 60 * 24,
    },
}

# ── Optional Sentry monitoring ──────────────────────────────────────────────
SENTRY_DSN = os.getenv("SENTRY_DSN", "")
if SENTRY_DSN:
    try:
        import sentry_sdk
        from sentry_sdk.integrations.django import DjangoIntegration

        sentry_sdk.init(
            dsn=SENTRY_DSN,
            integrations=[DjangoIntegration()],
            traces_sample_rate=float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.1")),
            send_default_pii=False,
            environment=os.getenv("SENTRY_ENVIRONMENT", "production"),
        )
    except ImportError:
        pass
