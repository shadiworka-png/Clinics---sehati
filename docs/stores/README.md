# Publishing the patient app

One Flutter app (`mobile/`), one package name `ye.sehati.patient`, four store builds:

| Store | Build | Push | Package |
|---|---|---|---|
| Google Play | flavor `google` | Firebase (FCM) | `.aab` |
| Huawei AppGallery | flavor `huawei` | Huawei Push Kit | `.aab` (or `.apk`) |
| Apple App Store | iOS project `mobile/ios` | Firebase → APNs | `.ipa` (uploaded by CI) |
| HarmonyOS NEXT | not yet (see [harmonyos.md](harmonyos.md)) | | |

Store texts, graphics and privacy answers: [listing-ar.md](listing-ar.md).
Account deletion (required by Apple and Google): [../ops/account-deletion.md](../ops/account-deletion.md).

## How builds are made

- **Every push (CI):** both Android flavors as APKs (size-checked, Google build checked free of
  Huawei code). iOS unsigned build when iOS files change (`mobile-ios.yml`, macOS runner).
- **Store release (by hand):** GitHub → Actions → *Mobile store release* → Run workflow.
  It makes the signed Google Play AAB, the AppGallery AAB and APK, and archives, signs and
  uploads the iPhone build to App Store Connect (TestFlight). Download the Android files from the
  run's artifacts and upload them in each console.

Release builds use `--obfuscate`; the `symbols` folder in the artifacts is kept to read crash
stack traces.

## Secrets and variables (GitHub → Settings → Secrets and variables → Actions)

Never commit any of these, never paste them in chat.

| Name | Kind | Where it comes from | Step |
|---|---|---|---|
| `API_BASE_URL` | variable | live API address, `https://…` | A1 |
| `SEHATI_KEYSTORE_BASE64` | secret | upload key file, base64 | A3 |
| `SEHATI_KEYSTORE_PASSWORD`, `SEHATI_KEY_ALIAS`, `SEHATI_KEY_PASSWORD` | secret | chosen when making the key | A3 |
| `FIREBASE_API_KEY`, `FIREBASE_APP_ID`, `FIREBASE_PROJECT_ID`, `FIREBASE_SENDER_ID` | secret | Firebase console, Android app (already set) | |
| `FIREBASE_IOS_APP_ID` | secret | Firebase console → add iOS app `ye.sehati.patient` | C3 |
| `HUAWEI_APP_ID` | secret | AppGallery Connect → app → App information | B3 |
| `APPLE_TEAM_ID` | secret | developer.apple.com → Membership | C1 |
| `APP_STORE_CONNECT_KEY_ID`, `APP_STORE_CONNECT_ISSUER_ID`, `APP_STORE_CONNECT_KEY_P8` | secret | App Store Connect → Users and Access → Integrations → Keys (Admin role); P8 = file text | C4 |

Server (`.env.prod`, not GitHub): `HUAWEI_PUSH_PROVIDER=apps.notifications.hms.HMSPushProvider`,
`HMS_APP_ID`, `HMS_APP_SECRET` (AppGallery Connect → Project settings → App secret),
`STORE_REVIEW_PHONE`, `STORE_REVIEW_CODE`.

## A. Google Play

1. Live server with HTTPS and the web pages `/privacy` and `/delete-account` reachable; set the
   `API_BASE_URL` variable.
2. Google Play Console account (one-time 25 USD). An organization account needs a D-U-N-S
   number; a personal account must first run a closed test with at least 12 testers for 14 days.
3. Upload key: on any computer with Java,
   `keytool -genkeypair -v -keystore upload.jks -keyalg RSA -keysize 2048 -validity 10000 -alias sehati`,
   then `base64 -w0 upload.jks` (Windows: `certutil -encode`) into `SEHATI_KEYSTORE_BASE64`.
   Keep `upload.jks` and its passwords in two safe places. Use **Play App Signing** (Google
   keeps the real app key; a lost upload key can be reset).
4. Create the app, fill the store listing and *App content* forms from `listing-ar.md`, run the
   release workflow, upload `app-google-release.aab` to *Internal testing*, then closed testing,
   then production.

## B. Huawei AppGallery

1. HUAWEI Developer account (free), real-name verified (individual: ID + bank card; enterprise:
   business licence). Medical apps may be asked for an enterprise account or a licence.
2. AppGallery Connect → create project and app, package `ye.sehati.patient`, category Medical.
3. Enable **Push Kit** for the project. Copy the app's **App ID** into the `HUAWEI_APP_ID` secret
   and, on the server, `HMS_APP_ID` / `HMS_APP_SECRET`.
4. Add the SHA-256 fingerprint of the upload key (`keytool -list -v -keystore upload.jks`) in
   AppGallery Connect → Project settings (needed by Push Kit). If you use AppGallery app signing,
   add its fingerprint as well.
5. Run the release workflow, upload `app-huawei-release.aab`, fill listing, privacy and rating,
   submit for review (usually 3-5 working days).

## C. Apple App Store

No Mac is needed: CI archives and signs in the cloud with an App Store Connect API key.

1. Apple Developer Program, 99 USD/year. Health apps must be published by an organization
   (App Review Guideline 5.1.1(ix)), so enroll as an organization: legal entity, D-U-N-S number,
   a working website on the organization's domain and an email on that domain. Enrollment may not
   be available in every country; if it is refused for Yemen, the usual way is to publish through
   a legal entity registered in a supported country.
2. In Certificates, Identifiers & Profiles create the App ID `ye.sehati.patient` with the
   **Push Notifications** capability. Create an **APNs key** (.p8) and upload it in Firebase →
   Project settings → Cloud Messaging → Apple app configuration.
3. Firebase → add an iOS app with bundle id `ye.sehati.patient` → copy its App ID into
   `FIREBASE_IOS_APP_ID`.
4. App Store Connect → Users and Access → Integrations → App Store Connect API → generate a key
   with the **Admin** role (needed for cloud signing). Save Key ID, Issuer ID and the .p8 text as
   secrets, and your Team ID as `APPLE_TEAM_ID`.
5. App Store Connect → My Apps → new app (bundle id above, primary language Arabic).
6. Run the release workflow with *upload_ios* on. The build appears in TestFlight after Apple's
   processing (~15-30 min). Add screenshots (6.9-inch), privacy answers, review notes, submit
   (review usually 1-3 days).

## Versions

`version:` in `mobile/pubspec.yaml` is the version users see (keep `lib/app/version.dart` equal).
The build number must grow with every upload; the release workflow uses the run number unless
you type one.
