import 'package:material_ui/material_ui.dart';

/// Switchable accent palettes matching `frontend/src/app/globals.css` & `ErpShell.tsx`.
enum ErpAccent {
  emerald('emerald', 'Emerald', Color(0xFF177A63), Color(0xFF55C2A7), Color(0xFFE7F5F0), Color(0xFF1D423A)),
  blue('blue', 'Blue', Color(0xFF2364D2), Color(0xFF6AA5FF), Color(0xFFEAF1FD), Color(0xFF1E3557)),
  violet('violet', 'Violet', Color(0xFF6D42D8), Color(0xFFA989FF), Color(0xFFF0EBFC), Color(0xFF332459)),
  amber('amber', 'Amber', Color(0xFFB56A16), Color(0xFFF0AC4A), Color(0xFFFCF3E6), Color(0xFF47331B)),
  rose('rose', 'Rose', Color(0xFFC9335A), Color(0xFFF47B99), Color(0xFFFCEBEF), Color(0xFF4C2230)),
  slate('slate', 'Slate', Color(0xFF475569), Color(0xFFBAC4D2), Color(0xFFEEF2F6), Color(0xFF2A3442));

  const ErpAccent(
    this.key,
    this.label,
    this.lightPrimary,
    this.darkPrimary,
    this.lightSoft,
    this.darkSoft,
  );

  final String key;
  final String label;
  final Color lightPrimary;
  final Color darkPrimary;
  final Color lightSoft;
  final Color darkSoft;

  static ErpAccent fromKey(String? raw) {
    return ErpAccent.values.firstWhere(
      (a) => a.key == raw,
      orElse: () => ErpAccent.emerald,
    );
  }
}

/// Accessibility text scaling presets matching `data-text="sm|md|lg|xl"` in `globals.css`.
enum ErpTextSize {
  sm('sm', 'SM', 0.90),
  md('md', 'MD', 1.00),
  lg('lg', 'LG', 1.10),
  xl('xl', 'XL', 1.20);

  const ErpTextSize(this.key, this.label, this.scale);
  final String key;
  final String label;
  final double scale;

  static ErpTextSize fromKey(String? raw) {
    return ErpTextSize.values.firstWhere(
      (s) => s.key == raw,
      orElse: () => ErpTextSize.md,
    );
  }
}

class ErpToneStyle {
  const ErpToneStyle({
    required this.bg,
    required this.fg,
    required this.border,
    required this.dot,
  });

  final Color bg;
  final Color fg;
  final Color border;
  final Color dot;
}

/// Design tokens synchronized with `frontend/src/app/globals.css`.
class ErpPalette {
  const ErpPalette._({
    required this.isDark,
    required this.accent,
    required this.background,
    required this.sidebar,
    required this.card,
    required this.muted,
    required this.foreground,
    required this.mutedForeground,
    required this.border,
    required this.input,
    required this.primary,
    required this.primaryForeground,
    required this.accentSoft,
    required this.gold,
    required this.goldSoft,
    required this.success,
    required this.successSoft,
    required this.warning,
    required this.warningSoft,
    required this.info,
    required this.infoSoft,
    required this.danger,
    required this.dangerSoft,
  });

