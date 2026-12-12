# Account deletion

Google Play and the App Store require that a user can delete their account from inside the app,
and Google Play also wants a web page that explains how. Sehati does both:

- **App:** حسابي → حذف حسابي → confirm. It calls `POST /api/v1/me/deletion-request/`.
- **Web:** `/delete-account` explains the same steps and the support-phone route.

## What happens at once

The request is saved (`DeletionRequest`, status *pending*), the account is deactivated, every
refresh token is blacklisted, push devices are removed, and an audit entry
`user.deletion_requested` is written. The person can no longer sign in.

## What staff do within 30 days

1. Open the Django admin → *Deletion requests* → pending ones.
2. For each: remove personal data that the law does not require facilities to keep (name,
   family members the account manages that have no visits, devices). Visits, lab results,
   prescriptions and invoices stay with the facilities for the legal retention period.
3. Mark the request *done* with the date.

A request by phone (no app) is handled the same way after the caller proves the number with a
login code.
