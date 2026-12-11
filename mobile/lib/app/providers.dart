import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/api_client.dart';
import '../auth/auth_controller.dart';
import '../auth/token_store.dart';
import 'config.dart';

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

/// Things to wipe on logout (the offline cache joins this in a later step).
final onLogoutProvider = Provider<Future<void> Function()>(
  (ref) => () async {},
);
