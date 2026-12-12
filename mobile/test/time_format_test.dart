import 'package:flutter_test/flutter_test.dart';
import 'package:sehati_patient/app/time_format.dart';

void main() {
  test('API times read as 12-hour Arabic with صباحاً / مساءً', () {
    expect(formatTime('00:00'), '12:00 صباحاً');
    expect(formatTime('09:30'), '9:30 صباحاً');
    expect(formatTime('12:00:00'), '12:00 مساءً');
    expect(formatTime('16:05'), '4:05 مساءً');
    expect(formatTime(null), '');
    expect(formatTimeRange('08:00', '14:00'), '8:00 صباحاً – 2:00 مساءً');
  });

  test('moments are shown in Yemen time', () {
    expect(formatMomentTime(DateTime.utc(2026, 12, 11, 9)), '12:00 مساءً');
    expect(formatMomentTime(DateTime.utc(2026, 12, 11, 22, 15)), '1:15 صباحاً');
  });
}
