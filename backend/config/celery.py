"""Celery application for background jobs (notifications, reports, sync)."""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("sehati")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
