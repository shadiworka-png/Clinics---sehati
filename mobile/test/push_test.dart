import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sehati_patient/auth/token_store.dart';
import 'package:sehati_patient/push/push_client.dart';

import 'support/app_harness.dart';
import 'support/fake_backend.dart';
import 'support/live_data.dart';

void main() {
  late Harness h;
  late List<Map<String, dynamic>?> registered;
  late List<Map<String, dynamic>?> removed;

  setUp(() {
    h = Harness(
      tokens: const Tokens(access: 'a', refresh: 'r'),
    );
    registered = [];
    removed = [];
    h.backend.reply('GET me/', 200, me);
    h.backend.reply('GET specialties/', 200, const <Object>[]);
    h.backend.reply('POST auth/logout/', 205);
    h.backend.on('POST me/devices/', (_, body) {
      registered.add(body);
      return const FakeReply(201);
    });
    h.backend.on('DELETE me/devices/', (_, body) {
      removed.add(body);
      return const FakeReply(204);
    });
    h.backend.reply('POST ws-ticket/', 200, {'ticket': 't'});
    h.backend.reply(
      'GET appointments/41/',
      200,
      queueAppointment('checked_in'),
    );
    h.backend.reply('GET appointments/41/live/', 200, livePosition());
  });

  testWidgets('a signed-in phone registers for push, and logout removes it', (
    tester,
  ) async {
    await h.pump(tester);
    expect(registered, [
      {'platform': 'android', 'token': 'fid-123'},
    ]);
    expect(h.push.permissionAsks, 1);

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
    expect(removed, [
      {'token': 'fid-123'},
    ]);
    expect(h.push.isRegistered, isFalse);
  });

  testWidgets('the AppGallery build registers its Push Kit token as huawei', (
    tester,
  ) async {
    h.push
      ..platform = 'huawei'
      ..id = 'hms-token';
    await h.pump(tester);
    expect(registered, [
      {'platform': 'huawei', 'token': 'hms-token'},
    ]);
  });

  testWidgets('deleting the account asks first, then signs out', (
    tester,
  ) async {
    var asked = 0;
    h.backend.on('POST me/deletion-request/', (_, _) {
      asked++;
      return const FakeReply(202);
    });
    await h.pump(tester);

    await tester.tap(find.byKey(const Key('tab-account')));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.byKey(const Key('delete-account')),
      200,
      scrollable: find.byType(Scrollable).last,
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('delete-account')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('تراجع'));
    await tester.pumpAndSettle();
    expect(asked, 0);

    await tester.tap(find.byKey(const Key('delete-account')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('delete-account-yes')));
    await tester.pumpAndSettle();
    expect(asked, 1);
    expect(removed, [
      {'token': 'fid-123'},
    ]);
    expect(await h.store.read(), isNull);
    expect(find.text('استلمنا طلب حذف حسابك'), findsOneWidget);
  });

  testWidgets('a new installation id is sent to the server', (tester) async {
    await h.pump(tester);
    h.push.id = 'fid-456';
    await h.push.register();
    await tester.pumpAndSettle();
    expect(registered.last, {'platform': 'android', 'token': 'fid-456'});
  });

  testWidgets('tapping a notification opens the live page', (tester) async {
    await h.pump(tester);
    h.push.opened.add(
      const PushMessage(appointmentId: 41, kind: 'three_ahead'),
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('live-card')), findsOneWidget);
  });

  testWidgets('an in-app push goes away by itself', (tester) async {
    await h.pump(tester);
    h.push.foreground.add(
      const PushMessage(appointmentId: 41, body: 'حان دورك'),
    );
    await tester.pumpAndSettle();
    expect(find.text('حان دورك'), findsOneWidget);
    await tester.pump(const Duration(seconds: 9));
    await tester.pumpAndSettle();
    expect(find.text('حان دورك'), findsNothing);
  });

  testWidgets('the notification that opened the app is followed', (
    tester,
  ) async {
    h.push.initial = const PushMessage(appointmentId: 41, kind: 'your_turn');
    await h.pump(tester);
    expect(find.byKey(const Key('live-card')), findsOneWidget);
  });

  testWidgets('a push while the app is open shows in the app', (tester) async {
    await h.pump(tester);
    h.push.foreground.add(
      const PushMessage(appointmentId: 41, body: 'حان دورك'),
    );
    await tester.pumpAndSettle();
    expect(find.text('حان دورك'), findsOneWidget);
    await tester.tap(find.text('تابع دورك'));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('live-card')), findsOneWidget);
  });

  testWidgets('no push registration when signed out', (tester) async {
    h = Harness();
    h.backend.reply('GET specialties/', 200, const <Object>[]);
    await h.pump(tester);
    expect(h.push.permissionAsks, 0);
  });
}