  factory ErpPalette.of(BuildContext context, {ErpAccent accent = ErpAccent.emerald}) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return isDark ? ErpPalette.dark(accent) : ErpPalette.light(accent);
  }

  factory ErpPalette.light(ErpAccent accent) {
    return ErpPalette._(
      isDark: false,
      accent: accent,
      background: const Color(0xFFF7FAF8),
      sidebar: const Color(0xFFF3F7F5),
      card: const Color(0xFFFFFFFF),
      muted: const Color(0xFFEFF4F1),
      foreground: const Color(0xFF0F1E24),
      mutedForeground: const Color(0xFF56696F),
      border: const Color(0xFFD7E0DC),
      input: const Color(0xFFC5D2CD),
      primary: accent.lightPrimary,
      primaryForeground: const Color(0xFFF9FDFB),
      accentSoft: accent.lightSoft,
      gold: const Color(0xFFC89B2B),
      goldSoft: const Color(0xFFFCF5E1),
      success: const Color(0xFF157F56),
      successSoft: const Color(0xFFE6F6EE),
      warning: const Color(0xFFB36B00),
      warningSoft: const Color(0xFFFEF4DE),
      info: const Color(0xFF1E67C6),
      infoSoft: const Color(0xFFE8F1FC),
      danger: const Color(0xFFC9302C),
      dangerSoft: const Color(0xFFFDECEC),
    );
  }

  factory ErpPalette.dark(ErpAccent accent) {
    return ErpPalette._(
      isDark: true,
      accent: accent,
      background: const Color(0xFF0C1519),
      sidebar: const Color(0xFF101C21),
      card: const Color(0xFF152329),
      muted: const Color(0xFF1C2E35),
      foreground: const Color(0xFFECF3F0),
      mutedForeground: const Color(0xFF9BB0B5),
      border: const Color(0xFF283B42),
      input: const Color(0xFF354D56),
      primary: accent.darkPrimary,
      primaryForeground: const Color(0xFF08201B),
      accentSoft: accent.darkSoft,
      gold: const Color(0xFFE5B84B),
      goldSoft: const Color(0xFF3A3018),
      success: const Color(0xFF4CD39A),
      successSoft: const Color(0xFF16382B),
      warning: const Color(0xFFF2BE54),
      warningSoft: const Color(0xFF3B2F16),
      info: const Color(0xFF72B4FF),
      infoSoft: const Color(0xFF172D47),
      danger: const Color(0xFFF57D78),
      dangerSoft: const Color(0xFF3E1D1E),
    );
  }

  final bool isDark;
  final ErpAccent accent;
  final Color background;
  final Color sidebar;
  final Color card;
  final Color muted;
  final Color foreground;
  final Color mutedForeground;
  final Color border;
  final Color input;
  final Color primary;
  final Color primaryForeground;
  final Color accentSoft;
  final Color gold;
  final Color goldSoft;
  final Color success;
  final Color successSoft;
  final Color warning;
  final Color warningSoft;
  final Color info;
  final Color infoSoft;
  final Color danger;
  final Color dangerSoft;

  ErpToneStyle toneForStatus(String rawStatus) {
    final up = rawStatus.trim().toUpperCase();
    switch (up) {
      case 'ACTIVE':
      case 'APPROVED':
      case 'CONFIRMED':
      case 'COMPLETED':
      case 'DELIVERED':
      case 'POSTED':
      case 'PAID':
      case 'IN_STOCK':
        return ErpToneStyle(
          bg: successSoft,
          fg: success,
          border: success.withValues(alpha: 0.28),
          dot: success,
        );
      case 'PARTIALLY_PAID':
      case 'PARTIALLY_DELIVERED':
      case 'PENDING':
      case 'PENDING_APPROVAL':
      case 'LOW_STOCK':
      case 'CREDIT_HOLD':
      case 'ON_HOLD':
        return ErpToneStyle(
          bg: warningSoft,
          fg: warning,
          border: warning.withValues(alpha: 0.30),
          dot: warning,
        );
      case 'CANCELLED':
      case 'REJECTED':
      case 'BLOCKED':
      case 'EXPIRED':
      case 'OVERDUE':
      case 'OUT_OF_STOCK':
        return ErpToneStyle(
          bg: dangerSoft,
          fg: danger,
          border: danger.withValues(alpha: 0.28),
          dot: danger,
        );
      case 'CONVERTED':
      case 'CREDIT_NOTE':
      case 'RECEIPT':
      case 'SERVICE':
      case 'AVAILABLE_TO_ORDER':
        return ErpToneStyle(
          bg: infoSoft,
          fg: info,
          border: info.withValues(alpha: 0.28),
          dot: info,
        );
      case 'GOLD':
      case 'VIP':
        return ErpToneStyle(
          bg: goldSoft,
          fg: isDark ? gold : const Color(0xFF7A5908),
          border: gold.withValues(alpha: 0.35),
          dot: gold,
        );
      default:
        return ErpToneStyle(
          bg: muted,
          fg: mutedForeground,
          border: border,
          dot: mutedForeground,
        );
    }
  }
}

