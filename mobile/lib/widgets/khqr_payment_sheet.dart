import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:qr/qr.dart';

import '../core/l10n/app_strings.dart';
import '../core/models/portal_models.dart';
import '../core/state/app_controller.dart';
import '../core/theme/erp_theme.dart';
import 'erp_primitives.dart';

/// Pure-Dart vector QR code renderer powered by `package:qr`.
class KhqrMatrixView extends StatelessWidget {
  const KhqrMatrixView({
    super.key,
    required this.data,
    this.size = 196,
  });

  final String data;
  final double size;

  @override
  Widget build(BuildContext context) {
    final qrCode = QrCode.fromData(
      data: data.isEmpty ? 'KHQR' : data,
      errorCorrectLevel: QrErrorCorrectLevel.M,
    );
    final qrImage = QrImage(qrCode);
    return Container(
      width: size,
      height: size,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: const Color(0xFFE2E8F0)),
      ),
      child: CustomPaint(
        size: Size(size - 24, size - 24),
        painter: _QrMatrixPainter(qrImage),
      ),
    );
  }
}

class _QrMatrixPainter extends CustomPainter {
  _QrMatrixPainter(this.qrImage);

  final QrImage qrImage;

  @override
  void paint(Canvas canvas, Size size) {
    final count = qrImage.moduleCount;
    if (count <= 0) return;
    final cell = size.width / count;
    final paint = Paint()
      ..color = const Color(0xFF0F172A)
      ..style = PaintingStyle.fill;

    for (var row = 0; row < count; row++) {
      for (var col = 0; col < count; col++) {
        if (qrImage.isDark(row, col)) {
          canvas.drawRect(
            Rect.fromLTWH(col * cell, row * cell, cell + 0.35, cell + 0.35),
            paint,
          );
        }
      }
    }
  }

  @override
  bool shouldRepaint(covariant _QrMatrixPainter oldDelegate) =>
      oldDelegate.qrImage != qrImage;
}

/// Interactive Cambodia Bakong KHQR Settlement Sheet for open Tax Invoices.
class KhqrPaymentSheet extends StatefulWidget {
  const KhqrPaymentSheet({super.key, required this.invoice});

  final PortalInvoice invoice;

  @override
  State<KhqrPaymentSheet> createState() => _KhqrPaymentSheetState();
}

class _KhqrPaymentSheetState extends State<KhqrPaymentSheet> {
  KhqrPayloadData? _khqr;
  bool _loading = true;
  bool _confirming = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _generate());
  }

  Future<void> _generate() async {
    final app = AppScope.of(context);
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = await app.generateInvoiceKhqr(widget.invoice.id);
      if (mounted) {
        setState(() {
          _khqr = data;
          _loading = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
          _loading = false;
        });
      }
    }
  }

  Future<void> _confirmPayment() async {
    final khqr = _khqr;
    if (khqr == null) return;
    final app = AppScope.of(context);
    setState(() {
      _confirming = true;
      _error = null;
    });
    try {
      final res = await app.confirmInvoiceKhqrPayment(
        invoiceId: widget.invoice.id,
        khqrId: khqr.khqrId,
      );
      if (!mounted) return;
      final receiptNo = res['receipt_doc_no'] ?? '';
      Navigator.of(context).pop(true);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('${app.strings.tr('invoices.paymentSuccess')} ($receiptNo)'),
        ),
      );
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
          _confirming = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final s = app.strings;

    return SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(20, 14, 20, 24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 40,
              height: 4,
              decoration: BoxDecoration(
                color: p.border,
                borderRadius: BorderRadius.circular(99),
              ),
            ),
            const SizedBox(height: 16),
            // Official Bakong KHQR Red Card Header
            Container(
              width: double.infinity,
              constraints: const BoxConstraints(maxWidth: 360),
              decoration: BoxDecoration(
                color: p.card,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: p.border),
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.08),
                    blurRadius: 16,
                    offset: const Offset(0, 6),
                  ),
                ],
              ),
              child: Column(
                children: [
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
                    decoration: const BoxDecoration(
                      color: Color(0xFFE1232E),
                      borderRadius: BorderRadius.vertical(top: Radius.circular(15)),
                    ),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text(
                          'KHQR',
                          style: TextStyle(
                            color: Colors.white,
                            fontSize: 18,
                            fontWeight: FontWeight.w800,
                            letterSpacing: 1.2,
                          ),
                        ),
                        Text(
                          widget.invoice.docNo,
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 12.5,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Padding(
                    padding: const EdgeInsets.all(18),
                    child: _loading
                        ? const Padding(
                            padding: EdgeInsets.symmetric(vertical: 44),
                            child: CircularProgressIndicator(),
                          )
                        : _error != null && _khqr == null
                            ? ErpAlert(message: _error!)
                            : Column(
                                children: [
                                  Text(
                                    'ICT BMC ENTERPRISE CO., LTD.',
                                    style: TextStyle(
                                      fontSize: 12,
                                      fontWeight: FontWeight.w700,
                                      color: p.mutedForeground,
                                    ),
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    ErpStrings.formatUsd(_khqr!.amountTxn),
                                    style: TextStyle(
                                      fontSize: 26,
                                      fontWeight: FontWeight.w800,
                                      color: p.foreground,
                                    ),
                                  ),
                                  Text(
                                    '≈ ${ErpStrings.formatKhr(_khqr!.amountKhr)}',
                                    style: TextStyle(
                                      fontSize: 13,
                                      color: p.mutedForeground,
                                      fontWeight: FontWeight.w600,
                                    ),
                                  ),
                                  const SizedBox(height: 14),
                                  KhqrMatrixView(data: _khqr!.qrPayload, size: 204),
                                  const SizedBox(height: 12),
                                  InkWell(
                                    onTap: () {
                                      Clipboard.setData(ClipboardData(text: _khqr!.qrPayload));
                                      ScaffoldMessenger.of(context).showSnackBar(
                                        const SnackBar(content: Text('EMVCo KHQR payload copied')),
                                      );
                                    },
                                    child: Text(
                                      'Bill: ${_khqr!.billNumber} · MD5: ${_khqr!.md5Hash.substring(0, 10)}…',
                                      style: TextStyle(
                                        fontSize: 11,
                                        color: p.mutedForeground,
                                        fontFamily: 'monospace',
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 12),
            Text(
              s.tr('invoices.khqrScanHint'),
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 12, color: p.mutedForeground),
            ),
            if (_error != null && _khqr != null) ...[
              const SizedBox(height: 10),
              ErpAlert(message: _error!),
            ],
            const SizedBox(height: 16),
            if (_khqr != null)
              SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  onPressed: _confirming ? null : _confirmPayment,
                  icon: _confirming
                      ? const SizedBox(
                          width: 16,
                          height: 16,
                          child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                        )
                      : const Icon(Icons.verified_rounded, size: 18),
                  label: Text(s.tr('invoices.confirmKhqrBtn')),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
