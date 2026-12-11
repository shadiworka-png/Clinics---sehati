import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'support/app_harness.dart';
import 'support/directory_data.dart';
import 'support/fake_backend.dart';

void main() {
  late Harness h;

  setUp(() {
    h = Harness();
    h.backend.reply('GET specialties/', 200, specialties);
    h.backend.reply('GET districts/', 200, districts);
    h.backend.reply('GET public/doctors/7/', 200, doctorProfile);
    h.backend.reply('GET public/facilities/1/', 200, {
      ...facility,
      'phone': '04210000',
      'description': '',
      'services': doctorProfile['services'],
      'doctors': [
        {'id': 7, 'full_name': 'د. منى أحمد العبسي', 'specialties': <Object>[]},
      ],
    });
  });

  testWidgets('patient searches, filters and opens a doctor', (tester) async {
    final queries = <Map<String, dynamic>>[];
    h.backend.on('GET search/doctors/', (request, _) {
      queries.add(request.uri.queryParameters);
      return FakeReply(200, page([doctorCard(7, 'د. منى أحمد العبسي')]));
    });
    await h.pump(tester);
    await tester.tap(find.byKey(const Key('home-search')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('doctor-card')), findsOneWidget);

    await tester.enterText(find.byKey(const Key('search-field')), 'منى');
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('available-today')));
    await tester.pumpAndSettle();
    expect(queries.last, {'available_today': '1', 'q': 'منى'});

    await tester.tap(find.byKey(const Key('doctor-card')));
    await tester.pumpAndSettle();
    expect(find.text('د. منى أحمد العبسي'), findsOneWidget);
    expect(find.text('في الطابور الآن: 4'), findsOneWidget);
    expect(find.text('معلم قريب: بجوار البريد'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('3000 ريال · 15 دقيقة'), 200);
    expect(find.text('3000 ريال · 15 دقيقة'), findsOneWidget);
    expect(find.text('السبت'), findsOneWidget);
  });

  testWidgets('specialty chips on the home screen open a filtered search', (
    tester,
  ) async {
    final queries = <Map<String, dynamic>>[];
    h.backend.on('GET search/doctors/', (request, _) {
      queries.add(request.uri.queryParameters);
      return FakeReply(200, page([]));
    });
    await h.pump(tester);
    await tester.tap(find.text('الباطنية'));
    await tester.pumpAndSettle();
    expect(queries.single, {'specialty': '6'});
    expect(
      find.text(
        'لم نجد نتائج بهذه المواصفات. جرّب كلمة أقصر أو أزل بعض الفلاتر.',
      ),
      findsOneWidget,
    );
  });

  testWidgets('more results load on demand', (tester) async {
    h.backend.on('GET search/doctors/', (request, _) {
      if (request.uri.queryParameters['page'] == '2') {
        return FakeReply(200, page([doctorCard(9, 'د. خالد')], count: 2));
      }
      return FakeReply(
        200,
        page([doctorCard(7, 'د. منى')], count: 2, next: 'p2'),
      );
    });
    await h.pump(tester);
    await tester.tap(find.byKey(const Key('home-search')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('عرض المزيد'));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('doctor-card')), findsNWidgets(2));
    expect(find.text('عرض المزيد'), findsNothing);
  });

  testWidgets('a doctor seen before still opens with no network', (
    tester,
  ) async {
    await h.cache.write('public/doctors/7/', doctorProfile);
    h.backend.offline = true;
    await h.pump(tester, location: '/doctors/7');
    expect(find.text('د. منى أحمد العبسي'), findsOneWidget);
    expect(find.text('لا يوجد اتصال. نعرض آخر بيانات محفوظة.'), findsOneWidget);
  });

  testWidgets('no network and nothing saved shows a retry button', (
    tester,
  ) async {
    h.backend.offline = true;
    await h.pump(tester, location: '/doctors/7');
    expect(find.textContaining('لا يوجد اتصال بالإنترنت'), findsOneWidget);
    h.backend.offline = false;
    await tester.tap(find.text('إعادة المحاولة'));
    await tester.pumpAndSettle();
    expect(find.text('د. منى أحمد العبسي'), findsOneWidget);
  });

  testWidgets('clinic page lists its doctors and services', (tester) async {
    h.backend.reply('GET search/facilities/', 200, page([facility]));
    h.backend.on('GET search/doctors/', (_, _) => FakeReply(200, page([])));
    await h.pump(tester);
    await tester.tap(find.byKey(const Key('home-search')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('العيادات'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('facility-card')));
    await tester.pumpAndSettle();
    expect(find.text('مجمع الأمل الطبي'), findsOneWidget);
    expect(find.byKey(const Key('doctor-card')), findsOneWidget);
    expect(find.text('كشف عام'), findsOneWidget);
  });
}
