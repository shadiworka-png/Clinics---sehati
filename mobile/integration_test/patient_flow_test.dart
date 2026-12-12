// Full patient flow on a real Android device or emulator, against a real backend with
// `seed_demo` data (see the `mobile-emulator` CI job). Not part of `flutter test`.
//
// The SMS outbox of the dev backend (FileSMSProvider) is served over HTTP by CI so that the
// test can read login codes, the same way the web end-to-end tests do.
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sehati_patient/app/app.dart';
import 'package:sehati_patient/app/config.dart';
import 'package:sehati_patient/app/providers.dart';
import 'package:sehati_patient/app/router.dart';
import 'package:sehati_patient/app/settings_store.dart';
import 'package:sehati_patient/auth/token_store.dart';
import 'package:sehati_patient/cache/cache_store.dart';
import 'package:sehati_patient/l10n/gen/app_localizations.dart';
import 'package:sehati_patient/push/push_client.dart';
import 'package:sehati_patient/push/push_controller.dart';
import 'package:sehati_patient/screens/appointment_screen.dart';

import '../test/support/fake_push.dart';

const outboxUrl = String.fromEnvironment(
  'SMS_OUTBOX_URL',
  defaultValue: 'http://10.0.2.2:8090/outbox.jsonl',
);
const patientPhone = '700000050'; // seed_demo: سارة, with her son يوسف
const deskPhone = '700000030'; // seed_demo: receptionist
const erDoctor = 'د. أنور ناجي الأغبري'; // seed_demo: on duty around the clock
const child = 'يوسف عبدالله';
const erDoctorPhone = '700000023';
const seededComplaint =
    'سعال وضيق تنفس منذ يومين'; // seed_demo: سارة's past visit

final api = Dio(
  BaseOptions(
    baseUrl: '${AppConfig.apiBaseUrl}/api/v1/',
    connectTimeout: const Duration(seconds: 10),
    receiveTimeout: const Duration(seconds: 20),
  ),
);

Future<String> lastCode(String local) async {
  final e164 = '+967$local';
  for (var i = 0; i < 40; i++) {
    final response = await Dio().get<String>(outboxUrl);
    final lines = const LineSplitter().convert(response.data ?? '').reversed;
    for (final line in lines) {
      if (line.trim().isEmpty) continue;
      final entry = jsonDecode(line) as Map<String, dynamic>;
      if (entry['phone'] == e164) {
        final code = RegExp(r'\d{6}').firstMatch(entry['message'] as String);
        if (code != null) return code[0]!;
      }
    }
    await Future<void>.delayed(const Duration(milliseconds: 500));
  }
  throw StateError('no SMS code for $local');
}

/// The receptionist's side, driven through the API like the desk screen does.
class Desk {
  Desk._(this.headers, this.facility);

  final Map<String, String> headers;
  final int facility;

  static Future<Desk> signIn() async {
    await api.post<void>('auth/otp/request/', data: {'phone': deskPhone});
    final code = await lastCode(deskPhone);
    final tokens = await api.post<Map<String, dynamic>>(
      'auth/otp/verify/',
      data: {'phone': deskPhone, 'code': code},
    );
    final headers = {'Authorization': 'Bearer ${tokens.data!['access']}'};
    final mine = await api.get<Object?>(
      'me/facilities/',
      options: Options(headers: headers),
    );
    final rows = mine.data is Map
        ? (mine.data! as Map)['results'] as List
        : mine.data! as List;
    return Desk._(headers, (rows.first as Map)['id'] as int);
  }

  /// Presses "التالي" until [appointmentId] is with the doctor.
  Future<void> callUntil(int appointmentId) async {
    for (var i = 0; i < 40; i++) {
      final day = await api.get<Map<String, dynamic>>(
        'facilities/$facility/queues/',
        options: Options(headers: headers),
      );
      final line = (day.data!['queues'] as List)
          .cast<Map<String, dynamic>>()
          .firstWhere(
            (q) => (q['entries'] as List).any(
              (e) => (e as Map)['id'] == appointmentId,
            ),
          );
      final queue = line['queue'] as Map<String, dynamic>;
      if (queue['current'] == appointmentId) return;
      await api.post<void>(
        'facilities/$facility/queues/${queue['id']}/next/',
        data: {'expected_current': queue['current']},
        options: Options(headers: headers),
      );
    }
    throw StateError('appointment $appointmentId was never called');
  }
}

/// The ER doctor at the same clinic asks for consent, as the web visit screen does.
Future<int> doctorAsksForConsent(int patientId) async {
  await api.post<void>('auth/otp/request/', data: {'phone': erDoctorPhone});
  final code = await lastCode(erDoctorPhone);
  final tokens = await api.post<Map<String, dynamic>>(
    'auth/otp/verify/',
    data: {'phone': erDoctorPhone, 'code': code},
  );
  final headers = {'Authorization': 'Bearer ${tokens.data!['access']}'};
  final mine = await api.get<List<dynamic>>(
    'me/facilities/',
    options: Options(headers: headers),
  );
  final facility = (mine.data!.first as Map)['id'] as int;
  final request = await api.post<Map<String, dynamic>>(
    'facilities/$facility/patients/$patientId/consent-request/',
    data: {'scope': 'facility'},
    options: Options(headers: headers),
  );
  return request.data!['id'] as int;
}

