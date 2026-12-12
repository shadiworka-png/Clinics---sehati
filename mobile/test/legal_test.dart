import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sehati_patient/auth/token_store.dart';
import 'package:sehati_patient/record/app_lock.dart';

import 'record_test.dart' show record;
import 'support/app_harness.dart';
import 'support/fake_backend.dart';

const legal = {
  'terms_version': '2026-12-12',
  'record_consent_version': '2026-12-12',
  'draft': true,
  'terms': {
    'title': 'شروط الاستخدام',
    'sections': [
      {
        'heading': 'ليست خدمة طوارئ',
        'body': ['توجّه إلى أقرب طوارئ.'],
      },
    ],
  },
  'privacy': {
    'title': 'سياسة الخصوصية',
    'sections': [
      {
        'heading': 'من يرى سجلك الطبي',
        'body': ['أنت وطبيبك.'],
      },
    ],
  },
  'record_consent': {
    'title': 'مشاركة السجل الطبي',
    'sections': [
      {
        'heading': 'قبل أن تفتح سجلك الطبي',
        'body': ['الطبيب الذي تزوره يراه أثناء زيارتك فقط.'],
      },
    ],
  },
};

void main() {
  late Harness h;

  setUp(() {
    h = Harness();
    h.backend.reply('GET legal/', 200, legal);
    h.backend.reply('GET specialties/', 200, const <Object>[]);
    h.backend.reply('GET me/dependents/', 200, const <Object>[]);
    h.backend.reply('POST me/devices/', 201);
  });

  testWidgets('signing in states and sends acceptance of the terms', (
    tester,
  ) async {
    h.backend.reply('POST auth/otp/request/', 202, {'detail': 'ok'});
    h.backend.reply('GET me/', 200, {...me, 'terms_current': true});
    Map<String, dynamic>? sent;
    h.backend.on('POST auth/otp/verify/', (_, body) {
      sent = body;
      return const FakeReply(200, {
        'access': 'a',
        'refresh': 'r',
        'created': false,
      });
    });
    await h.pump(tester);
    await tester.tap(find.byKey(const Key('login')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('phone')), '700000050');
    await tester.tap(find.byKey(const Key('send-code')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('open-terms')), findsOneWidget);
    await tester.tap(find.byKey(const Key('open-privacy')));
    await tester.pumpAndSettle();
    expect(find.text('من يرى سجلك الطبي'), findsOneWidget);
    GoRouter.of(tester.element(find.byKey(const Key('legal-privacy')))).pop();
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('code')), '123456');
    await tester.pumpAndSettle();
    expect(sent?['accept_terms'], isTrue);
  });

  testWidgets('a new terms version blocks the app until accepted', (
    tester,
  ) async {
    h = Harness(
      tokens: const Tokens(access: 'a', refresh: 'r'),
    );
    h.backend.reply('GET legal/', 200, legal);
    h.backend.reply('GET specialties/', 200, const <Object>[]);
    h.backend.reply('POST me/devices/', 201);
    h.backend.reply('GET me/', 200, {...me, 'terms_current': false});
    h.backend.reply('POST me/terms/', 200, {...me, 'terms_current': true});
    await h.pump(tester);
    expect(find.byKey(const Key('terms-gate')), findsOneWidget);
    await tester.tap(find.byKey(const Key('open-terms')));
    await tester.pumpAndSettle();
    expect(find.text('ليست خدمة طوارئ'), findsOneWidget);
    await tester.tap(find.byKey(const Key('accept-terms')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('terms-gate')), findsNothing);
    expect(h.backend.paths, contains('POST me/terms/'));
  });

  testWidgets('the record explains sharing once before it opens', (
    tester,
  ) async {
    h = Harness(
      tokens: const Tokens(access: 'a', refresh: 'r'),
    );
    h.backend.reply('GET legal/', 200, legal);
    h.backend.reply('GET specialties/', 200, const <Object>[]);
    h.backend.reply('GET me/dependents/', 200, const <Object>[]);
    h.backend.reply('POST me/devices/', 201);
    h.backend.reply('GET me/', 200, {...me, 'record_consent_current': false});
    h.backend.reply('POST me/record-consent/', 200, {
      ...me,
      'record_consent_current': true,
    });
    h.backend.reply('GET me/record/', 200, record);
    h.backend.reply('GET me/record/attachments/', 200, const <Object>[]);
    const salt = 'abc';
    await h.settings.write('lock.pin', '$salt:${hashPin('2580', salt)}');
    await h.pump(tester, location: '/record');
    await tester.enterText(find.byKey(const Key('pin-field')), '2580');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('record-consent')), findsOneWidget);
    expect(find.text('قبل أن تفتح سجلك الطبي'), findsOneWidget);
    expect(h.backend.paths, isNot(contains('GET me/record/')));
    await tester.tap(find.byKey(const Key('accept-record-consent')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('record-screen')), findsOneWidget);
    expect(h.backend.paths, contains('POST me/record-consent/'));
  });
}
