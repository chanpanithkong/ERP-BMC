import 'package:material_ui/material_ui.dart';

import '../core/l10n/app_strings.dart';
import '../core/state/app_controller.dart';
import '../core/theme/erp_theme.dart';
import 'erp_primitives.dart';

/// Responsive Customer Portal Shell matching `frontend/src/components/ErpShell.tsx`.
/// Uses a Sidebar Rail on tablets/desktop (>= 900px) and Bottom NavigationBar on phones.
class CustomerShell extends StatelessWidget {
  const CustomerShell({
    super.key,
    required this.body,
    required this.onOpenCart,
  });

  final Widget body;
  final VoidCallback onOpenCart;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final s = app.strings;
    final width = MediaQuery.of(context).size.width;
    final isWide = width >= 900;

    final navItems = <({IconData icon, IconData activeIcon, String label})>[
      (icon: Icons.dashboard_outlined, activeIcon: Icons.dashboard_rounded, label: s.tr('nav.overview')),
      (icon: Icons.storefront_outlined, activeIcon: Icons.storefront_rounded, label: s.tr('nav.catalog')),
      (icon: Icons.shopping_bag_outlined, activeIcon: Icons.shopping_bag_rounded, label: s.tr('nav.orders')),
      (icon: Icons.receipt_long_outlined, activeIcon: Icons.receipt_long_rounded, label: s.tr('nav.invoices')),
      (icon: Icons.person_outline_rounded, activeIcon: Icons.person_rounded, label: s.tr('nav.account')),
    ];

