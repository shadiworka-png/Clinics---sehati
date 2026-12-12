import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sehati_patient/push/hms_push_client.dart';
import 'package:sehati_patient/push/push_client.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const channel = MethodChannel('sehati/hms_push-test');
  late List<String> calls;
  late StreamController<Object?> events;
  late HmsPushClient client;

  setUp(() {
    calls = [];
    events = StreamController<Object?>.broadcast();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(channel, (call) async {
          calls.add(call.method);
          switch (call.method) {
            case 'requestPermission':
              return true;
            case 'initialMessage':
              return {'appointment': '41', 'kind': 'your_turn'};
          }
          return null;
        });
    client = HmsPushClient.forTest(channel, events.stream);
  });

  test('reports itself as huawei so the server uses Push Kit', () {
    expect(client.platform, 'huawei');
    expect(client.available, isTrue);
  });

  test('tokens, messages and taps arrive from the native events', () async {
    final tokens = <String>[];
    final shown = <PushMessage>[];
    final opened = <PushMessage>[];
    client.onRegistered.listen(tokens.add);
    client.onForeground.listen(shown.add);
    client.onOpened.listen(opened.add);

    await client.register();
    events
      ..add({'type': 'token', 'token': ''})
      ..add({'type': 'token', 'token': 'hms-abc'})
      ..add({
        'type': 'message',
        'appointment': '41',
        'kind': 'three_ahead',
        'title': 'اقترب دورك',
        'body': 'أمامك ٣',
      })
      ..add({'type': 'opened', 'appointment': '42', 'kind': 'your_turn'})
      ..add('noise');
    await pumpEventQueue();

    expect(calls, ['register']);
    expect(tokens, ['hms-abc']);
    expect(shown.single.appointmentId, 41);
    expect(shown.single.title, 'اقترب دورك');
    expect(opened.single.appointmentId, 42);
    expect(opened.single.kind, 'your_turn');
  });

  test('permission and the starting notification come from native', () async {
    expect(await client.requestPermission(), isTrue);
    final first = await client.initialMessage();
    expect(first?.appointmentId, 41);
  });

  test('without the native side the app falls back to no push', () async {
    expect(await HmsPushClient.start(), isA<NoPushClient>());
  });
}
