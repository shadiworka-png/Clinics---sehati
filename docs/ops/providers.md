# Adding service providers

Sehati was built so that providers can be added later (owner's decision, 2026-12-12): SMS gateway, mobile wallets, push notifications, file storage and error tracking are all behind small interfaces and switched on by settings in `.env.prod`. None of their secrets go in the code or the repository.

| Provider | Needed for go-live? | Kind of change |
|---|---|---|
| SMS gateway | **Yes** (sign-in codes) | Settings only, for most gateways |
| Push (Firebase) | Recommended | Settings only |
| Error tracking | Recommended | Settings only |
| Off-site backup bucket | Recommended | Settings only |
| File storage (S3) | No (files stay on the server) | Settings only |
| Mobile wallets | No (cash works) | A small adapter per wallet, then settings |

## SMS gateway

Production refuses the development "console" provider, so nobody can sign in until a gateway is set.

Most Yemeni and international gateways take an HTTPS request with the number, the text and an API key. `HttpSMSProvider` sends that request from settings alone:

```ini
SMS_PROVIDER=apps.accounts.sms.HttpSMSProvider
SMS_HTTP_URL=https://gateway.example/api/send        # https only
SMS_HTTP_METHOD=POST                                 # or GET
SMS_HTTP_FORMAT=json                                 # json, form, or query
SMS_HTTP_FIELDS={"to": "{phone}", "text": "{message}", "sender": "Sehati"}
SMS_HTTP_HEADERS={"Authorization": "Bearer {api_key}"}
SMS_HTTP_API_KEY=<from the gateway>
SMS_HTTP_PHONE=e164                                  # +9677..., or intl (9677...), or local (7...)
```

`{phone}`, `{message}` and `{api_key}` are filled in for each message. Copy the field names from the gateway's documentation. Example for a gateway that wants `GET https://sms.example/send?user=..&pass=..&to=9677..&msg=..`:

```ini
SMS_HTTP_URL=https://sms.example/send
SMS_HTTP_METHOD=GET
SMS_HTTP_FIELDS={"user": "sehati", "pass": "{api_key}", "to": "{phone}", "msg": "{message}"}
SMS_HTTP_PHONE=intl
```

Test it: `dc up -d backend worker`, request a sign-in code for your own number on the site, and check `dc logs worker` for "SMS gateway failed". Ask the gateway for an Arabic (Unicode) sender name and for delivery to all Yemeni networks (Yemen Mobile, Sabafon, YOU, Y).

A gateway with an unusual API (for example a signed request) needs a small class with one method, `send(phone, message)`, next to `HttpSMSProvider` in `backend/apps/accounts/sms.py`, and `SMS_PROVIDER` pointing at it.

## Mobile wallets (Jawali, Floosak, ONE Cash, Cash, ...)

Today only the mock wallet exists (`PAYMENT_MOCK_CONFIRM` must stay `false` in production, which also turns the mock off). Patients pay cash at the facility. For each real wallet:

1. **Owner:** open a merchant account with the wallet and get the API documentation, test credentials and the webhook signing method.
2. **Developer:** add an adapter class in `backend/apps/billing/payments.py` with the same two methods as `MockWalletProvider`:
   - `start(payment, phone) -> reference`: ask the wallet to charge the patient's wallet number; return the wallet's reference.
   - `parse_webhook(headers, body) -> (reference, "succeeded" | "failed")`: check the wallet's signature (constant-time compare, timestamp window, as the mock does), then read the result.
   Give it a `name` (e.g. `"jawali"`) and an Arabic `label` (e.g. `"جوالي"`). Credentials come from new settings read from the environment.
3. Register it in `PAYMENT_PROVIDERS` in `backend/config/settings/base.py`: `{"jawali": "apps.billing.payments.JawaliProvider", ...}`.
4. Web (`web/src/components/billing/MyInvoices.tsx`) and app (`mobile/lib/billing/billing_service.dart`) send `provider: "mock"` today: show the wallets as choices and send the chosen name.
5. Give the wallet the webhook address `https://<domain>/api/v1/payments/webhook/<name>/`.
6. Tests: copy the mock wallet tests in `apps/billing/tests/test_billing.py` (signature, replay, idempotency, a payment that arrives after cash) for the new adapter. Then test with the wallet's sandbox before real money.

Everything else is already in place: invoices, receipts, the owner's report split by cash and wallet, idempotent completion, and refusing a wallet success when the invoice was meanwhile paid in cash.

## Push notifications (Firebase)

1. **Owner:** in the Firebase console of project `sehati-35187`, create a service account key (Project settings, Service accounts, Generate new private key).
2. On the server only, put the JSON text in `.env.prod` as `FCM_CREDENTIALS_JSON` (one line), with `FCM_PROJECT_ID=sehati-35187` and `PUSH_PROVIDER=apps.notifications.fcm.FCMPushProvider`. Never commit it, never paste it in chat.
3. The release APK needs `google-services.json` at build time (CI gets it from the GitHub secrets `FIREBASE_*`).

Notifications never carry medical details, only "you have a new result" style text.

## Error tracking

Create a project at sentry.io (free tier) or run GlitchTip (open source, same protocol) and set `SENTRY_DSN`. Reports hold the error, the stack (without variables), the path with ids masked and the user id; no bodies, query strings, headers, cookies, names or phone numbers (`backend/apps/core/monitoring.py`, tested).

## Off-site backups

Any S3-compatible bucket (Backblaze B2, Wasabi, Cloudflare R2, AWS S3):

```ini
BACKUP_RCLONE_REMOTE=offsite:<bucket>/sehati
OFFSITE_S3_PROVIDER=Other          # or AWS, Cloudflare, Wasabi...
OFFSITE_S3_ENDPOINT=https://...
OFFSITE_S3_ACCESS_KEY=...
OFFSITE_S3_SECRET_KEY=...
```

The copies are already encrypted with the owner's key, so the bucket provider cannot read them. Give the access key write rights to that bucket only.

## File storage

Uploads (licenses, medical files, lab reports) are encrypted by the app and kept on the server's `media` volume, which the nightly backup includes. To use an S3-compatible service instead, set `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY` and `S3_SECRET_KEY`, and copy the existing files across before switching.
