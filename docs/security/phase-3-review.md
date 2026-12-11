# Security review – Phase 3

Date: 2026-12-11. Scope: the Flutter patient app (`mobile/`), the FCM push sender and the public app-config endpoint.

## Controls in place (with tests)

| Area | Control |
|---|---|
| Who can use the app | Patients only. Staff, owners and admins (accounts that need two-factor) are told to use the web dashboard; the app never stores their tokens. |
| Tokens on the phone | Access and refresh tokens live in `flutter_secure_storage` (Android Keystore). They are refreshed once on a 401 through a queued interceptor; a failed refresh signs the patient out. Logout revokes the refresh token on the server, unregisters push and wipes tokens and cached data. |
| Cached data on the phone | Search results, profiles and the patient's own appointments are cached in the app's private storage for weak connections. No medical content exists in Phase 3. Android backup is disabled (`allowBackup=false`), so the cache and keystore entries are not copied to cloud backups. |
| Network | Release builds allow HTTPS only (network security config); cleartext is allowed only in debug builds and only to the emulator host and localhost. WebSockets use the Phase 2 one-time ticket, never the JWT in the URL. |
| Permissions | The app asks only for INTERNET and, on Android 13+, notifications. No location, contacts, camera or storage permissions. |
| External links | Only `https:` (update download page) and `tel:` (support) links can be opened, so a changed server value cannot open other schemes. |
| Server rules unchanged | The app uses the same REST API as the web; every permission is still checked by Django. The permission matrix covers the new `GET /api/v1/app/config/` (public, read-only, no data about users). |
| Push (FCM HTTP v1) | The service-account key comes only from `FCM_CREDENTIALS_JSON` or `FCM_CREDENTIALS_FILE`, never from the repository. The OAuth access token is kept in memory only, until a minute before it expires. Push texts carry no diagnosis or medical content; the data part holds only the appointment id and notification kind. Installation ids that Firebase reports as gone are deleted. Device ids are stored encrypted (Phase 2). |
| Forced update | A minimum version from the server blocks unsupported versions, also offline (last known answer), so a future security fix can be enforced. |
| Build | Release builds are minified and shrunk; one APK per CPU type, each under 20 MB (CI gate). `avoid_print` lint and no HTTP logging interceptor, so no tokens or personal data reach the device log. |

## Accepted risks / follow-ups

1. **No app lock yet** (owner decision 4): anyone holding an unlocked phone can see the patient's appointments. A PIN/fingerprint lock and `FLAG_SECURE` on medical screens come with medical records in Phase 4.
2. **The forced update is enforced by the app itself.** A modified app could skip it; the server must still reject anything unsafe. Server-side minimum version checks can be added if an old version ever needs to be cut off hard.
3. **Release signing key** is not created yet. CI builds are signed with the debug key and are for testing only; the real upload key is created and stored outside the repository before the first public release (Phase 8).
4. **Dart dependency audit**: there is no `pip-audit`/`npm audit` equivalent wired into CI for Dart packages yet. Dependencies are few and well known; add `osv-scanner` on `pubspec.lock` in Phase 8.
5. **Firebase project** belongs to the owner and is not created yet; until then push is off and SMS covers every notification.
6. **Earlier items stay open**: Phase 1 items 1–5 and Phase 2 items 1–3.
