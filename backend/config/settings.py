"""Django settings for the Hokimiyat task management backend."""

import json
import os
from datetime import timedelta
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


DEBUG = env_bool("DJANGO_DEBUG", True)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is false.")
    SECRET_KEY = "dev-only-insecure-secret-key-change-me"

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # third party
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "corsheaders",
    "django_filters",
    # local
    "apps.core",
    "apps.organization",
    "apps.accounts",
    "apps.tasks",
    "apps.audit",
    "apps.bot",
    "apps.ai",
    "apps.monitoring",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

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
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=60,
    )
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "uz"
TIME_ZONE = os.environ.get("TIME_ZONE", "Asia/Tashkent")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
MEDIA_URL = "media/"
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", BASE_DIR / "media"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Upload limits: the per-file limit is enforced in the API from PlatformSettings
# (max 100 MB), so let Django stream large files to disk instead of memory.
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

# ---------------------------------------------------------------------------
# Django REST framework
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ("rest_framework_simplejwt.authentication.JWTAuthentication",),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": os.environ.get("THROTTLE_ANON", "60/min"),
        "user": os.environ.get("THROTTLE_USER", "1000/min"),
        "login": os.environ.get("THROTTLE_LOGIN", "10/min"),
        "otp": os.environ.get("THROTTLE_OTP", "5/min"),
        "reports": os.environ.get("THROTTLE_REPORTS", "10/min"),
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.environ.get("JWT_ACCESS_MINUTES", "60"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.environ.get("JWT_REFRESH_DAYS", "7"))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Hokimiyat API",
    "DESCRIPTION": (
        "Qorako'l tuman hokimligi topshiriqlarni boshqarish markazi uchun REST API. "
        "Avtorizatsiya: veb — `POST /api/v1/auth/otp/request/` (telefon) va "
        "`POST /api/v1/auth/otp/verify/` (SMS kod); Telegram Mini App — `POST /api/v1/auth/telegram/` "
        "(initData). Olingan `access` tokenni `Authorization: Bearer <access>` sarlavhasida yuboring."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "SWAGGER_UI_SETTINGS": {
        "persistAuthorization": True,
        "displayOperationId": False,
        "filter": True,
    },
    "ENUM_NAME_OVERRIDES": {
        "PermissionEnum": "apps.core.permissions.PERMISSION_CHOICES",
        "TaskStatusEnum": "apps.tasks.models.TaskStatus",
        "ExtensionStatusEnum": "apps.tasks.models.ExtensionStatus",
        "DocumentRequirementEnum": "apps.tasks.models.DocumentRequirement",
        "GroupStatusEnum": "apps.organization.models.TelegramGroup.Status",
        "RegistrationStatusEnum": "apps.accounts.models.RegistrationRequest.Status",
        "DocumentChannelEnum": "apps.tasks.models.DocumentChannel",
        "ScanStatusEnum": "apps.tasks.models.ScanStatus",
        "SignatureStageEnum": "apps.tasks.models.Signature.Stage",
        "DelayStageEnum": "apps.tasks.models.TaskDelay.Stage",
        "SubmissionStatusEnum": "apps.tasks.models.Submission.Status",
        "ReviewDecisionEnum": "apps.tasks.models.ReviewDecision.Decision",
        "ReviewSourceEnum": "apps.tasks.models.ReviewDecision.Source",
        "ReportKindEnum": "apps.ai.models.AIReport.Kind",
        "ReportSourceEnum": "apps.ai.models.AIReport.Source",
        "OrganizationKindEnum": "apps.organization.models.Organization.Kind",
    },
}

# ---------------------------------------------------------------------------
# CORS / CSRF
# ---------------------------------------------------------------------------
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173",
)
CORS_ALLOW_ALL_ORIGINS = env_bool("CORS_ALLOW_ALL_ORIGINS", False)
CORS_ALLOW_CREDENTIALS = True
CORS_URLS_REGEX = r"^/(api|media)/.*$"
CORS_EXPOSE_HEADERS = ["Content-Disposition"]
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "")

# ---------------------------------------------------------------------------
# Authentication flows
# ---------------------------------------------------------------------------
# Web: phone -> SMS one-time code -> JWT. Telegram Mini App: initData -> JWT.
# Username/password login is off unless explicitly enabled (e.g. for local development).
AUTH_PASSWORD_LOGIN_ENABLED = env_bool("AUTH_PASSWORD_LOGIN_ENABLED", False)

OTP_LENGTH = int(os.environ.get("OTP_LENGTH", "6"))
OTP_TTL_SECONDS = int(os.environ.get("OTP_TTL_SECONDS", "120"))
OTP_RESEND_SECONDS = int(os.environ.get("OTP_RESEND_SECONDS", "60"))
OTP_MAX_ATTEMPTS = int(os.environ.get("OTP_MAX_ATTEMPTS", "5"))
OTP_HOURLY_LIMIT = int(os.environ.get("OTP_HOURLY_LIMIT", "5"))
# Eskiz only delivers texts that match an approved template — keep this in sync with it.
OTP_MESSAGE_TEMPLATE = os.environ.get("OTP_MESSAGE_TEMPLATE", "Qorako'l tuman hokimligi tizimiga kirish kodi: {code}")

