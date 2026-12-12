"""Local development settings."""

from .base import *  # noqa: F403
from .base import env

DEBUG = env.bool("DJANGO_DEBUG", default=True)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "backend"])
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=["http://localhost:3000"])
SPECTACULAR_SETTINGS["SERVE_PERMISSIONS"] = ["rest_framework.permissions.AllowAny"]  # noqa: F405

# Without an S3 endpoint (e.g. running outside Docker), store files on local disk.
if not env("S3_ENDPOINT_URL", default=""):
    MEDIA_ROOT = BASE_DIR / "media"  # noqa: F405
    STORAGES["default"] = {  # noqa: F405
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": MEDIA_ROOT},
    }

# Docker and local networks host the web server in development.
TRUSTED_PROXY_NETWORKS = env.list(
    "TRUSTED_PROXY_NETWORKS", default=["127.0.0.1/32", "::1/128", "172.16.0.0/12"]
)

PAYMENT_MOCK_CONFIRM = env.bool("PAYMENT_MOCK_CONFIRM", default=True)
