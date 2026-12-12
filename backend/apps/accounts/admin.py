from django.contrib import admin

from .models import DeletionRequest


@admin.register(DeletionRequest)
class DeletionRequestAdmin(admin.ModelAdmin[DeletionRequest]):
    """Staff close the account, then mark the request done (docs/ops/account-deletion.md)."""

    list_display = ("created_at", "user", "status", "handled_at")
    list_filter = ("status",)
    readonly_fields = ("user", "reason", "created_at")
