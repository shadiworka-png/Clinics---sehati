import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sehati_patient/account/update_gate.dart';
import 'package:sehati_patient/auth/token_store.dart';
import 'package:sehati_patient/models/booking.dart';

import 'support/app_harness.dart';
import 'support/directory_data.dart';
import 'support/fake_backend.dart';

const profile = {
  'id': 3,
  'full_name': 'سارة محمد الشميري',
  'date_of_birth': '1994-05-02',
  'sex': 'female',
  'phone': '+967700000050',
  'relationship': '',
  'created_at': '2026-12-01T09:00:00Z',
};

Map<String, dynamic> member(int id, String name, String relationship) => {
  'id': id,
  'full_name': name,
  'date_of_birth': '2019-02-10',
  'sex': 'male',
  'phone': '',
  'relationship': relationship,
  'created_at': '2026-12-01T09:00:00Z',
};

void main() {
  late Harness h;

  setUp(() {
    h = Harness(
      tokens: const Tokens(access: 'a', refresh: 'r'),
    );
    h.backend.reply('GET me/', 200, me);
    h.backend.reply('GET specialties/', 200, specialties);
    h.backend.reply('GET me/patient/', 200, profile);
    h.backend.reply('GET me/dependents/', 200, const <Object>[]);
    h.backend.reply('POST me/devices/', 201);
  });

  Future<void> openAccount(WidgetTester tester) async {
    await h.pump(tester);
    await tester.tap(find.byKey(const Key('tab-account')));
    await tester.pumpAndSettle();
  }

  Future<void> fillForm(
    WidgetTester tester, {
    String? name,
    String? birth,
    String? sex,
    String? relationship,
  }) async {
    if (name != null) {
      await tester.enterText(find.byKey(const Key('patient-name')), name);
    }
    if (birth != null) {
      await tester.enterText(find.byKey(const Key('patient-birth')), birth);
    }
    if (sex != null) await tester.tap(find.byKey(Key('sex-$sex')));
    if (relationship != null) {
      await tester.enterText(
        find.byKey(const Key('patient-relationship')),
        relationship,
      );
    }
    await tester.pumpAndSettle();
  }

  Future<void> save(WidgetTester tester) async {
    await scrollTo(tester, find.byKey(const Key('patient-save')));
    await tester.tap(find.byKey(const Key('patient-save')));
    await tester.pumpAndSettle();
  }

  testWidgets('account tab shows the patient, settings and app version', (
    tester,
  ) async {
    await openAccount(tester);
    expect(find.text('سارة محمد الشميري'), findsOneWidget);
    expect(find.byKey(const Key('notifications-switch')), findsOneWidget);
    await tester.scrollUntilVisible(
      find.text('إصدار التطبيق 0.1.0'),
      200,
      scrollable: find.byType(Scrollable).last,
    );
    expect(find.text('إصدار التطبيق 0.1.0'), findsOneWidget);
    expect(
      find.text('لم تكمل ملفك بعد. تحتاجه العيادة عند الحجز.'),
      findsNothing,
    );
  });

  testWidgets('a new patient fills in their profile', (tester) async {
    h.backend.reply('GET me/patient/', 404, {'detail': 'غير موجود'});
    Map<String, dynamic>? sent;
    h.backend.on('PUT me/patient/', (_, body) {
      sent = body;
      h.backend.reply('GET me/patient/', 200, profile);
      return const FakeReply(200, profile);
    });
    await openAccount(tester);
    expect(
      find.text('لم تكمل ملفك بعد. تحتاجه العيادة عند الحجز.'),
      findsOneWidget,
    );

    await tester.tap(find.byKey(const Key('open-profile')));
    await tester.pumpAndSettle();
    await save(tester);
    expect(find.text('اكتب اسمك الكامل'), findsOneWidget);
    expect(find.text('اكتب التاريخ بالشكل 2015-03-21'), findsOneWidget);
    expect(find.text('اختر الجنس'), findsOneWidget);
    expect(sent, isNull);

    await fillForm(
      tester,
      name: 'سارة محمد الشميري',
      birth: '1994-05-02',
      sex: 'female',
    );
    await save(tester);
    expect(sent, {
      'full_name': 'سارة محمد الشميري',
      'date_of_birth': '1994-05-02',
      'sex': 'female',
    });
    expect(find.text('تم الحفظ'), findsOneWidget);
    expect(find.byKey(const Key('open-profile')), findsOneWidget);
    expect(
      find.text('لم تكمل ملفك بعد. تحتاجه العيادة عند الحجز.'),
      findsNothing,
    );
  });

  testWidgets('server field errors show under the field', (tester) async {
    h.backend.reply('PUT me/patient/', 400, {
      'date_of_birth': ['تاريخ الميلاد غير صحيح'],
    });
    await openAccount(tester);
    await tester.tap(find.byKey(const Key('open-profile')));
    await tester.pumpAndSettle();
    expect(find.text('سارة محمد الشميري'), findsOneWidget);
    await fillForm(tester, birth: '1899-01-01');
    await save(tester);
    expect(find.text('تاريخ الميلاد غير صحيح'), findsOneWidget);
  });

  testWidgets('a future birth date is refused before sending', (tester) async {
    var puts = 0;
    h.backend.on('PUT me/patient/', (_, _) {
      puts++;
      return const FakeReply(200, profile);
    });
    await openAccount(tester);
    await tester.tap(find.byKey(const Key('open-profile')));
    await tester.pumpAndSettle();
    final nextYear = todayInAden().year + 1;
    await fillForm(tester, birth: '$nextYear-01-01');
    await save(tester);
    expect(find.text('تاريخ الميلاد في المستقبل'), findsOneWidget);
    expect(puts, 0);
  });

  testWidgets('add a child, then edit them', (tester) async {
    final family = <Map<String, dynamic>>[];
    Map<String, dynamic>? added;
    Map<String, dynamic>? changed;
    h.backend.on('GET me/dependents/', (_, _) => FakeReply(200, family));
    h.backend.on('POST me/dependents/', (_, body) {
      added = body;
      family.add(member(9, 'يوسف عبدالله', 'ابن'));
      return FakeReply(201, family.last);
    });
    h.backend.on(
      'GET me/dependents/9/',
      (_, _) => FakeReply(200, family.first),
    );
    h.backend.on('PATCH me/dependents/9/', (_, body) {
      changed = body;
      family[0] = member(9, 'يوسف عبدالله الشميري', 'ابن');
      return FakeReply(200, family.first);
    });

    await openAccount(tester);
    await tester.tap(find.byKey(const Key('open-family')));
    await tester.pumpAndSettle();
    expect(
      find.text('لم تضف أحدًا بعد. أضف أطفالك أو والديك لتحجز لهم من حسابك.'),
      findsOneWidget,
    );

    await tester.tap(find.byKey(const Key('add-family')));
    await tester.pumpAndSettle();
    await fillForm(
      tester,
      name: 'يوسف عبدالله',
      birth: '2019-02-10',
      sex: 'male',
      relationship: 'ابن',
    );
    await save(tester);
    expect(added, {
      'full_name': 'يوسف عبدالله',
      'date_of_birth': '2019-02-10',
      'sex': 'male',
      'relationship': 'ابن',
    });
    expect(find.text('يوسف عبدالله'), findsOneWidget);
    expect(find.textContaining('ابن · ذكر'), findsOneWidget);

    await tester.tap(find.byKey(const Key('family-9')));
    await tester.pumpAndSettle();
    await fillForm(tester, name: 'يوسف عبدالله الشميري');
    await save(tester);
    expect(changed?['full_name'], 'يوسف عبدالله الشميري');
    expect(find.text('يوسف عبدالله الشميري'), findsOneWidget);
  });

  testWidgets('booking asks for the profile first, with a way to fill it', (
    tester,
  ) async {
    h.backend.reply('GET public/doctors/7/', 200, doctorProfile);
    h.backend.reply('GET public/doctors/7/slots/', 200, {
      'date': isoDate(todayInAden()),
      'minutes': 15,
      'slots': [
        {'start': '09:00', 'end': '09:15', 'available': true},
      ],
    });
    h.backend.reply('POST appointments/', 400, {
      'detail': 'أكمل ملفك الشخصي قبل الحجز',
      'code': 'patient_profile_required',
    });
    await h.pump(tester, location: '/doctors/7');
    await scrollTo(tester, find.byKey(const Key('slot-09:00')));
    await tester.tap(find.byKey(const Key('slot-09:00')));
    await tester.pumpAndSettle();
    await scrollTo(tester, find.byKey(const Key('confirm-booking')));
    await tester.tap(find.byKey(const Key('confirm-booking')));
    await tester.pumpAndSettle();
    await scrollTo(tester, find.byKey(const Key('complete-profile')));
    await tester.tap(find.byKey(const Key('complete-profile')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('patient-save')), findsOneWidget);
  });

  testWidgets('turning notifications off removes this phone from push', (
    tester,
  ) async {
    Map<String, dynamic>? removed;
    h.backend.on('DELETE me/devices/', (_, body) {
      removed = body;
      return const FakeReply(204);
    });
    await openAccount(tester);
    expect(h.push.isRegistered, isTrue);
    await tester.scrollUntilVisible(
      find.byKey(const Key('notifications-switch')),
      200,
      scrollable: find.byType(Scrollable).last,
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('notifications-switch')));
    await tester.pumpAndSettle();
    expect(removed, {'token': 'fid-123'});
    expect(h.push.isRegistered, isFalse);
    expect(await h.settings.read('push_enabled'), 'false');
  });

  testWidgets('with notifications off, the next start does not register', (
    tester,
  ) async {
    await h.settings.write('push_enabled', 'false');
    await openAccount(tester);
    expect(h.push.permissionAsks, 0);
    expect(h.push.isRegistered, isFalse);
  });

  testWidgets('home shows the next appointment', (tester) async {
    h.backend.reply('GET me/appointments/', 200, {
      'count': 1,
      'next': null,
      'previous': null,
      'results': [
        {
          'id': 41,
          'kind': 'queue',
          'status': 'checked_in',
          'date': isoDate(todayInAden()),
          'slot_start': null,
          'slot_end': null,
          'queue_number': 13,
          'source': 'app',
          'patient': {'id': 3, 'full_name': 'سارة محمد الشميري'},
          'doctor': {'id': 7, 'full_name': 'د. منى أحمد العبسي'},
          'facility': facility,
          'service': null,
          'can_cancel': true,
          'created_at': '2026-12-11T09:00:00Z',
          'cancelled_at': null,
        },
      ],
    });
    await h.pump(tester);
    expect(find.byKey(const Key('next-appointment')), findsOneWidget);
    expect(find.byKey(const Key('appointment-41')), findsOneWidget);
  });

  group('forced update', () {
    testWidgets('an unsupported version shows only the update screen', (
      tester,
    ) async {
      h.backend.reply('GET app/config/', 200, {
        'min_version': '9.0.0',
        'latest_version': '9.0.0',
        'download_url': 'https://example.org/sehati.apk',
        'support_phone': '+967700000000',
      });
      await h.pump(tester);
      expect(find.byKey(const Key('update-required')), findsOneWidget);
      expect(find.byKey(const Key('update-button')), findsOneWidget);
      expect(find.byKey(const Key('home-search')), findsNothing);
    });

    testWidgets('a supported version opens normally', (tester) async {
      h.backend.reply('GET app/config/', 200, {
        'min_version': '0.1.0',
        'latest_version': '0.2.0',
        'download_url': 'https://example.org/sehati.apk',
        'support_phone': '',
      });
      await openAccount(tester);
      expect(find.byKey(const Key('update-required')), findsNothing);
      await tester.scrollUntilVisible(
        find.byKey(const Key('update-available')),
        200,
        scrollable: find.byType(Scrollable).last,
      );
      expect(find.byKey(const Key('update-available')), findsOneWidget);
    });

    testWidgets('the last known minimum also applies offline', (tester) async {
      await h.cache.write(appConfigPath, {'min_version': '9.0.0'});
      h.backend.offline = true;
      await h.pump(tester);
      expect(find.byKey(const Key('update-required')), findsOneWidget);
    });

    testWidgets('an unknown minimum never blocks', (tester) async {
      h.backend.offline = true;
      await h.pump(tester);
      expect(find.byKey(const Key('update-required')), findsNothing);
    });
  });

  testWidgets('profile form fits a small phone with large text', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(360 * 2, 640 * 2);
    tester.view.devicePixelRatio = 2;
    tester.platformDispatcher.textScaleFactorTestValue = 1.5;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await openAccount(tester);
    expect(tester.takeException(), isNull);
    await h.pump(tester, location: '/account/family/new');
    expect(find.byKey(const Key('patient-relationship')), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