# SMS: "console" writes codes to the log (development), "eskiz" sends through eskiz.uz.
SMS_BACKEND = os.environ.get("SMS_BACKEND", "console" if DEBUG else "eskiz")
ESKIZ_BASE_URL = os.environ.get("ESKIZ_BASE_URL", "https://notify.eskiz.uz/api")
ESKIZ_EMAIL = os.environ.get("ESKIZ_EMAIL", "")
ESKIZ_PASSWORD = os.environ.get("ESKIZ_PASSWORD", "")
ESKIZ_FROM = os.environ.get("ESKIZ_FROM", "4546")
ESKIZ_CALLBACK_URL = os.environ.get("ESKIZ_CALLBACK_URL", "")

# Telegram bot / Mini App
TELEGRAM_BOT_SECRET = os.environ.get("TELEGRAM_BOT_SECRET", "")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_INIT_DATA_MAX_AGE = int(os.environ.get("TELEGRAM_INIT_DATA_MAX_AGE", "86400"))
# Outgoing messages (new task -> group, personal notifications). Off when no token is set.
TELEGRAM_NOTIFICATIONS_ENABLED = env_bool("TELEGRAM_NOTIFICATIONS_ENABLED", True)
TELEGRAM_API_BASE = os.environ.get("TELEGRAM_API_BASE", "https://api.telegram.org")
# Bot username without @, and the Mini App short name registered in @BotFather (/newapp).
# Together they build group-safe deep links: https://t.me/<bot>/<app>?startapp=task_<id>
TELEGRAM_BOT_USERNAME = os.environ.get("TELEGRAM_BOT_USERNAME", "").lstrip("@")
TELEGRAM_MINIAPP_SHORT_NAME = os.environ.get("TELEGRAM_MINIAPP_SHORT_NAME", "")
# Public HTTPS address of the Mini App (the React app's /tg route), e.g. https://hokimiyat.uz/tg
TELEGRAM_WEBAPP_URL = os.environ.get("TELEGRAM_WEBAPP_URL", "").rstrip("/")
# Send messages from a background thread so API requests do not wait for Telegram.
TELEGRAM_SEND_ASYNC = env_bool("TELEGRAM_SEND_ASYNC", True)

# ---------------------------------------------------------------------------
# AI report checking (see docs/AI_TEKSHIRUV.md)
# ---------------------------------------------------------------------------
# Keys are read from OPENAI_API_KEY, GEMINI_API_KEY and ANTHROPIC_API_KEY when a check runs; they are
# never stored in the database or returned by the API. Switching the AI on, the monthly budget and the
# permission to send documents outside are on the "AI sozlamalari" page.
AI_PROVIDER = os.environ.get("AI_PROVIDER", "openai").strip().lower()
AI_MODEL = os.environ.get("AI_MODEL", "").strip()
AI_REVIEW_MODEL = os.environ.get("AI_REVIEW_MODEL", "").strip()
AI_FALLBACK_MODEL = os.environ.get("AI_FALLBACK_MODEL", "").strip()
AI_REASONING_EFFORT = os.environ.get("AI_REASONING_EFFORT", "medium").strip()
AI_TIMEOUT_SECONDS = int(os.environ.get("AI_TIMEOUT_SECONDS", "90"))
# Own server with an OpenAI-compatible API (vLLM, Ollama): AI_PROVIDER=onprem
ONPREM_AI_MODEL = os.environ.get("ONPREM_AI_MODEL", "").strip()
ONPREM_AI_KEY = os.environ.get("ONPREM_AI_KEY", "").strip()
# Scanned protocols: auto (the AI reads them, Tesseract when it may not) or local (always Tesseract)
OCR_ENGINE = os.environ.get("OCR_ENGINE", "auto").strip().lower()
OCR_LANGUAGES = os.environ.get("OCR_LANGUAGES", "uzb+uzb_cyrl+rus").strip()
TESSERACT_CMD = os.environ.get("TESSERACT_CMD", "tesseract").strip()
# Folder with DejaVuSans.ttf and DejaVuSans-Bold.ttf for the PDF portfolio
PDF_FONT_DIR = os.environ.get("PDF_FONT_DIR", "/usr/share/fonts/truetype/dejavu")
# {"model": {"input": 0.1, "cached": 0.01, "output": 0.5}} in USD per 1M tokens
AI_PRICES = json.loads(os.environ.get("AI_PRICES") or "{}")

if not DEBUG and SMS_BACKEND == "eskiz" and not (ESKIZ_EMAIL and ESKIZ_PASSWORD):
    raise RuntimeError("ESKIZ_EMAIL and ESKIZ_PASSWORD must be set when SMS_BACKEND=eskiz.")

# ---------------------------------------------------------------------------
# Production security
# ---------------------------------------------------------------------------
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    # Behind plain HTTP (e.g. local docker compose) set SECURE_COOKIES/SECURE_SSL_REDIRECT=false.
    SESSION_COOKIE_SECURE = env_bool("SECURE_COOKIES", True)
    CSRF_COOKIE_SECURE = env_bool("SECURE_COOKIES", True)
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/$"]
    SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "0"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
}
