"""Settings shared by every environment. Secrets and hosts come from environment variables."""

from datetime import timedelta
from pathlib import Path

import django_stubs_ext
import environ
from celery.schedules import crontab

# Lets type-annotated generics like ModelAdmin[Model] work at runtime.
django_stubs_ext.monkeypatch()

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env", overwrite=False)

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS: list[str] = env.list("DJANGO_ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "django_filters",
    "apps.core",
    "apps.audit",
    "apps.accounts",
    "apps.facilities",
    "apps.staff",
    "apps.patients",
    "apps.directory",
    "apps.booking",
    "apps.notifications",
    "apps.records",
    "apps.labs",
    "apps.pharmacy",
    "apps.billing",
]

AUTH_USER_MODEL = "accounts.User"

# Fernet keys for encrypted fields, newest first. Generate with:
#   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
FIELD_ENCRYPTION_KEYS: list[str] = env.list("FIELD_ENCRYPTION_KEYS", default=[])

MIDDLEWARE = [
    "apps.core.proxy.TrustedProxyMiddleware",
    "apps.core.middleware.RequestIDMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# Proxies allowed to set X-Forwarded-For (the web server and reverse proxy). CIDRs or IPs.
TRUSTED_PROXY_NETWORKS: list[str] = env.list("TRUSTED_PROXY_NETWORKS", default=[])

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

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

DATABASES = {"default": env.db("DATABASE_URL")}
# Under ASGI every sync view runs in a thread, and persistent per-thread connections pile up
# until Postgres refuses more (found by the Phase 8 load test). A bounded pool per process
# instead: workers x DB_POOL_MAX_SIZE (+ Celery) must stay below Postgres max_connections.
DB_POOL_MAX_SIZE = env.int("DB_POOL_MAX_SIZE", default=10)
if DB_POOL_MAX_SIZE > 0:
    DATABASES["default"]["CONN_MAX_AGE"] = 0
    DATABASES["default"].setdefault("OPTIONS", {})["pool"] = {
        "min_size": 1,
        "max_size": DB_POOL_MAX_SIZE,
        "timeout": env.int("DB_POOL_TIMEOUT", default=10),
    }
else:
    DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=0)

REDIS_URL = env("REDIS_URL")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
    }
}
# Live queue updates (Django Channels over the same Redis).
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [env("CHANNELS_REDIS_URL", default=REDIS_URL)]},
    }
}
WS_TICKET_SECONDS = 60

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Arabic UI, Yemen time zone. Data is stored in UTC.
LANGUAGE_CODE = "ar"
LANGUAGES = [("ar", "العربية")]
TIME_ZONE = "Asia/Aden"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Object storage (S3-compatible, MinIO in development). Sensitive files are encrypted by the app
# before upload (apps.core.files), in addition to any server-side encryption.
STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": env("S3_BUCKET", default="sehati"),
            "endpoint_url": env("S3_ENDPOINT_URL", default=None),
            "access_key": env("S3_ACCESS_KEY", default=None),
            "secret_key": env("S3_SECRET_KEY", default=None),
            "region_name": env("S3_REGION", default="us-east-1"),
            "default_acl": "private",
            "querystring_auth": True,
            "file_overwrite": False,
        },
    },
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CORS_ALLOWED_ORIGINS: list[str] = env.list("CORS_ALLOWED_ORIGINS", default=[])

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.ScopedRateThrottle",
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "auth": env("THROTTLE_AUTH", default="20/min"),
        "anon": env("THROTTLE_ANON", default="60/min"),
        "user": env("THROTTLE_USER", default="600/min"),
    },
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

# Versions of the legal texts in apps/accounts/legal.py. Raising one asks every user again.
LEGAL_TERMS_VERSION = "2026-12-12"
RECORD_CONSENT_VERSION = "2026-12-12"

SPECTACULAR_SETTINGS = {
    "TITLE": "Sehati API",
    "DESCRIPTION": "Sehati unified health platform API",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": ["rest_framework.permissions.IsAdminUser"],
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env.int("JWT_ACCESS_MINUTES", default=15)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env.int("JWT_REFRESH_DAYS", default=14)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "SIGNING_KEY": env("JWT_SIGNING_KEY", default=SECRET_KEY),
}

# SMS gateway (SPEC §5). Dev prints to the log; set a real provider before the pilot.
SMS_PROVIDER = env("SMS_PROVIDER", default="apps.accounts.sms.ConsoleSMSProvider")
# HttpSMSProvider: any HTTPS gateway, by configuration (docs/ops/providers.md).
SMS_HTTP_URL = env("SMS_HTTP_URL", default="")
SMS_HTTP_METHOD = env("SMS_HTTP_METHOD", default="POST")
SMS_HTTP_FORMAT = env("SMS_HTTP_FORMAT", default="json")
SMS_HTTP_FIELDS = env("SMS_HTTP_FIELDS", default='{"to": "{phone}", "text": "{message}"}')
SMS_HTTP_HEADERS = env("SMS_HTTP_HEADERS", default="{}")
SMS_HTTP_API_KEY = env("SMS_HTTP_API_KEY", default="")
SMS_HTTP_PHONE = env("SMS_HTTP_PHONE", default="e164")

