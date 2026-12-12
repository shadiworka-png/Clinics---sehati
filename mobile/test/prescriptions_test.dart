import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sehati_patient/auth/token_store.dart';
import 'package:sehati_patient/push/push_client.dart';
import 'package:sehati_patient/record/app_lock.dart';

import 'support/app_harness.dart';
import 'support/directory_data.dart';

Map<String, dynamic> drug(int id, String name, String form, String strength) =>
    {
      'id': id,
      'code': 'D$id',
      'generic_name': 'Generic',
      'name_ar': name,
      'form': form,
      'strength': strength,
    };

Map<String, dynamic> prescription({
  required int id,
  required String status,
  int dispensed = 0,
  List<String> pharmacies = const [],
}) => {
  'id': id,
  'code': 'RX7K2M9P',
  'status': status,
  'status_label': '',
  'note': '',
  'patient': {'id': 3, 'full_name': 'سارة', 'sex': 'female', 'age': 36},
  'doctor': {'id': 5, 'full_name': 'د. أنور ناجي الأغبري'},
  'facility': {'id': 1, 'name': 'مجمع الأمل الطبي'},
  'items': [
    {
      'id': id * 10,
      'drug': drug(1, 'أزيثرومايسين', 'أقراص', '500 mg'),
      'dose': 'قرص واحد',
      'frequency': 'مرة يوميًا',
      'duration': '3 أيام',
      'quantity': 2,
      'instructions': 'قبل الأكل بساعة',
      'dispensed': dispensed,
      'due': 2 - dispensed,
    },
  ],
  'dispenses': [
    for (final (i, name) in pharmacies.indexed)
      {
        'id': i + 1,
        'pharmacy': {'id': 9, 'name': name, 'phone': '04260015'},
        'pharmacist': 'سامية',
        'at': '2026-12-11T10:00:00Z',
        'note': '',
        'lines': const <Object>[],
      },
  ],
  'issued_at': '2026-12-11T09:00:00Z',
  'valid_until': '2099-01-10T09:00:00Z',
};

final openRx = prescription(id: 71, status: 'active');
final doneRx = prescription(
  id: 72,
  status: 'dispensed',
  dispensed: 2,
  pharmacies: ['صيدلية الشفاء'],
);

const pharmacies = [
  {
    'id': 9,
    'name': 'صيدلية الشفاء',
    'district': 'القاهرة',
    'address': 'شارع 26 سبتمبر',
    'phone': '04260015',
    'available': [1],
    'limited': <int>[],
    'missing': <int>[],
    'updated_at': '2026-12-12T08:00:00Z',
  },
  {
    'id': 10,
    'name': 'صيدلية ابن سينا',
    'district': 'المظفر',
    'address': 'شارع 26 سبتمبر',
    'phone': '04260016',
    'available': <int>[],
    'limited': [1],
    'missing': <int>[],
    'updated_at': '2026-12-12T08:00:00Z',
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
    h.backend.reply('GET me/prescriptions/', 200, {
      'count': 2,
      'next': null,
      'previous': null,
      'results': [openRx, doneRx],
    });
    h.backend.reply('GET me/prescriptions/71/pharmacies/', 200, pharmacies);
    const salt = 'abc';
    await h.settings.write('lock.pin', '$salt:${hashPin('2580', salt)}');
  });

  Future<void> openRxTab(WidgetTester tester) async {
    await h.pump(tester, location: '/record?tab=5');
    await tester.enterText(find.byKey(const Key('pin-field')), '2580');
    await tester.pumpAndSettle();
  }

  testWidgets('shows the code, the medicines and where it was dispensed', (
    tester,
  ) async {
    await openRxTab(tester);
    expect(find.text('RX7K2M9P'), findsOneWidget);
    expect(find.text('لم تُصرف بعد'), findsOneWidget);
    expect(find.textContaining('أزيثرومايسين · أقراص'), findsNWidgets(2));
    expect(find.text('قرص واحد · مرة يوميًا · 3 أيام'), findsNWidgets(2));
    expect(find.text('صُرف 0 من 2'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.text('صُرفت في صيدلية الشفاء'),
      200,
      scrollable: find.byType(Scrollable).last,
    );
    expect(find.text('صُرف 2 من 2'), findsOneWidget);
    expect(find.byKey(const Key('find-pharmacy-72')), findsNothing);
    expect(h.backend.paths, contains('GET me/prescriptions/'));
  });

  testWidgets('lists pharmacies that have the medicines', (tester) async {
    await openRxTab(tester);
    await tester.tap(find.byKey(const Key('find-pharmacy-71')));
    await tester.pumpAndSettle();
    expect(h.backend.paths, contains('GET me/prescriptions/71/pharmacies/'));
    expect(find.text('صيدلية الشفاء'), findsOneWidget);
    expect(find.textContaining('تتوفر كل الأدوية'), findsNWidgets(2));
    expect(find.textContaining('بعضها بكمية محدودة'), findsOneWidget);
  });

  testWidgets('a prescription notification opens the prescriptions tab', (
    tester,
  ) async {
    await h.pump(tester);
    h.push.opened.add(const PushMessage(kind: 'prescription'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('pin-field')), '2580');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('rx-71')), findsOneWidget);
  });
}
