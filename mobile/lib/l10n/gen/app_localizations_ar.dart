// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Arabic (`ar`).
class AppLocalizationsAr extends AppLocalizations {
  AppLocalizationsAr([String locale = 'ar']) : super(locale);

  @override
  String get appName => 'صحتي';

  @override
  String get appTagline => 'منصة صحتي الموحدة';

  @override
  String get homeTitle => 'مرحبًا بك في صحتي';

  @override
  String get homeBody =>
      'ابحث عن طبيب، احجز موعدك، وتابع دورك في الطابور من هاتفك.';

  @override
  String get comingSoon => 'قريبًا';
}
