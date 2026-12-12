import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sehati_patient/auth/token_store.dart';
import 'package:sehati_patient/push/push_client.dart';
import 'package:sehati_patient/record/app_lock.dart';
import 'package:sehati_patient/screens/invoices_screen.dart';

import 'support/app_harness.dart';
import 'support/directory_data.dart';
import 'support/fake_backend.dart';

Map<String, dynamic> invoice({
  required int id,
  required String status,
  required int paid,
}) => {
  'id': id,
  'number': '1-2026-00000$id',
  'status': status,
  'status_label': '',
  'facility': {
    'id': 1,
    'name': 'مجمع الأمل الطبي',
    'kind': 'clinic',
    'address': 'شارع جمال',
    'phone': '04210000',
    'district': 'القاهرة',
  },
  'patient': 3,
  'customer_name': 'سارة',
  'customer_phone': '+967700000050',
  'appointment': null,
  'lab_order': null,
  'lines': [
    {
      'id': 1,
      'description': 'كشف عام',
      'quantity': 1,
      'unit_price': 3000,
      'total': 3000,
      'service': 1,
    },
    {
      'id': 2,
      'description': 'قياس سكر',
      'quantity': 1,
      'unit_price': 500,
      'total': 500,
      'service': null,
    },
  ],
  'total': 3500,
  'paid': paid,
  'balance': 3500 - paid,
  'payments': const <Object>[],
  'created_at': '2026-12-11T09:00:00Z',
  'issued_at': '2026-12-11T09:00:00Z',
  'void_reason': '',
};

void main() {
  late Harness h;
  var paid = false;

  setUp(() async {
    paid = false;
    h = Harness(
      tokens: const Tokens(access: 'a', refresh: 'r'),
    );
    h.backend.reply('GET me/', 200, me);
    h.backend.reply('GET specialties/', 200, specialties);
    h.backend.reply('GET me/dependents/', 200, const <Object>[]);
    h.backend.reply('POST me/devices/', 201);
    h.backend.on(
      'GET me/invoices/',
      (_, _) => FakeReply(200, {
        'count': 2,
        'next': null,
        'previous': null,
        'results': [
          invoice(
            id: 1,
            status: paid ? 'paid' : 'issued',
            paid: paid ? 3500 : 0,
          ),
          invoice(id: 2, status: 'paid', paid: 3500),
        ],
      }),
    );
    const salt = 'abc';
    await h.settings.write('lock.pin', '$salt:${hashPin('2580', salt)}');
  });

  Future<void> openInvoices(WidgetTester tester) async {
    await h.pump(tester, location: '/account/invoices');
    await tester.enterText(find.byKey(const Key('pin-field')), '2580');
    await tester.pumpAndSettle();
  }

  test('money is grouped and kept left-to-right', () {
    expect(money(3500), '\u20663,500\u2069');
    expect(money(1234567), '\u20661,234,567\u2069');
    expect(money(-500), '\u2066-500\u2069');
  });

  testWidgets('lists invoices with lines, totals and what is left', (
    tester,
  ) async {
    await openInvoices(tester);
    expect(find.text('مجمع الأمل الطبي'), findsNWidgets(2));
    expect(find.text('غير مدفوعة'), findsOneWidget);
    expect(find.text('مدفوعة'), findsOneWidget);
    expect(find.text('كشف عام'), findsNWidgets(2));
    expect(find.byKey(const Key('pay-1')), findsOneWidget);
    expect(find.byKey(const Key('pay-2')), findsNothing);
    expect(h.backend.paths, contains('GET me/invoices/'));
  });

  testWidgets('pays with the mock wallet', (tester) async {
    Map<String, dynamic>? started;
    Map<String, dynamic>? answered;
    h.backend.on('POST me/invoices/1/pay/', (_, body) {
      started = body;
      return const FakeReply(201, {
        'id': 9,
        'amount': 3500,
        'status': 'pending',
        'reference': 'MOCK-ABC',
        'mock_confirm': true,
      });
    });
    h.backend.on('POST payments/mock/MOCK-ABC/confirm/', (_, body) {
      answered = body;
      paid = true;
      return const FakeReply(200, {'id': 9, 'status': 'succeeded'});
    });
    await openInvoices(tester);
    await tester.tap(find.byKey(const Key('pay-1')));
    await tester.pumpAndSettle();
    expect(
      tester
          .widget<TextField>(find.byKey(const Key('wallet-phone')))
          .controller!
          .text,
      '+967700000050',
    );
    await tester.tap(find.byKey(const Key('wallet-start')));
    await tester.pumpAndSettle();
    expect(started, {'provider': 'mock', 'phone': '+967700000050'});
    expect(find.byKey(const Key('mock-wallet')), findsOneWidget);
    await tester.tap(find.byKey(const Key('mock-confirm')));
    await tester.pumpAndSettle();
    expect(answered, {'result': 'succeeded'});
    expect(find.text('تم الدفع بنجاح'), findsOneWidget);
    expect(find.byKey(const Key('pay-1')), findsNothing);
    expect(find.text('مدفوعة'), findsNWidgets(2));
  });

  testWidgets('an invoice notification opens the invoices', (tester) async {
    await h.pump(tester);
    h.push.opened.add(const PushMessage(kind: 'invoice'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('pin-field')), '2580');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('invoice-1')), findsOneWidget);
  });
}
