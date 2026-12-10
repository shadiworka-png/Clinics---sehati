from celery import shared_task


@shared_task
def ping() -> str:
    """Sample task proving the worker is wired up."""
    return "pong"
