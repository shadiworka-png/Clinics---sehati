import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Small device preferences (e.g. notifications on/off). Kept across logins.
abstract class SettingsStore {
  Future<String?> read(String key);
  Future<void> write(String key, String value);
}

class SecureSettingsStore implements SettingsStore {
  const SecureSettingsStore([this._storage = const FlutterSecureStorage()]);

  final FlutterSecureStorage _storage;
  static const _prefix = 'setting.';

  @override
  Future<String?> read(String key) => _storage.read(key: '$_prefix$key');

  @override
  Future<void> write(String key, String value) =>
      _storage.write(key: '$_prefix$key', value: value);
}

class MemorySettingsStore implements SettingsStore {
  final Map<String, String> values = {};

  @override
  Future<String?> read(String key) async => values[key];

  @override
  Future<void> write(String key, String value) async => values[key] = value;
}
