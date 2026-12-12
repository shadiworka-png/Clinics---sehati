"""What each pharmacy says it has: one status per drug, set by hand or from an Excel sheet."""

import io
import zipfile
from dataclasses import dataclass, field

from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.core.text import normalize_arabic
from apps.facilities.models import Facility

from .models import Drug, PharmacyStock

St = PharmacyStock.Status
MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_UNPACKED_BYTES = 20 * 1024 * 1024  # an .xlsx is a zip; refuse "zip bombs" before parsing
MAX_ROWS = 3000
HEADER = ("drug_code", "status")

# Accepted spellings for the status column (compared after Arabic normalization, lower case).
_STATUS_WORDS = {
    St.AVAILABLE: ("available", "متوفر", "متاح", "نعم", "yes", "1"),
    St.LIMITED: ("limited", "محدود", "كمية محدودة", "قليل"),
    St.UNAVAILABLE: ("unavailable", "غير متوفر", "غير متاح", "لا", "no", "0", "نفد"),
}
STATUS_BY_WORD = {
    normalize_arabic(word).lower(): status
    for status, words in _STATUS_WORDS.items()
    for word in words
}


class StockError(Exception):
    def __init__(self, message: str, code: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


def parse_status(raw: object) -> str | None:
    word = normalize_arabic(str(raw if raw is not None else "")).strip().lower()
    return STATUS_BY_WORD.get(word)


def set_status(pharmacy: Facility, drug: Drug, status: str, *, by: User) -> PharmacyStock:
    if status not in St.values:
        raise StockError("حالة غير صحيحة", "bad_status")
    if not drug.is_active:
        raise StockError("الدواء غير موجود في القائمة", "unknown_drug")
    row, _ = PharmacyStock.objects.update_or_create(
        pharmacy=pharmacy, drug=drug, defaults={"status": status, "updated_by": by}
    )
    record(
        AuditLog.Action.UPDATE,
        actor=by,
        target=row,
        facility_id=pharmacy.pk,
        event="stock.set",
        status=status,
    )
    return row


@dataclass
class UploadResult:
    updated: int = 0
    errors: list[dict[str, object]] = field(default_factory=list)


def upload(pharmacy: Facility, file: UploadedFile[bytes], *, by: User) -> UploadResult:
    """Reads an .xlsx sheet: column A the drug code, column B the status.

    A first row whose code cell is not a known drug is taken as a header, and rows with an empty
    status are left as they are. Bad rows are reported
    with their row number; good rows are saved. Nothing is saved when every row is bad.
    """
    if (file.size or 0) > MAX_UPLOAD_BYTES:
        raise StockError("الملف أكبر من 2 ميجابايت", "file_too_large")
    if not (file.name or "").lower().endswith(".xlsx"):
        raise StockError("الملف يجب أن يكون Excel بصيغة ‎.xlsx", "bad_file")
    data = file.read()
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            unpacked = sum(info.file_size for info in archive.infolist())
    except zipfile.BadZipFile:
        raise StockError("تعذر قراءة ملف Excel", "bad_file") from None
    if unpacked > MAX_UNPACKED_BYTES:
        raise StockError("الملف كبير جدًا بعد فك الضغط", "file_too_large")
    try:
        # openpyxl parses the XML with defusedxml (installed), so entity tricks are refused.
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except (InvalidFileException, zipfile.BadZipFile, KeyError, OSError, ValueError, TypeError):
        raise StockError("تعذر قراءة ملف Excel", "bad_file") from None
    sheet = book.worksheets[0] if book.worksheets else None
    if sheet is None:
        raise StockError("الملف فارغ", "empty_file")

    drugs = {d.code: d for d in Drug.objects.filter(is_active=True)}
    wanted: dict[int, tuple[Drug, str]] = {}
    result = UploadResult()
    seen_rows = 0
    for number, row in enumerate(sheet.iter_rows(max_col=2, values_only=True), start=1):
        cells = [*row, None, None]
        code = str(cells[0] if cells[0] is not None else "").strip().upper()
        raw_status = cells[1]
        if not code and raw_status in (None, ""):
            continue
        seen_rows += 1
        if seen_rows > MAX_ROWS:
            raise StockError(f"الحد الأقصى {MAX_ROWS} صف", "too_many_rows")
        drug = drugs.get(code)
        if drug is None:
            if number == 1:  # header row
                continue
            result.errors.append({"row": number, "code": code, "error": "رمز دواء غير معروف"})
            continue
        if raw_status in (None, ""):
            continue  # left blank: no change (the template has a row for every drug)
        status = parse_status(raw_status)
        if status is None:
            result.errors.append({"row": number, "code": code, "error": "حالة غير مفهومة"})
            continue
        wanted[drug.pk] = (drug, status)
    book.close()
    if not wanted:
        if not result.errors:
            raise StockError("الملف لا يحتوي على أدوية", "empty_file")
        return result

    with transaction.atomic():
        existing = {
            s.drug_id: s
            for s in PharmacyStock.objects.select_for_update().filter(
                pharmacy=pharmacy, drug_id__in=wanted
            )
        }
        new: list[PharmacyStock] = []
        changed: list[PharmacyStock] = []
        for drug_id, (drug, status) in wanted.items():
            current = existing.get(drug_id)
            if current is None:
                new.append(
                    PharmacyStock(pharmacy=pharmacy, drug=drug, status=status, updated_by=by)
                )
            else:
                current.status = status
                current.updated_by = by
                changed.append(current)
        PharmacyStock.objects.bulk_create(new)
        for current in changed:  # save() so updated_at moves; a pharmacy has a few hundred rows
            current.save(update_fields=["status", "updated_by", "updated_at"])
    result.updated = len(wanted)
    record(
        AuditLog.Action.UPDATE,
        actor=by,
        target=pharmacy,
        facility_id=pharmacy.pk,
        event="stock.uploaded",
        rows=result.updated,
        errors=len(result.errors),
    )
    return result


def template(pharmacy: Facility) -> bytes:
    """Every active drug with the pharmacy's current status, ready to edit and upload again."""
    current = dict(PharmacyStock.objects.filter(pharmacy=pharmacy).values_list("drug_id", "status"))
    labels = dict(St.choices)
    book = Workbook()
    sheet = book.create_sheet("stock", 0)
    del book[book.sheetnames[1]]  # the empty default sheet
    sheet.title = "stock"
    sheet.sheet_view.rightToLeft = True
    sheet.append([*HEADER, "الاسم", "الشكل", "التركيز"])
    for drug in Drug.objects.filter(is_active=True).order_by("name_ar", "strength"):
        status = current.get(drug.pk)
        sheet.append(
            [drug.code, labels[status] if status else "", drug.name_ar, drug.form, drug.strength]
        )
    for column, width in zip("ABCDE", (16, 14, 30, 12, 16), strict=True):
        sheet.column_dimensions[column].width = width
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
