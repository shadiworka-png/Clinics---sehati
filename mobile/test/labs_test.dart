import 'package:flutter_test/flutter_test.dart';
import 'package:sehati_patient/models/labs.dart' show measure;
import 'package:sehati_patient/models/prescriptions.dart' show ltr;
import 'package:material_ui/material_ui.dart';
import 'package:sehati_patient/auth/token_store.dart';
import 'package:sehati_patient/push/push_client.dart';
import 'package:sehati_patient/record/app_lock.dart';

import 'support/app_harness.dart';
import 'support/directory_data.dart';
import 'support/fake_backend.dart';

Map<String, dynamic> test_(String code, String name, String unit) => {
  'id': code.hashCode,
  'code': code,
  'name_ar': name,
  'sample': 'دم',
  'unit': unit,
  'result_kind': 'number',
  'low': code == 'FBS' ? '70.000' : '12.000',
  'high': code == 'FBS' ? '100.000' : '17.500',
  'normal_text': '',
};

Map<String, dynamic> order({
  required int id,
  required String status,
  String? lab,
  List<Map<String, dynamic>> items = const [],
}) => {
  'id': id,
  'code': 'K7PQ2M9X',
  'status': status,
  'status_label': '',
  'priority': 'routine',
  'note': '',
  'patient': {'id': 3, 'full_name': 'سارة', 'sex': 'female', 'age': 36},
  'doctor': {'id': 5, 'full_name': 'د. أنور ناجي الأغبري'},
  'facility': {'id': 1, 'name': 'مجمع الأمل الطبي'},
  'lab': lab == null
      ? null
      : {'id': 7, 'name': lab, 'phone': '04250013', 'address': 'شارع التحرير'},
  'items': items,
  'total': status == 'ready' ? 2300 : null,
  'report': null,
  'created_at': '2026-12-11T09:00:00Z',
  'expires_at': '2027-01-10T09:00:00Z',
  'received_at': null,
  'ready_at': null,
  'corrected_at': null,
  'events': const <Object>[],
};

final openOrder = order(
  id: 61,
  status: 'ordered',
  items: [
    {
      'id': 1,
      'test': test_('CBC-HB', 'الهيموجلوبين', 'g/dL'),
      'price': null,
      'value': null,
      'flag': null,
    },
  ],
);

final readyOrder = order(
  id: 62,
  status: 'ready',
  lab: 'مختبر النور الطبي',
  items: [
    {
      'id': 2,
      'test': test_('CBC-HB', 'الهيموجلوبين', 'g/dL'),
      'price': '1500',
      'value': '9.5',
      'flag': 'low',
    },
    {
      'id': 3,
      'test': test_('FBS', 'سكر صائم', 'mg/dL'),
      'price': '800',
      'value': '90',
      'flag': 'normal',
    },
  ],
);

const labs = [
  {
    'id': 7,
    'name': 'مختبر النور الطبي',
    'district': 'القاهرة',
    'address': 'شارع التحرير',
    'phone': '04250013',
    'total': 1500,
    'turnaround_hours': 24,
  },
];

void main() {
  late Harness h;

  setUp(() async {
    h = Harness(
      tokens: const Tokens(access: 'a', refresh: 'r'),
    );
    h.backend.reply('GET me/', 200, me);
    h.backend.reply('GET specialties/', 200, specialties);
    h.backend.reply('GET me/dependents/', 200, const <Object>[]);
    h.backend.reply('POST me/devices/', 201);
    h.backend.reply('GET me/lab-orders/', 200, {
      'count': 2,
      'next': null,
      'previous': null,
      'results': [openOrder, readyOrder],
    });
    h.backend.reply('GET me/lab-orders/61/labs/', 200, labs);
    const salt = 'abc';
    await h.settings.write('lock.pin', '$salt:${hashPin('2580', salt)}');
  });

  Future<void> openLabs(WidgetTester tester) async {
    await h.pump(tester, location: '/record?tab=4');
    await tester.enterText(find.byKey(const Key('pin-field')), '2580');
    await tester.pumpAndSettle();
  }

  testWidgets('shows the order code and flagged results', (tester) async {
    await openLabs(tester);
    expect(find.text('K7PQ2M9X'), findsOneWidget);
    expect(find.text('بانتظار المختبر'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.byKey(const Key('lab-item-3')),
      200,
      scrollable: find.byType(Scrollable).last,
    );
    // Value and unit read left to right inside the Arabic line.
    expect(
      find.text('الهيموجلوبين: ${ltr('9.5 g/dL')} · منخفض'),
      findsOneWidget,
    );
    expect(find.text('المعدل الطبيعي: ${ltr('12 – 17.5 g/dL')}'), findsWidgets);
    expect(find.text('سكر صائم: ${ltr('90 mg/dL')}'), findsOneWidget);
    expect(measure('سلبي'), 'سلبي'); // Arabic results are left as they are
    expect(find.text('المجموع: 2300 ريال'), findsOneWidget);
    expect(h.backend.paths, contains('GET me/lab-orders/'));
  });

  testWidgets('the patient picks a lab', (tester) async {
    h.backend.on('POST me/lab-orders/61/choose-lab/', (req, body) {
      expect(body, {'lab': 7});
      return FakeReply(200, {...openOrder, 'lab': readyOrder['lab']});
    });
    await openLabs(tester);
    await tester.tap(find.byKey(const Key('choose-lab-61')));
    await tester.pumpAndSettle();
    expect(find.textContaining('1500 ريال'), findsOneWidget);
    await tester.tap(find.byKey(const Key('lab-choice-7')));
    await tester.pumpAndSettle();
    expect(h.backend.paths, contains('POST me/lab-orders/61/choose-lab/'));
    expect(find.textContaining('اخترت مختبر النور الطبي'), findsOneWidget);
  });

  testWidgets('the patient cancels an open order', (tester) async {
    h.backend.reply('POST me/lab-orders/61/cancel/', 200, {
      ...openOrder,
      'status': 'cancelled',
    });
    await openLabs(tester);
    await tester.tap(find.byKey(const Key('cancel-lab-61')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('confirm-cancel-lab')));
    await tester.pumpAndSettle();
    expect(h.backend.paths, contains('POST me/lab-orders/61/cancel/'));
    expect(find.text('أُلغي الطلب.'), findsOneWidget);
  });

  testWidgets('a results-ready notification opens the labs tab', (
    tester,
  ) async {
    await h.pump(tester);
    h.push.opened.add(const PushMessage(kind: 'lab_ready'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('pin-field')), '2580');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('lab-order-62')), findsOneWidget);
  });
}
