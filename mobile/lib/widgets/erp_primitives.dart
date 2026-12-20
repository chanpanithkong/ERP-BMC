import 'package:material_ui/material_ui.dart';

import '../core/l10n/app_strings.dart';
import '../core/state/app_controller.dart';
import '../core/theme/erp_theme.dart';

/// Brand emblem matching `ErpShell.tsx`: rounded primary square + gold status dot.
class ErpBrandEmblem extends StatelessWidget {
  const ErpBrandEmblem({super.key, this.size = 36, this.onDarkBanner = false});

  final double size;
  final bool onDarkBanner;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    return SizedBox(
      width: size,
      height: size,
      child: Stack(
        clipBehavior: Clip.none,
        children: [
          Container(
            width: size,
            height: size,
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(size * 0.30),
              gradient: onDarkBanner
                  ? null
                  : LinearGradient(
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                      colors: [p.primary, p.primary.withValues(alpha: 0.78)],
                    ),
              color: onDarkBanner ? Colors.white.withValues(alpha: 0.14) : null,
              border: Border.all(
                color: onDarkBanner
                    ? Colors.white.withValues(alpha: 0.22)
                    : p.primary.withValues(alpha: 0.22),
              ),
            ),
            child: Icon(
              Icons.apartment_rounded,
              size: size * 0.52,
              color: onDarkBanner ? Colors.white : p.primaryForeground,
            ),
          ),
          Positioned(
            right: -2,
            bottom: -2,
            child: Container(
              width: size * 0.30,
              height: size * 0.30,
              decoration: BoxDecoration(
                color: p.gold,
                shape: BoxShape.circle,
                border: Border.all(
                  color: onDarkBanner ? const Color(0xFF163B35) : p.card,
                  width: 2,
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Framed surface card matching `Card` in `frontend/src/components/ui/primitives.tsx`.
class ErpCard extends StatelessWidget {
  const ErpCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(16),
    this.onTap,
    this.borderColor,
    this.gradient,
  });

  final Widget child;
  final EdgeInsetsGeometry padding;
  final VoidCallback? onTap;
  final Color? borderColor;
  final Gradient? gradient;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final content = Container(
      padding: padding,
      decoration: BoxDecoration(
        color: gradient == null ? p.card : null,
        gradient: gradient,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: borderColor ?? p.border),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: p.isDark ? 0.16 : 0.03),
            blurRadius: 4,
            offset: const Offset(0, 1),
          ),
        ],
      ),
      child: child,
    );

    if (onTap == null) return content;
    return Material(
      color: Colors.transparent,
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: onTap,
        child: content,
      ),
    );
  }
}

/// Status pill with colored dot matching `StatusBadge` in `frontend/src/components/ui/primitives.tsx`.
class StatusBadge extends StatelessWidget {
  const StatusBadge({
    super.key,
    required this.status,
    this.showDot = true,
    this.customLabel,
  });

