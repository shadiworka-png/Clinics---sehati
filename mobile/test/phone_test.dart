import 'package:flutter_test/flutter_test.dart';
import 'package:sehati_patient/auth/phone.dart';

void main() {
  test('accepts the usual ways Yemenis write a mobile number', () {
    for (final input in [
      '777123456',
      '777 123 456',
      '+967777123456',
      '00967777123456',
      '0777123456',
      '٧٧٧١٢٣٤٥٦',
      '۷۷۷۱۲۳۴۵۶',
    ]) {
      expect(normalizeYemeniMobile(input), '777123456', reason: input);
    }
  });

  test('rejects landlines and wrong lengths', () {
    for (final input in [
      '04210000',
      '77712345',
      '7771234567',
      '677123456',
      '',
      'abc',
    ]) {
      expect(normalizeYemeniMobile(input), isNull, reason: input);
    }
  });
}
