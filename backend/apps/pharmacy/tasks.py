from celery import shared_task

from . import prescriptions


@shared_task
def expire_prescriptions() -> int:
    """Prescriptions with something still due expire 30 days after issue (SPEC §12)."""
    return prescriptions.expire_old()
