import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show GlobalMaterialLocalizations;
import 'package:intl/intl.dart' as intl;

import 'app_localizations_ar.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'gen/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegates.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        ...GlobalMaterialLocalizations.delegates,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[Locale('ar')];

  /// No description provided for @appName.
  ///
  /// In ar, this message translates to:
  /// **'صحتي'**
  String get appName;

  /// No description provided for @appTagline.
  ///
  /// In ar, this message translates to:
  /// **'منصة صحتي الموحدة'**
  String get appTagline;

  /// No description provided for @homeTitle.
  ///
  /// In ar, this message translates to:
  /// **'مرحبًا بك في صحتي'**
  String get homeTitle;

  /// No description provided for @homeBody.
  ///
  /// In ar, this message translates to:
  /// **'ابحث عن طبيب، احجز موعدك، وتابع دورك في الطابور من هاتفك.'**
  String get homeBody;

  /// No description provided for @homeGreeting.
  ///
  /// In ar, this message translates to:
  /// **'أهلًا {name}'**
  String homeGreeting(String name);

  /// No description provided for @comingSoon.
  ///
  /// In ar, this message translates to:
  /// **'قريبًا'**
  String get comingSoon;

  /// No description provided for @errorGeneric.
  ///
  /// In ar, this message translates to:
  /// **'حدث خطأ. حاول مرة أخرى.'**
  String get errorGeneric;

  /// No description provided for @errorOffline.
  ///
  /// In ar, this message translates to:
  /// **'لا يوجد اتصال بالإنترنت. تأكد من الشبكة وحاول مجددًا.'**
  String get errorOffline;

  /// No description provided for @retry.
  ///
  /// In ar, this message translates to:
  /// **'إعادة المحاولة'**
  String get retry;

  /// No description provided for @loginButton.
  ///
  /// In ar, this message translates to:
  /// **'تسجيل الدخول'**
  String get loginButton;

  /// No description provided for @logoutButton.
  ///
  /// In ar, this message translates to:
  /// **'تسجيل الخروج'**
  String get logoutButton;

  /// No description provided for @loginTitle.
  ///
  /// In ar, this message translates to:
  /// **'تسجيل الدخول إلى صحتي'**
  String get loginTitle;

  /// No description provided for @loginIntro.
  ///
  /// In ar, this message translates to:
  /// **'أدخل رقم جوالك وسنرسل لك رمز دخول برسالة نصية.'**
  String get loginIntro;

  /// No description provided for @phoneLabel.
  ///
  /// In ar, this message translates to:
  /// **'رقم الجوال'**
  String get phoneLabel;

  /// No description provided for @phoneHint.
  ///
  /// In ar, this message translates to:
  /// **'مثال: 777123456'**
  String get phoneHint;

  /// No description provided for @phoneInvalid.
  ///
  /// In ar, this message translates to:
  /// **'أدخل رقم جوال يمني من 9 أرقام يبدأ بـ 7'**
  String get phoneInvalid;

  /// No description provided for @sendCode.
  ///
  /// In ar, this message translates to:
  /// **'أرسل رمز الدخول'**
  String get sendCode;

  /// No description provided for @codeLabel.
  ///
  /// In ar, this message translates to:
  /// **'رمز الدخول'**
  String get codeLabel;

  /// No description provided for @codeHint.
  ///
  /// In ar, this message translates to:
  /// **'أرسلنا رمزًا من 6 أرقام إلى {phone}'**
  String codeHint(String phone);

  /// No description provided for @verify.
  ///
  /// In ar, this message translates to:
  /// **'دخول'**
  String get verify;

  /// No description provided for @changePhone.
  ///
  /// In ar, this message translates to:
  /// **'تغيير الرقم'**
  String get changePhone;

  /// No description provided for @resend.
  ///
  /// In ar, this message translates to:
  /// **'إعادة إرسال الرمز'**
  String get resend;

  /// No description provided for @resendIn.
  ///
  /// In ar, this message translates to:
  /// **'إعادة الإرسال بعد {seconds} ثانية'**
  String resendIn(int seconds);

  /// No description provided for @codeResent.
  ///
  /// In ar, this message translates to:
  /// **'أرسلنا رمزًا جديدًا'**
  String get codeResent;

  /// No description provided for @nameTitle.
  ///
  /// In ar, this message translates to:
  /// **'ما اسمك؟'**
  String get nameTitle;

  /// No description provided for @nameIntro.
  ///
  /// In ar, this message translates to:
  /// **'اكتب اسمك الكامل كما في البطاقة، ليظهر للعيادة عند الحجز.'**
  String get nameIntro;

  /// No description provided for @nameLabel.
  ///
  /// In ar, this message translates to:
  /// **'الاسم الكامل'**
  String get nameLabel;

  /// No description provided for @nameRequired.
  ///
  /// In ar, this message translates to:
  /// **'اكتب اسمك الكامل'**
  String get nameRequired;

  /// No description provided for @continueButton.
  ///
  /// In ar, this message translates to:
  /// **'متابعة'**
  String get continueButton;

  /// No description provided for @staffAccountTitle.
  ///
  /// In ar, this message translates to:
  /// **'هذا الحساب لإدارة منشأة'**
  String get staffAccountTitle;

  /// No description provided for @staffAccountBody.
  ///
  /// In ar, this message translates to:
  /// **'حسابات المدراء وأصحاب المنشآت تُستخدم من لوحة التحكم على الموقع. تطبيق صحتي مخصص للمرضى.'**
  String get staffAccountBody;

  /// No description provided for @backButton.
  ///
  /// In ar, this message translates to:
  /// **'رجوع'**
  String get backButton;

  /// No description provided for @searchTitle.
  ///
  /// In ar, this message translates to:
  /// **'ابحث عن طبيب'**
  String get searchTitle;

  /// No description provided for @searchHint.
  ///
  /// In ar, this message translates to:
  /// **'اسم الطبيب أو التخصص أو العيادة'**
  String get searchHint;

  /// No description provided for @searchTabDoctors.
  ///
  /// In ar, this message translates to:
  /// **'الأطباء'**
  String get searchTabDoctors;

  /// No description provided for @searchTabClinics.
  ///
  /// In ar, this message translates to:
  /// **'العيادات'**
  String get searchTabClinics;

  /// No description provided for @specialty.
  ///
  /// In ar, this message translates to:
  /// **'التخصص'**
  String get specialty;

  /// No description provided for @district.
  ///
  /// In ar, this message translates to:
  /// **'المديرية'**
  String get district;

  /// No description provided for @all.
  ///
  /// In ar, this message translates to:
  /// **'الكل'**
  String get all;

  /// No description provided for @availableToday.
  ///
  /// In ar, this message translates to:
  /// **'يعمل اليوم'**
  String get availableToday;

  /// No description provided for @resultsCount.
  ///
  /// In ar, this message translates to:
  /// **'{count, plural, =0{لا توجد نتائج} =1{نتيجة واحدة} =2{نتيجتان} few{{count} نتائج} many{{count} نتيجة} other{{count} نتيجة}}'**
  String resultsCount(int count);

  /// No description provided for @noResults.
  ///
  /// In ar, this message translates to:
  /// **'لم نجد نتائج بهذه المواصفات. جرّب كلمة أقصر أو أزل بعض الفلاتر.'**
  String get noResults;

  /// No description provided for @loadMore.
  ///
  /// In ar, this message translates to:
  /// **'عرض المزيد'**
  String get loadMore;

  /// No description provided for @specialtiesTitle.
  ///
  /// In ar, this message translates to:
  /// **'التخصصات'**
  String get specialtiesTitle;

  /// No description provided for @worksToday.
  ///
  /// In ar, this message translates to:
  /// **'يعمل اليوم'**
  String get worksToday;

  /// No description provided for @doctorFacility.
  ///
  /// In ar, this message translates to:
  /// **'مكان العمل'**
  String get doctorFacility;

  /// No description provided for @doctorHours.
  ///
  /// In ar, this message translates to:
  /// **'أوقات الدوام'**
  String get doctorHours;

  /// No description provided for @doctorServices.
  ///
  /// In ar, this message translates to:
  /// **'الخدمات والأسعار'**
  String get doctorServices;

  /// No description provided for @doctorAbout.
  ///
  /// In ar, this message translates to:
  /// **'نبذة'**
  String get doctorAbout;

  /// No description provided for @facilityPhone.
  ///
  /// In ar, this message translates to:
  /// **'هاتف المنشأة'**
  String get facilityPhone;

  /// No description provided for @facilityDoctors.
  ///
  /// In ar, this message translates to:
  /// **'الأطباء'**
  String get facilityDoctors;

  /// No description provided for @landmark.
  ///
  /// In ar, this message translates to:
  /// **'معلم قريب: {landmark}'**
  String landmark(String landmark);

  /// No description provided for @priceYer.
  ///
  /// In ar, this message translates to:
  /// **'{price} ريال'**
  String priceYer(int price);

  /// No description provided for @minutes.
  ///
  /// In ar, this message translates to:
  /// **'{count} دقيقة'**
  String minutes(int count);

  /// No description provided for @queueNow.
  ///
  /// In ar, this message translates to:
  /// **'في الطابور الآن: {waiting}'**
  String queueNow(int waiting);

  /// No description provided for @servingNow.
  ///
  /// In ar, this message translates to:
  /// **'الرقم الحالي عند الطبيب: {number}'**
  String servingNow(int number);

  /// No description provided for @notWorkingToday.
  ///
  /// In ar, this message translates to:
  /// **'الطبيب لا يعمل اليوم.'**
  String get notWorkingToday;

  /// No description provided for @cachedJustNow.
  ///
  /// In ar, this message translates to:
  /// **'معروض من آخر تحديث على هذا الهاتف'**
  String get cachedJustNow;

  /// No description provided for @cachedAgo.
  ///
  /// In ar, this message translates to:
  /// **'{minutes, plural, =1{آخر تحديث قبل دقيقة} =2{آخر تحديث قبل دقيقتين} few{آخر تحديث قبل {minutes} دقائق} other{آخر تحديث قبل {minutes} دقيقة}}'**
  String cachedAgo(int minutes);

  /// No description provided for @cachedOffline.
  ///
  /// In ar, this message translates to:
  /// **'لا يوجد اتصال. نعرض آخر بيانات محفوظة.'**
  String get cachedOffline;

  /// No description provided for @kindClinic.
  ///
  /// In ar, this message translates to:
  /// **'عيادة'**
  String get kindClinic;

  /// No description provided for @kindLab.
  ///
  /// In ar, this message translates to:
  /// **'مختبر'**
  String get kindLab;

  /// No description provided for @kindPharmacy.
  ///
  /// In ar, this message translates to:
  /// **'صيدلية'**
  String get kindPharmacy;

  /// No description provided for @weekday0.
  ///
  /// In ar, this message translates to:
  /// **'السبت'**
  String get weekday0;

  /// No description provided for @weekday1.
  ///
  /// In ar, this message translates to:
  /// **'الأحد'**
  String get weekday1;

  /// No description provided for @weekday2.
  ///
  /// In ar, this message translates to:
  /// **'الاثنين'**
  String get weekday2;

  /// No description provided for @weekday3.
  ///
  /// In ar, this message translates to:
  /// **'الثلاثاء'**
  String get weekday3;

  /// No description provided for @weekday4.
  ///
  /// In ar, this message translates to:
  /// **'الأربعاء'**
  String get weekday4;

  /// No description provided for @weekday5.
  ///
  /// In ar, this message translates to:
  /// **'الخميس'**
  String get weekday5;

  /// No description provided for @weekday6.
  ///
  /// In ar, this message translates to:
  /// **'الجمعة'**
  String get weekday6;

  /// No description provided for @navHome.
  ///
  /// In ar, this message translates to:
  /// **'الرئيسية'**
  String get navHome;

  /// No description provided for @navAppointments.
  ///
  /// In ar, this message translates to:
  /// **'مواعيدي'**
  String get navAppointments;

  /// No description provided for @navAccount.
  ///
  /// In ar, this message translates to:
  /// **'حسابي'**
  String get navAccount;

  /// No description provided for @bookTitle.
  ///
  /// In ar, this message translates to:
  /// **'احجز'**
  String get bookTitle;

  /// No description provided for @bookTime.
  ///
  /// In ar, this message translates to:
  /// **'موعد بوقت محدد'**
  String get bookTime;

  /// No description provided for @joinQueue.
  ///
  /// In ar, this message translates to:
  /// **'طابور اليوم'**
  String get joinQueue;

  /// No description provided for @service.
  ///
  /// In ar, this message translates to:
  /// **'الخدمة'**
  String get service;

  /// No description provided for @noService.
  ///
  /// In ar, this message translates to:
  /// **'كشف عام'**
  String get noService;

  /// No description provided for @day.
  ///
  /// In ar, this message translates to:
  /// **'اليوم'**
  String get day;

  /// No description provided for @today.
  ///
  /// In ar, this message translates to:
  /// **'اليوم'**
  String get today;

  /// No description provided for @tomorrow.
  ///
  /// In ar, this message translates to:
  /// **'غدًا'**
  String get tomorrow;

  /// No description provided for @chooseSlot.
  ///
  /// In ar, this message translates to:
  /// **'اختر الوقت'**
  String get chooseSlot;

  /// No description provided for @noSlots.
  ///
  /// In ar, this message translates to:
  /// **'لا توجد مواعيد متاحة في هذا اليوم. جرّب يومًا آخر.'**
  String get noSlots;

  /// No description provided for @forWhom.
  ///
  /// In ar, this message translates to:
  /// **'الحجز لـ'**
  String get forWhom;

  /// No description provided for @self.
  ///
  /// In ar, this message translates to:
  /// **'لي أنا'**
  String get self;

  /// No description provided for @loginToBook.
  ///
  /// In ar, this message translates to:
  /// **'سجّل الدخول لإتمام الحجز'**
  String get loginToBook;

  /// No description provided for @profileRequired.
  ///
  /// In ar, this message translates to:
  /// **'أكمل ملفك الشخصي أولًا (الاسم وتاريخ الميلاد) ثم عد للحجز.'**
  String get profileRequired;

  /// No description provided for @completeProfile.
  ///
  /// In ar, this message translates to:
  /// **'إكمال الملف'**
  String get completeProfile;

  /// No description provided for @confirmBooking.
  ///
  /// In ar, this message translates to:
  /// **'تأكيد الحجز'**
  String get confirmBooking;

  /// No description provided for @confirmJoin.
  ///
  /// In ar, this message translates to:
  /// **'تأكيد الانضمام'**
  String get confirmJoin;

  /// No description provided for @remoteQueueOff.
  ///
  /// In ar, this message translates to:
  /// **'هذه المنشأة لا تتيح الانضمام للطابور عن بُعد. يمكنك الحجز بموعد أو الحضور مباشرة.'**
  String get remoteQueueOff;

  /// No description provided for @queuePaused.
  ///
  /// In ar, this message translates to:
  /// **'الطابور متوقف مؤقتًا الآن.'**
  String get queuePaused;

  /// No description provided for @queueClosed.
  ///
  /// In ar, this message translates to:
  /// **'الطابور مغلق اليوم.'**
  String get queueClosed;

  /// No description provided for @bookingCheckAfterDrop.
  ///
  /// In ar, this message translates to:
  /// **'انقطع الاتصال أثناء الحجز. تحققنا من مواعيدك قبل المحاولة من جديد.'**
  String get bookingCheckAfterDrop;

  /// No description provided for @appointmentsTitle.
  ///
  /// In ar, this message translates to:
  /// **'مواعيدي'**
  String get appointmentsTitle;

  /// No description provided for @upcoming.
  ///
  /// In ar, this message translates to:
  /// **'القادمة'**
  String get upcoming;

  /// No description provided for @past.
  ///
  /// In ar, this message translates to:
  /// **'السابقة'**
  String get past;

  /// No description provided for @noAppointments.
  ///
  /// In ar, this message translates to:
  /// **'لا توجد مواعيد.'**
  String get noAppointments;

  /// No description provided for @findDoctor.
  ///
  /// In ar, this message translates to:
  /// **'ابحث عن طبيب'**
  String get findDoctor;

  /// No description provided for @cancelBooking.
  ///
  /// In ar, this message translates to:
  /// **'إلغاء الحجز'**
  String get cancelBooking;

  /// No description provided for @cancelConfirm.
  ///
  /// In ar, this message translates to:
  /// **'هل تريد إلغاء هذا الحجز؟'**
  String get cancelConfirm;

  /// No description provided for @cancelYes.
  ///
  /// In ar, this message translates to:
  /// **'نعم، ألغِ الحجز'**
  String get cancelYes;

  /// No description provided for @cancelNo.
  ///
  /// In ar, this message translates to:
  /// **'لا'**
  String get cancelNo;

  /// No description provided for @cancelled.
  ///
  /// In ar, this message translates to:
  /// **'تم إلغاء الحجز'**
  String get cancelled;

  /// No description provided for @cancelHint.
  ///
  /// In ar, this message translates to:
  /// **'يمكن الإلغاء حتى موعد الإلغاء المسموح في المنشأة.'**
  String get cancelHint;

  /// No description provided for @booked.
  ///
  /// In ar, this message translates to:
  /// **'تم الحجز بنجاح'**
  String get booked;

  /// No description provided for @yourNumber.
  ///
  /// In ar, this message translates to:
  /// **'رقمك {number}'**
  String yourNumber(int number);

  /// No description provided for @atTime.
  ///
  /// In ar, this message translates to:
  /// **'الساعة {time}'**
  String atTime(String time);

  /// No description provided for @forPatient.
  ///
  /// In ar, this message translates to:
  /// **'المريض: {name}'**
  String forPatient(String name);

  /// No description provided for @followTurn.
  ///
  /// In ar, this message translates to:
  /// **'تابع دورك'**
  String get followTurn;

  /// No description provided for @kindScheduled.
  ///
  /// In ar, this message translates to:
  /// **'موعد محدد'**
  String get kindScheduled;

  /// No description provided for @kindQueue.
  ///
  /// In ar, this message translates to:
  /// **'طابور اليوم'**
  String get kindQueue;

  /// No description provided for @statusBooked.
  ///
  /// In ar, this message translates to:
  /// **'محجوز'**
  String get statusBooked;

  /// No description provided for @statusCheckedIn.
  ///
  /// In ar, this message translates to:
  /// **'حاضر'**
  String get statusCheckedIn;

  /// No description provided for @statusCalled.
  ///
  /// In ar, this message translates to:
  /// **'تم النداء'**
  String get statusCalled;

  /// No description provided for @statusInConsultation.
  ///
  /// In ar, this message translates to:
  /// **'عند الطبيب'**
  String get statusInConsultation;

  /// No description provided for @statusDone.
  ///
  /// In ar, this message translates to:
  /// **'انتهى'**
  String get statusDone;

  /// No description provided for @statusCancelled.
  ///
  /// In ar, this message translates to:
  /// **'ملغى'**
  String get statusCancelled;

  /// No description provided for @statusNoShow.
  ///
  /// In ar, this message translates to:
  /// **'لم يحضر'**
  String get statusNoShow;

  /// No description provided for @liveTitle.
  ///
  /// In ar, this message translates to:
  /// **'متابعة الدور'**
  String get liveTitle;

  /// No description provided for @liveYourNumber.
  ///
  /// In ar, this message translates to:
  /// **'رقمك'**
  String get liveYourNumber;

  /// No description provided for @liveServing.
  ///
  /// In ar, this message translates to:
  /// **'الرقم الحالي'**
  String get liveServing;

  /// No description provided for @liveAhead.
  ///
  /// In ar, this message translates to:
  /// **'{count, plural, =0{لا أحد أمامك} =1{أمامك مريض واحد} =2{أمامك مريضان} few{أمامك {count} مرضى} many{أمامك {count} مريضًا} other{أمامك {count} مريض}}'**
  String liveAhead(int count);

  /// No description provided for @liveNext.
  ///
  /// In ar, this message translates to:
  /// **'أنت التالي، استعد'**
  String get liveNext;

  /// No description provided for @liveWait.
  ///
  /// In ar, this message translates to:
  /// **'الانتظار المتوقع {min}–{max} دقيقة'**
  String liveWait(int min, int max);

  /// No description provided for @liveNotInLine.
  ///
  /// In ar, this message translates to:
  /// **'ستدخل الطابور عند تسجيل حضورك في الاستقبال.'**
  String get liveNotInLine;

  /// No description provided for @liveYourTurn.
  ///
  /// In ar, this message translates to:
  /// **'حان دورك، تفضل إلى غرفة الطبيب'**
  String get liveYourTurn;

  /// No description provided for @liveWithDoctor.
  ///
  /// In ar, this message translates to:
  /// **'أنت الآن عند الطبيب'**
  String get liveWithDoctor;

  /// No description provided for @liveFinished.
  ///
  /// In ar, this message translates to:
  /// **'انتهت الزيارة. نتمنى لك الصحة.'**
  String get liveFinished;

  /// No description provided for @liveCancelled.
  ///
  /// In ar, this message translates to:
  /// **'هذا الحجز ملغى.'**
  String get liveCancelled;

  /// No description provided for @liveNoShow.
  ///
  /// In ar, this message translates to:
  /// **'سُجّل الحجز كغياب.'**
  String get liveNoShow;

  /// No description provided for @livePaused.
  ///
  /// In ar, this message translates to:
  /// **'الطابور متوقف مؤقتًا، سيُستأنف قريبًا.'**
  String get livePaused;

  /// No description provided for @liveClosed.
  ///
  /// In ar, this message translates to:
  /// **'الطابور مغلق.'**
  String get liveClosed;

  /// No description provided for @liveModeLive.
  ///
  /// In ar, this message translates to:
  /// **'تحديث مباشر'**
  String get liveModeLive;

  /// No description provided for @liveModePolling.
  ///
  /// In ar, this message translates to:
  /// **'يتحدّث كل بضع ثوانٍ'**
  String get liveModePolling;

  /// No description provided for @liveEstimateNote.
  ///
  /// In ar, this message translates to:
  /// **'الوقت تقديري ويعتمد على مدة الكشف الفعلية.'**
  String get liveEstimateNote;

  /// No description provided for @accountTitle.
  ///
  /// In ar, this message translates to:
  /// **'حسابي'**
  String get accountTitle;

  /// No description provided for @myProfile.
  ///
  /// In ar, this message translates to:
  /// **'ملفي الشخصي'**
  String get myProfile;

  /// No description provided for @myProfileHint.
  ///
  /// In ar, this message translates to:
  /// **'الاسم وتاريخ الميلاد والجنس'**
  String get myProfileHint;

  /// No description provided for @profileMissing.
  ///
  /// In ar, this message translates to:
  /// **'لم تكمل ملفك بعد. تحتاجه العيادة عند الحجز.'**
  String get profileMissing;

  /// No description provided for @familyTitle.
  ///
  /// In ar, this message translates to:
  /// **'أفراد العائلة'**
  String get familyTitle;

  /// No description provided for @familyHint.
  ///
  /// In ar, this message translates to:
  /// **'احجز لأطفالك أو والديك من حسابك'**
  String get familyHint;

  /// No description provided for @familyEmpty.
  ///
  /// In ar, this message translates to:
  /// **'لم تضف أحدًا بعد. أضف أطفالك أو والديك لتحجز لهم من حسابك.'**
  String get familyEmpty;

  /// No description provided for @addFamilyMember.
  ///
  /// In ar, this message translates to:
  /// **'إضافة فرد'**
  String get addFamilyMember;

  /// No description provided for @editFamilyMember.
  ///
  /// In ar, this message translates to:
  /// **'تعديل البيانات'**
  String get editFamilyMember;

  /// No description provided for @newFamilyMember.
  ///
  /// In ar, this message translates to:
  /// **'فرد جديد من العائلة'**
  String get newFamilyMember;

  /// No description provided for @birthDateLabel.
  ///
  /// In ar, this message translates to:
  /// **'تاريخ الميلاد'**
  String get birthDateLabel;

  /// No description provided for @birthDateHint.
  ///
  /// In ar, this message translates to:
  /// **'سنة-شهر-يوم، مثال: 2015-03-21'**
  String get birthDateHint;

  /// No description provided for @birthDateInvalid.
  ///
  /// In ar, this message translates to:
  /// **'اكتب التاريخ بالشكل 2015-03-21'**
  String get birthDateInvalid;

  /// No description provided for @birthDateFuture.
  ///
  /// In ar, this message translates to:
  /// **'تاريخ الميلاد في المستقبل'**
  String get birthDateFuture;

  /// No description provided for @pickDate.
  ///
  /// In ar, this message translates to:
  /// **'اختر من التقويم'**
  String get pickDate;

  /// No description provided for @sexLabel.
  ///
  /// In ar, this message translates to:
  /// **'الجنس'**
  String get sexLabel;

  /// No description provided for @sexMale.
  ///
  /// In ar, this message translates to:
  /// **'ذكر'**
  String get sexMale;

  /// No description provided for @sexFemale.
  ///
  /// In ar, this message translates to:
  /// **'أنثى'**
  String get sexFemale;

  /// No description provided for @sexRequired.
  ///
  /// In ar, this message translates to:
  /// **'اختر الجنس'**
  String get sexRequired;

  /// No description provided for @relationshipLabel.
  ///
  /// In ar, this message translates to:
  /// **'صلة القرابة'**
  String get relationshipLabel;

  /// No description provided for @relationshipHint.
  ///
  /// In ar, this message translates to:
  /// **'مثال: ابن، ابنة، أم، أب'**
  String get relationshipHint;

  /// No description provided for @saveButton.
  ///
  /// In ar, this message translates to:
  /// **'حفظ'**
  String get saveButton;

  /// No description provided for @saved.
  ///
  /// In ar, this message translates to:
  /// **'تم الحفظ'**
  String get saved;

  /// No description provided for @ageYears.
  ///
  /// In ar, this message translates to:
  /// **'{years} سنة'**
  String ageYears(int years);

  /// No description provided for @settingsTitle.
  ///
  /// In ar, this message translates to:
  /// **'الإعدادات'**
  String get settingsTitle;

  /// No description provided for @notificationsSwitch.
  ///
  /// In ar, this message translates to:
  /// **'إشعارات الدور والمواعيد'**
  String get notificationsSwitch;

  /// No description provided for @notificationsHint.
  ///
  /// In ar, this message translates to:
  /// **'عند إيقافها تصلك الرسائل المهمة برسالة نصية فقط.'**
  String get notificationsHint;

  /// No description provided for @appVersion.
  ///
  /// In ar, this message translates to:
  /// **'إصدار التطبيق {version}'**
  String appVersion(String version);

  /// No description provided for @supportPhone.
  ///
  /// In ar, this message translates to:
  /// **'الدعم: {phone}'**
  String supportPhone(String phone);

  /// No description provided for @updateTitle.
  ///
  /// In ar, this message translates to:
  /// **'يلزم تحديث التطبيق'**
  String get updateTitle;

  /// No description provided for @updateBody.
  ///
  /// In ar, this message translates to:
  /// **'هذا الإصدار من صحتي لم يعد مدعومًا. حدّث التطبيق لتتابع الحجز ومتابعة دورك.'**
  String get updateBody;

  /// No description provided for @updateButton.
  ///
  /// In ar, this message translates to:
  /// **'تحديث التطبيق'**
  String get updateButton;

  /// No description provided for @updateAvailable.
  ///
  /// In ar, this message translates to:
  /// **'يتوفر إصدار أحدث من صحتي'**
  String get updateAvailable;

  /// No description provided for @nextAppointment.
  ///
  /// In ar, this message translates to:
  /// **'موعدك القادم'**
  String get nextAppointment;

  /// No description provided for @viewAppointment.
  ///
  /// In ar, this message translates to:
  /// **'عرض الموعد'**
  String get viewAppointment;

  /// No description provided for @recordTitle.
  ///
  /// In ar, this message translates to:
  /// **'سجلي الطبي'**
  String get recordTitle;

  /// No description provided for @recordHint.
  ///
  /// In ar, this message translates to:
  /// **'الزيارات والتشخيص ومن اطّلع على سجلك'**
  String get recordHint;

  /// No description provided for @recordWhose.
  ///
  /// In ar, this message translates to:
  /// **'سجل'**
  String get recordWhose;

  /// No description provided for @recordSelf.
  ///
  /// In ar, this message translates to:
  /// **'أنا'**
  String get recordSelf;

  /// No description provided for @recordTabRecord.
  ///
  /// In ar, this message translates to:
  /// **'السجل'**
  String get recordTabRecord;

  /// No description provided for @recordTabConsents.
  ///
  /// In ar, this message translates to:
  /// **'الموافقات'**
  String get recordTabConsents;

  /// No description provided for @recordTabRequests.
  ///
  /// In ar, this message translates to:
  /// **'الطلبات'**
  String get recordTabRequests;

  /// No description provided for @recordTabLog.
  ///
  /// In ar, this message translates to:
  /// **'من اطّلع'**
  String get recordTabLog;

  /// No description provided for @recordProfile.
  ///
  /// In ar, this message translates to:
  /// **'الملف الطبي'**
  String get recordProfile;

  /// No description provided for @recordAllergies.
  ///
  /// In ar, this message translates to:
  /// **'الحساسية'**
  String get recordAllergies;

  /// No description provided for @recordNoAllergies.
  ///
  /// In ar, this message translates to:
  /// **'لا حساسية مسجّلة'**
  String get recordNoAllergies;

  /// No description provided for @recordChronic.
  ///
  /// In ar, this message translates to:
  /// **'الأمراض المزمنة'**
  String get recordChronic;

  /// No description provided for @recordMedications.
  ///
  /// In ar, this message translates to:
  /// **'الأدوية الدائمة'**
  String get recordMedications;

  /// No description provided for @recordBloodType.
  ///
  /// In ar, this message translates to:
  /// **'فصيلة الدم'**
  String get recordBloodType;

  /// No description provided for @recordUnknown.
  ///
  /// In ar, this message translates to:
  /// **'غير مسجّل'**
  String get recordUnknown;

  /// No description provided for @recordVisits.
  ///
  /// In ar, this message translates to:
  /// **'الزيارات'**
  String get recordVisits;

  /// No description provided for @recordNoVisits.
  ///
  /// In ar, this message translates to:
  /// **'لا توجد زيارات مسجّلة.'**
  String get recordNoVisits;

  /// No description provided for @recordVisitAt.
  ///
  /// In ar, this message translates to:
  /// **'{date} · {facility}'**
  String recordVisitAt(String date, String facility);

  /// No description provided for @recordComplaint.
  ///
  /// In ar, this message translates to:
  /// **'الشكوى'**
  String get recordComplaint;

  /// No description provided for @recordExamination.
  ///
  /// In ar, this message translates to:
  /// **'الفحص'**
  String get recordExamination;

  /// No description provided for @recordPlan.
  ///
  /// In ar, this message translates to:
  /// **'الخطة والعلاج'**
  String get recordPlan;

  /// No description provided for @recordFollowUp.
  ///
  /// In ar, this message translates to:
  /// **'موعد المراجعة: {date}'**
  String recordFollowUp(String date);

  /// No description provided for @recordDiagnoses.
  ///
  /// In ar, this message translates to:
  /// **'التشخيص'**
  String get recordDiagnoses;

  /// No description provided for @recordPrimary.
  ///
  /// In ar, this message translates to:
  /// **'رئيسي'**
  String get recordPrimary;

  /// No description provided for @recordEdited.
  ///
  /// In ar, this message translates to:
  /// **'عُدّل {date}'**
  String recordEdited(String date);

  /// No description provided for @recordAddenda.
  ///
  /// In ar, this message translates to:
  /// **'ملحقات'**
  String get recordAddenda;

  /// No description provided for @recordFiles.
  ///
  /// In ar, this message translates to:
  /// **'الملفات'**
  String get recordFiles;

  /// No description provided for @recordFilesHint.
  ///
  /// In ar, this message translates to:
  /// **'تُفتح الملفات من موقع صحتي، ولا تُحفظ على الهاتف.'**
  String get recordFilesHint;

  /// No description provided for @recordByPatient.
  ///
  /// In ar, this message translates to:
  /// **'رفعه المريض'**
  String get recordByPatient;

  /// No description provided for @consentsIntro.
  ///
  /// In ar, this message translates to:
  /// **'هؤلاء يستطيعون قراءة السجل كاملًا. السحب يسري فورًا.'**
  String get consentsIntro;

  /// No description provided for @consentsEmpty.
  ///
  /// In ar, this message translates to:
  /// **'لم تمنح أحدًا الاطلاع على السجل.'**
  String get consentsEmpty;

  /// No description provided for @consentFacility.
  ///
  /// In ar, this message translates to:
  /// **'كل أطباء {facility}'**
  String consentFacility(String facility);

  /// No description provided for @consentDoctor.
  ///
  /// In ar, this message translates to:
  /// **'{doctor} في {facility}'**
  String consentDoctor(String doctor, String facility);

  /// No description provided for @consentUntil.
  ///
  /// In ar, this message translates to:
  /// **'حتى {date}'**
  String consentUntil(String date);

  /// No description provided for @consentUntilRevoked.
  ///
  /// In ar, this message translates to:
  /// **'حتى تسحبها'**
  String get consentUntilRevoked;

  /// No description provided for @consentRevoked.
  ///
  /// In ar, this message translates to:
  /// **'مسحوبة'**
  String get consentRevoked;

  /// No description provided for @consentRevoke.
  ///
  /// In ar, this message translates to:
  /// **'سحب الموافقة'**
  String get consentRevoke;

  /// No description provided for @consentRevokeConfirm.
  ///
  /// In ar, this message translates to:
  /// **'سحب موافقة {name}؟ لن يستطيع قراءة السجل بعد الآن.'**
  String consentRevokeConfirm(String name);

  /// No description provided for @consentRevokedDone.
  ///
  /// In ar, this message translates to:
  /// **'سُحبت الموافقة'**
  String get consentRevokedDone;

  /// No description provided for @consentGrantOnWeb.
  ///
  /// In ar, this message translates to:
  /// **'لمنح منشأة جديدة: وافق على طلب الطبيب هنا، أو أعطه الرمز الذي يصلك برسالة.'**
  String get consentGrantOnWeb;

  /// No description provided for @requestsEmpty.
  ///
  /// In ar, this message translates to:
  /// **'لا توجد طلبات بانتظار ردك.'**
  String get requestsEmpty;

  /// No description provided for @requestFrom.
  ///
  /// In ar, this message translates to:
  /// **'{doctor} من {facility} يطلب الاطلاع على سجل {patient}'**
  String requestFrom(String doctor, String facility, String patient);

  /// No description provided for @requestAccept.
  ///
  /// In ar, this message translates to:
  /// **'موافقة'**
  String get requestAccept;

  /// No description provided for @requestDecline.
  ///
  /// In ar, this message translates to:
  /// **'رفض'**
  String get requestDecline;

  /// No description provided for @requestAccepted.
  ///
  /// In ar, this message translates to:
  /// **'تمت الموافقة'**
  String get requestAccepted;

  /// No description provided for @requestDeclined.
  ///
  /// In ar, this message translates to:
  /// **'تم الرفض'**
  String get requestDeclined;

  /// No description provided for @logEmpty.
  ///
  /// In ar, this message translates to:
  /// **'لم يطّلع أحد على السجل بعد.'**
  String get logEmpty;

  /// No description provided for @logEmergency.
  ///
  /// In ar, this message translates to:
  /// **'دخول طارئ'**
  String get logEmergency;

  /// No description provided for @logSms.
  ///
  /// In ar, this message translates to:
  /// **'برمز SMS'**
  String get logSms;

  /// No description provided for @openRecord.
  ///
  /// In ar, this message translates to:
  /// **'عرض'**
  String get openRecord;

  /// No description provided for @lockTitle.
  ///
  /// In ar, this message translates to:
  /// **'أدخل رمز القفل'**
  String get lockTitle;

  /// No description provided for @lockHint.
  ///
  /// In ar, this message translates to:
  /// **'سجلك الطبي محمي برمز من 4 أرقام.'**
  String get lockHint;

  /// No description provided for @lockCreateTitle.
  ///
  /// In ar, this message translates to:
  /// **'اختر رمز قفل من 4 أرقام'**
  String get lockCreateTitle;

  /// No description provided for @lockCreateHint.
  ///
  /// In ar, this message translates to:
  /// **'ستحتاجه لفتح سجلك الطبي على هذا الهاتف.'**
  String get lockCreateHint;

  /// No description provided for @lockConfirmTitle.
  ///
  /// In ar, this message translates to:
  /// **'أعد إدخال الرمز'**
  String get lockConfirmTitle;

  /// No description provided for @lockMismatch.
  ///
  /// In ar, this message translates to:
  /// **'الرمزان غير متطابقين، حاول مرة أخرى'**
  String get lockMismatch;

  /// No description provided for @lockWrong.
  ///
  /// In ar, this message translates to:
  /// **'رمز غير صحيح. بقيت {left} محاولات'**
  String lockWrong(String left);

  /// No description provided for @lockTooMany.
  ///
  /// In ar, this message translates to:
  /// **'محاولات كثيرة. سجّل الدخول من جديد.'**
  String get lockTooMany;

  /// No description provided for @lockFingerprint.
  ///
  /// In ar, this message translates to:
  /// **'استخدم البصمة'**
  String get lockFingerprint;

  /// No description provided for @lockReason.
  ///
  /// In ar, this message translates to:
  /// **'افتح سجلك الطبي'**
  String get lockReason;

  /// No description provided for @cancel.
  ///
  /// In ar, this message translates to:
  /// **'إلغاء'**
  String get cancel;

  /// No description provided for @recordTabLabs.
  ///
  /// In ar, this message translates to:
  /// **'التحاليل'**
  String get recordTabLabs;

  /// No description provided for @labsEmpty.
  ///
  /// In ar, this message translates to:
  /// **'لا توجد طلبات تحاليل.'**
  String get labsEmpty;

  /// No description provided for @labsCode.
  ///
  /// In ar, this message translates to:
  /// **'رمز الطلب'**
  String get labsCode;

  /// No description provided for @labsCodeHint.
  ///
  /// In ar, this message translates to:
  /// **'اعرض هذا الرمز في المختبر الذي تختاره.'**
  String get labsCodeHint;

  /// No description provided for @labsOrderedBy.
  ///
  /// In ar, this message translates to:
  /// **'طلبه {doctor} · {facility}'**
  String labsOrderedBy(String doctor, String facility);

  /// No description provided for @labsAt.
  ///
  /// In ar, this message translates to:
  /// **'في {lab}'**
  String labsAt(String lab);

  /// No description provided for @labsStatusOrdered.
  ///
  /// In ar, this message translates to:
  /// **'بانتظار المختبر'**
  String get labsStatusOrdered;

  /// No description provided for @labsStatusReceived.
  ///
  /// In ar, this message translates to:
  /// **'استلمه المختبر'**
  String get labsStatusReceived;

  /// No description provided for @labsStatusSampleTaken.
  ///
  /// In ar, this message translates to:
  /// **'أُخذت العينة'**
  String get labsStatusSampleTaken;

  /// No description provided for @labsStatusInProgress.
  ///
  /// In ar, this message translates to:
  /// **'قيد التحليل'**
  String get labsStatusInProgress;

  /// No description provided for @labsStatusReady.
  ///
  /// In ar, this message translates to:
  /// **'النتائج جاهزة'**
  String get labsStatusReady;

  /// No description provided for @labsStatusCancelled.
  ///
  /// In ar, this message translates to:
  /// **'ملغى'**
  String get labsStatusCancelled;

  /// No description provided for @labsStatusExpired.
  ///
  /// In ar, this message translates to:
  /// **'منتهي'**
  String get labsStatusExpired;

  /// No description provided for @labsResultsLater.
  ///
  /// In ar, this message translates to:
  /// **'تظهر النتائج هنا عندما يصدرها المختبر.'**
  String get labsResultsLater;

  /// No description provided for @labsTotal.
  ///
  /// In ar, this message translates to:
  /// **'المجموع: {amount} ريال'**
  String labsTotal(int amount);

  /// No description provided for @labsFlagLow.
  ///
  /// In ar, this message translates to:
  /// **'منخفض'**
  String get labsFlagLow;

  /// No description provided for @labsFlagHigh.
  ///
  /// In ar, this message translates to:
  /// **'مرتفع'**
  String get labsFlagHigh;

  /// No description provided for @labsCorrected.
  ///
  /// In ar, this message translates to:
  /// **'عُدّلت النتيجة'**
  String get labsCorrected;

  /// No description provided for @labsUrgent.
  ///
  /// In ar, this message translates to:
  /// **'عاجل'**
  String get labsUrgent;

  /// No description provided for @labsChooseLab.
  ///
  /// In ar, this message translates to:
  /// **'اختر مختبرًا'**
  String get labsChooseLab;

  /// No description provided for @labsChooseHint.
  ///
  /// In ar, this message translates to:
  /// **'المختبرات التي تجري كل التحاليل المطلوبة، الأرخص أولًا.'**
  String get labsChooseHint;

  /// No description provided for @labsNoLabs.
  ///
  /// In ar, this message translates to:
  /// **'لا يوجد مختبر يجري كل هذه التحاليل حاليًا.'**
  String get labsNoLabs;

  /// No description provided for @labsLabLine.
  ///
  /// In ar, this message translates to:
  /// **'{total} ريال · النتائج خلال {hours} ساعة تقريبًا'**
  String labsLabLine(int total, int hours);

  /// No description provided for @labsChosen.
  ///
  /// In ar, this message translates to:
  /// **'اخترت {lab}. اذهب إليه واعرض رمز الطلب.'**
  String labsChosen(String lab);

  /// No description provided for @labsCancel.
  ///
  /// In ar, this message translates to:
  /// **'إلغاء الطلب'**
  String get labsCancel;

  /// No description provided for @labsCancelConfirm.
  ///
  /// In ar, this message translates to:
  /// **'إلغاء طلب التحاليل؟'**
  String get labsCancelConfirm;

  /// No description provided for @labsCancelled.
  ///
  /// In ar, this message translates to:
  /// **'أُلغي الطلب.'**
  String get labsCancelled;

  /// No description provided for @labsReference.
  ///
  /// In ar, this message translates to:
  /// **'المعدل الطبيعي: {range}'**
  String labsReference(String range);

  /// No description provided for @recordTabRx.
  ///
  /// In ar, this message translates to:
  /// **'الوصفات'**
  String get recordTabRx;

  /// No description provided for @rxEmpty.
  ///
  /// In ar, this message translates to:
  /// **'لا توجد وصفات.'**
  String get rxEmpty;

  /// No description provided for @rxCode.
  ///
  /// In ar, this message translates to:
  /// **'رمز الوصفة'**
  String get rxCode;

  /// No description provided for @rxCodeHint.
  ///
  /// In ar, this message translates to:
  /// **'اعرض هذا الرمز في أي صيدلية.'**
  String get rxCodeHint;

  /// No description provided for @rxPrescribedBy.
  ///
  /// In ar, this message translates to:
  /// **'كتبها {doctor} · {facility}'**
  String rxPrescribedBy(String doctor, String facility);

  /// No description provided for @rxValidUntil.
  ///
  /// In ar, this message translates to:
  /// **'صالحة حتى {date}'**
  String rxValidUntil(String date);

  /// No description provided for @rxStatusActive.
  ///
  /// In ar, this message translates to:
  /// **'لم تُصرف بعد'**
  String get rxStatusActive;

  /// No description provided for @rxStatusPartly.
  ///
  /// In ar, this message translates to:
  /// **'صُرف جزء منها'**
  String get rxStatusPartly;

  /// No description provided for @rxStatusDispensed.
  ///
  /// In ar, this message translates to:
  /// **'صُرفت'**
  String get rxStatusDispensed;

  /// No description provided for @rxStatusCancelled.
  ///
  /// In ar, this message translates to:
  /// **'ملغاة'**
  String get rxStatusCancelled;

  /// No description provided for @rxStatusExpired.
  ///
  /// In ar, this message translates to:
  /// **'منتهية'**
  String get rxStatusExpired;

  /// No description provided for @rxDueLine.
  ///
  /// In ar, this message translates to:
  /// **'صُرف {dispensed} من {quantity}'**
  String rxDueLine(int dispensed, int quantity);

  /// No description provided for @rxDispensedAt.
  ///
  /// In ar, this message translates to:
  /// **'صُرفت في {pharmacy}'**
  String rxDispensedAt(String pharmacy);

  /// No description provided for @rxFindPharmacy.
  ///
  /// In ar, this message translates to:
  /// **'صيدليات يتوفر فيها الدواء'**
  String get rxFindPharmacy;

  /// No description provided for @rxPharmaciesHint.
  ///
  /// In ar, this message translates to:
  /// **'حسب ما أبلغت به الصيدليات، الأكثر اكتمالًا أولًا. اتصل قبل الذهاب للتأكد.'**
  String get rxPharmaciesHint;

  /// No description provided for @rxNoPharmacies.
  ///
  /// In ar, this message translates to:
  /// **'لم تبلغ أي صيدلية بتوفر هذه الأدوية حاليًا. يمكنك عرض رمز الوصفة في أي صيدلية.'**
  String get rxNoPharmacies;

  /// No description provided for @rxHasAll.
  ///
  /// In ar, this message translates to:
  /// **'تتوفر كل الأدوية'**
  String get rxHasAll;

  /// No description provided for @rxHasSome.
  ///
  /// In ar, this message translates to:
  /// **'يتوفر {count} من {total}'**
  String rxHasSome(int count, int total);

  /// No description provided for @rxLimitedNote.
  ///
  /// In ar, this message translates to:
  /// **'بعضها بكمية محدودة'**
  String get rxLimitedNote;

  /// No description provided for @invoicesTitle.
  ///
  /// In ar, this message translates to:
  /// **'فواتيري'**
  String get invoicesTitle;

  /// No description provided for @invoicesHint.
  ///
  /// In ar, this message translates to:
  /// **'فواتير العيادات والمختبرات والصيدليات، والدفع بالمحفظة'**
  String get invoicesHint;

  /// No description provided for @invoicesEmpty.
  ///
  /// In ar, this message translates to:
  /// **'لا توجد فواتير.'**
  String get invoicesEmpty;

  /// No description provided for @invoiceNumber.
  ///
  /// In ar, this message translates to:
  /// **'فاتورة رقم {number}'**
  String invoiceNumber(String number);

  /// No description provided for @yerAmount.
  ///
  /// In ar, this message translates to:
  /// **'{amount} ريال'**
  String yerAmount(String amount);

  /// No description provided for @invoiceStatusIssued.
  ///
  /// In ar, this message translates to:
  /// **'غير مدفوعة'**
  String get invoiceStatusIssued;

  /// No description provided for @invoiceStatusPartly.
  ///
  /// In ar, this message translates to:
  /// **'مدفوعة جزئيًا'**
  String get invoiceStatusPartly;

  /// No description provided for @invoiceStatusPaid.
  ///
  /// In ar, this message translates to:
  /// **'مدفوعة'**
  String get invoiceStatusPaid;

  /// No description provided for @invoiceStatusVoid.
  ///
  /// In ar, this message translates to:
  /// **'ملغاة'**
  String get invoiceStatusVoid;

  /// No description provided for @invoiceTotal.
  ///
  /// In ar, this message translates to:
  /// **'الإجمالي'**
  String get invoiceTotal;

  /// No description provided for @invoicePaid.
  ///
  /// In ar, this message translates to:
  /// **'المدفوع'**
  String get invoicePaid;

  /// No description provided for @invoiceBalance.
  ///
  /// In ar, this message translates to:
  /// **'المتبقي'**
  String get invoiceBalance;

  /// No description provided for @invoicePay.
  ///
  /// In ar, this message translates to:
  /// **'ادفع بالمحفظة'**
  String get invoicePay;

  /// No description provided for @invoicePayTitle.
  ///
  /// In ar, this message translates to:
  /// **'الدفع بالمحفظة'**
  String get invoicePayTitle;

  /// No description provided for @invoicePayHint.
  ///
  /// In ar, this message translates to:
  /// **'سيُطلب منك تأكيد دفع {amount} ريال من محفظتك.'**
  String invoicePayHint(String amount);

  /// No description provided for @invoiceWalletPhone.
  ///
  /// In ar, this message translates to:
  /// **'رقم المحفظة'**
  String get invoiceWalletPhone;

  /// No description provided for @invoicePayStart.
  ///
  /// In ar, this message translates to:
  /// **'متابعة الدفع'**
  String get invoicePayStart;

  /// No description provided for @invoicePayPending.
  ///
  /// In ar, this message translates to:
  /// **'بانتظار تأكيد المحفظة'**
  String get invoicePayPending;

  /// No description provided for @invoiceMockTitle.
  ///
  /// In ar, this message translates to:
  /// **'محفظة تجريبية'**
  String get invoiceMockTitle;

  /// No description provided for @invoiceMockHint.
  ///
  /// In ar, this message translates to:
  /// **'هذه محفظة تجريبية للعرض فقط. لا تُخصم أي أموال حقيقية.'**
  String get invoiceMockHint;

  /// No description provided for @invoiceMockConfirm.
  ///
  /// In ar, this message translates to:
  /// **'تأكيد الدفع'**
  String get invoiceMockConfirm;

  /// No description provided for @invoiceMockDecline.
  ///
  /// In ar, this message translates to:
  /// **'رفض'**
  String get invoiceMockDecline;

  /// No description provided for @invoicePaySucceeded.
  ///
  /// In ar, this message translates to:
  /// **'تم الدفع بنجاح'**
  String get invoicePaySucceeded;

  /// No description provided for @invoicePayFailed.
  ///
  /// In ar, this message translates to:
  /// **'لم يتم الدفع'**
  String get invoicePayFailed;

  /// No description provided for @legalTerms.
  ///
  /// In ar, this message translates to:
  /// **'شروط الاستخدام'**
  String get legalTerms;

  /// No description provided for @legalPrivacy.
  ///
  /// In ar, this message translates to:
  /// **'سياسة الخصوصية'**
  String get legalPrivacy;

  /// No description provided for @legalAgreePrefix.
  ///
  /// In ar, this message translates to:
  /// **'بالمتابعة فإنك توافق على:'**
  String get legalAgreePrefix;

  /// No description provided for @legalDraft.
  ///
  /// In ar, this message translates to:
  /// **'نسخة أولية قيد المراجعة القانونية.'**
  String get legalDraft;

  /// No description provided for @legalUnavailable.
  ///
  /// In ar, this message translates to:
  /// **'تعذّر تحميل النص الآن. حاول لاحقًا.'**
  String get legalUnavailable;

  /// No description provided for @legalGateTitle.
  ///
  /// In ar, this message translates to:
  /// **'حدّثنا شروط الاستخدام وسياسة الخصوصية'**
  String get legalGateTitle;

  /// No description provided for @legalGateBody.
  ///
  /// In ar, this message translates to:
  /// **'لمتابعة استخدام صحتي اقرأ النصين ثم وافق عليهما.'**
  String get legalGateBody;

  /// No description provided for @legalAccept.
  ///
  /// In ar, this message translates to:
  /// **'قرأت وأوافق'**
  String get legalAccept;

  /// No description provided for @legalConsentAccept.
  ///
  /// In ar, this message translates to:
  /// **'فهمت، افتح سجلي'**
  String get legalConsentAccept;

  /// No description provided for @deleteAccount.
  ///
  /// In ar, this message translates to:
  /// **'حذف حسابي'**
  String get deleteAccount;

  /// No description provided for @deleteAccountHint.
  ///
  /// In ar, this message translates to:
  /// **'يوقف دخولك فورًا، ويُحذف الحساب خلال 30 يومًا'**
  String get deleteAccountHint;

  /// No description provided for @deleteAccountConfirm.
  ///
  /// In ar, this message translates to:
  /// **'هل تريد حذف حسابك في صحتي؟ لن تتمكن من الدخول به بعد الآن، وستُحذف بياناتك الشخصية خلال 30 يومًا. تبقى السجلات الطبية التي يُلزم القانون المنشآت الصحية بحفظها لديها.'**
  String get deleteAccountConfirm;

  /// No description provided for @deleteAccountNo.
  ///
  /// In ar, this message translates to:
  /// **'تراجع'**
  String get deleteAccountNo;

  /// No description provided for @deleteAccountYes.
  ///
  /// In ar, this message translates to:
  /// **'احذف حسابي'**
  String get deleteAccountYes;

  /// No description provided for @deleteAccountDone.
  ///
  /// In ar, this message translates to:
  /// **'استلمنا طلب حذف حسابك'**
  String get deleteAccountDone;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['ar'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'ar':
      return AppLocalizationsAr();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
