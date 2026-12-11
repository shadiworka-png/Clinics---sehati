# Phase 2 – Search, Booking and Live Queue (MVP)

Status: **Approved 2026-12-11.** Owner accepted all seven proposed answers in section 7.

Goal: the core value for the Taiz pilot.
Done when: a patient can find a doctor, book, watch the queue move live and receive notifications, and the receptionist can run a full day offline and sync. Includes an end-to-end Playwright test of this flow.

## 1. Key design decisions (proposed)

1. **Two ways to see a doctor, one queue.** Each doctor has one queue per facility per day. A patient either books a *scheduled slot* (built from the doctor's working hours and the service duration) or *joins today's queue*. Scheduled patients enter the queue when they check in at the desk (see open question 1 for ordering).
2. **No double booking.** A database constraint allows one active booking per doctor per slot. Queue numbers come from a locked per-day counter, so two people can never get the same number.
3. **Waiting time estimate** = people ahead × the doctor's average consultation time (rolling average of the last 20 finished visits; the service duration until there is enough history). Shown as a range, e.g. "15–25 minutes".
4. **Live updates: WebSocket with polling fallback.** This adds **Django Channels** (with the Redis we already run) and runs Django under an ASGI server (uvicorn). It is an *addition* to the approved stack, not a replacement; the brief asks for WebSockets and this is Django's standard way. Phones on weak networks fall back to polling a tiny status endpoint (about 200 bytes, with ETag so unchanged answers cost almost nothing).
5. **Notifications** go through one service with two channels: Firebase push (mock in development, real in Phase 3 with the app) and SMS. Rule: push first; SMS when the patient has no app or the push fails; cancellations by the facility always go by SMS too (see open question 4).
6. **Receptionist books for walk-in, phone and WhatsApp patients.** Each booking records its source (app, web, desk, phone, WhatsApp). If the phone number belongs to an existing Sehati patient, the booking is attached to that patient so it appears in their account and they get the notifications; otherwise a facility patient record is created (duplicate detection from Phase 1 applies).
7. **Offline receptionist screen.** The dashboard becomes an installable web app (PWA). Today's queue is stored on the device (IndexedDB) and every action is saved locally first, with a unique id. When the connection returns, actions are sent in order to a sync endpoint that applies each one once only. Conflict rules:
   - What happened at the desk wins: check-in, call, done and no-show recorded offline are kept even if the patient cancelled online meanwhile.
   - Walk-ins registered offline get a temporary number on the device and their final number on sync; the screen shows the change.
   - Online bookings made while the desk was offline are added after sync and highlighted.
   - The device keeps working through power cuts and refreshes: nothing is lost until the server confirms it.
8. **Per-facility rules**: cancellation cut-off, no-show grace period, and a limit on no-shows before online booking is paused for that patient at that facility (desk booking still allowed). Bookings not checked in by the end of the day are marked no-show automatically (scheduled job; adds a Celery beat service).
9. **Arabic search** uses the Phase 1 normalized names plus PostgreSQL trigram matching, so small spelling differences ("عبد الله" / "عبدالله", missing hamza) still match. Search is public (no login), paginated, with small responses.

## 2. Data models (new app `booking`, plus additions)

| Model | Key fields |
|---|---|
| `FacilityPolicy` | facility, booking_window_days, cancel_cutoff_minutes, no_show_grace_minutes, max_no_shows, no_show_period_days, block_days |
| `DoctorQueue` | facility, doctor membership, date, status (open/paused/closed), last_number, current_appointment, avg_consult_seconds |
| `Appointment` | patient, facility, doctor membership, service, kind (scheduled/queue), date, slot_start, queue_number, status (booked/checked_in/called/in_consultation/done/cancelled/no_show), source, booked_by, cancelled_by, timestamps for each step, client_op_id |
| `QueueEvent` | appointment, action, actor, at, device_id, client_op_id (unique) – history and sync idempotency |
| `DeviceToken` | user, platform, token (encrypted), last_seen |
| `Notification` | user/patient, appointment, kind, channel (push/sms), status, attempts, sent_at |
| Additions | trigram indexes on normalized facility, doctor and specialty names; `Facility.location_note` (landmark text, common in Taiz addresses) |

## 3. API endpoints (`/api/v1/`)

Public: `GET search/doctors?q=&specialty=&district=&facility=&available_today=`, `GET search/facilities?q=&kind=&district=`, `GET public/facilities/{id}`, `GET public/doctors/{membership_id}` (profile, services, hours), `GET public/doctors/{id}/slots?date=`, `GET public/queues/{id}/status` (polling, ETag).

Patient: `POST appointments` (slot or queue, for self or a dependent), `GET me/appointments`, `POST appointments/{id}/cancel`, `GET appointments/{id}/live` (queue position + estimate), `POST me/devices` (push token), `WS /ws/appointments/{id}/` (ticket-authenticated).

Front desk (owner, receptionist): `GET facilities/{id}/queues?date=`, `POST facilities/{id}/appointments` (book on behalf, with source), `POST facilities/{id}/appointments/{a}/check-in|call|start|done|no-show|cancel`, `POST facilities/{id}/queues/{q}/next` (one tap: finish current, call next), `POST facilities/{id}/queues/{q}/open|pause|close`, `POST facilities/{id}/sync` (offline batch), `GET/PUT facilities/{id}/policy`, `GET facilities/{id}/dashboard?date=`, `WS /ws/facilities/{id}/queues/`.

Doctor: `GET facilities/{id}/doctors/{me}/queue` (own queue, read-only in Phase 2).

## 4. Screens (Arabic RTL, phone-first)

Patient (web, until the app in Phase 3): search with filters → doctor/facility profile → choose "book a time" or "join today's queue" → choose self or a family member → confirmation → **live queue page** ("أمامك 3 مرضى، الانتظار المتوقع 15–25 دقيقة") → my appointments (cancel).

Receptionist: today's queues by doctor with a large **"التالي"** button, check-in list, quick booking for walk-in/phone/WhatsApp (search by phone, add patient), offline banner with pending-sync count.

Owner: dashboard for a chosen day (bookings, queue length, no-shows, average wait), facility rules.

## 5. Tests

- Unit: slot generation from hours and service duration, ETA calculation, no-show rules, conflict resolution for each offline case.
- Concurrency: two patients booking the same slot at once (one wins), parallel queue joins (unique numbers), double tap on "next".
- API tests for every endpoint; the permission matrix extended to all new endpoints (patient can only see and cancel their own and their dependents' bookings; front desk only its facility).
- WebSocket tests (Channels test client): only the patient and the facility staff receive updates; polling returns the same data.
- Notification tests: push first, SMS fallback, "3 ahead" sent once, cancellation always by SMS.
- **E2E (Playwright)**: patient searches → books → receptionist checks in and taps "next" → patient's page updates live → notification recorded; then the receptionist goes offline (browser offline mode), runs check-ins/next/walk-ins, comes back online, and the server state matches.
- Fake Arabic seed data extended with bookings and queues.

## 6. Steps (one commit each, tests green before the next)

1. Search (trigram indexes, filters) and public profiles.
2. Facility policy, slot generation, booking and cancellation.
3. Queues: numbers, check-in, next, ETA; front-desk endpoints and booking on behalf.
4. Channels/ASGI, WebSocket and polling.
5. Notifications (push interface, SMS fallback), device tokens, Celery beat jobs (no-show, reminders).
6. Offline sync endpoint and conflict rules.
7. Web: patient search, profiles, booking, live queue, my appointments.
8. Web: receptionist queue screen with offline mode (PWA), owner dashboard and rules.
9. Permission matrix, E2E flow incl. offline day, seed data, security review, docs.

## 7. Owner decisions (2026-12-11: all defaults in brackets accepted)

1. **Queue order:** when a scheduled patient checks in, where do they go relative to walk-ins? [By appointment time: a 10:00 booking goes ahead of walk-ins who joined after 10:00. Late arrivals beyond the grace period join at the end.]
2. **How far ahead can patients book?** [14 days, changeable per facility.]
3. **Cancellation and no-show rules:** [cancel up to 2 hours before; 15-minute grace; 3 no-shows in 90 days pauses online booking at that facility for 30 days.]
4. **SMS cost:** SMS costs money per message. [SMS only when there is no app/push, plus always for facility cancellations and for bookings made by the desk for a patient without the app.]
5. **Remote queue joining:** anyone could join today's queue from home. [Allowed while the queue is open, one active queue place per patient per doctor; the facility can turn remote joining off.]
6. **WhatsApp:** [no WhatsApp integration in Phase 2; the desk records WhatsApp bookings with source "WhatsApp". A WhatsApp Business integration can come later.]
7. **Stack addition:** approve Django Channels + uvicorn for live updates? [Yes.]
