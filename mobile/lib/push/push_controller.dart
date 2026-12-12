import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/api_error.dart';
import '../app/providers.dart';
import 'push_client.dart';

/// Replaced at start-up with the real client (see main.dart) and in tests with a fake.
final pushClientProvider = Provider<PushClient>((ref) => const NoPushClient());

/// Whether the patient wants push on this phone (Settings screen). Default on.
final pushEnabledProvider = NotifierProvider<PushEnabled, bool>(
  PushEnabled.new,
);

class PushEnabled extends Notifier<bool> {
  @override
  bool build() {
    Future.microtask(() async {
      final saved = await ref.read(settingsStoreProvider).read('push_enabled');
      if (saved == 'false' && ref.mounted) state = false;
    });
    return true;
  }

  Future<void> set(bool enabled) async {
    state = enabled;
    await ref.read(settingsStoreProvider).write('push_enabled', '$enabled');
    final registration = ref.read(pushRegistrationProvider);
    if (enabled) {
      await registration.register();
    } else {
      await registration.unregister();
    }
  }
}

/// Keeps the server's list of this phone's push id current.
class PushRegistration {
  PushRegistration(this._ref);

  final Ref _ref;
  String? _registered;
  StreamSubscription<String>? _ids;

  PushClient get _client => _ref.read(pushClientProvider);

  /// After sign-in (and on each app start while signed in).
  Future<void> register() async {
    if (!_client.available) return;
    // Read the stored choice directly: at app start the provider may not have loaded it yet.
    final saved = await _ref.read(settingsStoreProvider).read('push_enabled');
    if (saved == 'false') return;
    await _client.requestPermission();
    _ids ??= _client.onRegistered.listen(_send);
    await _client.register();
  }

  Future<void> _send(String id) async {
    try {
      await _ref.read(apiClientProvider).postJson('me/devices/', {
        'platform': _client.platform,
        'token': id,
      });
      _registered = id;
    } on ApiError {
      // Offline: sent again on the next start. SMS still covers this patient.
    }
  }

  /// Before logout, or when the patient turns notifications off.
  Future<void> unregister() async {
    unawaited(_ids?.cancel());
    _ids = null;
    final id = _registered;
    _registered = null;
    if (id != null) {
      final api = _ref.read(apiClientProvider);
      try {
        await api.guard(
          () => api.dio.delete<void>('me/devices/', data: {'token': id}),
        );
      } on ApiError {
        // The server also drops ids Firebase reports as gone.
      }
    }
    await _client.unregister();
  }
}

final pushRegistrationProvider = Provider<PushRegistration>(
  PushRegistration.new,
);
