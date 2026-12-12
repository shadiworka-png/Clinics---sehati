"""Validated, encrypted file storage for sensitive uploads (licenses now, medical files later).

Files are encrypted with the field-encryption keys before they reach object storage, so a leaked
bucket does not expose documents. They are streamed back through the API after a permission check;
storage URLs are never handed to clients.
"""

import uuid

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import UploadedFile
from django.utils.translation import gettext_lazy as _

from .fields import _fernet

MAX_UPLOAD_BYTES = 5 * 1024 * 1024

_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    "application/pdf": (b"%PDF-",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
}
_EXTENSIONS = {"application/pdf": "pdf", "image/png": "png", "image/jpeg": "jpg"}


def sniff_content_type(head: bytes) -> str | None:
    for content_type, signatures in _SIGNATURES.items():
        if any(head.startswith(sig) for sig in signatures):
            return content_type
    return None


def validate_upload(
    upload: UploadedFile[bytes], max_bytes: int = MAX_UPLOAD_BYTES
) -> tuple[bytes, str]:
    """Return (bytes, content_type) or raise ValidationError. Trusts file content, not names."""
    too_large = _("حجم الملف أكبر من %(mb)d ميغابايت") % {"mb": max_bytes // (1024 * 1024)}
    if upload.size is None or upload.size > max_bytes:
        raise ValidationError(too_large, code="too_large")
    data = upload.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValidationError(too_large, code="too_large")
    content_type = sniff_content_type(data[:16])
    if content_type is None:
        raise ValidationError(_("نوع الملف غير مدعوم. استخدم PDF أو صورة JPG أو PNG"), code="type")
    return data, content_type


def save_encrypted(prefix: str, data: bytes, content_type: str) -> str:
    name = f"{prefix}/{uuid.uuid4().hex}.{_EXTENSIONS[content_type]}.enc"
    saved: str = default_storage.save(name, ContentFile(_fernet().encrypt(data)))
    return saved


def read_decrypted(name: str) -> bytes:
    with default_storage.open(name, "rb") as handle:
        return _fernet().decrypt(handle.read())