class ErpTheme {
  static const List<String> _khmerFallbackFonts = <String>[
    'Kantumruy Pro',
    'Noto Sans Khmer',
    'Khmer OS Siemreap',
    'Leelawadee UI',
    'Khmer UI',
    'Segoe UI',
    'sans-serif',
  ];

  static ThemeData build({
    required Brightness brightness,
    required ErpAccent accent,
    required bool isKm,
  }) {
    final p = brightness == Brightness.dark ? ErpPalette.dark(accent) : ErpPalette.light(accent);
    final lineHeight = isKm ? 1.62 : 1.38;

    final baseScheme = ColorScheme(
      brightness: brightness,
      primary: p.primary,
      onPrimary: p.primaryForeground,
      secondary: p.gold,
      onSecondary: p.foreground,
      error: p.danger,
      onError: Colors.white,
      surface: p.card,
      onSurface: p.foreground,
      surfaceContainerHighest: p.muted,
      outline: p.border,
    );

    final baseText = (brightness == Brightness.dark
            ? Typography.material2021().white
            : Typography.material2021().black)
        .apply(
      bodyColor: p.foreground,
      displayColor: p.foreground,
      fontFamilyFallback: _khmerFallbackFonts,
    );

    return ThemeData(
      useMaterial3: true,
      brightness: brightness,
      colorScheme: baseScheme,
      scaffoldBackgroundColor: p.background,
      dividerColor: p.border,
      textTheme: baseText.copyWith(
        headlineMedium: baseText.headlineMedium?.copyWith(
          fontWeight: FontWeight.w700,
          height: isKm ? 1.45 : 1.25,
          letterSpacing: isKm ? 0 : -0.4,
        ),
        titleLarge: baseText.titleLarge?.copyWith(
          fontWeight: FontWeight.w600,
          height: isKm ? 1.45 : 1.28,
          letterSpacing: isKm ? 0 : -0.25,
        ),
        titleMedium: baseText.titleMedium?.copyWith(
          fontWeight: FontWeight.w600,
          height: lineHeight,
        ),
        bodyLarge: baseText.bodyLarge?.copyWith(height: lineHeight),
        bodyMedium: baseText.bodyMedium?.copyWith(height: lineHeight, fontSize: 13.5),
        bodySmall: baseText.bodySmall?.copyWith(
          height: lineHeight,
          color: p.mutedForeground,
          fontSize: 12,
        ),
        labelLarge: baseText.labelLarge?.copyWith(
          fontWeight: FontWeight.w600,
          height: isKm ? 1.5 : 1.25,
        ),
      ),
      appBarTheme: AppBarTheme(
        backgroundColor: p.card,
        foregroundColor: p.foreground,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        surfaceTintColor: Colors.transparent,
      ),
      cardTheme: CardThemeData(
        color: p.card,
        elevation: 0,
        margin: EdgeInsets.zero,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
          side: BorderSide(color: p.border),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: p.card,
        isDense: true,
        contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 11),
        hintStyle: TextStyle(color: p.mutedForeground, fontSize: 13),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: BorderSide(color: p.input),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: BorderSide(color: p.input),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: BorderSide(color: p.primary, width: 1.6),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: BorderSide(color: p.danger),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: p.primary,
          foregroundColor: p.primaryForeground,
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 11),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
          textStyle: TextStyle(
            fontWeight: FontWeight.w600,
            fontSize: 13.5,
            fontFamilyFallback: _khmerFallbackFonts,
          ),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: p.foreground,
          backgroundColor: p.card,
          side: BorderSide(color: p.border),
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
          textStyle: TextStyle(
            fontWeight: FontWeight.w600,
            fontSize: 13,
            fontFamilyFallback: _khmerFallbackFonts,
          ),
        ),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: p.card,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: BorderSide(color: p.border),
        ),
      ),
      bottomSheetTheme: BottomSheetThemeData(
        backgroundColor: p.card,
        surfaceTintColor: Colors.transparent,
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(top: Radius.circular(18)),
        ),
      ),
    );
  }
}
