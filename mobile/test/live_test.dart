import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sehati_patient/auth/token_store.dart';
import 'package:sehati_patient/live/live_position.dart';
import 'package:sehati_patient/models/booking.dart';

import 'support/app_harness.dart';
import 'support/fake_backend.dart';
import 'support/fake_socket.dart';

Map<String, dynamic> position({
  String status = 'checked_in',
  int? ahead = 3,
  int? serving = 10,
  String queueStatus = 'open',
}) => {
  'queue_status': queueStatus,
  'status': status,
  'queue_number': 14,
  'serving_number': serving,
  'ahead': ahead,
  'wait_min': ahead == null ? null : ahead * 5,
  'wait_max': ahead == null ? null : ahead * 10,
};

Map<String, dynamic> todayQueueAppointment(String status) => {
  'id': 41,
  'kind': 'queue',
  'status': status,
  'date': isoDate(todayInAden()),
  'slot_start': null,
  'slot_end': null,
  'queue_number': 14,
  'source': 'app',
  'patient': {'id': 3, 'full_name': 'سارة محمد الشميري'},
  'doctor': {'id': 7, 'full_name': 'د. أنور ناجي الأغبري'},
  'facility': {
    'id': 1,
    'name': 'مجمع الأمل الطبي',
    'address': '',
    'landmark': '',
  },
  'service': null,
  'can_cancel': false,
  'created_at': '2026-12-11T09:00:00Z',
  'cancelled_at': null,
};

void main() {
  late Harness h;
  var appointmentReads = 0;
  var status = 'checked_in';

  setUp(() {
    h = Harness(
      tokens: const Tokens(access: 'a', refresh: 'r'),
    );
    appointmentReads = 0;
    status = 'checked_in';
    h.backend.reply('GET me/', 200, me);
    h.backend.reply('GET specialties/', 200, const <Object>[]);
    h.backend.reply('POST ws-ticket/', 200, {'ticket': 'one-time'});
    h.backend.on('GET appointments/41/', (_, _) {
      appointmentReads++;
      return FakeReply(200, todayQueueAppointment(status));
    });
  });

  testWidgets('polls with ETag when the WebSocket is blocked', (tester) async {
    final etags = <String?>[];
    var current = position();
    h.backend.on('GET appointments/41/live/', (request, _) {
      final sent = request.headers['If-None-Match'] as String?;
      etags.add(sent);
      final tag = '"${current['ahead']}"';
      if (sent == tag) return FakeReply(304, null, {'etag': tag});
      return FakeReply(200, current, {'etag': tag});
    });
    await h.pump(tester, location: '/appointments/41');
    expect(find.text('أمامك 3 مرضى'), findsOneWidget);
    expect(find.text('الانتظار المتوقع 15–30 دقيقة'), findsOneWidget);
    expect(find.text('يتحدّث كل بضع ثوانٍ'), findsOneWidget);
    expect(
      h.sockets.single.toString(),
      contains('/ws/appointments/41/?ticket=one-time'),
    );

    await tester.pump(const Duration(seconds: 15));
    await tester.pumpAndSettle();
    expect(etags.last, '"3"', reason: 'an unchanged queue costs a 304');

    current = position(ahead: 0);
    await tester.pump(const Duration(seconds: 15));
    await tester.pumpAndSettle();
    expect(find.text('أنت التالي، استعد'), findsOneWidget);
  });

  testWidgets('updates live over the WebSocket and reacts to being called', (
    tester,
  ) async {
    final socket = FakeSocket();
    h.socket = (_) => socket;
    h.backend.reply('GET appointments/41/live/', 200, position());
    await h.pump(tester, location: '/appointments/41');
    expect(find.text('تحديث مباشر'), findsOneWidget);
    final readsBefore = appointmentReads;

    socket.push({'type': 'position', ...position(ahead: 1, serving: 12)});
    await tester.pumpAndSettle();
    expect(find.text('أمامك مريض واحد'), findsOneWidget);
    expect(find.byKey(const Key('serving-number')), findsOneWidget);
    expect(find.text('12'), findsOneWidget);

    status = 'called';
    socket.push({
      'type': 'position',
      ...position(status: 'called', ahead: 0, serving: 14),
    });
    await tester.pumpAndSettle();
    expect(find.text('حان دورك، تفضل إلى غرفة الطبيب'), findsOneWidget);
    expect(
      appointmentReads,
      greaterThan(readsBefore),
      reason: 'the page refreshes its status',
    );
    expect(find.text('تم النداء'), findsOneWidget);
  });

  testWidgets('falls back to polling when the WebSocket drops', (tester) async {
    final socket = FakeSocket();
    h.socket = (_) => socket;
    h.backend.reply('GET appointments/41/live/', 200, position());
    await h.pump(tester, location: '/appointments/41');
    expect(find.text('تحديث مباشر'), findsOneWidget);
    await socket.drop();
    await tester.pumpAndSettle();
    expect(find.text('يتحدّث كل بضع ثوانٍ'), findsOneWidget);
  });

  testWidgets('no live card for past or finished visits', (tester) async {
    status = 'done';
    h.backend.reply('GET appointments/41/live/', 200, position(status: 'done'));
    await h.pump(tester, location: '/appointments/41');
    expect(find.byKey(const Key('live-card')), findsNothing);
  });

  test('socket address follows the API address', () {
    expect(
      liveSocketUri('https://api.sehati.ye', 41, 'abc').toString(),
      'wss://api.sehati.ye/ws/appointments/41/?ticket=abc',
    );
    expect(
      liveSocketUri('http://10.0.2.2:8000', 41, 'abc').toString(),
      'ws://10.0.2.2:8000/ws/appointments/41/?ticket=abc',
    );
  });
}
