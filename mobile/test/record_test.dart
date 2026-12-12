import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sehati_patient/auth/token_store.dart';
import 'package:sehati_patient/push/push_client.dart';
import 'package:sehati_patient/record/app_lock.dart';

import 'support/app_harness.dart';
import 'support/directory_data.dart';
import 'support/fake_backend.dart';

const record = {
  'patient': {'id': 3, 'full_name': 'سارة محمد الشميري'},
  'profile': {
    'blood_type': 'O+',
    'chronic_conditions': 'ربو خفيف',
    'allergies': 'حساسية من البنسلين',
    'medications': '',
  },
  'visits': [
    {
      'id': 11,
      'visit_date': '2026-11-11',
      'facility': {'id': 1, 'name': 'مجمع الأمل الطبي'},
      'doctor': {'id': 5, 'full_name': 'د. خالد محمد الحكيمي'},
      'complaint': 'سعال وضيق تنفس',
      'examination': '',
      'plan': 'بخاخ عند الحاجة',
      'follow_up_date': null,
      'diagnoses': [
        {
          'code': 'J45.9',
          'label_ar': 'الربو',
          'label_en': 'Asthma',
          'is_primary': true,
          'note': '',
        },
      ],
      'addenda': [],
      'created_at': '2026-11-11T09:00:00Z',
      'updated_at': '2026-11-11T09:00:00Z',
      'edited': false,
      'editable': false,
    },
  ],
};

const consent = {
  'id': 21,
  'patient': {'id': 3, 'full_name': 'سارة'},
  'facility': {'id': 2, 'name': 'مستوصف السلام'},
  'doctor': null,
  'method': 'sms',
  'starts_at': '2026-12-11T09:00:00Z',
  'ends_at': null,
  'revoked_at': null,
  'active': true,
};

const request = {
  'id': 31,
  'patient': {'id': 3, 'full_name': 'سارة'},
  'facility': {'id': 2, 'name': 'مستوصف السلام'},
  'doctor': {'id': 9, 'full_name': 'د. هشام علي الصلوي'},
  'scope': 'facility',
  'duration': 'until_revoked',
  'status': 'pending',
  'expires_at': '2026-12-11T09:10:00Z',
  'created_at': '2026-12-11T09:00:00Z',
};

const logRows = {
  'count': 2,
  'next': null,
  'previous': null,
  'results': [
    {
      'id': 41,
      'at': '2026-12-11T10:00:00Z',
      'event': 'emergency.opened',
      'label': 'فتح السجل في حالة طارئة',
      'who': 'د. هشام علي الصلوي',
      'facility': 'مستوصف السلام',
      'emergency': true,
      'by_sms_code': false,
    },
    {
      'id': 40,
      'at': '2026-12-11T09:00:00Z',
      'event': 'consent.granted',
      'label': 'حصل على الموافقة',
      'who': 'د. هشام علي الصلوي',
      'facility': 'مستوصف السلام',
      'emergency': false,
      'by_sms_code': true,
    },
  ],
};

