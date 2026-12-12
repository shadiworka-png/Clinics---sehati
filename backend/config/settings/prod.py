"""Production settings: secure defaults, everything else from the environment."""

from .base import *  # noqa: F403
from .base import env

DEBUG = False

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_SECURE = True
X_FRAME_OPTIONS = "DENY"
# Container health probes call the API over plain HTTP inside the private network.
SECURE_REDIRECT_EXEMPT = [r"^api/health/"]

# One-server installs keep uploads on a local volume (already encrypted by the app); set
# S3_ENDPOINT_URL to use an S3-compatible service instead.
if not env("S3_ENDPOINT_URL", default=""):
    MEDIA_ROOT = env("MEDIA_ROOT", default="/data/media")
    STORAGES["default"] = {  # noqa: F405
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": MEDIA_ROOT},
    }
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

from apps.core.monitoring import init_sentry  # noqa: E402

init_sentry(
    SENTRY_DSN,  # noqa: F405
    environment=SENTRY_ENVIRONMENT,  # noqa: F405
    release=APP_RELEASE,  # noqa: F405
    traces_rate=SENTRY_TRACES_SAMPLE_RATE,  # noqa: F405
)
