"""Live updates for queues. Filled in by the WebSocket step; for now a no-op hook."""

from .models import DoctorQueue


def queue_changed(queue: DoctorQueue) -> None:
    """Called after every committed change to a queue."""
