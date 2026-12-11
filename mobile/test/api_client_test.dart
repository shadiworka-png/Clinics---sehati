import 'package:flutter_test/flutter_test.dart';
import 'package:sehati_patient/api/api_client.dart';
import 'package:sehati_patient/api/api_error.dart';
import 'package:sehati_patient/auth/token_store.dart';

import 'support/fake_backend.dart';

void main() {
  late FakeBackend backend;
  late MemoryTokenStore store;
  late ApiClient api;
  var signedOut = 0;

  setUp(() {
    backend = FakeBackend();
    store = MemoryTokenStore(const Tokens(access: 'old', refresh: 'r1'));
    signedOut = 0;
    api = ApiClient(
      baseUrl: 'http://test/',
      tokens: store,
      adapter: backend,
      onSignedOut: () => signedOut++,
    );
  });

  test('sends the access token and the API base path', () async {
    backend.reply('GET me/', 200, {'id': 1});
    await api.getJson('me/');
    expect(backend.calls.single.uri.toString(), 'http://test/api/v1/me/');
    expect(backend.calls.single.headers['Authorization'], 'Bearer old');
  });

  test('refreshes an expired access token once and retries', () async {
    backend.on('GET me/', (request, _) {
      final ok = request.headers['Authorization'] == 'Bearer new';
      return FakeReply(ok ? 200 : 401, ok ? {'id': 1} : {'detail': 'expired'});
    });
    Map<String, dynamic>? sent;
    backend.on('POST auth/token/refresh/', (_, body) {
      sent = body;
      return const FakeReply(200, {'access': 'new', 'refresh': 'r2'});
    });
    expect(await api.getJson('me/'), {'id': 1});
    expect(sent, {'refresh': 'r1'});
    final saved = await store.read();
    expect(saved?.access, 'new');
    expect(saved?.refresh, 'r2');
    expect(backend.paths, ['GET me/', 'POST auth/token/refresh/', 'GET me/']);
  });

  test('a rejected refresh signs the user out', () async {
    backend.reply('GET me/', 401, {'detail': 'expired'});
    backend.reply('POST auth/token/refresh/', 401, {'detail': 'blacklisted'});
    await expectLater(
      api.getJson('me/'),
      throwsA(isA<ApiError>().having((e) => e.status, 'status', 401)),
    );
    expect(await store.read(), isNull);
    expect(signedOut, 1);
  });

  test(
    'no network keeps the session (the phone may just be offline)',
    () async {
      backend.offline = true;
      await expectLater(
        api.getJson('me/'),
        throwsA(isA<ApiError>().having((e) => e.offline, 'offline', true)),
      );
      expect(await store.read(), isNotNull);
      expect(signedOut, 0);
    },
  );

  test('unauthenticated calls carry no token', () async {
    backend.reply('POST auth/otp/request/', 202, {'detail': 'ok'});
    await api.postJson('auth/otp/request/', {'phone': '777123456'}, false);
    expect(backend.calls.single.headers['Authorization'], isNull);
  });

  test('server messages are kept in Arabic, field errors included', () {
    final detail = ApiError.fromBody(429, {
      'code': 'locked',
      'detail': 'تم إيقاف المحاولات مؤقتًا',
    });
    expect(detail.code, 'locked');
    expect(detail.message, 'تم إيقاف المحاولات مؤقتًا');
    final field = ApiError.fromBody(400, {
      'phone': ['رقم غير صالح'],
    });
    expect(field.message, 'رقم غير صالح');
    expect(field.fields?['phone'], ['رقم غير صالح']);
  });
}