    return Scaffold(
      backgroundColor: isWide ? p.sidebar : p.background,
      body: SafeArea(
        child: Row(
          children: [
            if (isWide)
              Container(
                width: 244,
                decoration: BoxDecoration(
                  color: p.sidebar,
                  border: Border(right: BorderSide(color: p.border)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 14, 16, 14),
                      child: Row(
                        children: [
                          const ErpBrandEmblem(size: 36),
                          const SizedBox(width: 11),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  s.tr('app.name'),
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: TextStyle(
                                    fontSize: 14.5,
                                    fontWeight: FontWeight.w700,
                                    color: p.foreground,
                                  ),
                                ),
                                Text(
                                  s.tr('app.portalSub'),
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: TextStyle(fontSize: 11, color: p.mutedForeground),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ),
                    Divider(height: 1, color: p.border),
                    Expanded(
                      child: ListView.separated(
                        padding: const EdgeInsets.all(10),
                        itemCount: navItems.length,
                        separatorBuilder: (_, _) => const SizedBox(height: 4),
                        itemBuilder: (context, idx) {
                          final item = navItems[idx];
                          final active = app.selectedTab == idx;
                          return Material(
                            color: Colors.transparent,
                            child: InkWell(
                              borderRadius: BorderRadius.circular(10),
                              onTap: () => app.setTab(idx),
                              child: Container(
                                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10.5),
                                decoration: BoxDecoration(
                                  color: active ? p.card : Colors.transparent,
                                  borderRadius: BorderRadius.circular(10),
                                  border: active ? Border.all(color: p.border) : null,
                                ),
                                child: Row(
                                  children: [
                                    Icon(
                                      active ? item.activeIcon : item.icon,
                                      size: 19,
                                      color: active ? p.primary : p.mutedForeground,
                                    ),
                                    const SizedBox(width: 11),
                                    Expanded(
                                      child: Text(
                                        item.label,
                                        style: TextStyle(
                                          fontSize: 13.5,
                                          fontWeight: active ? FontWeight.w700 : FontWeight.w500,
                                          color: active ? p.foreground : p.mutedForeground,
                                        ),
                                      ),
                                    ),
                                    if (idx == 1 && app.cartUnitsCount > 0)
                                      Container(
                                        padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                                        decoration: BoxDecoration(
                                          color: p.primary,
                                          borderRadius: BorderRadius.circular(99),
                                        ),
                                        child: Text(
                                          '${app.cartUnitsCount}',
                                          style: TextStyle(
                                            fontSize: 11,
                                            fontWeight: FontWeight.w700,
                                            color: p.primaryForeground,
                                          ),
                                        ),
                                      ),
                                  ],
                                ),
                              ),
                            ),
                          );
                        },
                      ),
                    ),
                    // Customer Identity Footer Card matching ErpShell sidebar footer
                    if (app.user != null)
                      Padding(
                        padding: const EdgeInsets.all(10),
                        child: Container(
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(
                            color: p.card,
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: p.border),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: [
                                  Expanded(
                                    child: Text(
                                      app.profile?.displayName(app.isKm) ?? app.user!.displayName(app.isKm),
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                      style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700),
                                    ),
                                  ),
                                  const StatusBadge(status: 'CUSTOMER', showDot: false, customLabel: 'CUSTOMER'),
                                ],
                              ),
                              const SizedBox(height: 6),
                              Text(
                                '${app.profile?.customerCode ?? 'CUST'} · ${app.profile?.customerTier ?? 'STANDARD'}',
                                style: TextStyle(fontSize: 11, color: p.mutedForeground, fontFamily: 'monospace'),
                              ),
                            ],
                          ),
                        ),
                      ),
                  ],
                ),
              ),
            Expanded(
              child: Container(
                margin: isWide ? const EdgeInsets.all(8) : EdgeInsets.zero,
                decoration: isWide
                    ? BoxDecoration(
                        color: p.background,
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(color: p.border),
                      )
                    : null,
                clipBehavior: isWide ? Clip.antiAlias : Clip.none,
                child: Column(
                  children: [
                    _TopHeaderBar(
                      isWide: isWide,
                      onOpenCart: onOpenCart,
                      onOpenSearch: () => _showQuickSearchSheet(context),
                      onOpenNotifications: () => _showNotificationsSheet(context),
                      onOpenDisplayMenu: () => _showDisplayMenuSheet(context),
                    ),
                    Expanded(child: body),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
      bottomNavigationBar: isWide
          ? null
          : Container(
              decoration: BoxDecoration(
                color: p.card,
                border: Border(top: BorderSide(color: p.border)),
              ),
              child: NavigationBar(
                height: 64,
                backgroundColor: p.card,
                indicatorColor: p.accentSoft,
                surfaceTintColor: Colors.transparent,
                selectedIndex: app.selectedTab,
                onDestinationSelected: app.setTab,
                labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
                destinations: List.generate(navItems.length, (idx) {
                  final item = navItems[idx];
                  Widget iconWidget = Icon(item.icon, size: 22);
                  Widget selectedWidget = Icon(item.activeIcon, size: 22, color: p.primary);
                  if (idx == 1 && app.cartUnitsCount > 0) {
                    iconWidget = Badge.count(count: app.cartUnitsCount, child: iconWidget);
                    selectedWidget = Badge.count(count: app.cartUnitsCount, child: selectedWidget);
                  }
                  return NavigationDestination(
                    icon: iconWidget,
                    selectedIcon: selectedWidget,
                    label: item.label,
                  );
                }),
              ),
            ),
    );
  }

  void _showQuickSearchSheet(BuildContext context) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const _GlobalSearchSheet(),
    );
  }

  void _showNotificationsSheet(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    showModalBottomSheet<void>(
      context: context,
      builder: (ctx) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    app.strings.tr('shell.notifications'),
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                  ),
                  IconButton(
                    onPressed: () => Navigator.pop(ctx),
                    icon: const Icon(Icons.close_rounded),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              if (app.notifications.isEmpty)
                EmptyStateView(
                  icon: Icons.notifications_none_rounded,
                  message: app.strings.tr('shell.noNotifications'),
                )
              else
                ConstrainedBox(
                  constraints: const BoxConstraints(maxHeight: 320),
                  child: ListView.separated(
                    shrinkWrap: true,
                    itemCount: app.notifications.length,
                    separatorBuilder: (_, _) => const SizedBox(height: 8),
                    itemBuilder: (_, i) {
                      final n = app.notifications[i];
                      return ErpCard(
                        padding: const EdgeInsets.all(12),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Icon(Icons.notifications_active_outlined, size: 18, color: p.primary),
                            const SizedBox(width: 10),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(n.title, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                                  const SizedBox(height: 2),
                                  Text(n.body, style: TextStyle(fontSize: 12, color: p.mutedForeground)),
                                ],
                              ),
                            ),
                          ],
                        ),
                      );
                    },
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }

  void _showDisplayMenuSheet(BuildContext context) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const _DisplayPreferencesSheet(),
    );
  }
}

