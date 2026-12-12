"""Mobile wallet payments behind one interface (SPEC Phase 7, §13).

Only a mock wallet exists until the owner chooses real providers. A provider starts a payment and
later tells us the outcome through a signed webhook; `complete` is idempotent, so a webhook that
arrives twice pays once.
"""

import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Protocol

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.module_loading import import_string

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.notifications.service import push_to_account
from apps.records import access

from .invoices import OPEN, BillingError, _audit, _receipt_number, _settle
from .models import Invoice, Payment

P = Payment.Status
WEBHOOK_WINDOW = 300  # seconds a signed webhook stays valid


class WebhookError(Exception):
    pass


class PaymentProvider(Protocol):
    name: str
    label: str

    def start(self, payment: Payment, phone: str) -> str:
        """Ask the wallet to charge `phone`; returns the provider's reference."""
        ...

    def parse_webhook(self, headers: dict[str, str], body: bytes) -> tuple[str, str]:
        """Check the signature and return (reference, "succeeded" | "failed")."""
        ...


def sign(secret: str, timestamp: str, body: bytes) -> str:
    message = timestamp.encode() + b"." + body
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


class MockWalletProvider:
    """Behaves like a wallet: a reference now, the outcome later by a signed webhook.

    In development the patient confirms on a test page (`confirm_mock`); tests post the webhook.
    """

    name = "mock"
    label = "محفظة تجريبية"

    def start(self, payment: Payment, phone: str) -> str:
        return "MOCK-" + secrets.token_hex(8).upper()

    def parse_webhook(self, headers: dict[str, str], body: bytes) -> tuple[str, str]:
        secret = settings.PAYMENT_WEBHOOK_SECRET
        if not secret:
            raise WebhookError("webhooks are not configured")
        timestamp = headers.get("x-sehati-timestamp", "")
        signature = headers.get("x-sehati-signature", "")
        if not timestamp.isdigit() or abs(time.time() - int(timestamp)) > WEBHOOK_WINDOW:
            raise WebhookError("stale or missing timestamp")
        if not hmac.compare_digest(sign(secret, timestamp, body), signature):
            raise WebhookError("bad signature")
        try:
            data = json.loads(body)
            reference, status = str(data["reference"]), str(data["status"])
        except (ValueError, KeyError, TypeError):
            raise WebhookError("bad body") from None
        if status not in (P.SUCCEEDED, P.FAILED):
            raise WebhookError("bad status")
        return reference, status


def provider(name: str) -> PaymentProvider:
    path = settings.PAYMENT_PROVIDERS.get(name)
    if path is None:
        raise BillingError("طريقة الدفع غير متاحة", "unknown_provider", 404)
    cls: Any = import_string(path)
    return cls()  # type: ignore[no-any-return]


def start_wallet(invoice: Invoice, *, by: User, provider_name: str, phone: str) -> Payment:
    """The patient pays the whole balance from a wallet. One pending payment per invoice."""
    wallet = provider(provider_name)
    if wallet.name == "mock" and not settings.PAYMENT_MOCK_CONFIRM:
        raise BillingError(
            "الدفع بالمحفظة غير متاح بعد. ادفع في المنشأة", "wallet_unavailable", 409
        )
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) < 9:
        raise BillingError("رقم المحفظة غير صحيح", "bad_phone")
    with transaction.atomic():
        invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
        if invoice.status not in OPEN or invoice.balance <= 0:
            raise BillingError("الفاتورة غير مفتوحة للدفع", "not_open", 409)
        pending = invoice.payments.filter(status=P.PENDING, provider=wallet.name).first()
        if pending is not None:
            return pending
        payment = Payment.objects.create(
            invoice=invoice,
            amount=invoice.balance,
            method=Payment.Method.WALLET,
            status=P.PENDING,
            provider=wallet.name,
            received_by=None,
        )
        payment.reference = wallet.start(payment, digits)
        payment.save(update_fields=["reference"])
        _audit(AuditLog.Action.CREATE, invoice, by, "invoice.wallet_started", amount=payment.amount)
    return payment


def complete(provider_name: str, reference: str, status: str) -> Payment | None:
    """Apply a provider's outcome. Unknown references are ignored; repeats change nothing."""
    with transaction.atomic():
        payment = (
            Payment.objects.select_for_update()
            .filter(provider=provider_name, reference=reference)
            .first()
        )
        if payment is None or payment.status != P.PENDING:
            return payment
        invoice = Invoice.objects.select_for_update().get(pk=payment.invoice_id)
        if status == P.SUCCEEDED and payment.amount > invoice.balance:
            status = P.FAILED  # paid in cash meanwhile; the wallet must refund the customer
            payment.note = "تجاوز المتبقي على الفاتورة"
        payment.status = status
        payment.completed_at = timezone.now()
        if status == P.SUCCEEDED:
            payment.receipt_number = _receipt_number(invoice)
        payment.save(update_fields=["status", "completed_at", "receipt_number", "note"])
        if status == P.SUCCEEDED:
            _settle(invoice)
        _audit(
            AuditLog.Action.UPDATE,
            invoice,
            None,
            f"invoice.wallet_{status}",
            amount=payment.amount,
        )
    account = access.account_for(invoice.patient) if invoice.patient else None
    if account is not None:
        title = "تم الدفع" if status == P.SUCCEEDED else "لم يتم الدفع"
        body = f"{invoice.facility.name} — فاتورة {invoice.number}"
        transaction.on_commit(
            lambda: push_to_account(
                account, title, body, {"kind": "invoice", "invoice": str(invoice.pk)}
            )
        )
    return payment