Future<void> pumpUntil(
  WidgetTester tester,
  Finder finder, {
  Duration timeout = const Duration(seconds: 30),
}) async {
  final end = DateTime.now().add(timeout);
  while (DateTime.now().isBefore(end)) {
    await tester.pump(const Duration(milliseconds: 250));
    if (finder.evaluate().isNotEmpty) return;
  }
  throw TestFailure('timed out waiting for $finder');
}

Future<void> tapWhenShown(WidgetTester tester, Finder finder) async {
  await reveal(tester, finder);
  await tester.ensureVisible(finder.first);
  await tester.pump(const Duration(milliseconds: 300));
  await tester.tap(finder.first);
  await tester.pump(const Duration(milliseconds: 300));
}

/// Waits for [finder]; if the page loaded but it is further down the list, scrolls to it.
Future<void> reveal(WidgetTester tester, Finder finder) async {
  try {
    await pumpUntil(tester, finder, timeout: const Duration(seconds: 8));
  } on TestFailure {
    await tester.scrollUntilVisible(
      finder,
      200,
      scrollable: find.byType(Scrollable).first,
      maxScrolls: 40,
    );
  }
}

Future<void> enter(WidgetTester tester, Finder field, String text) async {
  await pumpUntil(tester, field);
  await tester.enterText(field, text);
  await tester.pump(const Duration(milliseconds: 300));
}

