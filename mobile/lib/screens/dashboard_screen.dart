import 'package:material_ui/material_ui.dart';

import '../core/l10n/app_strings.dart';
import '../core/models/portal_models.dart';
import '../core/state/app_controller.dart';
import '../core/theme/erp_theme.dart';
import '../widgets/erp_charts.dart';
import '../widgets/erp_primitives.dart';
import '../widgets/khqr_payment_sheet.dart';

/// Customer Executive Dashboard matching `frontend/src/app/[locale]/dashboard/page.tsx`.
class DashboardScreen extends StatelessWidget {
  const DashboardScreen({super.key});

  void _openKhqr(BuildContext context, PortalInvoice inv) {
    showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (_) => KhqrPaymentSheet(invoice: inv),
    );
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final s = app.strings;
    final sum = app.summary;
    final custName = sum?.customer.displayName(app.isKm) ??
        app.profile?.displayName(app.isKm) ??
        app.user?.displayName(app.isKm) ??
        'Customer';

    return RefreshIndicator(
      onRefresh: app.refreshAllPortalData,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // Gradient Hero Greeting Card matching DashboardPage hero card in frontend-web
          ErpCard(
            borderColor: p.primary.withValues(alpha: 0.22),
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [
                p.primary.withValues(alpha: p.isDark ? 0.16 : 0.08),
                p.card,
                p.gold.withValues(alpha: p.isDark ? 0.12 : 0.06),
              ],
            ),
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        s.tr('dashboard.title').toUpperCase(),
                        style: TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                          letterSpacing: 0.8,
                          color: p.mutedForeground,
                        ),
                      ),
                    ),
                    IconButton(
                      visualDensity: VisualDensity.compact,
                      tooltip: s.tr('app.refresh'),
                      onPressed: app.refreshAllPortalData,
                      icon: app.loadingSummary
                          ? const SizedBox(
                              width: 16,
                              height: 16,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Icon(Icons.refresh_rounded, size: 19),
                    ),
                  ],
                ),
                Text(
                  '${s.greetingForHour(DateTime.now().hour)}, $custName',
                  style: TextStyle(
                    fontSize: 21,
                    fontWeight: FontWeight.w700,
                    color: p.foreground,
                  ),
                ),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 6,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    const StatusBadge(status: 'ACTIVE', customLabel: 'CUSTOMER'),
                    if (sum != null) ...[
                      StatusBadge(status: sum.customer.customerTier, customLabel: sum.customer.customerTier),
                      StatusBadge(status: sum.customer.creditStatus),
                      Text(
                        '${sum.customer.customerCode} · ${sum.customer.paymentTerms}',
                        style: TextStyle(
                          fontSize: 11.5,
                          color: p.mutedForeground,
                          fontFamily: 'monospace',
                        ),
                      ),
                    ],
                  ],
                ),
                const SizedBox(height: 14),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    FilledButton.icon(
                      onPressed: () => app.setTab(1),
                      icon: const Icon(Icons.storefront_rounded, size: 17),
                      label: Text(s.tr('dashboard.quickShop')),
                    ),
                    OutlinedButton.icon(
                      onPressed: () => app.setTab(2),
                      icon: const Icon(Icons.shopping_bag_outlined, size: 17),
                      label: Text(s.tr('dashboard.quickOrders')),
                    ),
                    OutlinedButton.icon(
                      onPressed: () => app.setTab(3),
                      icon: const Icon(Icons.qr_code_2_rounded, size: 17),
                      label: Text(s.tr('dashboard.quickPay')),
                    ),
                  ],
                ),
              ],
            ),
          ),

          if (app.globalError != null) ...[
            const SizedBox(height: 12),
            ErpAlert(message: app.globalError!),
          ],

          // Needs Attention Strip
          if (sum != null && sum.unpaidInvoicesCount > 0) ...[
            const SizedBox(height: 12),
            ErpCard(
              onTap: () => app.setTab(3),
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              child: Row(
                children: [
                  Icon(Icons.warning_amber_rounded, size: 18, color: p.warning),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      '${s.tr('dashboard.needsAttention')}: ${sum.unpaidInvoicesCount} ${s.tr('dashboard.unpaidInvoices')}',
                      style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600),
                    ),
                  ),
                  StatusBadge(
                    status: 'PARTIALLY_PAID',
                    customLabel: ErpStrings.formatUsd(sum.openArUsd),
                  ),
                ],
              ),
            ),
          ],

          const SizedBox(height: 14),

          // 4 Executive KPI StatCards
          LayoutBuilder(
            builder: (context, constraints) {
              final cols = constraints.maxWidth >= 840
                  ? 4
                  : (constraints.maxWidth >= 500 ? 2 : 1);
              final spacing = 12.0;
              final itemWidth = (constraints.maxWidth - spacing * (cols - 1)) / cols;

              final cards = <Widget>[
                StatCard(
                  icon: Icons.account_balance_wallet_outlined,
                  label: s.tr('dashboard.openBalance'),
                  value: ErpStrings.formatUsd(sum?.openArUsd ?? 0),
                  subvalue: '≈ ${ErpStrings.formatKhr(sum?.openArKhr ?? 0)}',
                  tone: (sum?.openArUsd ?? 0) > 0 ? 'warning' : 'success',
                  footerLeft: s.tr('dashboard.openBalanceHint'),
                  footerRight: '${sum?.unpaidInvoicesCount ?? 0} INV',
                  onTap: () => app.setTab(3),
                ),
                StatCard(
                  icon: Icons.credit_score_rounded,
                  label: s.tr('dashboard.availCredit'),
                  value: ErpStrings.formatUsd(sum?.availableCreditUsd ?? 0),
                  subvalue: '${s.tr('dashboard.creditLimit')}: ${ErpStrings.formatUsd(sum?.creditLimitUsd ?? 0)}',
                  tone: 'info',
                  footerLeft: 'Terms',
                  footerRight: sum?.customer.paymentTerms ?? 'NET_30',
                  onTap: () => app.setTab(3),
                ),
                StatCard(
                  icon: Icons.local_shipping_outlined,
                  label: s.tr('dashboard.activeOrders'),
                  value: '${sum?.activeOrdersCount ?? 0}',
                  subvalue: '${s.tr('dashboard.totalOrders')}: ${sum?.totalOrdersCount ?? 0}',
                  tone: 'primary',
                  footerLeft: s.tr('orders.tabQuotes'),
                  footerRight: '${sum?.quotationsCount ?? 0} QT',
                  onTap: () => app.setTab(2),
                ),
                StatCard(
                  icon: Icons.workspace_premium_outlined,
                  label: s.tr('dashboard.loyaltyPoints'),
                  value: '${(sum?.loyaltyPoints ?? app.profile?.loyaltyPoints ?? 0).toStringAsFixed(0)} pts',
                  subvalue: 'Total Spend: ${ErpStrings.formatUsd(sum?.totalSpentUsd ?? 0)}',
                  tone: 'gold',
                  footerLeft: s.tr('dashboard.tier'),
                  footerRight: sum?.customer.customerTier ?? 'STANDARD',
                  onTap: () => app.setTab(4),
                ),
              ];

              return Wrap(
                spacing: spacing,
                runSpacing: spacing,
                children: cards.map((c) => SizedBox(width: itemWidth, child: c)).toList(),
              );
            },
          ),

          const SizedBox(height: 16),

          // Charts Section: Spend Trend + AR Aging Donut
          LayoutBuilder(
            builder: (context, constraints) {
              final wide = constraints.maxWidth >= 820;
              final trendCard = ErpSectionCard(
                title: s.tr('dashboard.spendTitle'),
                description: s.tr('dashboard.spendDesc'),
                child: SpendTrendChart(points: sum?.monthlySpend ?? const []),
              );
              final agingCard = ErpSectionCard(
                title: s.tr('dashboard.agingTitle'),
                description: s.tr('dashboard.agingDesc'),
                child: AgingDonutChart(aging: sum?.arAging ?? const {}),
              );

              if (!wide) {
                return Column(
                  children: [
                    trendCard,
                    const SizedBox(height: 14),
                    agingCard,
                  ],
                );
              }
              return Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(flex: 3, child: trendCard),
                  const SizedBox(width: 14),
                  Expanded(flex: 2, child: agingCard),
                ],
              );
            },
          ),

          const SizedBox(height: 16),

          // Open Tax Invoices (Payable via Bakong KHQR)
          ErpSectionCard(
            title: s.tr('dashboard.openInvoicesList'),
            trailing: TextButton(
              onPressed: () => app.setTab(3),
              child: Text(app.isKm ? 'មើលទាំងអស់ →' : 'View all →'),
            ),
            child: (sum == null || sum.openInvoices.isEmpty)
                ? EmptyStateView(
                    icon: Icons.check_circle_outline_rounded,
                    message: app.isKm
                        ? 'មិនមានវិក្កយបត្រជំពាក់ទេ។ គណនីរបស់អ្នកបានទូទាត់រួចរាល់!'
                        : 'No unpaid invoices. Your account is clear!',
                  )
                : Column(
                    children: sum.openInvoices.map((inv) {
                      return Padding(
                        padding: const EdgeInsets.only(bottom: 10),
                        child: ErpCard(
                          padding: const EdgeInsets.all(12),
                          child: Row(
                            children: [
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Row(
                                      children: [
                                        Text(
                                          inv.docNo,
                                          style: const TextStyle(
                                            fontWeight: FontWeight.w700,
                                            fontFamily: 'monospace',
                                          ),
                                        ),
                                        const SizedBox(width: 8),
                                        StatusBadge(status: inv.isOverdue ? 'OVERDUE' : inv.status),
                                      ],
                                    ),
                                    const SizedBox(height: 3),
                                    Text(
                                      '${s.tr('invoices.dueDate')}: ${inv.dueDate} · ${ErpStrings.formatDual(inv.balanceDueTxn, app.khrRate)}',
                                      style: TextStyle(fontSize: 12, color: p.mutedForeground),
                                    ),
                                  ],
                                ),
                              ),
                              FilledButton.icon(
                                onPressed: () => _openKhqr(context, inv),
                                icon: const Icon(Icons.qr_code_2_rounded, size: 16),
                                label: Text(s.tr('invoices.payKhqr')),
                              ),
                            ],
                          ),
                        ),
                      );
                    }).toList(),
                  ),
          ),

          const SizedBox(height: 16),

          // Recent Sales Orders
          ErpSectionCard(
            title: s.tr('dashboard.recentOrders'),
            trailing: TextButton(
              onPressed: () => app.setTab(2),
              child: Text(app.isKm ? 'មើលទាំងអស់ →' : 'View all →'),
            ),
            child: (sum == null || sum.recentOrders.isEmpty)
                ? EmptyStateView(
                    icon: Icons.shopping_bag_outlined,
                    message: app.isKm
                        ? 'មិនទាន់មានការបញ្ជាទិញនៅឡើយទេ។'
                        : 'No orders yet. Browse the catalog to place your first order.',
                    action: FilledButton.icon(
                      onPressed: () => app.setTab(1),
                      icon: const Icon(Icons.storefront_rounded, size: 16),
                      label: Text(s.tr('dashboard.quickShop')),
                    ),
                  )
                : Column(
                    children: sum.recentOrders.map((o) {
                      return Padding(
                        padding: const EdgeInsets.only(bottom: 8),
                        child: ErpCard(
                          onTap: () => app.setTab(2),
                          padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 11),
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    o.docNo,
                                    style: const TextStyle(fontWeight: FontWeight.w700, fontFamily: 'monospace'),
                                  ),
                                  Text(
                                    o.orderDate,
                                    style: TextStyle(fontSize: 11.5, color: p.mutedForeground),
                                  ),
                                ],
                              ),
                              Row(
                                children: [
                                  Text(
                                    ErpStrings.formatUsd(o.totalBase),
                                    style: const TextStyle(fontWeight: FontWeight.w700),
                                  ),
                                  const SizedBox(width: 10),
                                  StatusBadge(status: o.status),
                                ],
                              ),
                            ],
                          ),
                        ),
                      );
                    }).toList(),
                  ),
          ),
        ],
      ),
    );
  }
}
