import 'package:material_ui/material_ui.dart';

import '../core/l10n/app_strings.dart';
import '../core/models/portal_models.dart';
import '../core/state/app_controller.dart';
import '../core/theme/erp_theme.dart';
import '../widgets/document_chatter_sheet.dart';
import '../widgets/erp_primitives.dart';

/// Customer Sales Orders, Quotations & Returns Workspace matching `frontend/src/app/[locale]/sales/page.tsx`.
class OrdersScreen extends StatefulWidget {
  const OrdersScreen({super.key});

  @override
  State<OrdersScreen> createState() => _OrdersScreenState();
}

class _OrdersScreenState extends State<OrdersScreen> {
  int _subTab = 0; // 0: Orders, 1: Quotations, 2: Returns
  String _statusFilter = 'ALL';

  void _openOrderDetail(PortalOrder order) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => _OrderDetailSheet(order: order),
    );
  }

  void _openChatter(String entityType, String id, String docNo) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => DocumentChatterSheet(entityType: entityType, entityId: id, docNo: docNo),
    );
  }

  void _openCreateReturnModal() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const _CreateReturnSheet(),
    );
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final s = app.strings;

    return RefreshIndicator(
      onRefresh: app.loadOrdersAndQuotes,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Row(
            children: [
              Container(
                width: 38,
                height: 38,
                decoration: BoxDecoration(
                  color: p.accentSoft,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Icon(Icons.shopping_bag_rounded, color: p.primary, size: 20),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  s.tr('orders.title'),
                  style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
                ),
              ),
              OutlinedButton.icon(
                onPressed: _openCreateReturnModal,
                icon: const Icon(Icons.assignment_return_outlined, size: 16),
                label: Text(s.tr('orders.requestReturn')),
              ),
            ],
          ),
          const SizedBox(height: 14),

          SegmentedButton<int>(
            segments: [
              ButtonSegment(
                value: 0,
                label: Text('${s.tr('orders.tabOrders')} (${app.orders.length})'),
              ),
              ButtonSegment(
                value: 1,
                label: Text('${s.tr('orders.tabQuotes')} (${app.quotations.length})'),
              ),
              ButtonSegment(
                value: 2,
                label: Text('${s.tr('orders.tabReturns')} (${app.returns.length})'),
              ),
            ],
            selected: {_subTab},
            onSelectionChanged: (set) => setState(() => _subTab = set.first),
          ),
          const SizedBox(height: 14),

          if (_subTab == 0) ...[
            SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(
                children: ['ALL', 'DRAFT', 'CONFIRMED', 'PARTIALLY_DELIVERED', 'DELIVERED', 'CREDIT_HOLD', 'CANCELLED']
                    .map((st) {
                  return Padding(
                    padding: const EdgeInsets.only(right: 8),
                    child: ChoiceChip(
                      label: Text(st == 'ALL' ? (app.isKm ? 'ទាំងអស់' : 'All') : s.statusLabel(st)),
                      selected: _statusFilter == st,
                      onSelected: (_) => setState(() => _statusFilter = st),
                    ),
                  );
                }).toList(),
              ),
            ),
            const SizedBox(height: 12),
            Builder(
              builder: (_) {
                final list = _statusFilter == 'ALL'
                    ? app.orders
                    : app.orders.where((o) => o.status == _statusFilter).toList();
                if (list.isEmpty) {
                  return EmptyStateView(
                    icon: Icons.shopping_bag_outlined,
                    message: s.tr('app.noRecords'),
                    action: FilledButton.icon(
                      onPressed: () => app.setTab(1),
                      icon: const Icon(Icons.storefront_rounded, size: 16),
                      label: Text(s.tr('dashboard.quickShop')),
                    ),
                  );
                }
                return Column(
                  children: list.map((order) {
                    return Padding(
                      padding: const EdgeInsets.only(bottom: 10),
                      child: ErpCard(
                        onTap: () => _openOrderDetail(order),
                        padding: const EdgeInsets.all(14),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Text(
                                  order.docNo,
                                  style: const TextStyle(
                                    fontSize: 15,
                                    fontWeight: FontWeight.w700,
                                    fontFamily: 'monospace',
                                  ),
                                ),
                                StatusBadge(status: order.status),
                              ],
                            ),
                            const SizedBox(height: 6),
                            Text(
                              '${order.orderDate} · ${app.isKm && order.warehouseNameKm.isNotEmpty ? order.warehouseNameKm : order.warehouseNameEn} · ${order.lines.length} items',
                              style: TextStyle(fontSize: 12, color: p.mutedForeground),
                            ),
                            const SizedBox(height: 10),
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Text(
                                  '${order.currency} ${order.totalTxn.toStringAsFixed(2)}',
                                  style: const TextStyle(fontSize: 15.5, fontWeight: FontWeight.w800),
                                ),
                                Wrap(
                                  spacing: 8,
                                  children: [
                                    OutlinedButton.icon(
                                      onPressed: () => _openChatter('sales_orders', order.id, order.docNo),
                                      icon: const Icon(Icons.forum_outlined, size: 15),
                                      label: Text(s.tr('orders.chatter')),
                                    ),
                                    if (order.canCancel)
                                      OutlinedButton(
                                        style: OutlinedButton.styleFrom(foregroundColor: p.danger),
                                        onPressed: () async {
                                          try {
                                            await app.cancelOrder(order.id);
                                          } catch (e) {
                                            if (context.mounted) {
                                              ScaffoldMessenger.of(context).showSnackBar(
                                                SnackBar(content: Text(e.toString())),
                                              );
                                            }
                                          }
                                        },
                                        child: Text(s.tr('orders.cancelOrder')),
                                      ),
                                  ],
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                    );
                  }).toList(),
                );
              },
            ),
          ] else if (_subTab == 1) ...[
            if (app.quotations.isEmpty)
              EmptyStateView(
                icon: Icons.request_quote_outlined,
                message: s.tr('app.noRecords'),
              )
            else
              ...app.quotations.map((qt) {
                return Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: ErpCard(
                    padding: const EdgeInsets.all(14),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Text(
                              qt.docNo,
                              style: const TextStyle(
                                fontSize: 15,
                                fontWeight: FontWeight.w700,
                                fontFamily: 'monospace',
                              ),
                            ),
                            StatusBadge(status: qt.status),
                          ],
                        ),
                        const SizedBox(height: 5),
                        Text(
                          'Issued: ${qt.quoteDate} · Valid until: ${qt.validUntil}',
                          style: TextStyle(fontSize: 12, color: p.mutedForeground),
                        ),
                        if (qt.lines.isNotEmpty) ...[
                          const SizedBox(height: 8),
                          ...qt.lines.map(
                            (ln) => Text(
                              '• ${ln.sku} ${ln.displayName(app.isKm)} × ${ln.qtyOrdered.toStringAsFixed(0)}',
                              style: const TextStyle(fontSize: 12.5),
                            ),
                          ),
                        ],
                        const SizedBox(height: 10),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Text(
                              '${qt.currency} ${qt.totalTxn.toStringAsFixed(2)}',
                              style: const TextStyle(fontSize: 15.5, fontWeight: FontWeight.w800),
                            ),
                            if (qt.canAccept)
                              FilledButton.icon(
                                onPressed: () async {
                                  try {
                                    final soNo = await app.acceptQuotation(qt.id);
                                    if (context.mounted) {
                                      setState(() => _subTab = 0);
                                      ScaffoldMessenger.of(context).showSnackBar(
                                        SnackBar(content: Text('Converted to Sales Order $soNo')),
                                      );
                                    }
                                  } catch (e) {
                                    if (context.mounted) {
                                      ScaffoldMessenger.of(context).showSnackBar(
                                        SnackBar(content: Text(e.toString())),
                                      );
                                    }
                                  }
                                },
                                icon: const Icon(Icons.check_rounded, size: 16),
                                label: Text(s.tr('orders.acceptQuote')),
                              ),
                          ],
                        ),
                      ],
                    ),
                  ),
                );
              }),
          ] else ...[
            if (app.returns.isEmpty)
              EmptyStateView(
                icon: Icons.assignment_return_outlined,
                message: s.tr('app.noRecords'),
              )
            else
              ...app.returns.map((ret) {
                return Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: ErpCard(
                    padding: const EdgeInsets.all(14),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                ret.docNo,
                                style: const TextStyle(fontWeight: FontWeight.w700, fontFamily: 'monospace'),
                              ),
                              const SizedBox(height: 3),
                              Text(
                                '${ret.returnDate} · ${ret.reason}',
                                style: TextStyle(fontSize: 12, color: p.mutedForeground),
                              ),
                            ],
                          ),
                        ),
                        Column(
                          crossAxisAlignment: CrossAxisAlignment.end,
                          children: [
                            Text(
                              ErpStrings.formatUsd(ret.totalRefundTxn),
                              style: const TextStyle(fontWeight: FontWeight.w700),
                            ),
                            const SizedBox(height: 4),
                            StatusBadge(status: ret.status),
                          ],
                        ),
                      ],
                    ),
                  ),
                );
              }),
          ],
        ],
      ),
    );
  }
}

