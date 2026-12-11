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

  @override
  String get searchTitle => 'ابحث عن طبيب';

  @override
  String get searchHint => 'اسم الطبيب أو التخصص أو العيادة';

  @override
  String get searchTabDoctors => 'الأطباء';

  @override
  String get searchTabClinics => 'العيادات';

  @override
  String get specialty => 'التخصص';

  @override
  String get district => 'المديرية';

  @override
  String get all => 'الكل';

  @override
  String get availableToday => 'يعمل اليوم';

  @override
  String resultsCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count نتيجة',
      many: '$count نتيجة',
      few: '$count نتائج',
      two: 'نتيجتان',
      one: 'نتيجة واحدة',
      zero: 'لا توجد نتائج',
    );
    return '$_temp0';
  }

  @override
  String get noResults =>
      'لم نجد نتائج بهذه المواصفات. جرّب كلمة أقصر أو أزل بعض الفلاتر.';

  @override
  String get loadMore => 'عرض المزيد';

  @override
  String get specialtiesTitle => 'التخصصات';

  @override
  String get worksToday => 'يعمل اليوم';

  @override
  String get doctorFacility => 'مكان العمل';

  @override
  String get doctorHours => 'أوقات الدوام';

  @override
  String get doctorServices => 'الخدمات والأسعار';

  @override
  String get doctorAbout => 'نبذة';

  @override
  String get facilityPhone => 'هاتف المنشأة';

  @override
  String get facilityDoctors => 'الأطباء';

  @override
  String landmark(String landmark) {
    return 'معلم قريب: $landmark';
  }

  @override
  String priceYer(int price) {
    return '$price ريال';
  }

  @override
  String minutes(int count) {
    return '$count دقيقة';
  }

  @override
  String queueNow(int waiting) {
    return 'في الطابور الآن: $waiting';
  }

  @override
  String servingNow(int number) {
    return 'الرقم الحالي عند الطبيب: $number';
  }

  @override
  String get notWorkingToday => 'الطبيب لا يعمل اليوم.';

  @override
  String get cachedJustNow => 'معروض من آخر تحديث على هذا الهاتف';

  @override
  String cachedAgo(int minutes) {
    String _temp0 = intl.Intl.pluralLogic(
      minutes,
      locale: localeName,
      other: 'آخر تحديث قبل $minutes دقيقة',
      few: 'آخر تحديث قبل $minutes دقائق',
      two: 'آخر تحديث قبل دقيقتين',
      one: 'آخر تحديث قبل دقيقة',
    );
    return '$_temp0';
  }

  @override
  String get cachedOffline => 'لا يوجد اتصال. نعرض آخر بيانات محفوظة.';

  @override
  String get kindClinic => 'عيادة';

  @override
  String get kindLab => 'مختبر';

  @override
  String get kindPharmacy => 'صيدلية';

  @override
  String get weekday0 => 'السبت';

  @override
  String get weekday1 => 'الأحد';

  @override
  String get weekday2 => 'الاثنين';

  @override
  String get weekday3 => 'الثلاثاء';

  @override
  String get weekday4 => 'الأربعاء';

  @override
  String get weekday5 => 'الخميس';

  @override
  String get weekday6 => 'الجمعة';
}
