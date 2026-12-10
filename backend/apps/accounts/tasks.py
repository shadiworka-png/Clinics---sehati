from celery import shared_task

from .sms import get_provider


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def send_sms(phone: str, message: str) -> None:
    get_provider().send(phone, message)
