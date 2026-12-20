import 'dart:convert';

import 'package:material_ui/material_ui.dart';

import '../core/l10n/app_strings.dart';
import '../core/models/portal_models.dart';
import '../core/state/app_controller.dart';
import '../core/theme/erp_theme.dart';
import '../widgets/document_chatter_sheet.dart';
import '../widgets/erp_primitives.dart';
import '../widgets/khqr_payment_sheet.dart';

/// Customer Tax Invoices, Bakong KHQR Settlement & Statement Screen
/// matching `frontend/src/app/[locale]/receivables/page.tsx` & `sales/invoices`.
class InvoicesScreen extends StatefulWidget {
  const InvoicesScreen({super.key});

  @override
  State<InvoicesScreen> createState() => _InvoicesScreenState();
}

class _InvoicesScreenState extends State<InvoicesScreen> {
  int _tab = 0; // 0: Tax Invoices, 1: Account Statement
  String _filter = 'ALL';

  void _openKhqr(PortalInvoice inv) {
    showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (_) => KhqrPaymentSheet(invoice: inv),
    );
  }

  void _openChatter(PortalInvoice inv) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => DocumentChatterSheet(
        entityType: 'sales_invoices',
        entityId: inv.id,
        docNo: inv.docNo,
      ),
    );
  }

  Future<void> _previewTaxInvoiceDocument(PortalInvoice inv) async {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    try {
      final doc = await app.api.downloadAuthenticatedDocument('/documents/tax-invoice/${inv.id}/pdf');
      if (!mounted) return;
      final isPdf = doc.contentType.contains('pdf');
      final previewText = isPdf
          ? 'Official GDT Bilingual PDF (${(doc.bytes.length / 1024).toStringAsFixed(1)} KB) verified from /api/v1/documents/tax-invoice/${inv.id}/pdf'
          : utf8.decode(doc.bytes, allowMalformed: true).replaceAll(RegExp(r'<[^>]*>'), ' ').replaceAll(RegExp(r'\s+'), ' ').trim();

      showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: Row(
            children: [
              Icon(Icons.picture_as_pdf_outlined, color: p.primary),
              const SizedBox(width: 8),
              Expanded(child: Text('វិក្កយបត្រអាករ / TAX INVOICE · ${inv.docNo}', style: const TextStyle(fontSize: 15))),
            ],
          ),
          content: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 460),
            child: SingleChildScrollView(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    'ICT BMC Enterprise Trading Co., Ltd.\nក្រុមហ៊ុន អាយស៊ីធី ប៊ីអឹមស៊ី អ៊ិនធើប្រាយ ខូអិលធីឌី',
                    style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13, color: p.foreground),
                  ),
                  const SizedBox(height: 8),
                  Divider(color: p.border),
                  Text('Date: ${inv.invoiceDate}   ·   Due: ${inv.dueDate}', style: const TextStyle(fontSize: 12.5)),
                  const SizedBox(height: 8),
                  ...inv.lines.map(
                    (ln) => Padding(
                      padding: const EdgeInsets.only(bottom: 4),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Expanded(child: Text('${ln.sku} ${ln.displayName(app.isKm)} × ${ln.qtyOrdered.toStringAsFixed(0)}')),
                          Text('${inv.currency} ${ln.lineTotalTxn.toStringAsFixed(2)}'),
                        ],
                      ),
                    ),
                  ),
                  Divider(color: p.border),
                  Text('Subtotal: ${inv.currency} ${inv.subtotalTxn.toStringAsFixed(2)}'),
                  Text('Cambodia VAT (10%): ${inv.currency} ${inv.taxAmountTxn.toStringAsFixed(2)}'),
                  const SizedBox(height: 4),
                  Text(
                    'Total: ${inv.currency} ${inv.totalAmountTxn.toStringAsFixed(2)} (${ErpStrings.formatKhr(inv.totalAmountTxn * app.khrRate)})',
                    style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 14),
                  ),
                  const SizedBox(height: 10),
                  Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: p.muted,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      previewText,
                      maxLines: 6,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(fontSize: 11, color: p.mutedForeground),
                    ),
                  ),
                ],
              ),
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: Text(app.strings.tr('app.close')),
            ),
          ],
        ),
      );
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.toString())));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final s = app.strings;

    return RefreshIndicator(
      onRefresh: app.loadInvoicesAndStatement,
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
                child: Icon(Icons.receipt_long_rounded, color: p.primary, size: 20),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  s.tr('invoices.title'),
                  style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
                ),
              ),
            ],
          ),
          const SizedBox(height: 14),

          SegmentedButton<int>(
            segments: [
              ButtonSegment(
                value: 0,
                icon: const Icon(Icons.receipt_outlined, size: 16),
                label: Text('${s.tr('invoices.tabInvoices')} (${app.invoices.length})'),
              ),
              ButtonSegment(
                value: 1,
                icon: const Icon(Icons.account_balance_outlined, size: 16),
                label: Text(s.tr('invoices.tabStatement')),
              ),
            ],
            selected: {_tab},
            onSelectionChanged: (set) => setState(() => _tab = set.first),
          ),
          const SizedBox(height: 14),

          if (_tab == 0) ...[
            Wrap(
              spacing: 8,
              children: ['ALL', 'UNPAID', 'PAID'].map((f) {
                return ChoiceChip(
                  label: Text(
                    f == 'ALL'
                        ? (app.isKm ? 'ទាំងអស់' : 'All')
                        : (f == 'UNPAID' ? (app.isKm ? 'មិនទាន់បង់' : 'Open / Unpaid') : s.statusLabel('PAID')),
                  ),
                  selected: _filter == f,
                  onSelected: (_) => setState(() => _filter = f),
                );
              }).toList(),
            ),
            const SizedBox(height: 12),
            Builder(
              builder: (_) {
                final list = app.invoices.where((inv) {
                  if (_filter == 'UNPAID') return inv.canPay;
                  if (_filter == 'PAID') return inv.status == 'PAID';
                  return true;
                }).toList();

                if (list.isEmpty) {
                  return EmptyStateView(
                    icon: Icons.receipt_long_outlined,
                    message: s.tr('app.noRecords'),
                  );
                }

                return Column(
                  children: list.map((inv) {
                    return Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: ErpCard(
                        padding: const EdgeInsets.all(14),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Row(
                                  children: [
                                    Text(
                                      inv.docNo,
                                      style: const TextStyle(
                                        fontSize: 15,
                                        fontWeight: FontWeight.w700,
                                        fontFamily: 'monospace',
                                      ),
                                    ),
                                    const SizedBox(width: 8),
                                    StatusBadge(
                                      status: inv.invoiceType,
                                      showDot: false,
                                      customLabel: inv.invoiceType == 'CREDIT_NOTE' ? 'CREDIT NOTE' : 'TAX INV',
                                    ),
                                  ],
                                ),
                                StatusBadge(status: inv.isOverdue ? 'OVERDUE' : inv.status),
                              ],
                            ),
                            const SizedBox(height: 6),
                            Text(
                              'Issued: ${inv.invoiceDate} · ${s.tr('invoices.dueDate')}: ${inv.dueDate}',
                              style: TextStyle(fontSize: 12, color: p.mutedForeground),
                            ),
                            const SizedBox(height: 10),
                            Row(
                              children: [
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        '${s.tr('invoices.paidAmount')}: ${ErpStrings.formatUsd(inv.paidAmountTxn)} / ${ErpStrings.formatUsd(inv.totalAmountTxn)}',
                                        style: TextStyle(fontSize: 12, color: p.mutedForeground),
                                      ),
                                      const SizedBox(height: 2),
                                      Text(
                                        '${s.tr('invoices.balanceDue')}: ${ErpStrings.formatUsd(inv.balanceDueTxn)} (≈ ${ErpStrings.formatKhr(inv.balanceDueKhr)})',
                                        style: TextStyle(
                                          fontSize: 14,
                                          fontWeight: FontWeight.w800,
                                          color: inv.canPay ? p.warning : p.success,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 10),
                            Wrap(
                              spacing: 8,
                              runSpacing: 8,
                              children: [
                                if (inv.canPay)
                                  FilledButton.icon(
                                    onPressed: () => _openKhqr(inv),
                                    icon: const Icon(Icons.qr_code_2_rounded, size: 17),
                                    label: Text(s.tr('invoices.payKhqr')),
                                  ),
                                OutlinedButton.icon(
                                  onPressed: () => _previewTaxInvoiceDocument(inv),
                                  icon: const Icon(Icons.description_outlined, size: 16),
                                  label: Text(s.tr('invoices.viewPdf')),
                                ),
                                OutlinedButton.icon(
                                  onPressed: () => _openChatter(inv),
                                  icon: const Icon(Icons.forum_outlined, size: 16),
                                  label: Text(s.tr('orders.chatter')),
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
          ] else ...[
            // Customer Account Statement Ledger
            Builder(
              builder: (_) {
                final st = app.statement;
                if (st == null) {
                  return const Padding(
                    padding: EdgeInsets.all(32),
                    child: Center(child: CircularProgressIndicator()),
                  );
                }
                final limit = st.customer.creditLimitBase;
                final ratio = limit > 0 ? (st.openArBalanceUsd / limit).clamp(0.0, 1.0) : 0.0;

                return Column(
                  children: [
                    ErpCard(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Text(
                                '${st.customer.customerCode} — ${st.customer.displayName(app.isKm)}',
                                style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14.5),
                              ),
                              StatusBadge(status: st.customer.creditStatus),
                            ],
                          ),
                          const SizedBox(height: 10),
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Text(
                                'Open AR: ${ErpStrings.formatUsd(st.openArBalanceUsd)} (${ErpStrings.formatKhr(st.openArBalanceKhr)})',
                                style: const TextStyle(fontWeight: FontWeight.w700),
                              ),
                              Text(
                                'Limit: ${ErpStrings.formatUsd(limit)}',
                                style: TextStyle(fontSize: 12, color: p.mutedForeground),
                              ),
                            ],
                          ),
                          const SizedBox(height: 8),
                          ClipRRect(
                            borderRadius: BorderRadius.circular(999),
                            child: LinearProgressIndicator(
                              value: ratio,
                              minHeight: 8,
                              backgroundColor: p.muted,
                              color: ratio > 0.85 ? p.danger : p.primary,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 12),
                    if (st.entries.isEmpty)
                      EmptyStateView(
                        icon: Icons.menu_book_outlined,
                        message: s.tr('app.noRecords'),
                      )
                    else
                      ...st.entries.map((entry) {
                        final isCredit = entry.creditUsd > 0;
                        return Padding(
                          padding: const EdgeInsets.only(bottom: 8),
                          child: ErpCard(
                            padding: const EdgeInsets.all(12),
                            child: Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Row(
                                        children: [
                                          Text(
                                            entry.docNo,
                                            style: const TextStyle(
                                              fontWeight: FontWeight.w700,
                                              fontFamily: 'monospace',
                                            ),
                                          ),
                                          const SizedBox(width: 8),
                                          StatusBadge(status: entry.entryType, showDot: false),
                                        ],
                                      ),
                                      const SizedBox(height: 2),
                                      Text(
                                        entry.date,
                                        style: TextStyle(fontSize: 11.5, color: p.mutedForeground),
                                      ),
                                    ],
                                  ),
                                ),
                                Column(
                                  crossAxisAlignment: CrossAxisAlignment.end,
                                  children: [
                                    Text(
                                      isCredit
                                          ? '-${ErpStrings.formatUsd(entry.creditUsd)}'
                                          : '+${ErpStrings.formatUsd(entry.debitUsd)}',
                                      style: TextStyle(
                                        fontWeight: FontWeight.w700,
                                        color: isCredit ? p.success : p.foreground,
                                      ),
                                    ),
                                    Text(
                                      '${s.tr('invoices.runningBal')}: ${ErpStrings.formatUsd(entry.runningBalanceUsd)}',
                                      style: TextStyle(fontSize: 11, color: p.mutedForeground),
                                    ),
                                  ],
                                ),
                              ],
                            ),
                          ),
                        );
                      }),
                  ],
                );
              },
            ),
          ],
        ],
      ),
    );
  }
}
