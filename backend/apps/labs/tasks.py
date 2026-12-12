from celery import shared_task

from . import orders


@shared_task
def expire_lab_orders() -> int:
    """Orders that no lab received within 30 days expire (SPEC §11)."""
    return orders.expire_old()
