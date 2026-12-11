import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sehati_patient/auth/token_store.dart';
import 'package:sehati_patient/models/booking.dart';

import 'support/app_harness.dart';
import 'support/directory_data.dart';
import 'support/fake_backend.dart';

Map<String, dynamic> appointment({
  int id = 41,
  String kind = 'scheduled',
  String status = 'booked',
  String? date,
  String? slot = '09:00',
  int? number,
  int patientId = 3,
  String patientName = 'سارة محمد الشميري',
  bool canCancel = true,
}) => {
  'id': id,
  'kind': kind,
  'status': status,
  'date': date ?? isoDate(todayInAden()),
  'slot_start': kind == 'queue' ? null : slot,
  'slot_end': null,
  'queue_number': number,
  'source': 'app',
  'patient': {'id': patientId, 'full_name': patientName},
  'doctor': {'id': 7, 'full_name': 'د. منى أحمد العبسي'},
  'facility': {
    'id': 1,
    'name': 'مجمع الأمل الطبي',
    'address': 'شارع جمال',
    'landmark': '',
  },
  'service': null,
  'can_cancel': canCancel,
  'created_at': '2026-12-11T09:00:00Z',
  'cancelled_at': null,
};

void main() {
  late Harness h;

  setUp(() {
    h = Harness(
      tokens: const Tokens(access: 'a', refresh: 'r'),
    );
    h.backend.reply('GET me/', 200, me);
    h.backend.reply('GET specialties/', 200, specialties);
    h.backend.reply('POST ws-ticket/', 200, {'ticket': 't'});
    h.backend.reply('GET appointments/41/live/', 200, {
      'queue_status': 'open',
      'status': 'booked',
      'queue_number': 13,
      'serving_number': 10,
      'ahead': 2,
      'wait_min': 10,
      'wait_max': 20,
    });
    h.backend.reply('GET public/doctors/7/', 200, doctorProfile);
    h.backend.reply('GET public/doctors/7/slots/', 200, {
      'date': isoDate(todayInAden()),
      'minutes': 15,
      'slots': [
        {'start': '08:45', 'end': '09:00', 'available': false},
        {'start': '09:00', 'end': '09:15', 'available': true},
      ],
    });
    h.backend.reply(
      'GET me/dependents/',
      200,
      page([
        {
          'id': 9,
          'full_name': 'يوسف عبدالله',
          'relationship': 'ابن',
          'date_of_birth': '2020-01-01',
          'sex': 'M',
        },
      ]),
    );
  });

  testWidgets('book a time for a child, then see it in my appointments', (
    tester,
  ) async {
    Map<String, dynamic>? sent;
    h.backend.on('POST appointments/', (_, body) {
      sent = body;
      return FakeReply(
        201,
        appointment(patientId: 9, patientName: 'يوسف عبدالله'),
      );
    });
    h.backend.reply(
      'GET appointments/41/',
      200,
      appointment(patientId: 9, patientName: 'يوسف عبدالله'),
    );
    h.backend.reply(
      'GET me/appointments/',
      200,
      page([appointment(patientId: 9, patientName: 'يوسف عبدالله')]),
    );

    await h.pump(tester, location: '/doctors/7');
    expect(
      find.byKey(const Key('slot-08:45')),
      findsNothing,
      reason: 'taken times are hidden',
    );
    await tester.tap(find.byKey(const Key('slot-09:00')));
    await tester.pumpAndSettle();
    await scrollTo(tester, find.byKey(const Key('for-whom')));
    await tester.tap(find.byKey(const Key('for-whom')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('يوسف عبدالله (ابن)').last);
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.byKey(const Key('confirm-booking')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('confirm-booking')));
    await tester.pumpAndSettle();

    expect(sent, {
      'kind': 'scheduled',
      'doctor': 7,
      'source': 'app',
      'patient': 9,
      'date': isoDate(todayInAden()),
      'slot_start': '09:00',
    });
    expect(find.text('تم الحجز بنجاح'), findsOneWidget);
    expect(find.text('المريض: يوسف عبدالله'), findsOneWidget);
  });

  testWidgets('join today\'s queue', (tester) async {
    Map<String, dynamic>? sent;
    h.backend.on('POST appointments/', (_, body) {
      sent = body;
      return FakeReply(201, appointment(kind: 'queue', number: 13));
    });
    h.backend.reply(
      'GET appointments/41/',
      200,
      appointment(kind: 'queue', number: 13),
    );
    await h.pump(tester, location: '/doctors/7');
    await tester.tap(find.text('طابور اليوم'));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.byKey(const Key('confirm-booking')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('confirm-booking')));
    await tester.pumpAndSettle();
    expect(sent?['kind'], 'queue');
    expect(sent?.containsKey('slot_start'), isFalse);
    expect(find.textContaining('رقمك 13'), findsOneWidget);
  });

  testWidgets('a dropped connection does not lead to a double booking', (
    tester,
  ) async {
    var posts = 0;
    h.backend.on('POST appointments/', (request, _) {
      posts++;
      throw StateError('connection reset');
    });
    h.backend.reply('GET me/appointments/', 200, page([appointment()]));
    h.backend.reply('GET appointments/41/', 200, appointment());
    await h.pump(tester, location: '/doctors/7');
    await tester.tap(find.byKey(const Key('slot-09:00')));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.byKey(const Key('confirm-booking')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('confirm-booking')));
    await tester.pumpAndSettle();
    expect(posts, 1);
    expect(
      find.text('تم الحجز بنجاح'),
      findsOneWidget,
      reason: 'the booking the server made is found',
    );
  });

  testWidgets('server rules are shown in Arabic (e.g. a taken time)', (
    tester,
  ) async {
    h.backend.reply('POST appointments/', 400, {
      'detail': 'هذا الوقت محجوز. اختر وقتًا آخر',
      'code': 'slot_taken',
    });
    await h.pump(tester, location: '/doctors/7');
    await tester.tap(find.byKey(const Key('slot-09:00')));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.byKey(const Key('confirm-booking')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('confirm-booking')));
    await tester.pumpAndSettle();
    expect(find.text('هذا الوقت محجوز. اختر وقتًا آخر'), findsOneWidget);
  });

  testWidgets('signed-out visitors are asked to sign in to book', (
    tester,
  ) async {
    h = Harness();
    h.backend.reply('GET specialties/', 200, specialties);
    h.backend.reply('GET public/doctors/7/', 200, doctorProfile);
    h.backend.reply('GET public/doctors/7/slots/', 200, {
      'date': '',
      'minutes': 15,
      'slots': <Object>[],
    });
    await h.pump(tester, location: '/doctors/7');
    await tester.ensureVisible(find.byKey(const Key('login-to-book')));
    await tester.tap(find.byKey(const Key('login-to-book')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('phone')), findsOneWidget);
  });

  testWidgets('my appointments needs sign-in', (tester) async {
    h = Harness();
    h.backend.reply('GET specialties/', 200, specialties);
    await h.pump(tester);
    await tester.tap(find.byKey(const Key('tab-appointments')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('phone')), findsOneWidget);
  });

  testWidgets('cancel a booking from my appointments', (tester) async {
    var cancelled = false;
    h.backend.on('GET me/appointments/', (request, _) {
      final past = request.uri.queryParameters['when'] == 'past';
      final rows = past
          ? [if (cancelled) appointment(status: 'cancelled', canCancel: false)]
          : [if (!cancelled) appointment()];
      return FakeReply(200, page(rows));
    });
    h.backend.on('GET appointments/41/', (_, _) {
      return FakeReply(
        200,
        appointment(
          status: cancelled ? 'cancelled' : 'booked',
          canCancel: !cancelled,
        ),
      );
    });
    h.backend.on('POST appointments/41/cancel/', (_, _) {
      cancelled = true;
      return FakeReply(200, appointment(status: 'cancelled', canCancel: false));
    });
    await h.pump(tester);
    await tester.tap(find.byKey(const Key('tab-appointments')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('appointment-41')));
    await tester.pumpAndSettle();
    await scrollTo(tester, find.byKey(const Key('cancel-booking')));
    await tester.tap(find.byKey(const Key('cancel-booking')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('cancel-yes')));
    await tester.pumpAndSettle();
    expect(cancelled, isTrue);
    expect(find.byKey(const Key('cancel-booking')), findsNothing);
    expect(find.text('ملغى'), findsOneWidget);
    await tester.binding.handlePopRoute();
    await tester.pumpAndSettle();
    expect(
      find.byKey(const Key('appointment-41')),
      findsNothing,
      reason: 'upcoming list refreshed',
    );
  });
}
