import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/api_client.dart';
import '../auth/auth_controller.dart';
import '../auth/token_store.dart';
import '../cache/cache_store.dart';
import 'config.dart';
import 'settings_store.dart';

/// Overridden in tests with [MemoryTokenStore].
final tokenStoreProvider = Provider<TokenStore>((ref) => SecureTokenStore());

final apiClientProvider = Provider<ApiClient>(
  (ref) => ApiClient(
    baseUrl: AppConfig.apiBaseUrl,
    tokens: ref.watch(tokenStoreProvider),
  ),
);

final authProvider = NotifierProvider<AuthController, AuthState>(
  AuthController.new,
);

/// Overridden in tests with [MemorySettingsStore].
final settingsStoreProvider = Provider<SettingsStore>(
  (ref) => const SecureSettingsStore(),
);

/// Overridden in tests with [MemoryCacheStore].
final cacheStoreProvider = Provider<CacheStore>((ref) => FileCacheStore());

/// Things to wipe on logout: nothing about the patient stays on a shared phone.
/// The app-lock PIN goes too, so the next person on the phone sets their own.
final onLogoutProvider = Provider<Future<void> Function()>(
  (ref) => () async {
    await ref.read(cacheStoreProvider).clear();
    await ref.read(settingsStoreProvider).write('lock.pin', '');
  },
);

/// Riverpod would retry failed providers on its own with growing delays, leaving screens on
/// a spinner. Screens here show the error with a retry button instead.
Duration? noAutoRetry(int retryCount, Object error) => null;
