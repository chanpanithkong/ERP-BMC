import 'package:material_ui/material_ui.dart';

import '../core/l10n/app_strings.dart';
import '../core/models/portal_models.dart';
import '../core/state/app_controller.dart';
import '../core/theme/erp_theme.dart';
import '../widgets/erp_primitives.dart';

/// Product Catalog & Shopping Cart Screen for Customer Self-Service Ordering.
class CatalogScreen extends StatefulWidget {
  const CatalogScreen({super.key, required this.onOpenCart});

  final VoidCallback onOpenCart;

  @override
  State<CatalogScreen> createState() => _CatalogScreenState();
}

class _CatalogScreenState extends State<CatalogScreen> {
  final TextEditingController _searchCtrl = TextEditingController();
  String? _selectedCategoryId;

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  void _applyFilter() {
    AppScope.of(context).loadCatalog(
      search: _searchCtrl.text,
      categoryId: _selectedCategoryId,
    );
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final s = app.strings;

    return Stack(
      children: [
        RefreshIndicator(
          onRefresh: () => app.loadCatalog(
            search: _searchCtrl.text,
            categoryId: _selectedCategoryId,
          ),
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
            children: [
              // Page Header
              Row(
                children: [
                  Container(
                    width: 38,
                    height: 38,
                    decoration: BoxDecoration(
                      color: p.accentSoft,
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Icon(Icons.storefront_rounded, color: p.primary, size: 20),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          s.tr('catalog.title'),
                          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
                        ),
                        Text(
                          s.tr('catalog.desc'),
                          style: TextStyle(fontSize: 12, color: p.mutedForeground),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),

              // Search Input
              TextField(
                controller: _searchCtrl,
                onSubmitted: (_) => _applyFilter(),
                onChanged: (_) => setState(() {}),
                decoration: InputDecoration(
                  prefixIcon: const Icon(Icons.search_rounded, size: 19),
                  hintText: s.tr('app.searchHint'),
                  suffixIcon: _searchCtrl.text.isNotEmpty
                      ? IconButton(
                          icon: const Icon(Icons.clear_rounded, size: 18),
                          onPressed: () {
                            _searchCtrl.clear();
                            _applyFilter();
                          },
                        )
                      : IconButton(
                          icon: const Icon(Icons.tune_rounded, size: 18),
                          onPressed: _applyFilter,
                        ),
                ),
              ),
              const SizedBox(height: 10),

              // Category Filter Chips
              if (app.categories.isNotEmpty) ...[
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: [
                      Padding(
                        padding: const EdgeInsets.only(right: 8),
                        child: ChoiceChip(
                          label: Text(s.tr('catalog.allCategories')),
                          selected: _selectedCategoryId == null,
                          onSelected: (_) {
                            setState(() => _selectedCategoryId = null);
                            _applyFilter();
                          },
                        ),
                      ),
                      ...app.categories.map((cat) {
                        final selected = _selectedCategoryId == cat.id;
                        return Padding(
                          padding: const EdgeInsets.only(right: 8),
                          child: ChoiceChip(
                            label: Text(cat.displayName(app.isKm)),
                            selected: selected,
                            onSelected: (_) {
                              setState(() => _selectedCategoryId = selected ? null : cat.id);
                              _applyFilter();
                            },
                          ),
                        );
                      }),
                    ],
                  ),
                ),
                const SizedBox(height: 12),
              ],

              // Filtered local + server catalog grid
              if (app.loadingCatalog && app.catalog.isEmpty)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 48),
                  child: Center(child: CircularProgressIndicator()),
                )
              else
                Builder(
                  builder: (context) {
                    final q = _searchCtrl.text.trim().toLowerCase();
                    final filtered = app.catalog.where((item) {
                      if (_selectedCategoryId != null && item.categoryId != _selectedCategoryId) {
                        return false;
                      }
                      if (q.isEmpty) return true;
                      return item.sku.toLowerCase().contains(q) ||
                          item.nameEn.toLowerCase().contains(q) ||
                          item.nameKm.toLowerCase().contains(q) ||
                          (item.barcode?.toLowerCase().contains(q) ?? false);
                    }).toList();

                    if (filtered.isEmpty) {
                      return EmptyStateView(
                        icon: Icons.inventory_2_outlined,
                        message: s.tr('app.noRecords'),
                      );
                    }

                    return LayoutBuilder(
                      builder: (context, constraints) {
                        final cols = constraints.maxWidth >= 900
                            ? 3
                            : (constraints.maxWidth >= 560 ? 2 : 1);
                        const spacing = 12.0;
                        final cardWidth = (constraints.maxWidth - spacing * (cols - 1)) / cols;

                        return Wrap(
                          spacing: spacing,
                          runSpacing: spacing,
                          children: filtered.map((prod) {
                            return SizedBox(
                              width: cardWidth,
                              child: _ProductCard(product: prod),
                            );
                          }).toList(),
                        );
                      },
                    );
                  },
                ),
            ],
          ),
        ),

        // Floating Cart Summary Bar matching Web POS / E-Commerce sticky bar
        if (app.cartUnitsCount > 0)
          Positioned(
            left: 16,
            right: 16,
            bottom: 14,
            child: Material(
              elevation: 6,
              borderRadius: BorderRadius.circular(14),
              color: p.primary,
              child: InkWell(
                borderRadius: BorderRadius.circular(14),
                onTap: widget.onOpenCart,
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
                  child: Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                        decoration: BoxDecoration(
                          color: Colors.white.withValues(alpha: 0.18),
                          borderRadius: BorderRadius.circular(999),
                        ),
                        child: Text(
                          '${app.cartUnitsCount} ${s.tr('catalog.inCart')}',
                          style: TextStyle(
                            color: p.primaryForeground,
                            fontWeight: FontWeight.w700,
                            fontSize: 12.5,
                          ),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Text(
                          ErpStrings.formatDual(app.cartGrandTotalUsd, app.khrRate),
                          style: TextStyle(
                            color: p.primaryForeground,
                            fontWeight: FontWeight.w700,
                            fontSize: 13.5,
                          ),
                        ),
                      ),
                      Text(
                        app.isKm ? 'ពិនិត្យកន្ត្រក →' : 'Checkout →',
                        style: TextStyle(
                          color: p.primaryForeground,
                          fontWeight: FontWeight.w700,
                          fontSize: 13,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
      ],
    );
  }
}

class _ProductCard extends StatelessWidget {
  const _ProductCard({required this.product});

  final CatalogProduct product;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final inCartQty = app.qtyInCart(product.id);

    return ErpCard(
      padding: const EdgeInsets.all(14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            spacing: 8,
            runSpacing: 6,
            alignment: WrapAlignment.spaceBetween,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                decoration: BoxDecoration(
                  color: p.muted,
                  borderRadius: BorderRadius.circular(6),
                ),
                child: Text(
                  '${product.sku} · ${product.uomCode}',
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    color: p.mutedForeground,
                    fontFamily: 'monospace',
                  ),
                ),
              ),
              StatusBadge(status: product.stockStatus),
            ],
          ),
          const SizedBox(height: 10),
          Text(
            product.displayName(app.isKm),
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
          ),
          if (product.nameKm.isNotEmpty && !app.isKm) ...[
            const SizedBox(height: 2),
            Text(
              product.nameKm,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(fontSize: 12, color: p.mutedForeground),
            ),
          ],
          const SizedBox(height: 6),
          Text(
            '${product.categoryDisplay(app.isKm)} · VAT ${product.taxRatePct.toStringAsFixed(0)}%',
            style: TextStyle(fontSize: 11.5, color: p.mutedForeground),
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            alignment: WrapAlignment.spaceBetween,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              DualCurrencyPrice(usd: product.salesPriceUsd, khrRate: app.khrRate, primarySize: 16.5),
              if (inCartQty == 0)
                FilledButton.icon(
                  onPressed: () => app.addToCart(product),
                  icon: const Icon(Icons.add_shopping_cart_rounded, size: 16),
                  label: Text(app.strings.tr('catalog.addToCart')),
                )
              else
                Container(
                  decoration: BoxDecoration(
                    color: p.accentSoft,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: p.primary.withValues(alpha: 0.35)),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      IconButton(
                        visualDensity: VisualDensity.compact,
                        onPressed: () => app.addToCart(product, delta: -1),
                        icon: Icon(Icons.remove_rounded, size: 17, color: p.primary),
                      ),
                      Text(
                        '$inCartQty',
                        style: TextStyle(fontWeight: FontWeight.w800, color: p.primary),
                      ),
                      IconButton(
                        visualDensity: VisualDensity.compact,
                        onPressed: () => app.addToCart(product, delta: 1),
                        icon: Icon(Icons.add_rounded, size: 17, color: p.primary),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ],
      ),
    );
  }
}