class _TopHeaderBar extends StatelessWidget {
  const _TopHeaderBar({
    required this.isWide,
    required this.onOpenCart,
    required this.onOpenSearch,
    required this.onOpenNotifications,
    required this.onOpenDisplayMenu,
  });

  final bool isWide;
  final VoidCallback onOpenCart;
  final VoidCallback onOpenSearch;
  final VoidCallback onOpenNotifications;
  final VoidCallback onOpenDisplayMenu;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final s = app.strings;
    final displayName = app.profile?.displayName(app.isKm) ?? app.user?.displayName(app.isKm) ?? 'CU';
    final initials = displayName.trim().isNotEmpty
        ? displayName
            .trim()
            .split(RegExp(r'\s+'))
            .take(2)
            .map((w) => w.characters.first.toUpperCase())
            .join()
        : 'CU';

    return Container(
      height: 56,
      padding: const EdgeInsets.symmetric(horizontal: 12),
      decoration: BoxDecoration(
        color: p.card,
        border: Border(bottom: BorderSide(color: p.border)),
      ),
      child: Row(
        children: [
          if (!isWide) ...[
            const ErpBrandEmblem(size: 32),
            const SizedBox(width: 9),
            Expanded(
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    s.tr('app.name'),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700),
                  ),
                  Text(
                    '1\$ = ${ErpStrings.formatKhr(app.khrRate)}',
                    style: TextStyle(fontSize: 10.5, color: p.mutedForeground, fontFamily: 'monospace'),
                  ),
                ],
              ),
            ),
          ] else ...[
            // Search pill button matching Ctrl+K search bar in ErpShell.tsx
            InkWell(
              borderRadius: BorderRadius.circular(999),
              onTap: onOpenSearch,
              child: Container(
                width: 290,
                height: 36,
                padding: const EdgeInsets.symmetric(horizontal: 13),
                decoration: BoxDecoration(
                  color: p.background,
                  borderRadius: BorderRadius.circular(999),
                  border: Border.all(color: p.border),
                ),
                child: Row(
                  children: [
                    Icon(Icons.search_rounded, size: 16, color: p.mutedForeground),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        s.tr('app.searchHint'),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(fontSize: 12, color: p.mutedForeground),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const Spacer(),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
              decoration: BoxDecoration(
                color: p.muted,
                borderRadius: BorderRadius.circular(999),
                border: Border.all(color: p.border),
              ),
              child: Text(
                '1 USD = ${ErpStrings.formatKhr(app.khrRate)}',
                style: TextStyle(
                  fontSize: 11.5,
                  fontWeight: FontWeight.w600,
                  color: p.foreground,
                  fontFamily: 'monospace',
                ),
              ),
            ),
            const SizedBox(width: 8),
          ],

          if (!isWide)
            IconButton(
              tooltip: s.tr('app.searchHint'),
              onPressed: onOpenSearch,
              icon: const Icon(Icons.search_rounded, size: 20),
            ),

          // EN / ខ្មែរ quick toggle pill
          InkWell(
            borderRadius: BorderRadius.circular(999),
            onTap: () => app.setLocale(app.isKm ? 'en' : 'km'),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
              decoration: BoxDecoration(
                color: p.accentSoft,
                borderRadius: BorderRadius.circular(999),
                border: Border.all(color: p.primary.withValues(alpha: 0.3)),
              ),
              child: Text(
                app.isKm ? 'ខ្មែរ' : 'EN',
                style: TextStyle(
                  fontSize: 11.5,
                  fontWeight: FontWeight.w700,
                  color: p.primary,
                ),
              ),
            ),
          ),
          const SizedBox(width: 4),

          // Shopping Cart Quick Button
          IconButton(
            tooltip: s.tr('catalog.cartTitle'),
            onPressed: onOpenCart,
            icon: app.cartUnitsCount > 0
                ? Badge.count(
                    count: app.cartUnitsCount,
                    child: const Icon(Icons.shopping_cart_outlined, size: 20),
                  )
                : const Icon(Icons.shopping_cart_outlined, size: 20),
          ),

          // Notifications Bell
          IconButton(
            tooltip: s.tr('shell.notifications'),
            onPressed: onOpenNotifications,
            icon: app.unreadNotificationsCount > 0
                ? Badge.count(
                    count: app.unreadNotificationsCount,
                    child: const Icon(Icons.notifications_outlined, size: 20),
                  )
                : const Icon(Icons.notifications_outlined, size: 20),
          ),

          // User Avatar & Display Menu trigger
          InkWell(
            borderRadius: BorderRadius.circular(999),
            onTap: onOpenDisplayMenu,
            child: Container(
              width: 33,
              height: 33,
              alignment: Alignment.center,
              decoration: BoxDecoration(
                color: p.primary,
                shape: BoxShape.circle,
              ),
              child: Text(
                initials,
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: p.primaryForeground,
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _DisplayPreferencesSheet extends StatelessWidget {
  const _DisplayPreferencesSheet();

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final s = app.strings;

    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 14, 20, 22),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        app.profile?.displayName(app.isKm) ?? app.user?.displayName(app.isKm) ?? '',
                        style: const TextStyle(fontSize: 15.5, fontWeight: FontWeight.w700),
                      ),
                      Text(
                        '${app.user?.email ?? ''} · ${app.profile?.customerCode ?? 'CUSTOMER'}',
                        style: TextStyle(fontSize: 12, color: p.mutedForeground),
                      ),
                    ],
                  ),
                ),
                const StatusBadge(status: 'GOLD', showDot: true, customLabel: 'CUSTOMER'),
              ],
            ),
            const SizedBox(height: 14),
            Divider(height: 1, color: p.border),
            const SizedBox(height: 14),
            Text(s.tr('shell.display'), style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700)),
            const SizedBox(height: 10),

            // Light / Dark + Language Row
            Row(
              children: [
                Expanded(
                  child: SegmentedButton<ThemeMode>(
                    segments: [
                      ButtonSegment(
                        value: ThemeMode.light,
                        icon: const Icon(Icons.wb_sunny_outlined, size: 16),
                        label: Text(s.tr('shell.light')),
                      ),
                      ButtonSegment(
                        value: ThemeMode.dark,
                        icon: const Icon(Icons.dark_mode_outlined, size: 16),
                        label: Text(s.tr('shell.dark')),
                      ),
                    ],
                    selected: {app.themeMode},
                    onSelectionChanged: (set) => app.setThemeMode(set.first),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 14),

            // 6 Accent Palettes matching ErpShell.tsx
            Text(
              s.tr('shell.accent'),
              style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: p.mutedForeground),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 10,
              runSpacing: 8,
              children: ErpAccent.values.map((ac) {
                final selected = app.accent == ac;
                return InkWell(
                  borderRadius: BorderRadius.circular(999),
                  onTap: () => app.setAccent(ac),
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                    decoration: BoxDecoration(
                      color: selected ? p.accentSoft : p.card,
                      borderRadius: BorderRadius.circular(999),
                      border: Border.all(color: selected ? p.primary : p.border, width: selected ? 1.5 : 1),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Container(
                          width: 14,
                          height: 14,
                          decoration: BoxDecoration(color: ac.lightPrimary, shape: BoxShape.circle),
                        ),
                        const SizedBox(width: 6),
                        Text(ac.label, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                      ],
                    ),
                  ),
                );
              }).toList(),
            ),
            const SizedBox(height: 14),

            // Text Size Scaling (SM, MD, LG, XL)
            Text(
              s.tr('shell.textSize'),
              style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: p.mutedForeground),
            ),
            const SizedBox(height: 8),
            Row(
              children: ErpTextSize.values.map((sz) {
                final active = app.textSize == sz;
                return Expanded(
                  child: Padding(
                    padding: const EdgeInsets.only(right: 6),
                    child: OutlinedButton(
                      style: OutlinedButton.styleFrom(
                        backgroundColor: active ? p.primary : p.card,
                        foregroundColor: active ? p.primaryForeground : p.foreground,
                      ),
                      onPressed: () => app.setTextSize(sz),
                      child: Text(sz.label),
                    ),
                  ),
                );
              }).toList(),
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: OutlinedButton.icon(
                style: OutlinedButton.styleFrom(
                  foregroundColor: p.danger,
                  side: BorderSide(color: p.danger.withValues(alpha: 0.4)),
                ),
                onPressed: () {
                  Navigator.pop(context);
                  app.signOut();
                },
                icon: const Icon(Icons.logout_rounded, size: 18),
                label: Text(s.tr('app.logout')),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _GlobalSearchSheet extends StatefulWidget {
  const _GlobalSearchSheet();

  @override
  State<_GlobalSearchSheet> createState() => _GlobalSearchSheetState();
}

class _GlobalSearchSheetState extends State<_GlobalSearchSheet> {
  String _q = '';

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final query = _q.trim().toLowerCase();

    final matchingProducts = app.catalog
        .where(
          (item) =>
              query.isEmpty ||
              item.sku.toLowerCase().contains(query) ||
              item.nameEn.toLowerCase().contains(query) ||
              item.nameKm.toLowerCase().contains(query),
        )
        .take(5)
        .toList();

    final matchingOrders = app.orders
        .where((o) => query.isNotEmpty && o.docNo.toLowerCase().contains(query))
        .take(4)
        .toList();

    final matchingInvoices = app.invoices
        .where((i) => query.isNotEmpty && i.docNo.toLowerCase().contains(query))
        .take(4)
        .toList();

    return SafeArea(
      child: Padding(
        padding: EdgeInsets.only(
          left: 18,
          right: 18,
          top: 14,
          bottom: MediaQuery.of(context).viewInsets.bottom + 18,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            TextField(
              autofocus: true,
              onChanged: (v) => setState(() => _q = v),
              decoration: InputDecoration(
                prefixIcon: const Icon(Icons.search_rounded),
                hintText: app.strings.tr('app.searchHint'),
              ),
            ),
            const SizedBox(height: 12),
            ConstrainedBox(
              constraints: const BoxConstraints(maxHeight: 320),
              child: ListView(
                shrinkWrap: true,
                children: [
                  ...matchingOrders.map(
                    (o) => ListTile(
                      dense: true,
                      leading: const Icon(Icons.shopping_bag_outlined),
                      title: Text(o.docNo, style: const TextStyle(fontWeight: FontWeight.w700)),
                      subtitle: Text('${o.orderDate} · ${ErpStrings.formatUsd(o.totalTxn)}'),
                      trailing: StatusBadge(status: o.status),
                      onTap: () {
                        Navigator.pop(context);
                        app.setTab(2);
                      },
                    ),
                  ),
                  ...matchingInvoices.map(
                    (inv) => ListTile(
                      dense: true,
                      leading: const Icon(Icons.receipt_long_outlined),
                      title: Text(inv.docNo, style: const TextStyle(fontWeight: FontWeight.w700)),
                      subtitle: Text('Due ${inv.dueDate} · ${ErpStrings.formatUsd(inv.balanceDueTxn)}'),
                      trailing: StatusBadge(status: inv.status),
                      onTap: () {
                        Navigator.pop(context);
                        app.setTab(3);
                      },
                    ),
                  ),
                  ...matchingProducts.map(
                    (prod) => ListTile(
                      dense: true,
                      leading: const Icon(Icons.inventory_2_outlined),
                      title: Text('${prod.sku} — ${prod.displayName(app.isKm)}'),
                      subtitle: Text(ErpStrings.formatDual(prod.salesPriceUsd, app.khrRate)),
                      trailing: IconButton(
                        icon: const Icon(Icons.add_shopping_cart_rounded),
                        onPressed: () {
                          app.addToCart(prod);
                          Navigator.pop(context);
                          app.setTab(1);
                        },
                      ),
                      onTap: () {
                        Navigator.pop(context);
                        app.setTab(1);
                      },
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
