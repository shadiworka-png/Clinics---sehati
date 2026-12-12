import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sehati_patient/auth/token_store.dart';

import 'support/app_harness.dart';
import 'support/fake_backend.dart';

Future<void> enterPhoneAndCode(
  WidgetTester tester,
  Harness h, {
  String phone = '700000050',
}) async {
  await tester.tap(find.byKey(const Key('login')));
  await tester.pumpAndSettle();
  await tester.enterText(find.byKey(const Key('phone')), phone);
  await tester.tap(find.byKey(const Key('send-code')));
  await tester.pumpAndSettle();
  await tester.enterText(find.byKey(const Key('code')), '123456');
  await tester.pumpAndSettle();
}

void main() {
  late Harness h;

  setUp(() {
    h = Harness();
    h.backend.reply('POST auth/otp/request/', 202, {
      'detail': 'تم إرسال الرمز',
    });
    h.backend.reply('GET me/', 200, me);
    h.backend.reply('POST auth/logout/', 205);
  });

  testWidgets('patient signs in with the SMS code and the session is saved', (
    tester,
  ) async {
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
    await enterPhoneAndCode(tester, h);
    expect(sent?['phone'], '700000050');
    expect(sent?['code'], '123456');
    expect(find.text('أهلًا سارة محمد الشميري'), findsOneWidget);
    expect((await h.store.read())?.access, 'a');
  });

  testWidgets('a new account is asked for its name', (tester) async {
    h.backend.reply('POST auth/otp/verify/', 200, {
      'access': 'a',
      'refresh': 'r',
      'created': true,
    });
    h.backend.on(
      'PATCH me/',
      (_, body) => FakeReply(200, {...me, 'full_name': body?['full_name']}),
    );
    await h.pump(tester);
    await enterPhoneAndCode(tester, h);
    expect(find.text('ما اسمك؟'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('name')), 'علي أحمد');
    await tester.tap(find.byKey(const Key('save-name')));
    await tester.pumpAndSettle();
    expect(find.text('أهلًا علي أحمد'), findsOneWidget);
  });

  testWidgets(
    'owners and admins are sent to the web dashboard, with no session',
    (tester) async {
      h.backend.reply('POST auth/otp/verify/', 200, {
        'mfa_required': true,
        'mfa_token': 'x',
      });
      await h.pump(tester);
      await enterPhoneAndCode(tester, h, phone: '700000010');
      expect(find.text('هذا الحساب لإدارة منشأة'), findsOneWidget);
      expect(await h.store.read(), isNull);
    },
  );

  testWidgets('a wrong phone number is caught before any SMS is sent', (
    tester,
  ) async {
    await h.pump(tester);
    await tester.tap(find.byKey(const Key('login')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('phone')), '04210000');
    await tester.tap(find.byKey(const Key('send-code')));
    await tester.pumpAndSettle();
    expect(
      find.text('أدخل رقم جوال يمني من 9 أرقام يبدأ بـ 7'),
      findsOneWidget,
    );
    expect(h.backend.paths, isNot(contains('POST auth/otp/request/')));
  });

  testWidgets('the server message is shown for a wrong code', (tester) async {
    h.backend.reply('POST auth/otp/verify/', 400, {
      'code': 'invalid_code',
      'detail': 'الرمز غير صحيح أو منتهي الصلاحية',
    });
    await h.pump(tester);
    await enterPhoneAndCode(tester, h);
    expect(find.text('الرمز غير صحيح أو منتهي الصلاحية'), findsOneWidget);
  });

  testWidgets('no network gives a clear Arabic message', (tester) async {
    await h.pump(tester);
    h.backend.offline = true;
    await tester.tap(find.byKey(const Key('login')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('phone')), '700000050');
    await tester.tap(find.byKey(const Key('send-code')));
    await tester.pumpAndSettle();
    expect(find.textContaining('لا يوجد اتصال'), findsOneWidget);
  });

  testWidgets(
    'a saved session is restored, and logout revokes and forgets it',
    (tester) async {
      h = Harness(
        tokens: const Tokens(access: 'a', refresh: 'r'),
      );
      h.backend.reply('GET me/', 200, me);
      Map<String, dynamic>? revoked;
      h.backend.on('POST auth/logout/', (_, body) {
        revoked = body;
        return const FakeReply(205);
      });
      await h.pump(tester);
      expect(find.text('أهلًا سارة محمد الشميري'), findsOneWidget);
      await tester.tap(find.byKey(const Key('tab-account')));
      await tester.pumpAndSettle();
      await tester.scrollUntilVisible(
        find.byKey(const Key('logout')),
        200,
        scrollable: find.byType(Scrollable).last,
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('logout')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('login')), findsOneWidget);
      expect(revoked, {'refresh': 'r'});
      expect(await h.store.read(), isNull);
      expect(h.cache.entries, isEmpty, reason: 'logout wipes cached data');
    },
  );
}
