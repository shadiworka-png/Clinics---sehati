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

  @override
  String get navHome => 'الرئيسية';

  @override
  String get navAppointments => 'مواعيدي';

  @override
  String get navAccount => 'حسابي';

  @override
  String get bookTitle => 'احجز';

  @override
  String get bookTime => 'موعد بوقت محدد';

  @override
  String get joinQueue => 'طابور اليوم';

  @override
  String get service => 'الخدمة';

  @override
  String get noService => 'كشف عام';

  @override
  String get day => 'اليوم';

  @override
  String get today => 'اليوم';

  @override
  String get tomorrow => 'غدًا';

  @override
  String get chooseSlot => 'اختر الوقت';

  @override
  String get noSlots => 'لا توجد مواعيد متاحة في هذا اليوم. جرّب يومًا آخر.';

  @override
  String get forWhom => 'الحجز لـ';

  @override
  String get self => 'لي أنا';

  @override
  String get loginToBook => 'سجّل الدخول لإتمام الحجز';

  @override
  String get profileRequired =>
      'أكمل ملفك الشخصي أولًا (الاسم وتاريخ الميلاد) ثم عد للحجز.';

  @override
  String get completeProfile => 'إكمال الملف';

  @override
  String get confirmBooking => 'تأكيد الحجز';

  @override
  String get confirmJoin => 'تأكيد الانضمام';

  @override
  String get remoteQueueOff =>
      'هذه المنشأة لا تتيح الانضمام للطابور عن بُعد. يمكنك الحجز بموعد أو الحضور مباشرة.';

  @override
  String get queuePaused => 'الطابور متوقف مؤقتًا الآن.';

  @override
  String get queueClosed => 'الطابور مغلق اليوم.';

  @override
  String get bookingCheckAfterDrop =>
      'انقطع الاتصال أثناء الحجز. تحققنا من مواعيدك قبل المحاولة من جديد.';

  @override
  String get appointmentsTitle => 'مواعيدي';

  @override
  String get upcoming => 'القادمة';

  @override
  String get past => 'السابقة';

  @override
  String get noAppointments => 'لا توجد مواعيد.';

  @override
  String get findDoctor => 'ابحث عن طبيب';

  @override
  String get cancelBooking => 'إلغاء الحجز';

  @override
  String get cancelConfirm => 'هل تريد إلغاء هذا الحجز؟';

  @override
  String get cancelYes => 'نعم، ألغِ الحجز';

  @override
  String get cancelNo => 'لا';

  @override
  String get cancelled => 'تم إلغاء الحجز';

  @override
  String get cancelHint => 'يمكن الإلغاء حتى موعد الإلغاء المسموح في المنشأة.';

  @override
  String get booked => 'تم الحجز بنجاح';

  @override
  String yourNumber(int number) {
    return 'رقمك $number';
  }

  @override
  String atTime(String time) {
    return 'الساعة $time';
  }

  @override
  String forPatient(String name) {
    return 'المريض: $name';
  }

  @override
  String get followTurn => 'تابع دورك';

  @override
  String get kindScheduled => 'موعد محدد';

  @override
  String get kindQueue => 'طابور اليوم';

  @override
  String get statusBooked => 'محجوز';

  @override
  String get statusCheckedIn => 'حاضر';

  @override
  String get statusCalled => 'تم النداء';

  @override
  String get statusInConsultation => 'عند الطبيب';

  @override
  String get statusDone => 'انتهى';

  @override
  String get statusCancelled => 'ملغى';

  @override
  String get statusNoShow => 'لم يحضر';

  @override
  String get liveTitle => 'متابعة الدور';

  @override
  String get liveYourNumber => 'رقمك';

  @override
  String get liveServing => 'الرقم الحالي';

  @override
  String liveAhead(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'أمامك $count مريض',
      many: 'أمامك $count مريضًا',
      few: 'أمامك $count مرضى',
      two: 'أمامك مريضان',
      one: 'أمامك مريض واحد',
      zero: 'لا أحد أمامك',
    );
    return '$_temp0';
  }

  @override
  String get liveNext => 'أنت التالي، استعد';

  @override
  String liveWait(int min, int max) {
    return 'الانتظار المتوقع $min–$max دقيقة';
  }

  @override
  String get liveNotInLine => 'ستدخل الطابور عند تسجيل حضورك في الاستقبال.';

  @override
  String get liveYourTurn => 'حان دورك، تفضل إلى غرفة الطبيب';

  @override
  String get liveWithDoctor => 'أنت الآن عند الطبيب';

  @override
  String get liveFinished => 'انتهت الزيارة. نتمنى لك الصحة.';

  @override
  String get liveCancelled => 'هذا الحجز ملغى.';

  @override
  String get liveNoShow => 'سُجّل الحجز كغياب.';

  @override
  String get livePaused => 'الطابور متوقف مؤقتًا، سيُستأنف قريبًا.';

  @override
  String get liveClosed => 'الطابور مغلق.';

  @override
  String get liveModeLive => 'تحديث مباشر';

  @override
  String get liveModePolling => 'يتحدّث كل بضع ثوانٍ';

  @override
  String get liveEstimateNote => 'الوقت تقديري ويعتمد على مدة الكشف الفعلية.';

  @override
  String get accountTitle => 'حسابي';

  @override
  String get myProfile => 'ملفي الشخصي';

  @override
  String get myProfileHint => 'الاسم وتاريخ الميلاد والجنس';

  @override
  String get profileMissing => 'لم تكمل ملفك بعد. تحتاجه العيادة عند الحجز.';

  @override
  String get familyTitle => 'أفراد العائلة';

  @override
  String get familyHint => 'احجز لأطفالك أو والديك من حسابك';

  @override
  String get familyEmpty =>
      'لم تضف أحدًا بعد. أضف أطفالك أو والديك لتحجز لهم من حسابك.';

  @override
  String get addFamilyMember => 'إضافة فرد';

  @override
  String get editFamilyMember => 'تعديل البيانات';

  @override
  String get newFamilyMember => 'فرد جديد من العائلة';

  @override
  String get birthDateLabel => 'تاريخ الميلاد';

  @override
  String get birthDateHint => 'سنة-شهر-يوم، مثال: 2015-03-21';

  @override
  String get birthDateInvalid => 'اكتب التاريخ بالشكل 2015-03-21';

  @override
  String get birthDateFuture => 'تاريخ الميلاد في المستقبل';

  @override
  String get pickDate => 'اختر من التقويم';

  @override
  String get sexLabel => 'الجنس';

  @override
  String get sexMale => 'ذكر';

  @override
  String get sexFemale => 'أنثى';

  @override
  String get sexRequired => 'اختر الجنس';

  @override
  String get relationshipLabel => 'صلة القرابة';

  @override
  String get relationshipHint => 'مثال: ابن، ابنة، أم، أب';

  @override
  String get saveButton => 'حفظ';

  @override
  String get saved => 'تم الحفظ';

  @override
  String ageYears(int years) {
    return '$years سنة';
  }

  @override
  String get settingsTitle => 'الإعدادات';

  @override
  String get notificationsSwitch => 'إشعارات الدور والمواعيد';

  @override
  String get notificationsHint =>
      'عند إيقافها تصلك الرسائل المهمة برسالة نصية فقط.';

  @override
  String appVersion(String version) {
    return 'إصدار التطبيق $version';
  }

  @override
  String supportPhone(String phone) {
    return 'الدعم: $phone';
  }

  @override
  String get updateTitle => 'يلزم تحديث التطبيق';

  @override
  String get updateBody =>
      'هذا الإصدار من صحتي لم يعد مدعومًا. حدّث التطبيق لتتابع الحجز ومتابعة دورك.';

  @override
  String get updateButton => 'تحديث التطبيق';

  @override
  String get updateAvailable => 'يتوفر إصدار أحدث من صحتي';

  @override
  String get nextAppointment => 'موعدك القادم';

  @override
  String get viewAppointment => 'عرض الموعد';

  @override
  String get recordTitle => 'سجلي الطبي';

  @override
  String get recordHint => 'الزيارات والتشخيص ومن اطّلع على سجلك';

  @override
  String get recordWhose => 'سجل';

  @override
  String get recordSelf => 'أنا';

  @override
  String get recordTabRecord => 'السجل';

  @override
  String get recordTabConsents => 'الموافقات';

  @override
  String get recordTabRequests => 'الطلبات';

  @override
  String get recordTabLog => 'من اطّلع';

  @override
  String get recordProfile => 'الملف الطبي';

  @override
  String get recordAllergies => 'الحساسية';

  @override
  String get recordNoAllergies => 'لا حساسية مسجّلة';

  @override
  String get recordChronic => 'الأمراض المزمنة';

  @override
  String get recordMedications => 'الأدوية الدائمة';

  @override
  String get recordBloodType => 'فصيلة الدم';

  @override
  String get recordUnknown => 'غير مسجّل';

  @override
  String get recordVisits => 'الزيارات';

  @override
  String get recordNoVisits => 'لا توجد زيارات مسجّلة.';

  @override
  String recordVisitAt(String date, String facility) {
    return '$date · $facility';
  }

  @override
  String get recordComplaint => 'الشكوى';

  @override
  String get recordExamination => 'الفحص';

  @override
  String get recordPlan => 'الخطة والعلاج';

  @override
  String recordFollowUp(String date) {
    return 'موعد المراجعة: $date';
  }

  @override
  String get recordDiagnoses => 'التشخيص';

  @override
  String get recordPrimary => 'رئيسي';

  @override
  String recordEdited(String date) {
    return 'عُدّل $date';
  }

  @override
  String get recordAddenda => 'ملحقات';

  @override
  String get recordFiles => 'الملفات';

  @override
  String get recordFilesHint =>
      'تُفتح الملفات من موقع صحتي، ولا تُحفظ على الهاتف.';

  @override
  String get recordByPatient => 'رفعه المريض';

  @override
  String get consentsIntro =>
      'هؤلاء يستطيعون قراءة السجل كاملًا. السحب يسري فورًا.';

  @override
  String get consentsEmpty => 'لم تمنح أحدًا الاطلاع على السجل.';

  @override
  String consentFacility(String facility) {
    return 'كل أطباء $facility';
  }

  @override
  String consentDoctor(String doctor, String facility) {
    return '$doctor في $facility';
  }

  @override
  String consentUntil(String date) {
    return 'حتى $date';
  }

  @override
  String get consentUntilRevoked => 'حتى تسحبها';

  @override
  String get consentRevoked => 'مسحوبة';

  @override
  String get consentRevoke => 'سحب الموافقة';

  @override
  String consentRevokeConfirm(String name) {
    return 'سحب موافقة $name؟ لن يستطيع قراءة السجل بعد الآن.';
  }

  @override
  String get consentRevokedDone => 'سُحبت الموافقة';

  @override
  String get consentGrantOnWeb =>
      'لمنح منشأة جديدة: وافق على طلب الطبيب هنا، أو أعطه الرمز الذي يصلك برسالة.';

  @override
  String get requestsEmpty => 'لا توجد طلبات بانتظار ردك.';

  @override
  String requestFrom(String doctor, String facility, String patient) {
    return '$doctor من $facility يطلب الاطلاع على سجل $patient';
  }

  @override
  String get requestAccept => 'موافقة';

  @override
  String get requestDecline => 'رفض';

  @override
  String get requestAccepted => 'تمت الموافقة';

  @override
  String get requestDeclined => 'تم الرفض';

  @override
  String get logEmpty => 'لم يطّلع أحد على السجل بعد.';

  @override
  String get logEmergency => 'دخول طارئ';

  @override
  String get logSms => 'برمز SMS';

  @override
  String get openRecord => 'عرض';

  @override
  String get lockTitle => 'أدخل رمز القفل';

  @override
  String get lockHint => 'سجلك الطبي محمي برمز من 4 أرقام.';

  @override
  String get lockCreateTitle => 'اختر رمز قفل من 4 أرقام';

  @override
  String get lockCreateHint => 'ستحتاجه لفتح سجلك الطبي على هذا الهاتف.';

  @override
  String get lockConfirmTitle => 'أعد إدخال الرمز';

  @override
  String get lockMismatch => 'الرمزان غير متطابقين، حاول مرة أخرى';

  @override
  String lockWrong(String left) {
    return 'رمز غير صحيح. بقيت $left محاولات';
  }

  @override
  String get lockTooMany => 'محاولات كثيرة. سجّل الدخول من جديد.';

  @override
  String get lockFingerprint => 'استخدم البصمة';

  @override
  String get lockReason => 'افتح سجلك الطبي';

  @override
  String get cancel => 'إلغاء';

  @override
  String get recordTabLabs => 'التحاليل';

  @override
  String get labsEmpty => 'لا توجد طلبات تحاليل.';

  @override
  String get labsCode => 'رمز الطلب';

  @override
  String get labsCodeHint => 'اعرض هذا الرمز في المختبر الذي تختاره.';

  @override
  String labsOrderedBy(String doctor, String facility) {
    return 'طلبه $doctor · $facility';
  }

  @override
  String labsAt(String lab) {
    return 'في $lab';
  }

  @override
  String get labsStatusOrdered => 'بانتظار المختبر';

  @override
  String get labsStatusReceived => 'استلمه المختبر';

  @override
  String get labsStatusSampleTaken => 'أُخذت العينة';

  @override
  String get labsStatusInProgress => 'قيد التحليل';

  @override
  String get labsStatusReady => 'النتائج جاهزة';

  @override
  String get labsStatusCancelled => 'ملغى';

  @override
  String get labsStatusExpired => 'منتهي';

  @override
  String get labsResultsLater => 'تظهر النتائج هنا عندما يصدرها المختبر.';

  @override
  String labsTotal(int amount) {
    return 'المجموع: $amount ريال';
  }

  @override
  String get labsFlagLow => 'منخفض';

  @override
  String get labsFlagHigh => 'مرتفع';

  @override
  String get labsCorrected => 'عُدّلت النتيجة';

  @override
  String get labsUrgent => 'عاجل';

  @override
  String get labsChooseLab => 'اختر مختبرًا';

  @override
  String get labsChooseHint =>
      'المختبرات التي تجري كل التحاليل المطلوبة، الأرخص أولًا.';

  @override
  String get labsNoLabs => 'لا يوجد مختبر يجري كل هذه التحاليل حاليًا.';

  @override
  String labsLabLine(int total, int hours) {
    return '$total ريال · النتائج خلال $hours ساعة تقريبًا';
  }

  @override
  String labsChosen(String lab) {
    return 'اخترت $lab. اذهب إليه واعرض رمز الطلب.';
  }

  @override
  String get labsCancel => 'إلغاء الطلب';

  @override
  String get labsCancelConfirm => 'إلغاء طلب التحاليل؟';

  @override
  String get labsCancelled => 'أُلغي الطلب.';

  @override
  String labsReference(String range) {
    return 'المعدل الطبيعي: $range';
  }

  @override
  String get recordTabRx => 'الوصفات';

  @override
  String get rxEmpty => 'لا توجد وصفات.';

  @override
  String get rxCode => 'رمز الوصفة';

  @override
  String get rxCodeHint => 'اعرض هذا الرمز في أي صيدلية.';

  @override
  String rxPrescribedBy(String doctor, String facility) {
    return 'كتبها $doctor · $facility';
  }

  @override
  String rxValidUntil(String date) {
    return 'صالحة حتى $date';
  }

  @override
  String get rxStatusActive => 'لم تُصرف بعد';

  @override
  String get rxStatusPartly => 'صُرف جزء منها';

  @override
  String get rxStatusDispensed => 'صُرفت';

  @override
  String get rxStatusCancelled => 'ملغاة';

  @override
  String get rxStatusExpired => 'منتهية';

  @override
  String rxDueLine(int dispensed, int quantity) {
    return 'صُرف $dispensed من $quantity';
  }

  @override
  String rxDispensedAt(String pharmacy) {
    return 'صُرفت في $pharmacy';
  }

  @override
  String get rxFindPharmacy => 'صيدليات يتوفر فيها الدواء';

  @override
  String get rxPharmaciesHint =>
      'حسب ما أبلغت به الصيدليات، الأكثر اكتمالًا أولًا. اتصل قبل الذهاب للتأكد.';

  @override
  String get rxNoPharmacies =>
      'لم تبلغ أي صيدلية بتوفر هذه الأدوية حاليًا. يمكنك عرض رمز الوصفة في أي صيدلية.';

  @override
  String get rxHasAll => 'تتوفر كل الأدوية';

  @override
  String rxHasSome(int count, int total) {
    return 'يتوفر $count من $total';
  }

  @override
  String get rxLimitedNote => 'بعضها بكمية محدودة';

  @override
  String get invoicesTitle => 'فواتيري';

  @override
  String get invoicesHint =>
      'فواتير العيادات والمختبرات والصيدليات، والدفع بالمحفظة';

  @override
  String get invoicesEmpty => 'لا توجد فواتير.';

  @override
  String invoiceNumber(String number) {
    return 'فاتورة رقم $number';
  }

  @override
  String yerAmount(String amount) {
    return '$amount ريال';
  }

  @override
  String get invoiceStatusIssued => 'غير مدفوعة';

  @override
  String get invoiceStatusPartly => 'مدفوعة جزئيًا';

  @override
  String get invoiceStatusPaid => 'مدفوعة';

  @override
  String get invoiceStatusVoid => 'ملغاة';

  @override
  String get invoiceTotal => 'الإجمالي';

  @override
  String get invoicePaid => 'المدفوع';

  @override
  String get invoiceBalance => 'المتبقي';

  @override
  String get invoicePay => 'ادفع بالمحفظة';

  @override
  String get invoicePayTitle => 'الدفع بالمحفظة';

  @override
  String invoicePayHint(String amount) {
    return 'سيُطلب منك تأكيد دفع $amount ريال من محفظتك.';
  }

  @override
  String get invoiceWalletPhone => 'رقم المحفظة';

  @override
  String get invoicePayStart => 'متابعة الدفع';

  @override
  String get invoicePayPending => 'بانتظار تأكيد المحفظة';

  @override
  String get invoiceMockTitle => 'محفظة تجريبية';

  @override
  String get invoiceMockHint =>
      'هذه محفظة تجريبية للعرض فقط. لا تُخصم أي أموال حقيقية.';

  @override
  String get invoiceMockConfirm => 'تأكيد الدفع';

  @override
  String get invoiceMockDecline => 'رفض';

  @override
  String get invoicePaySucceeded => 'تم الدفع بنجاح';

  @override
  String get invoicePayFailed => 'لم يتم الدفع';

  @override
  String get legalTerms => 'شروط الاستخدام';

  @override
  String get legalPrivacy => 'سياسة الخصوصية';

  @override
  String get legalAgreePrefix => 'بالمتابعة فإنك توافق على:';

  @override
  String get legalDraft => 'نسخة أولية قيد المراجعة القانونية.';

  @override
  String get legalUnavailable => 'تعذّر تحميل النص الآن. حاول لاحقًا.';

  @override
  String get legalGateTitle => 'حدّثنا شروط الاستخدام وسياسة الخصوصية';

  @override
  String get legalGateBody =>
      'لمتابعة استخدام صحتي اقرأ النصين ثم وافق عليهما.';

  @override
  String get legalAccept => 'قرأت وأوافق';

  @override
  String get legalConsentAccept => 'فهمت، افتح سجلي';

  @override
  String get deleteAccount => 'حذف حسابي';

  @override
  String get deleteAccountHint =>
      'يوقف دخولك فورًا، ويُحذف الحساب خلال 30 يومًا';

  @override
  String get deleteAccountConfirm =>
      'هل تريد حذف حسابك في صحتي؟ لن تتمكن من الدخول به بعد الآن، وستُحذف بياناتك الشخصية خلال 30 يومًا. تبقى السجلات الطبية التي يُلزم القانون المنشآت الصحية بحفظها لديها.';

  @override
  String get deleteAccountNo => 'تراجع';

  @override
  String get deleteAccountYes => 'احذف حسابي';

  @override
  String get deleteAccountDone => 'استلمنا طلب حذف حسابك';
}
