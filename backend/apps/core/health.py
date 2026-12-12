"""Dependency checks used by the health endpoint."""

import logging
import time
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.db import connection

logger = logging.getLogger(__name__)

HEARTBEAT_KEY = "health:heartbeat"


def check_database() -> bool:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("Database health check failed")
        return False
    return True


def check_cache() -> bool:
    try:
        cache.set("health:ping", "pong", timeout=5)
        return bool(cache.get("health:ping") == "pong")
    except Exception:
        logger.exception("Cache health check failed")
        return False


def check_scheduler() -> bool:
    """Celery beat and a worker ran the heartbeat task recently."""
    try:
        last = cache.get(HEARTBEAT_KEY)
    except Exception:
        logger.exception("Scheduler health check failed")
        return False
    return last is not None and time.time() - float(last) < int(settings.HEARTBEAT_MAX_AGE_SECONDS)


def check_backup(status_file: str) -> bool:
    """The backup job writes the time of its last success to a file (Unix seconds)."""
    try:
        last = float(Path(status_file).read_text().strip())
    except (OSError, ValueError):
        return False
    return time.time() - last < int(settings.BACKUP_MAX_AGE_HOURS) * 3600
