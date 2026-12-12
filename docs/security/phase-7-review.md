# Security review – Phase 7

Date: 2026-12-12. Scope: invoices, cash payments, the payment provider interface and mock wallet, plans and subscriptions, facility and admin reports, Excel export and health statistics (`backend/apps/billing`), the web billing, print, report and admin pages, and the app's invoices screen.

## Controls in place (with tests)

| Area | Control |
|---|---|
| Who sees what | Invoices of a facility are reachable only through that facility by its owner, receptionist, lab staff or pharmacist; doctors, patients, other facilities and the admin get 403/404. Reports and the subscription are owner only. Patients see issued invoices of their own account and family; drafts never. Plans, subscriptions, the platform report and health statistics are admin only (with the second factor). Permission matrix: every new route × 9 roles. |
| Money rules | Amounts are whole YER, checked on the server: at most 100,000,000 per line, total above zero, 1–50 lines, quantity 1–999. A cash payment is 1..balance; overpaying is refused. Discount lines (negative prices), voids and refunds are owner only; a void needs a reason and no payments; a refund needs a reason and is at most what was paid. Issued invoices cannot be edited. A database check refuses `paid > total`. |
| Concurrency | Every change to an invoice locks it (`select_for_update`). Numbers come from a locked per-facility, per-year counter: four invoices issued at the same moment get four different numbers (thread test). |
| Linked records | An invoice can only point to this facility's appointment, this lab's lab order, and a patient the facility has cared for; services must belong to the facility. |
| Wallet webhook | No session; HMAC-SHA256 over timestamp and body with `PAYMENT_WEBHOOK_SECRET`, compared in constant time; timestamps older than 5 minutes are refused (replay); no secret configured means every webhook is refused. Completing a payment is idempotent (a repeated webhook pays once). A wallet success after the invoice was paid in cash meanwhile is recorded as failed, never double counted. Unknown providers are 404. Throttled like sign-in. |
| Mock wallet | The confirm page exists only when `PAYMENT_MOCK_CONFIRM` is on (off by default, on in development); only the payer's account can confirm. With it off, starting a mock payment is refused, so production cannot create payments nobody can finish. |
| Reports | Counts and sums only, never names or medical text. Facility report views and exports are audited. Ranges are checked (at most 366 days). |
| Health statistics | Diagnoses counted as distinct patients per district, month and ICD-10 code; groups under 5 patients are hidden. Ranges are widened to whole months, so overlapping ranges cannot be subtracted to reveal a small group (test). |
| Excel | Text that a spreadsheet would run as a formula (`=`, `+`, `-`, `@`) is written as plain text (test). Sheets are right-to-left. |
| Audit | Drafts, issue, void, cash, refund, wallet start and wallet outcome are audited with ids and amounts only. |
| App | The invoices screen is behind the app lock and read live, never cached. |
| Dependencies | No new dependencies. `pip-audit` and `npm audit` report no known vulnerabilities. |

## Accepted risks / follow-ups

1. **No real wallet yet.** Only the mock wallet exists; real providers (for example Jawali, Floosak, Cash, ONE Cash) are added behind the same interface once the owner chooses them and supplies merchant accounts. Each will need its own signature check.
2. **Invoice lines can name services or tests** (for example a lab test), which says something about health. They are visible only to the facility's billing staff and the patient, like the lab order itself.
3. **Subscriptions are not enforced** in the pilot: an ended subscription shows a warning to the owner but nothing is blocked.
4. **Cash is trusted to the receptionist.** Every payment records who took it and is in the owner's report and the audit log; daily cash closing is a Phase 8 idea.
5. **Receipts are printed from the browser.** There is no tamper-proof PDF or tax number yet; Yemen e-invoicing rules were not in scope.
6. Earlier open items are unchanged (see the Phase 6 review).
