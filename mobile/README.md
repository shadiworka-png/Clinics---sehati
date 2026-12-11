# Sehati patient app

Flutter app for patients, Android 8.0+ (API 26), Arabic and right-to-left only.
Plan: [`docs/plans/phase-3.md`](../docs/plans/phase-3.md).

## Run

Needs Flutter 3.50 (stable) and the Android SDK. Start the backend first (see the root README).

```bash
cd mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000   # Android emulator → your computer
```

On a real phone on the same Wi-Fi, use your computer's address instead of `10.0.2.2`.
Release builds only allow HTTPS.

## Checks (same as CI)

```bash
dart format --output=none --set-exit-if-changed lib test
flutter analyze
flutter test
flutter build apk --release --split-per-abi --target-platform android-arm,android-arm64   # each APK < 20 MB
```

## Notes

- All text is in `lib/l10n/app_ar.arb`; never write Arabic text in code.
- Colors and font match the web (`lib/app/theme.dart`). The IBM Plex Sans Arabic font is subset to Arabic and basic Latin (SIL Open Font License, `assets/fonts/OFL.txt`).
- Release signing reads `android/key.properties` or the `SEHATI_KEYSTORE*` environment variables; keystores are never committed.
