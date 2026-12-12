# Phase 6 – E-Prescriptions and Pharmacies

Status: **Approved 2026-12-12 under the owner's standing approval** (SPEC §11). The defaults in section 5 are the decisions.

Goal: a doctor writes a prescription, the patient finds pharmacies that have the medicines, and a pharmacist dispenses it fully or partly, never twice.

Done when: a prescription can be issued, located and dispensed once only, with tests (including two pharmacists dispensing at the same moment).

## 1. Key design decisions

1. **New Django app `pharmacy`.** Models:
   - `Drug` (catalog, generic level): generic name (English), Arabic name, form (tablet, syrup, …), strength, brand names (a short list of common trade names), active flag. About 120 common medicines from the WHO essential medicines list are loaded by a command; admins add and edit.
   - `PharmacyStock`: pharmacy, drug, status (`available` / `limited` / `unavailable`), updated at, updated by. Manual entry, or an Excel upload (`.xlsx`: drug code, status).
   - `Prescription`: patient, doctor, facility, optional visit, encrypted note, 8-character code, issued at, valid until (30 days), status (`active` / `partly_dispensed` / `dispensed` / `cancelled` / `expired`).
   - `PrescriptionItem`: drug, dose, how often, how long, quantity (packs), instructions (encrypted), quantity dispensed.
   - `Dispense` and `DispenseLine`: which pharmacy, which pharmacist, when, how much of each item. History is kept; nothing is deleted.
   - `PrescriptionTemplate`: a doctor's own saved list of items (for example "التهاب اللوزتين للبالغين").
2. **No double dispensing.** Dispensing locks the prescription row. Each line may give at most what is still due (prescribed minus already given). When nothing is due the prescription is "dispensed" and further attempts are refused. A test runs two pharmacists at the same time.
3. **Partial dispensing.** A pharmacy may give some items or part of a quantity (for example when it has only one box). The rest can be dispensed later at the same or another pharmacy, until the prescription expires.
4. **Finding the prescription works without a smartphone,** like lab orders: the pharmacist enters the code from the SMS plus the last 4 digits of the patient's phone (rate limited and audited).
5. **Finding pharmacies with stock.** The patient sees approved pharmacies ranked by how many of the prescription's medicines they have (available first, then limited), with district and phone. Stock is what the pharmacy reported; the page shows when it was updated.
6. **Who sees what:**
   - **Patient** and family account: their prescriptions, what was dispensed and where.
   - **Prescribing doctor:** their own prescriptions. **Other doctors:** follow the record rules (facility, consent, emergency).
   - **Pharmacists:** only prescriptions they looked up by code and phone, or dispensed before; they see the patient's name, age, sex, the items and the doctor's note. Never the rest of the record.
   - **Pharmacy owners and pharmacists** manage stock. Stock is public (no patient data).
7. **Record and audit.** Prescriptions appear in the patient's record and the doctor's view. Every read, issue, cancel and dispense is audited and shows in "who viewed my record". Notes and instructions are encrypted.

## 2. API additions (all under `/api/v1/`)

| Area | Endpoints |
|---|---|
| Reference | `drugs/?q=` (search catalog). |
| Doctor | `facilities/{id}/patients/{pid}/prescriptions/` (create, list), `…/prescriptions/{rx}/cancel/`, `me/prescription-templates/` (+ detail). |
| Pharmacy | `facilities/{ph}/stock/` (list, set one), `facilities/{ph}/stock/upload/` (Excel), `facilities/{ph}/prescriptions/lookup/`, `facilities/{ph}/prescriptions/{rx}/` (detail), `…/{rx}/dispense/`, `facilities/{ph}/dispenses/` (history). |
| Patient | `me/prescriptions/` (`?patient=`), `me/prescriptions/{rx}/`, `me/prescriptions/{rx}/pharmacies/`. |
| Admin | `admin/drugs/` (add/edit). |

## 3. Tests

- Permission matrix for every new endpoint × every role.
- Service tests: issuing needs a visit today; quantities; partial dispensing at two pharmacies; refusing more than is due; refusing after dispensed, cancelled or expired; concurrency (two dispenses at once); Excel upload with bad rows reported; lookup limits; encryption; audit rows.
- Web Playwright flow: doctor prescribes with a template → patient sees pharmacies with stock → pharmacist uploads stock, finds by code, dispenses part → second dispense completes it → a third attempt is refused.
- App: widget tests for prescriptions and pharmacies; the emulator flow shows a seeded prescription.

## 4. Steps

1. Catalog, stock (manual and Excel), permission matrix entries.
2. Prescriptions and templates (doctor).
3. Dispensing with locks, partial and full; lookup by code.
4. Patient side: list, pharmacies with stock; record and access log integration.
5. Web: doctor prescription form, pharmacy dashboard, patient tab, Playwright.
6. App: prescriptions tab, pharmacies with stock, tests and emulator flow.
7. Security review, README, CHANGELOG, screenshots, PR, merge.

## 5. Decisions (recommended defaults, applied under standing approval)

1. **Drug catalog source** (SPEC open question 6): a starter list of about 120 common medicines from the WHO essential medicines list, with Arabic names and a few common trade names, admin-editable. A Yemen-specific list (for example from the Supreme Board of Drugs) can be imported later.
2. **Validity:** 30 days from issue.
3. **Prescribing** needs an appointment with that doctor today (same rule as visits and lab orders).
4. **Partial dispensing** is allowed, across pharmacies, until nothing is due.
5. **Controlled medicines:** not handled specially in this phase; noted for Phase 8.
6. **Stock levels** are three states only (available, limited, unavailable), no quantities.
7. **Prices** are not shown for medicines in this phase.
