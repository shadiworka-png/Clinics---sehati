# Phase 7 – Payments, Billing and Reports

Status: **Approved 2026-12-12 under the owner's standing approval** (SPEC §11). The defaults in section 5 are the decisions.

Goal: money flows and reporting.

Done when: invoices and reports are correct and tested, and the payment interface has a working mock provider.

## 1. Key design decisions

1. **New Django app `billing`.** Models:
   - `Invoice`: facility, patient (optional for walk-in name only), patient name and phone as printed, number, status (`draft` / `issued` / `partly_paid` / `paid` / `void`), totals in whole YER, issued at, issued by, optional link to an appointment or a lab order, void reason.
   - `InvoiceLine`: description, quantity, unit price (YER), line total; optional link to a facility service.
   - `Payment`: invoice, amount, method (`cash` / `wallet`), provider name, provider reference, status (`pending` / `succeeded` / `failed`), received by, at. A succeeded payment is never edited or deleted; mistakes are fixed with a refund row (negative amount, reason, owner only).
   - `InvoiceCounter`: one row per facility and year, locked while numbering, so numbers have no gaps or duplicates: `{facility id}-{year}-{sequence}` (for example `12-2026-000045`).
   - `Plan` and `Subscription` (see 4).
2. **Invoices.** Staff create a draft (lines from the facility's services, the fixed lab-order prices, or free lines for pharmacies, which have no catalog prices yet), then issue it. An issued invoice cannot change, only be voided with a reason (owner only, and only before any payment). Totals are computed on the server; the client never sends totals.
3. **Arabic invoices and receipts** are print-ready web pages (RTL, A5/A4 and 80 mm receipt printers) that the browser prints or saves as PDF. This avoids Arabic shaping problems in server PDF libraries. The patient sees their invoices and receipts in the web and the app.
4. **Subscriptions and plans.** Admin manages plans (name, monthly price in YER, limits: doctors, staff) and assigns a subscription to each facility (start, end, status). In the pilot nothing is blocked when a subscription ends: the owner and admin see a warning. Enforcement can be switched on later.
5. **Payment provider interface.** `PaymentProvider` with `start(payment, phone) -> reference`, `status(reference)`, and `verify_webhook(headers, body)`. A `MockWalletProvider` behaves like a wallet: it returns a reference, the patient "confirms" on a dev-only page (or a test calls the signed webhook), and the payment succeeds or fails. Webhooks are signed with HMAC-SHA256 and replay-safe (reference + timestamp window). Real wallets (for example Jawali, Floosak, ONE Cash, Cash) are added only after the owner chooses them.
6. **Reports.** Facility owner: appointments, no-shows, average wait, revenue by day and method, invoices, lab orders and prescriptions for a date range, with Excel export. Admin: facilities, users, bookings and subscription revenue, with Excel export. Reports read aggregates, never medical text.
7. **Anonymized health statistics by district.** Counts of diagnoses (ICD-10 code and chapter) per district (of the facility) per month. Cells with fewer than 5 patients are hidden. No names, ages or dates of birth. Admin only in this phase.

## 2. API additions (all under `/api/v1/`)

| Area | Endpoints |
|---|---|
| Facility billing | `facilities/{id}/invoices/` (list, create draft), `…/invoices/{inv}/` (detail, edit draft), `…/issue/`, `…/void/`, `…/payments/` (record cash, refund), `facilities/{id}/subscription/` (read) |
| Reports | `facilities/{id}/reports/summary/?from=&to=`, `…/reports/export/` (Excel) |
| Patient | `me/invoices/` (`?patient=`), `me/invoices/{inv}/`, `me/invoices/{inv}/pay/` (wallet, mock) |
| Payments | `payments/webhook/{provider}/` (signed), `payments/mock/{reference}/confirm/` (dev only) |
| Admin | `admin/plans/`, `admin/subscriptions/`, `admin/reports/summary/`, `admin/reports/export/`, `admin/health-stats/` |

## 3. Tests

- Permission matrix for every new endpoint × every role.
- Invoice numbering under concurrency (two staff issuing at once), totals, issue/void rules, immutability after issue, partial and full payment, overpayment refused, refunds owner only.
- Mock wallet: start, confirm, fail, signed webhook, bad signature, replay, idempotency (the same webhook twice pays once).
- Reports: numbers match the seeded data exactly; Excel opens and has the same numbers; date range rules.
- Health stats: small cells suppressed; no personal fields in the output.
- Web Playwright flow: receptionist bills a visit, records cash, prints the receipt; patient pays another invoice with the mock wallet; owner sees the report and downloads Excel.
- App: invoices list and mock wallet payment widget tests.

## 4. Steps

1. Billing models, numbering, invoices and cash payments; permission matrix.
2. Payment provider interface, mock wallet, webhook.
3. Plans and subscriptions (admin).
4. Reports and Excel export; anonymized health stats.
5. Web: billing screens, print views, reports, admin plans and stats; Playwright.
6. App: invoices and wallet payment; tests and emulator flow.
7. Security review, README, CHANGELOG, screenshots, PR, merge.

## 5. Decisions (recommended defaults, applied under standing approval)

1. **Wallet providers** (SPEC open question 3): mock only; the interface is ready for the owner's choice.
2. **Invoice format:** print-ready Arabic web pages, Western digits, whole YER, facility name, address and phone, invoice number, date, patient name, lines, total, paid, balance.
3. **Who bills:** owner and receptionist in clinics and labs, lab staff in labs, pharmacist in pharmacies. Only the owner voids or refunds.
4. **Subscriptions:** warn only in the pilot, no blocking.
5. **Health stats:** admin only; minimum cell size 5.
6. **No VAT or discounts** in this phase (a discount can be a negative free line, owner only).
