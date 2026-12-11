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
  String homeGreeting(String name) {
    return 'أهلًا $name';
  }

  @override
  String get comingSoon => 'قريبًا';

  @override
  String get errorGeneric => 'حدث خطأ. حاول مرة أخرى.';

  @override
  String get errorOffline =>
      'لا يوجد اتصال بالإنترنت. تأكد من الشبكة وحاول مجددًا.';

  @override
  String get retry => 'إعادة المحاولة';

  @override
  String get loginButton => 'تسجيل الدخول';

  @override
  String get logoutButton => 'تسجيل الخروج';

  @override
  String get loginTitle => 'تسجيل الدخول إلى صحتي';

  @override
  String get loginIntro => 'أدخل رقم جوالك وسنرسل لك رمز دخول برسالة نصية.';

  @override
  String get phoneLabel => 'رقم الجوال';

  @override
  String get phoneHint => 'مثال: 777123456';

  @override
  String get phoneInvalid => 'أدخل رقم جوال يمني من 9 أرقام يبدأ بـ 7';

  @override
  String get sendCode => 'أرسل رمز الدخول';

  @override
  String get codeLabel => 'رمز الدخول';

  @override
  String codeHint(String phone) {
    return 'أرسلنا رمزًا من 6 أرقام إلى $phone';
  }

  @override
  String get verify => 'دخول';

  @override
  String get changePhone => 'تغيير الرقم';

  @override
  String get resend => 'إعادة إرسال الرمز';

  @override
  String resendIn(int seconds) {
    return 'إعادة الإرسال بعد $seconds ثانية';
  }

  @override
  String get codeResent => 'أرسلنا رمزًا جديدًا';

  @override
  String get nameTitle => 'ما اسمك؟';

  @override
  String get nameIntro =>
      'اكتب اسمك الكامل كما في البطاقة، ليظهر للعيادة عند الحجز.';

  @override
  String get nameLabel => 'الاسم الكامل';

  @override
  String get nameRequired => 'اكتب اسمك الكامل';

  @override
  String get continueButton => 'متابعة';

  @override
  String get staffAccountTitle => 'هذا الحساب لإدارة منشأة';

  @override
  String get staffAccountBody =>
      'حسابات المدراء وأصحاب المنشآت تُستخدم من لوحة التحكم على الموقع. تطبيق صحتي مخصص للمرضى.';

  @override
  String get backButton => 'رجوع';
}
