import 'package:material_ui/material_ui.dart';

/// Colors shared with the web dashboard (web/src/app/globals.css).
class SehatiColors {
  const SehatiColors._();

  static const brand50 = Color(0xFFECFDF7);
  static const brand100 = Color(0xFFD1FAEC);
  static const brand500 = Color(0xFF0F9F77);
  static const brand600 = Color(0xFF0B7F60);
  static const brand700 = Color(0xFF0A654D);
  static const ink = Color(0xFF1A2B2A);
  static const inkMuted = Color(0xFF4F625F);
  static const surface = Color(0xFFFFFFFF);
  static const canvas = Color(0xFFF5F8F7);
  static const line = Color(0xFFDDE6E3);
  static const ok = Color(0xFF15803D);
  static const warn = Color(0xFFB45309);
  static const danger = Color(0xFFB91C1C);
}

const fontFamily = 'IBMPlexSansArabic';

ThemeData buildTheme() {
  final scheme = ColorScheme.fromSeed(
    seedColor: SehatiColors.brand600,
    primary: SehatiColors.brand600,
    onPrimary: Colors.white,
    surface: SehatiColors.surface,
    onSurface: SehatiColors.ink,
    error: SehatiColors.danger,
  );
  final shape = RoundedRectangleBorder(borderRadius: BorderRadius.circular(14));
  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    fontFamily: fontFamily,
    scaffoldBackgroundColor: SehatiColors.canvas,
    appBarTheme: const AppBarTheme(
      backgroundColor: SehatiColors.surface,
      foregroundColor: SehatiColors.ink,
      elevation: 0,
      scrolledUnderElevation: 1,
    ),
    cardTheme: CardThemeData(
      color: SehatiColors.surface,
      elevation: 0,
      shape: shape.copyWith(side: const BorderSide(color: SehatiColors.line)),
      margin: EdgeInsets.zero,
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size.fromHeight(52),
        shape: shape,
        textStyle: const TextStyle(
          fontFamily: fontFamily,
          fontSize: 17,
          fontWeight: FontWeight.w700,
        ),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: SehatiColors.surface,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
    ),
    textTheme: const TextTheme(
      bodyLarge: TextStyle(fontSize: 17, height: 1.6, color: SehatiColors.ink),
      bodyMedium: TextStyle(fontSize: 15, height: 1.6, color: SehatiColors.ink),
    ),
  );
}
