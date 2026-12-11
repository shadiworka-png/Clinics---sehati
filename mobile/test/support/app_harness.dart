import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:sehati_patient/api/api_client.dart';
import 'package:sehati_patient/app/app.dart';
import 'package:sehati_patient/app/providers.dart';
import 'package:sehati_patient/auth/token_store.dart';

import 'fake_backend.dart';

const me = {
  'id': 7,
  'phone': '+967700000050',
  'full_name': 'سارة محمد الشميري',
};

class Harness {
  Harness({Tokens? tokens}) : store = MemoryTokenStore(tokens);

  final backend = FakeBackend();
  final MemoryTokenStore store;

  List<Override> get overrides => [
    tokenStoreProvider.overrideWithValue(store),
    apiClientProvider.overrideWith(
      (ref) =>
          ApiClient(baseUrl: 'http://test', tokens: store, adapter: backend),
    ),
  ];

  Future<void> pump(WidgetTester tester) async {
    await tester.pumpWidget(
      ProviderScope(overrides: overrides, child: const SehatiApp()),
    );
    await tester.pumpAndSettle();
  }
}
