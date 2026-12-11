import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sehati_patient/api/api_client.dart';
import 'package:sehati_patient/app/app.dart';
import 'package:sehati_patient/app/providers.dart';
import 'package:sehati_patient/auth/token_store.dart';
import 'package:sehati_patient/cache/cache_store.dart';
import 'package:sehati_patient/app/settings_store.dart';
import 'package:sehati_patient/live/live_position.dart';
import 'package:sehati_patient/push/push_controller.dart';
import 'package:sehati_patient/record/app_lock.dart';

import 'fake_backend.dart';
import 'fake_push.dart';
import 'fake_socket.dart';

const me = {
  'id': 7,
  'phone': '+967700000050',
  'full_name': 'سارة محمد الشميري',
};

class Harness {
  Harness({Tokens? tokens}) : store = MemoryTokenStore(tokens);

  final backend = FakeBackend();
  final MemoryTokenStore store;
  final cache = MemoryCacheStore();
  final settings = MemorySettingsStore();
  final push = FakePushClient();
  final biometrics = FakeBiometrics();
  final secure = FakeSecureScreen();

  /// WebSockets the app opened; by default they fail, so the app polls.
  final sockets = <Uri>[];
  LiveSocket Function(Uri uri) socket = (_) => FailingSocket();

  List<Override> get overrides => [
    tokenStoreProvider.overrideWithValue(store),
    cacheStoreProvider.overrideWithValue(cache),
    settingsStoreProvider.overrideWithValue(settings),
    pushClientProvider.overrideWithValue(push),
    biometricAuthProvider.overrideWithValue(biometrics),
    secureScreenProvider.overrideWithValue(secure),
    socketConnectorProvider.overrideWithValue((uri) {
      sockets.add(uri);
      return socket(uri);
    }),
    apiClientProvider.overrideWith(
      (ref) =>
          ApiClient(baseUrl: 'http://test', tokens: store, adapter: backend),
    ),
  ];

  /// Starts the app, optionally on [location] (e.g. '/doctors/7').
  Future<void> pump(WidgetTester tester, {String? location}) async {
    await tester.pumpWidget(
      ProviderScope(
        retry: noAutoRetry,
        overrides: overrides,
        child: const SehatiApp(),
      ),
    );
    await tester.pumpAndSettle();
    // Sign-in restore finishes in the last frame and can start more requests (e.g. the
    // next appointment); let those finish too.
    await tester.pump(const Duration(milliseconds: 50));
    await tester.pumpAndSettle();
    if (location != null) {
      GoRouter.of(tester.element(find.byType(Scaffold).first)).go(location);
      await tester.pumpAndSettle();
    }
  }
}

/// Scrolls the page's main list (not the day picker) until [finder] is on screen.
Future<void> scrollTo(WidgetTester tester, Finder finder) => tester
    .scrollUntilVisible(finder, 200, scrollable: find.byType(Scrollable).first);

class FakeBiometrics implements BiometricAuth {
  bool isAvailable = false;
  bool succeed = true;
  int prompts = 0;

  @override
  Future<bool> available() async => isAvailable;

  @override
  Future<bool> authenticate(String reason) async {
    prompts++;
    return succeed;
  }
}

/// Records FLAG_SECURE changes: true while a medical screen is open.
class FakeSecureScreen implements SecureScreen {
  final calls = <bool>[];
  bool get on => calls.isNotEmpty && calls.last;

  @override
  Future<void> set(bool on) async => calls.add(on);
}
