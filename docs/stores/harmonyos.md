# HarmonyOS: what is possible

| Huawei phone | What it runs | Sehati build that works |
|---|---|---|
| Huawei phones sold outside China (2019 on), incl. Yemen | EMUI / HarmonyOS 2-4, Android-based | **huawei** flavor from AppGallery (this repo) |
| Older Huawei phones with Google services | Android | **google** flavor from Google Play, or huawei flavor |
| HarmonyOS NEXT / HarmonyOS 5-6 (mostly China so far) | Native HarmonyOS, **no Android apps** | Needs a separate native app (below) |

As of Dec 2026 Huawei sells NEXT-based phones mainly in China and says international phones keep
Android app support for now; it is piloting HarmonyOS abroad without dates. So the AppGallery
Android build covers Huawei users in Yemen today.

## Options for HarmonyOS NEXT later

1. **Flutter-OH** (the OpenHarmony community fork of Flutter, `oh-flutter/flutter_flutter` on
   AtomGit, 3.50.0-ohos released Nov 2026). Our app is on Flutter 3.50, so the Dart code can mostly
   be reused. Work needed: an `ohos/` project, OpenHarmony versions of the plugins we use
   (secure storage, local auth, path provider, url launcher), Huawei Push Kit for HarmonyOS
   instead of Firebase, build and sign with DevEco Studio and a HUAWEI developer account.
   Rough effort: 3-5 weeks including testing on a real NEXT phone.
2. **Native ArkTS app**: the most reliable, but a full rewrite (8-12 weeks).
3. **Web app**: the Sehati website already works in the HarmonyOS browser; can be the stop-gap.

Recommendation: ship Google Play, AppGallery (Android) and App Store first; start option 1 when
Huawei launches HarmonyOS NEXT phones in the Gulf/Yemen market or when a NEXT test phone is
available.
