# Phase 3 – Patient Mobile App

Status: **Approved 2026-12-11.** Owner accepted all six proposed answers in section 6.

Goal: an Android app for patients.
Done when: the full Phase 2 patient flow (find a doctor, book or join today's queue, watch the queue move live, receive notifications, family members) works in the app on a low-end Android emulator.

## 1. Key design decisions (proposed)

1. **Flutter, Android first, in `mobile/`.** Current stable Flutter and Dart, Arabic only, right-to-left everywhere. Minimum Android 8.0 (API 26), as the brief asks. iOS is not built in this phase.
2. **The app talks to the same API as the web.** No new business logic on the server: search, booking, cancellation, live position, family members and devices already exist from Phases 1–2. The app sends its token in the `Authorization` header (the web keeps tokens in server cookies instead).
3. **Small app (< 20 MB).** We build one APK per phone type (ARM 32-bit and ARM 64-bit), shrink code, and bundle only the Arabic font weights we use. CI fails if any APK passes 20 MB. Expected size is about 8–12 MB.
4. **Few, well-known packages:** `dio` (HTTP), `flutter_riverpod` (state), `go_router` (screens), `flutter_secure_storage` (tokens, in the Android Keystore), `web_socket_channel` (live queue), `firebase_messaging` (push), `connectivity_plus`, and Flutter's own Arabic translation files (`.arb`). All UI text comes from the translation file, none in code.
5. **Weak connections:**
   - Results the patient already saw (search results, doctor and clinic pages, my appointments, family members, profile) are cached on the phone and shown at once, then refreshed in the background. The screen says when data is from the cache ("آخر تحديث قبل 5 دقائق").
   - Requests retry with backoff and short timeouts; responses are compressed; lists are paged.
   - The live queue uses the WebSocket and falls back to the 200-byte status check with ETag every 15 seconds, the same as the web.
   - Booking and cancelling need a connection (the server must confirm the place). If the network drops mid-request, the app re-checks "my appointments" before allowing a retry, so a booking is never made twice.
6. **Sign-in:** phone + SMS code, same rules and limits as the web. Patients only: staff, owners and admins are told to use the web dashboard. Tokens are refreshed automatically; logout clears tokens and the cache.
7. **Push notifications (Firebase Cloud Messaging):** the backend gets a real FCM sender (HTTP v1 API) behind the Phase 2 push interface. The SMS fallback stays as is. Notification texts carry no medical details. Tapping a notification opens that appointment's live page.
8. **Forced update:** a tiny public endpoint returns the minimum supported app version, so a future security fix can require an update.
9. **Testing on a low-end phone:** widget and unit tests for every screen and the cache/retry logic, plus an integration test of the full patient flow that runs on an **Android 8 emulator with 1 GB RAM** in GitHub Actions against a real backend with demo data. (This sandbox has no hardware virtualization, so the emulator runs in CI; screenshots come from the CI run.)

## 2. Backend additions

| Item | Detail |
|---|---|
| `FCMPushProvider` | Sends through FCM HTTP v1 with a service-account key from an environment variable. Removes tokens FCM reports as invalid. Mock stays the default in development and tests. |
| `GET /api/v1/app/config` | Public: minimum and latest app version, support phone. |
| Login guard | Mobile sign-in accepts patient accounts only (a clear Arabic message for staff). |
| Tests | Provider tests with a fake FCM server, config endpoint, permission matrix entries. |

## 3. Screens (Arabic RTL, large touch targets, works at 360 px wide)

1. Welcome → phone number → SMS code (auto-filled when Android allows) → name on first sign-up.
2. Home: search box, specialties, "my next appointment" card with live position.
3. Search results with filters (specialty, district, available today).
4. Doctor page: clinic, hours, services and prices in YER, "book a time" or "join today's queue", for me or a family member.
5. Confirmation → **live queue page** ("أمامك 3 مرضى، الانتظار المتوقع 15–25 دقيقة"), which updates live.
6. My appointments (upcoming and past, cancel within the rules).
7. Family members (add, edit) and my profile.
8. Settings: notifications on/off, logout, app version.

## 4. Tests

- Unit: cache freshness and fallback, retry rules, "no double booking after a dropped connection", token refresh, version check.
- Widget tests for each screen in RTL, including 360 px width and large system font.
- Integration test on the Android 8 emulator (1 GB RAM): sign in → search → book for a child → desk calls "next" (driven through the API) → live page updates → push notification received (mock) → cancel another booking.
- Backend: FCM provider, config endpoint, permission matrix.
- CI: `flutter analyze`, formatting, tests, APK size check (< 20 MB per APK), emulator test.

## 5. Steps (one commit each, tests green before the next)

1. Flutter project skeleton: RTL, Arabic font and translations, theme matching the web, CI job (analyze, test, size check).
2. API client, secure token storage, OTP sign-in and sign-out.
3. Search, doctor and clinic pages, with the offline cache.
4. Booking (time or queue, self or family), my appointments, cancellation.
5. Live queue page (WebSocket + polling fallback).
6. Backend FCM provider and app config endpoint; app push registration and notification taps.
7. Family members, profile, settings, forced-update screen.
8. Emulator integration test in CI, security review, README and CHANGELOG, screenshots.

## 6. Owner decisions (2026-12-11: all defaults in brackets accepted)

1. **Firebase account:** real push needs a Firebase project owned by you (free). You create it with your Google account and send me two files privately; I give exact steps. [Until then the app works with SMS and the live page only; real push is switched on as soon as the files arrive.]
2. **How patients get the app:** Google Play, or a direct APK download (common in Yemen when Play is slow or blocked)? [Build both formats now; decide the store listing in Phase 8.]
3. **App name and ID:** shown name "صحتي", Android ID `ye.sehati.patient`. The ID cannot change after the first public release. [As proposed.]
4. **App lock:** ask for a PIN or fingerprint when opening the app? [Not in Phase 3, because the app holds only appointments. Add it in Phase 4 when medical records arrive.]
5. **Digits** (SPEC open question 4): [Western digits 0–9, as on the web.]
6. **Who can use the app:** [Patients only in Phase 3; staff keep using the web dashboard.]