  final String status;
  final bool showDot;
  final String? customLabel;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final tone = p.toneForStatus(status);
    final label = customLabel ?? app.strings.statusLabel(status);

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8.5, vertical: 3.5),
      decoration: BoxDecoration(
        color: tone.bg,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: tone.border),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (showDot) ...[
            Container(
              width: 6,
              height: 6,
              decoration: BoxDecoration(color: tone.dot, shape: BoxShape.circle),
            ),
            const SizedBox(width: 5.5),
          ],
          Flexible(
            child: Text(
              label,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                color: tone.fg,
                fontSize: 11.5,
                fontWeight: FontWeight.w600,
                height: app.isKm ? 1.45 : 1.2,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Alert banner matching `Alert` in `primitives.tsx`.
class ErpAlert extends StatelessWidget {
  const ErpAlert({
    super.key,
    required this.message,
    this.title,
    this.tone = 'danger',
    this.icon,
  });

  final String message;
  final String? title;
  final String tone; // danger, warning, success, info
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);

    late Color bg;
    late Color fg;
    late IconData resolvedIcon;
    switch (tone) {
      case 'success':
        bg = p.successSoft;
        fg = p.success;
        resolvedIcon = icon ?? Icons.check_circle_outline_rounded;
        break;
      case 'warning':
        bg = p.warningSoft;
        fg = p.warning;
        resolvedIcon = icon ?? Icons.warning_amber_rounded;
        break;
      case 'info':
        bg = p.infoSoft;
        fg = p.info;
        resolvedIcon = icon ?? Icons.info_outline_rounded;
        break;
      default:
        bg = p.dangerSoft;
        fg = p.danger;
        resolvedIcon = icon ?? Icons.error_outline_rounded;
    }

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 11),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: fg.withValues(alpha: 0.28)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(resolvedIcon, size: 18, color: fg),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (title != null && title!.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 2),
                    child: Text(
                      title!,
                      style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12.5, color: fg),
                    ),
                  ),
                Text(
                  message,
                  style: TextStyle(fontSize: 12.5, color: fg, height: app.isKm ? 1.55 : 1.35),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Executive KPI StatCard matching `StatCard` in `frontend/src/components/ui/primitives.tsx`.
class StatCard extends StatelessWidget {
  const StatCard({
    super.key,
    required this.icon,
    required this.label,
    required this.value,
    this.subvalue,
    this.footerLeft,
    this.footerRight,
    this.tone = 'primary',
    this.onTap,
  });

  final IconData icon;
  final String label;
  final String value;
  final String? subvalue;
  final String? footerLeft;
  final String? footerRight;
  final String tone; // primary, gold, info, success, warning
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);

    late Color iconBg;
    late Color iconFg;
    switch (tone) {
      case 'gold':
        iconBg = p.goldSoft;
        iconFg = p.isDark ? p.gold : const Color(0xFF8C6508);
        break;
      case 'info':
        iconBg = p.infoSoft;
        iconFg = p.info;
        break;
      case 'success':
        iconBg = p.successSoft;
        iconFg = p.success;
        break;
      case 'warning':
        iconBg = p.warningSoft;
        iconFg = p.warning;
        break;
      default:
        iconBg = p.accentSoft;
        iconFg = p.primary;
    }

    return ErpCard(
      onTap: onTap,
      padding: const EdgeInsets.all(14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    color: p.mutedForeground,
                  ),
                ),
              ),
              Container(
                width: 32,
                height: 32,
                decoration: BoxDecoration(
                  color: iconBg,
                  borderRadius: BorderRadius.circular(9),
                ),
                child: Icon(icon, size: 17, color: iconFg),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            value,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.w700,
              color: p.foreground,
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
          if (subvalue != null) ...[
            const SizedBox(height: 3),
            Text(
              subvalue!,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(fontSize: 11.5, color: p.mutedForeground),
            ),
          ],
          if (footerLeft != null || footerRight != null) ...[
            const SizedBox(height: 10),
            Container(
              padding: const EdgeInsets.only(top: 8),
              decoration: BoxDecoration(
                border: Border(top: BorderSide(color: p.border)),
              ),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Flexible(
                    child: Text(
                      footerLeft ?? '',
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(fontSize: 11.5, color: p.mutedForeground),
                    ),
                  ),
                  if (footerRight != null)
                    Text(
                      footerRight!,
                      style: TextStyle(
                        fontSize: 11.5,
                        fontWeight: FontWeight.w700,
                        color: p.foreground,
                        fontFeatures: const [FontFeature.tabularFigures()],
                      ),
                    ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }
}

/// Section card with header title, description & optional trailing widget matching `Section` in `primitives.tsx`.
class ErpSectionCard extends StatelessWidget {
  const ErpSectionCard({
    super.key,
    required this.title,
    this.description,
    this.trailing,
    required this.child,
  });

  final String title;
  final String? description;
  final Widget? trailing;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    return ErpCard(
      padding: EdgeInsets.zero,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 14, 16, 12),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        title,
                        style: TextStyle(
                          fontSize: 14.5,
                          fontWeight: FontWeight.w700,
                          color: p.foreground,
                        ),
                      ),
                      if (description != null && description!.isNotEmpty) ...[
                        const SizedBox(height: 2),
                        Text(
                          description!,
                          style: TextStyle(fontSize: 12, color: p.mutedForeground),
                        ),
                      ],
                    ],
                  ),
                ),
                ?trailing,
              ],
            ),
          ),
          Divider(height: 1, color: p.border),
          Padding(
            padding: const EdgeInsets.all(16),
            child: child,
          ),
        ],
      ),
    );
  }
}

class EmptyStateView extends StatelessWidget {
  const EmptyStateView({
    super.key,
    required this.icon,
    required this.message,
    this.action,
  });

  final IconData icon;
  final String message;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 28),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: p.border),
        color: p.muted.withValues(alpha: 0.35),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 32, color: p.mutedForeground),
          const SizedBox(height: 10),
          Text(
            message,
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: 13, color: p.mutedForeground),
          ),
          if (action != null) ...[
            const SizedBox(height: 12),
            action!,
          ],
        ],
      ),
    );
  }
}

class DualCurrencyPrice extends StatelessWidget {
  const DualCurrencyPrice({
    super.key,
    required this.usd,
    required this.khrRate,
    this.primarySize = 15,
    this.alignEnd = false,
  });

  final double usd;
  final double khrRate;
  final double primarySize;
  final bool alignEnd;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final khr = ((usd * khrRate) / 100).round() * 100;
    return Column(
      crossAxisAlignment: alignEnd ? CrossAxisAlignment.end : CrossAxisAlignment.start,
      children: [
        Text(
          ErpStrings.formatUsd(usd),
          style: TextStyle(
            fontSize: primarySize,
            fontWeight: FontWeight.w700,
            color: p.foreground,
            fontFeatures: const [FontFeature.tabularFigures()],
          ),
        ),
        Text(
          ErpStrings.formatKhr(khr),
          style: TextStyle(
            fontSize: primarySize - 3.5,
            color: p.mutedForeground,
            fontFeatures: const [FontFeature.tabularFigures()],
          ),
        ),
      ],
    );
  }
}