void main() {
  late Harness h;

  setUp(() {
    h = Harness(
      tokens: const Tokens(access: 'a', refresh: 'r'),
    );
    h.backend.reply('GET me/', 200, me);
    h.backend.reply('GET specialties/', 200, specialties);
    h.backend.reply('GET me/dependents/', 200, const <Object>[]);
    h.backend.reply('POST me/devices/', 201);
    h.backend.reply('GET me/record/', 200, record);
    h.backend.reply('GET me/record/attachments/', 200, const <Object>[]);
    h.backend.reply('GET me/consents/', 200, [consent]);
    h.backend.reply('GET me/consent-requests/', 200, [request]);
    h.backend.reply('GET me/record/access-log/', 200, logRows);
  });

  Future<void> typePin(WidgetTester tester, String pin) async {
    await tester.enterText(find.byKey(const Key('pin-field')), pin);
    await tester.pumpAndSettle();
  }

  Future<void> withPin(String pin) async {
    const salt = 'abc';
    await h.settings.write('lock.pin', '$salt:${hashPin(pin, salt)}');
  }

  ProviderContainer container(WidgetTester tester) =>
      ProviderScope.containerOf(tester.element(find.byType(Scaffold).first));

  testWidgets(
    'first visit sets a PIN, then shows the record with allergies first',
    (tester) async {
      await h.pump(tester, location: '/record');
      expect(find.byKey(const Key('lock-screen')), findsOneWidget);
      expect(
        h.secure.on,
        isTrue,
      ); // screenshots blocked while the medical screen is open
      await typePin(tester, '1234');
      await typePin(tester, '1234');
      expect(find.byKey(const Key('record-screen')), findsOneWidget);
      expect(find.textContaining('حساسية من البنسلين'), findsOneWidget);
      expect(find.textContaining('J45.9 الربو'), findsOneWidget);
      expect(find.text('سعال وضيق تنفس'), findsOneWidget);
      final stored = await h.settings.read('lock.pin');
      expect(stored, isNot(contains('1234'))); // only a salted hash is kept

      GoRouter.of(tester.element(find.byType(Scaffold).first)).go('/');
      await tester.pumpAndSettle();
      expect(h.secure.on, isFalse);
    },
  );

  testWidgets('mismatched PINs start over', (tester) async {
    await h.pump(tester, location: '/record');
    await typePin(tester, '1234');
    await typePin(tester, '4321');
    expect(find.byKey(const Key('lock-screen')), findsOneWidget);
    expect(await h.settings.read('lock.pin'), isNull);
  });

  testWidgets('wrong PIN is refused, the right one opens the record', (
    tester,
  ) async {
    await withPin('2580');
    await h.pump(tester, location: '/record');
    await typePin(tester, '1111');
    expect(find.textContaining('رمز غير صحيح'), findsOneWidget);
    expect(find.byKey(const Key('record-screen')), findsNothing);
    await typePin(tester, '2580');
    expect(find.byKey(const Key('record-screen')), findsOneWidget);
    expect(h.backend.paths, contains('GET me/record/'));
  });

  testWidgets('no medical data is requested before unlocking', (tester) async {
    await withPin('2580');
    await h.pump(tester, location: '/record');
    expect(h.backend.paths, isNot(contains('GET me/record/')));
  });

  testWidgets('fingerprint opens the record without the PIN', (tester) async {
    await withPin('2580');
    h.biometrics.isAvailable = true;
    await h.pump(tester, location: '/record');
    expect(h.biometrics.prompts, 1);
    expect(find.byKey(const Key('record-screen')), findsOneWidget);
  });

  testWidgets('failed fingerprint leaves the PIN', (tester) async {
    await withPin('2580');
    h.biometrics
      ..isAvailable = true
      ..succeed = false;
    await h.pump(tester, location: '/record');
    expect(find.byKey(const Key('pin-fingerprint')), findsOneWidget);
    expect(find.byKey(const Key('record-screen')), findsNothing);
  });

  testWidgets('locks again after 5 minutes in the background, not before', (
    tester,
  ) async {
    await withPin('2580');
    await h.pump(tester, location: '/record');
    await typePin(tester, '2580');
    final lock = container(tester).read(appLockProvider.notifier);
    lock.backgroundedFor(const Duration(minutes: 4));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('record-screen')), findsOneWidget);
    lock.backgroundedFor(const Duration(minutes: 5));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('lock-screen')), findsOneWidget);
  });

  testWidgets('five wrong PINs sign out and forget the PIN', (tester) async {
    await withPin('2580');
    h.backend.reply('POST auth/logout/', 205);
    h.backend.reply('DELETE me/devices/', 204);
    await h.pump(tester, location: '/record');
    for (var i = 0; i < maxPinAttempts; i++) {
      await typePin(tester, '0000');
    }
    expect(await h.store.read(), isNull);
    expect(await h.settings.read('lock.pin'), '');
  });

  testWidgets('patient revokes a consent', (tester) async {
    await withPin('2580');
    h.backend.reply('POST me/consents/21/revoke/', 200, {
      ...consent,
      'active': false,
    });
    await h.pump(tester, location: '/record');
    await typePin(tester, '2580');
    await tester.tap(find.byKey(const Key('tab-consents')));
    await tester.pumpAndSettle();
    expect(find.text('كل أطباء مستوصف السلام'), findsOneWidget);
    await tester.tap(find.byKey(const Key('revoke-21')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('confirm-revoke')));
    await tester.pumpAndSettle();
    expect(h.backend.paths, contains('POST me/consents/21/revoke/'));
    expect(find.text('سُحبت الموافقة'), findsOneWidget);
  });

  testWidgets('patient accepts a doctor request in the app', (tester) async {
    await withPin('2580');
    h.backend.on('POST me/consent-requests/31/accept/', (req, body) {
      expect(body, {'method': 'app'});
      return FakeReply(200, Map.of(request)..['status'] = 'accepted');
    });
    await h.pump(tester, location: '/record?tab=2');
    await typePin(tester, '2580');
    expect(
      find.textContaining('د. هشام علي الصلوي من مستوصف السلام'),
      findsOneWidget,
    );
    await tester.tap(find.byKey(const Key('accept-31')));
    await tester.pumpAndSettle();
    expect(h.backend.paths, contains('POST me/consent-requests/31/accept/'));
  });

  testWidgets('access log marks emergency and SMS-code entries', (
    tester,
  ) async {
    await withPin('2580');
    await h.pump(tester, location: '/record?tab=3');
    await typePin(tester, '2580');
    expect(find.byKey(const Key('log-41')), findsOneWidget);
    expect(find.textContaining('دخول طارئ'), findsOneWidget);
    expect(find.textContaining('برمز SMS'), findsOneWidget);
  });

  testWidgets('a consent-request notification opens the requests tab', (
    tester,
  ) async {
    await withPin('2580');
    await h.pump(tester);
    h.push.opened.add(const PushMessage(kind: 'consent_request'));
    await tester.pumpAndSettle();
    await typePin(tester, '2580');
    expect(find.byKey(const Key('request-31')), findsOneWidget);
  });

  testWidgets('the record is reachable from the account tab', (tester) async {
    await h.pump(tester);
    await tester.tap(find.byKey(const Key('tab-account')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('open-record')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('lock-screen')), findsOneWidget);
  });
}
