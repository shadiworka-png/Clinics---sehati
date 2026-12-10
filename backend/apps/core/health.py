"""Dependency checks used by the health endpoint."""

import logging

from django.core.cache import cache
from django.db import connection

logger = logging.getLogger(__name__)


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