class _OrderDetailSheet extends StatelessWidget {
  const _OrderDetailSheet({required this.order});

  final PortalOrder order;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final s = app.strings;

    return SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(20, 14, 20, 24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    order.docNo,
                    style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800, fontFamily: 'monospace'),
                  ),
                ),
                StatusBadge(status: order.status),
                IconButton(
                  onPressed: () => Navigator.pop(context),
                  icon: const Icon(Icons.close_rounded),
                ),
              ],
            ),
            Text(
              'Date: ${order.orderDate} · ${app.isKm && order.warehouseNameKm.isNotEmpty ? order.warehouseNameKm : order.warehouseNameEn}',
              style: TextStyle(fontSize: 12.5, color: p.mutedForeground),
            ),
            if (order.cancelReason != null && order.cancelReason!.isNotEmpty) ...[
              const SizedBox(height: 8),
              ErpAlert(message: 'Cancel Reason: ${order.cancelReason}', tone: 'warning'),
            ],
            const SizedBox(height: 14),
            Text(s.tr('orders.lineItems'), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5)),
            const SizedBox(height: 8),
            ...order.lines.map(
              (ln) => Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: ErpCard(
                  padding: const EdgeInsets.all(11),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              '${ln.sku} — ${ln.displayName(app.isKm)}',
                              style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                            ),
                            Text(
                              'Ordered: ${ln.qtyOrdered.toStringAsFixed(0)} · Delivered: ${ln.qtyDelivered.toStringAsFixed(0)}',
                              style: TextStyle(fontSize: 11.5, color: p.mutedForeground),
                            ),
                          ],
                        ),
                      ),
                      Text(
                        '${order.currency} ${ln.lineTotalTxn.toStringAsFixed(2)}',
                        style: const TextStyle(fontWeight: FontWeight.w700),
                      ),
                    ],
                  ),
                ),
              ),
            ),
            if (order.deliveries.isNotEmpty) ...[
              const SizedBox(height: 10),
              Text(s.tr('orders.deliveries'), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5)),
              const SizedBox(height: 6),
              ...order.deliveries.map(
                (d) => ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(Icons.local_shipping_outlined, color: p.primary),
                  title: Text(d.docNo, style: const TextStyle(fontFamily: 'monospace', fontWeight: FontWeight.w700)),
                  subtitle: Text(d.deliveryDate),
                  trailing: StatusBadge(status: d.status),
                ),
              ),
            ],
            Divider(height: 20, color: p.border),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(s.tr('catalog.grandTotal'), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
                Text(
                  '${order.currency} ${order.totalTxn.toStringAsFixed(2)}',
                  style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _CreateReturnSheet extends StatefulWidget {
  const _CreateReturnSheet();

  @override
  State<_CreateReturnSheet> createState() => _CreateReturnSheetState();
}

class _CreateReturnSheetState extends State<_CreateReturnSheet> {
  String? _productId;
  String? _invoiceId;
  final _qtyCtrl = TextEditingController(text: '1');
  final _reasonCtrl = TextEditingController(text: 'Damaged / Defective item');
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _qtyCtrl.dispose();
    _reasonCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final app = AppScope.of(context);
    final pid = _productId ?? app.catalog.firstOrNull?.id;
    if (pid == null) return;
    final qty = double.tryParse(_qtyCtrl.text) ?? 1;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await app.submitReturnRequest(
        invoiceId: _invoiceId,
        productId: pid,
        qty: qty,
        reason: _reasonCtrl.text.trim(),
      );
      if (mounted) Navigator.pop(context);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    return SafeArea(
      child: Padding(
        padding: EdgeInsets.only(
          left: 20,
          right: 20,
          top: 14,
          bottom: MediaQuery.of(context).viewInsets.bottom + 20,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              app.strings.tr('orders.requestReturn'),
              style: const TextStyle(fontSize: 16.5, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 12),
            if (_error != null) ...[
              ErpAlert(message: _error!),
              const SizedBox(height: 10),
            ],
            if (app.catalog.isNotEmpty)
              DropdownButtonFormField<String>(
                initialValue: _productId ?? app.catalog.first.id,
                decoration: const InputDecoration(labelText: 'Product / SKU'),
                items: app.catalog
                    .map((p) => DropdownMenuItem(value: p.id, child: Text('${p.sku} — ${p.displayName(app.isKm)}')))
                    .toList(),
                onChanged: (v) => setState(() => _productId = v),
              ),
            const SizedBox(height: 10),
            if (app.invoices.isNotEmpty)
              DropdownButtonFormField<String?>(
                initialValue: _invoiceId,
                decoration: const InputDecoration(labelText: 'Reference Tax Invoice (optional)'),
                items: [
                  const DropdownMenuItem<String?>(value: null, child: Text('None')),
                  ...app.invoices.map((i) => DropdownMenuItem<String?>(value: i.id, child: Text(i.docNo))),
                ],
                onChanged: (v) => setState(() => _invoiceId = v),
              ),
            const SizedBox(height: 10),
            TextField(
              controller: _qtyCtrl,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(labelText: 'Quantity to Return'),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: _reasonCtrl,
              decoration: const InputDecoration(labelText: 'Return Reason'),
            ),
            const SizedBox(height: 14),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: _saving ? null : _submit,
                child: Text(app.strings.tr('app.submit')),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