# Mobile wallets (Phase 7). Only the mock exists until the owner chooses providers.
PAYMENT_PROVIDERS = {"mock": "apps.billing.payments.MockWalletProvider"}
PAYMENT_WEBHOOK_SECRET = env("PAYMENT_WEBHOOK_SECRET", default="")
# The "confirm on a test page" shortcut of the mock wallet; never on in production.
PAYMENT_MOCK_CONFIRM = env.bool("PAYMENT_MOCK_CONFIRM", default=False)
SMS_OUTBOX_FILE = env("SMS_OUTBOX_FILE", default="/tmp/sehati-sms-outbox.jsonl")  # noqa: S108

CELERY_BROKER_URL = env("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default=REDIS_URL)
CELERY_TASK_ACKS_LATE = True
# Run tasks inline (no worker). Only for local E2E runs; never in production.
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=False)
CELERY_TASK_TIME_LIMIT = 300
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = {
    "heartbeat": {"task": "apps.core.tasks.heartbeat", "schedule": 60},
    "send-reminders": {
        "task": "apps.notifications.tasks.send_reminders",
        "schedule": 15 * 60,
    },
    "close-past-days": {
        "task": "apps.notifications.tasks.close_past_days",
        "schedule": crontab(hour=0, minute=15),
    },
    "expire-lab-orders": {
        "task": "apps.labs.tasks.expire_lab_orders",
        "schedule": crontab(hour=0, minute=30),
    },
    "expire-prescriptions": {
        "task": "apps.pharmacy.tasks.expire_prescriptions",
        "schedule": crontab(hour=0, minute=40),
    },
}

# Notifications
PUSH_PROVIDER = env("PUSH_PROVIDER", default="apps.notifications.push.LogPushProvider")
# Firebase (PUSH_PROVIDER=apps.notifications.fcm.FCMPushProvider): the service-account key as a
# file path or as JSON text, never committed. The project id defaults to the key's.
FCM_PROJECT_ID = env("FCM_PROJECT_ID", default="")
FCM_CREDENTIALS_FILE = env("FCM_CREDENTIALS_FILE", default="")
FCM_CREDENTIALS_JSON = env("FCM_CREDENTIALS_JSON", default="")
# Huawei Push Kit for the AppGallery build
# (HUAWEI_PUSH_PROVIDER=apps.notifications.hms.HMSPushProvider): the app's id and secret from
# AppGallery Connect, never committed.
HUAWEI_PUSH_PROVIDER = env(
    "HUAWEI_PUSH_PROVIDER", default="apps.notifications.push.LogPushProvider"
)
HMS_APP_ID = env("HMS_APP_ID", default="")
HMS_APP_SECRET = env("HMS_APP_SECRET", default="")

# Patient app: versions below the minimum must update (e.g. after a security fix).
APP_MIN_VERSION = env("APP_MIN_VERSION", default="0.1.0")
APP_LATEST_VERSION = env("APP_LATEST_VERSION", default="0.1.0")
APP_DOWNLOAD_URL = env("APP_DOWNLOAD_URL", default="")
SUPPORT_PHONE = env("SUPPORT_PHONE", default="")
REMINDER_HOURS_BEFORE = env.int("REMINDER_HOURS_BEFORE", default=3)

LOG_LEVEL = env("LOG_LEVEL", default="INFO")
# Error tracking: on only when a DSN is set (sentry.io or self-hosted GlitchTip).
SENTRY_DSN = env("SENTRY_DSN", default="")
SENTRY_ENVIRONMENT = env("SENTRY_ENVIRONMENT", default="production")
SENTRY_TRACES_SAMPLE_RATE = env.float("SENTRY_TRACES_SAMPLE_RATE", default=0.0)
APP_RELEASE = env("APP_RELEASE", default="")

# Health checks beyond database and cache, switched on where those parts run.
HEALTH_CHECK_SCHEDULER = env.bool("HEALTH_CHECK_SCHEDULER", default=False)
HEARTBEAT_MAX_AGE_SECONDS = 180
BACKUP_STATUS_FILE = env("BACKUP_STATUS_FILE", default="")
BACKUP_MAX_AGE_HOURS = env.int("BACKUP_MAX_AGE_HOURS", default=26)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"request_id": {"()": "apps.core.logging.RequestIDFilter"}},
    "formatters": {
        "json": {
            "()": "pythonjsonlogger.json.JsonFormatter",
            "fmt": "%(asctime)s %(levelname)s %(name)s %(request_id)s %(message)s",
        },
        "plain": {"format": "%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": env("LOG_FORMAT", default="json"),
            "filters": ["request_id"],
        }
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {"django.db.backends": {"level": "WARNING"}},
}

# Login codes one IP may request per 10 minutes. The end-to-end run signs in more test
# accounts than that from one machine, so CI raises it; production keeps the default.
OTP_REQUESTS_PER_IP = env.int("OTP_REQUESTS_PER_IP", default=10)

# App store review: one demo patient phone (E.164, e.g. +967700000099) whose login code is
# this fixed 6-digit code instead of an SMS. Off unless both are set; patient accounts only.
STORE_REVIEW_PHONE = env("STORE_REVIEW_PHONE", default="")
STORE_REVIEW_CODE = env("STORE_REVIEW_CODE", default="")
