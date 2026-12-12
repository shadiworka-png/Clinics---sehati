import time

from celery import shared_task
from django.core.cache import cache

from .health import HEARTBEAT_KEY


@shared_task
def ping() -> str:
    """Sample task proving the worker is wired up."""
    return "pong"


@shared_task
def heartbeat() -> None:
    """Scheduled by beat every minute and run by a worker: proves both are alive."""
    cache.set(HEARTBEAT_KEY, time.time(), timeout=None)
