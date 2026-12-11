import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:sehati_patient/account/patient_form.dart';
import 'package:sehati_patient/app/config.dart';
import 'package:sehati_patient/app/version.dart';
import 'package:sehati_patient/models/patient.dart';

void main() {
  test('versions compare as numbers, part by part', () {
    expect(compareVersions('0.1.0', '0.1.0'), 0);
    expect(compareVersions('0.1.0', '0.2.0'), -1);
    expect(compareVersions('0.10.0', '0.9.9'), 1);
    expect(compareVersions('1.0', '1.0.0'), 0);
    expect(compareVersions('1.0.0+7', '1.0.0'), 0);
    expect(compareVersions('2', '1.9.9'), 1);
  });

  test('only a real minimum version blocks the app', () {
    expect(isBelow('0.1.0', '0.2.0'), isTrue);
    expect(isBelow('0.1.0', '0.1.0'), isFalse);
    expect(isBelow('0.1.0', ''), isFalse);
    expect(isBelow('0.1.0', null), isFalse);
  });

  test('the version shown matches pubspec.yaml', () {
    final pubspec = File('pubspec.yaml').readAsStringSync();
    final version = RegExp(
      r'^version:\s*([\d.]+)',
      multiLine: true,
    ).firstMatch(pubspec)![1];
    expect(appVersion, version);
  });

  test('birth dates are typed as year-month-day', () {
    expect(parseBirthDate('2015-03-21'), DateTime(2015, 3, 21));
    expect(parseBirthDate(' 2015/3/1 '), DateTime(2015, 3, 1));
    expect(parseBirthDate('2015-02-31'), isNull);
    expect(parseBirthDate('21-03-2015'), isNull);
    expect(parseBirthDate(''), isNull);
  });

  test('age in whole years', () {
    final p = Patient(
      id: 1,
      fullName: 'x',
      dateOfBirth: DateTime(2020, 6, 15),
      sex: 'male',
    );
    expect(p.ageOn(DateTime(2026, 6, 14)), 5);
    expect(p.ageOn(DateTime(2026, 6, 15)), 6);
  });
}