int appointmentIdOnScreen(WidgetTester tester) =>
    tester.widget<AppointmentScreen>(find.byType(AppointmentScreen).last).id;

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  final t = lookupAppLocalizations(appLocale);
  var shots = 0;

  Future<void> screenshot(WidgetTester tester, String name) async {
    await tester.pump(const Duration(milliseconds: 500));
    shots++;
    await binding.takeScreenshot('${shots.toString().padLeft(2, '0')}-$name');
  }

  testWidgets('sign in, book for a child, follow the queue, cancel', (
    tester,
  ) async {
    await binding.convertFlutterSurfaceToImage();
    final push = FakePushClient();
    await tester.pumpWidget(
      ProviderScope(
        retry: noAutoRetry,
        overrides: [
          tokenStoreProvider.overrideWithValue(MemoryTokenStore()),
          cacheStoreProvider.overrideWithValue(MemoryCacheStore()),
          settingsStoreProvider.overrideWithValue(MemorySettingsStore()),
          pushClientProvider.overrideWithValue(push),
        ],
        child: const SehatiApp(),
      ),
    );
    await pumpUntil(tester, find.byKey(const Key('home-search')));
    await screenshot(tester, 'home');

    // Sign in with an SMS code (sent automatically once 6 digits are typed).
    // The account tab asks a signed-out visitor to sign in.
    await tapWhenShown(tester, find.byKey(const Key('tab-account')));
    await enter(tester, find.byKey(const Key('phone')), patientPhone);
    await tapWhenShown(tester, find.byKey(const Key('send-code')));
    await pumpUntil(tester, find.byKey(const Key('code')));
    await screenshot(tester, 'login-code');
    await enter(
      tester,
      find.byKey(const Key('code')),
      await lastCode(patientPhone),
    );
    await pumpUntil(tester, find.byKey(const Key('open-family')));
    await tapWhenShown(tester, find.byKey(const Key('tab-home')));
    await pumpUntil(tester, find.textContaining('سارة'));

    // Find the doctor (spelling without hamza still matches).
    await tapWhenShown(tester, find.byKey(const Key('home-search')));
    await enter(tester, find.byKey(const Key('search-field')), 'انور الاغبري');
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await pumpUntil(tester, find.text(erDoctor));
    await screenshot(tester, 'search');
    await tapWhenShown(
      tester,
      find.ancestor(
        of: find.text(erDoctor),
        matching: find.byKey(const Key('doctor-card')),
      ),
    );

    // Join today's queue for the child.
    final queueTab = find.descendant(
      of: find.byKey(const Key('booking-panel')),
      matching: find.text(t.joinQueue),
    );
    await reveal(tester, find.byKey(const Key('booking-panel')));
    await tapWhenShown(tester, queueTab);
    await tapWhenShown(tester, find.byKey(const Key('for-whom')));
    await tapWhenShown(tester, find.text('$child (ابن)').last);
    await screenshot(tester, 'doctor-booking');
    await tapWhenShown(tester, find.byKey(const Key('confirm-booking')));
    await pumpUntil(tester, find.byKey(const Key('live-card')));
    final childAppointment = appointmentIdOnScreen(tester);
    await screenshot(tester, 'live-queue');

    // The desk calls patients; the live page follows without a reload.
    final desk = await Desk.signIn();
    await desk.callUntil(childAppointment);
    await pumpUntil(
      tester,
      find.text(t.liveYourTurn),
      timeout: const Duration(seconds: 25),
    );
    await screenshot(tester, 'your-turn');

    // A push arriving while the app is open shows inside the app (Firebase mocked).
    push.foreground.add(
      PushMessage(appointmentId: childAppointment, body: 'حان دورك'),
    );
    await pumpUntil(tester, find.byKey(const Key('push-banner')));

    // Book again for the mother herself, then cancel that booking.
    await tester.binding.handlePopRoute();
    await reveal(tester, find.byKey(const Key('booking-panel')));
    await tapWhenShown(tester, queueTab);
    await tapWhenShown(tester, find.byKey(const Key('for-whom')));
    await tapWhenShown(tester, find.text(t.self).last);
    await tapWhenShown(tester, find.byKey(const Key('confirm-booking')));
    await pumpUntil(tester, find.byKey(const Key('live-card')));
    final ownAppointment = appointmentIdOnScreen(tester);
    expect(ownAppointment, isNot(childAppointment));
    await tapWhenShown(tester, find.byKey(const Key('cancel-booking')));
    await tapWhenShown(tester, find.byKey(const Key('cancel-yes')));
    await tester.pump(const Duration(seconds: 1));
    await tester.drag(find.byType(Scrollable).first, const Offset(0, 2000));
    await reveal(tester, find.text(t.statusCancelled));
    await screenshot(tester, 'cancelled');

    // The family list in the account tab.
    ProviderScope.containerOf(tester.element(find.byType(SehatiApp)))
        .read(routerProvider)
        .go('/account/family');
    await pumpUntil(tester, find.text(child));
    await screenshot(tester, 'family');

    // Phase 4: the medical record behind the app lock.
    final container = ProviderScope.containerOf(
      tester.element(find.byType(SehatiApp)),
    );
    final me = await container.read(apiClientProvider).getJson('me/patient/');
    final requestId = await doctorAsksForConsent(me['id'] as int);
    container.read(routerProvider).go('/record?tab=2');
    await pumpUntil(tester, find.byKey(const Key('pin-field')));
    await screenshot(tester, 'lock-create');
    await enter(tester, find.byKey(const Key('pin-field')), '2468');
    await enter(tester, find.byKey(const Key('pin-field')), '2468');
    await pumpUntil(tester, find.byKey(Key('request-$requestId')));
    await screenshot(tester, 'consent-request');
    await tapWhenShown(tester, find.byKey(Key('accept-$requestId')));
    await pumpUntil(tester, find.text(t.requestAccepted));

    await tapWhenShown(tester, find.byKey(const Key('tab-record')));
    await reveal(tester, find.text(seededComplaint));
    await tester.drag(find.byType(Scrollable).last, const Offset(0, 2000));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.byKey(const Key('record-allergies')), findsOneWidget);
    await screenshot(tester, 'record');

    await tapWhenShown(tester, find.byKey(const Key('tab-consents')));
    await pumpUntil(tester, find.text(t.consentRevoke));
    await screenshot(tester, 'consents');
    await tapWhenShown(tester, find.text(t.consentRevoke));
    await tapWhenShown(tester, find.byKey(const Key('confirm-revoke')));
    await pumpUntil(tester, find.text(t.consentRevokedDone));
    await pumpUntil(tester, find.textContaining(t.consentRevoked));

    await tapWhenShown(tester, find.byKey(const Key('tab-log')));
    // The doctor's request is listed; the patient's own answers are not.
    await pumpUntil(tester, find.textContaining('طلب الاطلاع على السجل'));
    await screenshot(tester, 'access-log');

    // Phase 5: the seeded lab result, with the low hemoglobin flagged.
    await tapWhenShown(tester, find.byKey(const Key('tab-labs')));
    await pumpUntil(tester, find.textContaining('الهيموجلوبين: \u206611.2'));
    expect(find.textContaining('منخفض'), findsWidgets);
    await screenshot(tester, 'lab-results');

    // Phase 6: the seeded prescription with its code and pharmacies that have the medicines.
    await tapWhenShown(tester, find.byKey(const Key('tab-rx')));
    await pumpUntil(tester, find.text('RXDEMO35'));
    expect(find.textContaining('أزيثرومايسين'), findsWidgets);
    await tapWhenShown(tester, find.textContaining(t.rxFindPharmacy));
    await pumpUntil(tester, find.textContaining('صيدلية الشفاء'));
    await screenshot(tester, 'prescription-pharmacies');

    // Phase 7: the seeded invoices; start a mock wallet payment, then decline it so the
    // seeded invoice stays open for the next run.
    container.read(routerProvider).go('/account/invoices');
    await pumpUntil(tester, find.text(t.invoiceStatusIssued));
    expect(find.text(t.invoiceStatusPaid), findsWidgets);
    await screenshot(tester, 'invoices');
    await tapWhenShown(tester, find.text(t.invoicePay));
    await tapWhenShown(tester, find.byKey(const Key('wallet-start')));
    await pumpUntil(tester, find.byKey(const Key('mock-wallet')));
    await screenshot(tester, 'mock-wallet');
    await tapWhenShown(tester, find.byKey(const Key('mock-decline')));
    await pumpUntil(tester, find.text(t.invoicePayFailed));
  });
}
