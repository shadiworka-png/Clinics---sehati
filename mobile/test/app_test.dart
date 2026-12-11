import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sehati_patient/app/theme.dart';

import 'support/app_harness.dart';

void main() {
  testWidgets('app is Arabic and right-to-left', (tester) async {
    await Harness().pump(tester);
    expect(find.text('صحتي'), findsWidgets);
    final context = tester.element(find.byType(Scaffold).first);
    expect(Directionality.of(context), TextDirection.rtl);
    expect(Localizations.localeOf(context).languageCode, 'ar');
  });

  testWidgets('uses the Arabic font from the web design', (tester) async {
    await Harness().pump(tester);
    final context = tester.element(find.byType(Scaffold).first);
    expect(Theme.of(context).textTheme.bodyMedium?.fontFamily, fontFamily);
  });

  testWidgets('fits a small phone with large system text', (tester) async {
    tester.view.physicalSize = const Size(360 * 2, 640 * 2);
    tester.view.devicePixelRatio = 2;
    tester.platformDispatcher.textScaleFactorTestValue = 1.5;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await Harness().pump(tester);
    expect(tester.takeException(), isNull);
  });
}
