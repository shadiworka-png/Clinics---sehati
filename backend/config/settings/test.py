"""Settings for the automated test suite."""

import os

from cryptography.fernet import Fernet

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-insecure-key-" + "x" * 40)
os.environ.setdefault("DATABASE_URL", "postgres://sehati:sehati@localhost:5432/sehati")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
# A fresh key per test run: nothing encrypted in tests outlives the process.
os.environ.setdefault("FIELD_ENCRYPTION_KEYS", Fernet.generate_key().decode())

from .base import *  # noqa: F403

DEBUG = False
# Tests open their own connections (and threads in the concurrency tests): no pool.
DATABASES["default"]["OPTIONS"].pop("pool", None)  # noqa: F405
ALLOWED_HOSTS = ["testserver", "localhost"]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
LOGGING["root"]["level"] = "WARNING"  # type: ignore[index]  # noqa: F405
SMS_PROVIDER = "apps.accounts.sms.MemorySMSProvider"
PUSH_PROVIDER = "apps.notifications.push.MemoryPushProvider"
HUAWEI_PUSH_PROVIDER = "apps.notifications.push.MemoryPushProvider"
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {  # noqa: F405
    "auth": "1000/min",
    "anon": "1000/min",
    "user": "1000/min",
}
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
PAYMENT_WEBHOOK_SECRET = "test-webhook-secret"
PAYMENT_MOCK_CONFIRM = True
