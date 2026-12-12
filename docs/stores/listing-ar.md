# Store listing texts (Arabic) and privacy answers

Copy these into each store console. Replace `<domain>` with the live web address.

## Names and texts

| Field | Limit | Text |
|---|---|---|
| App name (Play, AppGallery) | 30 | صحتي - مواعيد ونتائج طبية |
| App name (App Store) | 30 | صحتي - مواعيد ونتائج طبية |
| Subtitle (App Store) | 30 | احجز وتابع دورك من جوالك |
| Short description (Play, AppGallery "brief") | 80 | احجز عند طبيبك، تابع دورك مباشرة، واستلم نتائجك ووصفاتك في مكان واحد. |
| Keywords (App Store) | 100 | حجز,طبيب,عيادة,مستشفى,موعد,مختبر,صيدلية,وصفة,تعز,اليمن |
| Category | | Play / AppGallery: Medical (طبي). App Store: Medical. |
| Support phone / email | | your support contacts |
| Privacy policy URL | | `https://<domain>/privacy` |
| Account deletion URL (Play) | | `https://<domain>/delete-account` |

### Full description

```
صحتي منصة صحية يمنية تجمع العيادات والمستشفيات والمختبرات والصيدليات في تطبيق واحد، بدأت في تعز.

• احجز موعدك: ابحث عن الطبيب بالاسم أو التخصص أو المنطقة، واختر الوقت المتاح.
• تابع دورك مباشرة: اعرف كم مريضًا قبلك، ويصلك إشعار عندما يقترب دورك وعندما يحين.
• سجلك الطبي معك: زياراتك وتشخيصاتك ونتائج المختبر والوصفات من كل المنشآت في مكان واحد.
• أنت من يقرر: لا يرى سجلك إلا الطبيب الذي تزوره، وأي طبيب آخر يحتاج موافقتك برمز. وترى من اطلع على سجلك ومتى.
• نتائج المختبر: تصلك النتيجة في التطبيق فور جاهزيتها.
• الوصفة الإلكترونية: اختر الصيدلية التي تصرف لك الدواء.
• أسرتك: أضف أطفالك ووالديك واحجز لهم من حسابك.
• فواتيرك: اطلع على فواتيرك وما دفعته.
• يعمل على الإنترنت الضعيف، ويحفظ آخر بياناتك لتراها دون اتصال.
• التطبيق مقفل برمز أو ببصمتك لحماية سجلك.

تسجيل الدخول برقم جوالك ورمز يصلك برسالة نصية. بياناتك مشفرة، ولا نبيعها ولا نستخدمها للإعلانات.

صحتي لا يقدم تشخيصًا ولا يغني عن زيارة الطبيب. في الحالات الطارئة اتصل بالإسعاف أو توجه إلى أقرب طوارئ.
```

### What's new (first release)

```
الإصدار الأول من صحتي: الحجز، متابعة الدور، السجل الطبي، نتائج المختبر، الوصفات، وأفراد الأسرة.
```

## Graphics in the repository (`mobile/store/graphics/`)

- `icon-512-google-play.png` (Play icon), `icon-216-appgallery.png`, `icon-1024-app-store.png`
- `feature-graphic-1024x500.png` (Play feature graphic)
- Screenshots: phone screenshots from the emulator run are in the project files
  (`phase-3/` … `phase-7/emulator/`). The App Store also needs 6.9-inch iPhone screenshots
  (1320×2868) taken from the iPhone build.

The icon is a first version made from the brand colours; replace it with a designer's icon if
you have one (same file names and sizes).

## Google Play: Data safety form

- Data collected: **Personal info** (name, phone number), **Health and fitness → Health info**
  (visits, diagnoses, lab results, prescriptions, files), **Financial info → Purchase history**
  (invoices), **Device or other IDs** (push notification id).
- Purpose for all: **App functionality** (and Account management for name and phone).
- Shared with third parties: **No** (SMS, push and hosting providers act for us and get no
  medical content).
- Optional or required: required for name, phone and health info; device id optional.
- Encrypted in transit: **Yes**. Users can request deletion: **Yes** (in app and on the web).
- Also fill: **Health apps declaration** (features: appointment booking, medical records,
  prescriptions, lab results; not a medical device), **Content rating** questionnaire (no
  violence etc. → Everyone/3+), **Target audience** 18+ (parents manage children),
  **Ads**: no ads, **Government app**: no.

## App Store: App privacy ("nutrition label")

- Data linked to the user, used for **App Functionality**, not for tracking:
  Contact Info → Name, Phone Number; Health & Fitness → Health; Purchases → Purchase History;
  Identifiers → Device ID (push).
- Tracking: **No**. Age rating questionnaire: **Medical/Treatment Information: Infrequent/Mild**
  → 12+ (Apple's usual result for medical apps).
- Export compliance: answered in the build (`ITSAppUsesNonExemptEncryption = false`, HTTPS only).

## AppGallery: privacy and rating

- Privacy policy URL as above, "Data security" questionnaire with the same data list as Google.
- Content rating: 3+ (or the medical category rating AppGallery suggests).

## Review notes (all stores)

```
Login uses a Yemeni phone number and an SMS code. For review, use:
Phone: <STORE_REVIEW_PHONE without +967, e.g. 700000099>
Code: <STORE_REVIEW_CODE>
This is a demo patient account. Please book only at "عيادة المراجعة التجريبية".
```

Set `STORE_REVIEW_PHONE` and `STORE_REVIEW_CODE` on the live server before submitting, and
create a demo facility for reviewers so their bookings never reach a real clinic.
