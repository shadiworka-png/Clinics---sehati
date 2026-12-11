# Security review – Phase 2

Date: 2026-12-11. Scope: public search, booking, live queues, notifications, WebSockets, offline front-desk sync, owner dashboard.

## Controls in place (with tests)

| Area | Control |
|---|---|
| Access control | Every new facility endpoint (queues, appointments, actions, sync, policy, dashboard) checks an active membership in *that* facility on the server. Front-desk actions need the receptionist role (or owner with `mfa=true`); a doctor only sees their own queue; the dashboard and booking rules are owner-only. The permission matrix gained 14 endpoints and still fails CI when a new route has no permission coverage. |
| Patient side | A patient can only book, view and cancel appointments for themselves or the family members they manage. Desk-side patient lookup only matches patients already linked to this facility, or a phone + name match; it never lists other facilities' patients. |
| Public endpoints | Search, doctor/clinic profiles, slots and the queue board are anonymous but read-only, limited to approved facilities, and return no patient data (the queue board shows numbers and counts only). Doctor phone numbers and licenses are never exposed. Anonymous rate limit 60/min per client IP. |
| Abuse of booking | One active booking per slot and per patient/doctor/day (database constraints), a booking window (14 days), cancellation cut-off (2 h), and 3 no-shows in 90 days block online booking at that facility for 30 days. Double booking is prevented by a row lock per doctor; a concurrent-booking test proves it. |
| Audit | Reading a facility's queues and appointments, every booking, cancellation, check-in, call, no-show and every offline sync batch are written to the append-only audit log. Metadata holds ids and actions only, no medical content. |
| Live updates (WebSocket) | Browsers get a single-use ticket valid 60 seconds from an authenticated endpoint; JWTs never appear in WebSocket URLs. The server re-checks the same permissions as the REST API when the socket opens (close codes 4401/4403). Origins must be in `CORS_ALLOWED_ORIGINS`/`ALLOWED_HOSTS`. Messages carry only "something changed" or the patient's own position. |
| Offline sync | Each operation has a client id and is applied at most once (unique constraint), so retries are safe. Operations are re-checked against current permissions and state when they arrive; times sent by the device are clamped to today and never later than the server's clock. Batches are capped at 500 operations. |
| Offline data on the device | The desk keeps today's queue (names and numbers, no medical content) in the browser's IndexedDB so it can work offline. It is cleared on logout and when access to the facility is lost. |
| Notifications | Push tokens are stored encrypted (Fernet) with a hash for lookup. SMS and push texts contain no diagnosis or medical content. Each notification kind is sent at most once per appointment and channel. |
| Web | CSP `connect-src` only adds the API's WebSocket origin. The service worker caches only the desk page and static assets, never API responses. |

## Accepted risks / follow-ups

1. **Queue board is public by queue id.** It shows only numbers, but ids are sequential. Acceptable for a waiting-room display; switch to random public ids if owners object.
2. **A device that stays logged in keeps today's queue offline.** Anyone holding the unlocked desk device can read names in the line. Mitigation: short desk sessions and a device lock policy at clinics; device-bound sessions in Phase 8.
3. **No limit on bookings across different doctors** by one account on one day (only per doctor). No-show blocking covers repeat abuse; a per-account daily cap can be added if misuse appears.
4. **Push provider** is a log/memory stub until the mobile app (Phase 7) picks FCM; SMS still goes to the dev console/file provider until the owner picks a Yemeni gateway.
5. **Phase 1 items 1–5 remain open** (SMS trust at first 2FA enrollment, inline-script CSP, duplicate merging, SMS gateway, production storage).
