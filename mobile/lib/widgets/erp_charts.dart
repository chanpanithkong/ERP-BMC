import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../core/l10n/app_strings.dart';
import '../core/models/portal_models.dart';
import '../core/state/app_controller.dart';
import '../core/theme/erp_theme.dart';

/// Monthly Ordered / Invoiced / Paid bar chart matching `TrendChart` in `frontend/src/components/Charts.tsx`.
class SpendTrendChart extends StatelessWidget {
  const SpendTrendChart({super.key, required this.points});

  final List<MonthlySpendPoint> points;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);

    if (points.isEmpty) {
      return SizedBox(
        height: 170,
        child: Center(
          child: Text(
            app.isKm ? 'មិនទាន់មានទិន្នន័យប្រតិបត្តិការប្រចាំខែ' : 'Place an order to visualize monthly spend activity.',
            style: TextStyle(fontSize: 12.5, color: p.mutedForeground),
          ),
        ),
      );
    }

    final maxVal = points.fold<double>(
      1.0,
      (m, pt) => math.max(m, math.max(pt.orderedUsd, math.max(pt.invoicedUsd, pt.paidUsd))),
    );

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Wrap(
          spacing: 14,
          runSpacing: 6,
          children: [
            _LegendDot(color: p.primary, label: app.isKm ? 'បញ្ជាទិញ' : 'Ordered'),
            _LegendDot(color: p.gold, label: app.isKm ? 'វិក្កយបត្រ' : 'Invoiced'),
            _LegendDot(color: p.info, label: app.isKm ? 'បានទូទាត់' : 'Paid'),
          ],
        ),
        const SizedBox(height: 14),
        SizedBox(
          height: 165,
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: points.map((pt) {
              double h(double val) => math.max(4.0, (val / maxVal) * 126.0);
              final shortMonth = pt.month.length >= 7 ? pt.month.substring(5) : pt.month;
              return Expanded(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 4),
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.end,
                    children: [
                      Tooltip(
                        message:
                            '${pt.month}\nOrdered: ${ErpStrings.formatUsd(pt.orderedUsd)}\nInvoiced: ${ErpStrings.formatUsd(pt.invoicedUsd)}\nPaid: ${ErpStrings.formatUsd(pt.paidUsd)}',
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.center,
                          crossAxisAlignment: CrossAxisAlignment.end,
                          children: [
                            _Bar(height: h(pt.orderedUsd), color: p.primary),
                            const SizedBox(width: 3),
                            _Bar(height: h(pt.invoicedUsd), color: p.gold),
                            const SizedBox(width: 3),
                            _Bar(height: h(pt.paidUsd), color: p.info),
                          ],
                        ),
                      ),
                      const SizedBox(height: 8),
                      Text(
                        shortMonth,
                        style: TextStyle(
                          fontSize: 11,
                          color: p.mutedForeground,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  ),
                ),
              );
            }).toList(),
          ),
        ),
      ],
    );
  }
}

class _Bar extends StatelessWidget {
  const _Bar({required this.height, required this.color});
  final double height;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 8,
      height: height,
      decoration: BoxDecoration(
        color: color,
        borderRadius: const BorderRadius.vertical(top: Radius.circular(4)),
      ),
    );
  }
}

class _LegendDot extends StatelessWidget {
  const _LegendDot({required this.color, required this.label});
  final Color color;
  final String label;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(width: 9, height: 9, decoration: BoxDecoration(color: color, shape: BoxShape.circle)),
        const SizedBox(width: 5),
        Text(label, style: TextStyle(fontSize: 11.5, color: p.mutedForeground, fontWeight: FontWeight.w600)),
      ],
    );
  }
}

/// AR Aging Donut Chart matching `Donut` in `frontend/src/components/Charts.tsx`.
class AgingDonutChart extends StatelessWidget {
  const AgingDonutChart({super.key, required this.aging});

  final Map<String, double> aging;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);

    final slices = <({String label, double value, Color color})>[
      (label: app.isKm ? 'មិនទាន់ដល់កំណត់' : 'Current', value: aging['current'] ?? 0, color: p.success),
      (label: '1–30d', value: aging['days_1_30'] ?? 0, color: p.info),
      (label: '31–60d', value: aging['days_31_60'] ?? 0, color: p.gold),
      (label: '61–90d', value: aging['days_61_90'] ?? 0, color: p.warning),
      (label: '90d+', value: aging['days_90_plus'] ?? 0, color: p.danger),
    ];

    final total = slices.fold<double>(0, (s, item) => s + item.value);

    return Column(
      children: [
        SizedBox(
          height: 150,
          width: 150,
          child: Stack(
            alignment: Alignment.center,
            children: [
              CustomPaint(
                size: const Size(150, 150),
                painter: _DonutPainter(
                  slices: slices,
                  emptyColor: p.muted,
                ),
              ),
              Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    ErpStrings.formatUsd(total),
                    style: TextStyle(
                      fontSize: 14.5,
                      fontWeight: FontWeight.w700,
                      color: p.foreground,
                    ),
                  ),
                  Text(
                    app.isKm ? 'ជំពាក់សរុប' : 'Open AR',
                    style: TextStyle(fontSize: 11, color: p.mutedForeground),
                  ),
                ],
              ),
            ],
          ),
        ),
        const SizedBox(height: 14),
        Wrap(
          spacing: 12,
          runSpacing: 6,
          alignment: WrapAlignment.center,
          children: slices
              .map(
                (s) => Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      width: 8,
                      height: 8,
                      decoration: BoxDecoration(color: s.color, shape: BoxShape.circle),
                    ),
                    const SizedBox(width: 4),
                    Text(
                      '${s.label}: ${ErpStrings.formatUsd(s.value)}',
                      style: TextStyle(fontSize: 11, color: p.mutedForeground),
                    ),
                  ],
                ),
              )
              .toList(),
        ),
      ],
    );
  }
}

class _DonutPainter extends CustomPainter {
  _DonutPainter({required this.slices, required this.emptyColor});

  final List<({String label, double value, Color color})> slices;
  final Color emptyColor;

  @override
  void paint(Canvas canvas, Size size) {
    const strokeWidth = 18.0;
    final rect = Offset.zero & size;
    final insetRect = rect.deflate(strokeWidth / 2 + 4);
    final total = slices.fold<double>(0, (s, e) => s + e.value);

    final bgPaint = Paint()
      ..color = emptyColor
      ..style = PaintingStyle.stroke
      ..strokeWidth = strokeWidth;
    canvas.drawArc(insetRect, 0, math.pi * 2, false, bgPaint);

    if (total <= 0) return;

    double startAngle = -math.pi / 2;
    for (final slice in slices) {
      if (slice.value <= 0) continue;
      final sweep = (slice.value / total) * math.pi * 2;
      final paint = Paint()
        ..color = slice.color
        ..style = PaintingStyle.stroke
        ..strokeWidth = strokeWidth
        ..strokeCap = StrokeCap.butt;
      canvas.drawArc(insetRect, startAngle, sweep, false, paint);
      startAngle += sweep;
    }
  }

  @override
  bool shouldRepaint(covariant _DonutPainter oldDelegate) => true;
}