/// Shopping Cart & Order / Quotation Checkout Bottom Sheet.
class CartCheckoutSheet extends StatefulWidget {
  const CartCheckoutSheet({super.key});

  @override
  State<CartCheckoutSheet> createState() => _CartCheckoutSheetState();
}

class _CartCheckoutSheetState extends State<CartCheckoutSheet> {
  String _currency = 'USD';
  String? _warehouseId;
  bool _submitting = false;
  String? _error;

  Future<void> _submit({required bool asQuotation}) async {
    final app = AppScope.of(context);
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      if (asQuotation) {
        final qtNo = await app.requestQuotationFromCart(currency: _currency);
        if (!mounted) return;
        Navigator.pop(context);
        app.setTab(2);
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('${app.strings.tr('catalog.quoteRequested')} ($qtNo)')),
        );
      } else {
        final order = await app.placeOrderFromCart(
          warehouseId: _warehouseId ?? app.summary?.warehouses.firstOrNull?.id,
          currency: _currency,
        );
        if (!mounted) return;
        Navigator.pop(context);
        app.setTab(2);
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('${app.strings.tr('catalog.orderPlaced')} (${order.docNo})')),
        );
      }
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final s = app.strings;
    final warehouses = app.summary?.warehouses ?? const [];

    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 14, 20, 22),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(Icons.shopping_cart_checkout_rounded, color: p.primary),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    s.tr('catalog.cartTitle'),
                    style: const TextStyle(fontSize: 16.5, fontWeight: FontWeight.w700),
                  ),
                ),
                if (app.cart.isNotEmpty)
                  TextButton(
                    onPressed: app.clearCart,
                    child: Text(app.isKm ? 'សម្អាត' : 'Clear'),
                  ),
                IconButton(
                  onPressed: () => Navigator.pop(context),
                  icon: const Icon(Icons.close_rounded),
                ),
              ],
            ),
            const SizedBox(height: 8),
            if (_error != null) ...[
              ErpAlert(message: _error!),
              const SizedBox(height: 10),
            ],
            if (app.cart.isEmpty)
              EmptyStateView(
                icon: Icons.remove_shopping_cart_outlined,
                message: s.tr('catalog.emptyCart'),
              )
            else ...[
              ConstrainedBox(
                constraints: const BoxConstraints(maxHeight: 230),
                child: ListView.separated(
                  shrinkWrap: true,
                  itemCount: app.cart.length,
                  separatorBuilder: (_, _) => Divider(height: 12, color: p.border),
                  itemBuilder: (_, idx) {
                    final item = app.cart[idx];
                    return Row(
                      children: [
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                item.product.displayName(app.isKm),
                                style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13.5),
                              ),
                              Text(
                                '${item.product.sku} · ${ErpStrings.formatUsd(item.product.salesPriceUsd)} × ${item.qty}',
                                style: TextStyle(fontSize: 11.5, color: p.mutedForeground),
                              ),
                            ],
                          ),
                        ),
                        IconButton(
                          visualDensity: VisualDensity.compact,
                          onPressed: () => app.addToCart(item.product, delta: -1),
                          icon: const Icon(Icons.remove_circle_outline_rounded, size: 19),
                        ),
                        Text('${item.qty}', style: const TextStyle(fontWeight: FontWeight.w700)),
                        IconButton(
                          visualDensity: VisualDensity.compact,
                          onPressed: () => app.addToCart(item.product, delta: 1),
                          icon: const Icon(Icons.add_circle_outline_rounded, size: 19),
                        ),
                        const SizedBox(width: 6),
                        Text(
                          ErpStrings.formatUsd(item.subtotalUsd),
                          style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13),
                        ),
                      ],
                    );
                  },
                ),
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  if (warehouses.isNotEmpty)
                    Expanded(
                      flex: 3,
                      child: DropdownButtonFormField<String>(
                        initialValue: _warehouseId ?? warehouses.first.id,
                        decoration: InputDecoration(labelText: s.tr('catalog.fulfillmentWh')),
                        items: warehouses
                            .map(
                              (w) => DropdownMenuItem(
                                value: w.id,
                                child: Text(w.displayName(app.isKm), overflow: TextOverflow.ellipsis),
                              ),
                            )
                            .toList(),
                        onChanged: (v) => setState(() => _warehouseId = v),
                      ),
                    ),
                  if (warehouses.isNotEmpty) const SizedBox(width: 10),
                  Expanded(
                    flex: 2,
                    child: DropdownButtonFormField<String>(
                      initialValue: _currency,
                      decoration: InputDecoration(labelText: s.tr('catalog.currency')),
                      items: const [
                        DropdownMenuItem(value: 'USD', child: Text('USD (\$)')),
                        DropdownMenuItem(value: 'KHR', child: Text('KHR (៛)')),
                      ],
                      onChanged: (v) {
                        if (v != null) setState(() => _currency = v);
                      },
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: p.muted.withValues(alpha: 0.55),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: p.border),
                ),
                child: Column(
                  children: [
                    _SummaryRow(label: s.tr('catalog.subtotal'), value: ErpStrings.formatUsd(app.cartSubtotalUsd)),
                    const SizedBox(height: 4),
                    _SummaryRow(label: s.tr('catalog.vat10'), value: ErpStrings.formatUsd(app.cartVatUsd)),
                    Divider(height: 14, color: p.border),
                    _SummaryRow(
                      label: s.tr('catalog.grandTotal'),
                      value: ErpStrings.formatDual(app.cartGrandTotalUsd, app.khrRate),
                      bold: true,
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: _submitting ? null : () => _submit(asQuotation: true),
                      icon: const Icon(Icons.request_quote_outlined, size: 17),
                      label: Text(s.tr('catalog.requestQuote')),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: FilledButton.icon(
                      onPressed: _submitting ? null : () => _submit(asQuotation: false),
                      icon: const Icon(Icons.check_circle_outline_rounded, size: 17),
                      label: Text(s.tr('catalog.placeOrder')),
                    ),
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _SummaryRow extends StatelessWidget {
  const _SummaryRow({required this.label, required this.value, this.bold = false});
  final String label;
  final String value;
  final bool bold;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(
          label,
          style: TextStyle(
            fontSize: bold ? 13.5 : 12.5,
            fontWeight: bold ? FontWeight.w700 : FontWeight.w500,
          ),
        ),
        Text(
          value,
          style: TextStyle(
            fontSize: bold ? 14 : 12.5,
            fontWeight: bold ? FontWeight.w800 : FontWeight.w600,
          ),
        ),
      ],
    );
  }
}
