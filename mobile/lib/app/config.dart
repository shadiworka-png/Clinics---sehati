/// This app's version; kept equal to `version:` in pubspec.yaml (a test checks it).
const appVersion = '0.1.0';

/// Build-time settings, passed with `--dart-define`.
class AppConfig {
  const AppConfig._();

  /// Base URL of the Sehati API, without the `/api/v1` suffix.
  /// The Android emulator reaches the host machine at 10.0.2.2.
  static const apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000',
  );
}
