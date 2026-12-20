import 'package:material_ui/material_ui.dart';

import '../core/models/portal_models.dart';
import '../core/state/app_controller.dart';
import '../core/theme/erp_theme.dart';
import 'erp_primitives.dart';

/// Per-document interactive Chatter matching `frontend/src/components/DocumentChatter.tsx`.
class DocumentChatterSheet extends StatefulWidget {
  const DocumentChatterSheet({
    super.key,
    required this.entityType,
    required this.entityId,
    required this.docNo,
  });

  final String entityType; // e.g. 'sales_orders' or 'sales_invoices'
  final String entityId;
  final String docNo;

  @override
  State<DocumentChatterSheet> createState() => _DocumentChatterSheetState();
}

class _DocumentChatterSheetState extends State<DocumentChatterSheet> {
  final TextEditingController _noteCtrl = TextEditingController();
  ChatterFeed? _feed;
  bool _loading = true;
  bool _posting = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _load());
  }

  @override
  void dispose() {
    _noteCtrl.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final app = AppScope.of(context);
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final raw = await app.api.requestJson(
        'GET',
        '/documents/chatter/${widget.entityType}/${widget.entityId}',
      ) as Map<String, dynamic>;
      if (mounted) {
        setState(() {
          _feed = ChatterFeed.fromJson(raw);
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

  Future<void> _postNote() async {
    final text = _noteCtrl.text.trim();
    if (text.isEmpty) return;
    final app = AppScope.of(context);
    setState(() {
      _posting = true;
      _error = null;
    });
    try {
      await app.api.requestJson(
        'POST',
        '/documents/chatter/${widget.entityType}/${widget.entityId}',
        body: <String, dynamic>{'body': text},
      );
      _noteCtrl.clear();
      await _load();
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _posting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);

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
            Row(
              children: [
                Icon(Icons.forum_outlined, size: 20, color: p.primary),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    '${app.isKm ? 'ការសន្ទនាឯកសារ' : 'Document Chatter'} · ${widget.docNo}',
                    style: const TextStyle(fontSize: 15.5, fontWeight: FontWeight.w700),
                  ),
                ),
                IconButton(
                  onPressed: () => Navigator.of(context).pop(),
                  icon: const Icon(Icons.close_rounded, size: 20),
                ),
              ],
            ),
            const SizedBox(height: 8),
            if (_error != null) ...[
              ErpAlert(message: _error!),
              const SizedBox(height: 8),
            ],
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _noteCtrl,
                    minLines: 1,
                    maxLines: 3,
                    decoration: InputDecoration(
                      hintText: app.isKm
                          ? 'សរសេរសំណួរ ឬប្រើ @admin ដើម្បីទាក់ទងផ្នែកលក់...'
                          : 'Write a message or @admin to notify sales team...',
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                FilledButton.icon(
                  onPressed: _posting ? null : _postNote,
                  icon: const Icon(Icons.send_rounded, size: 16),
                  label: Text(app.isKm ? 'ផ្ញើ' : 'Post'),
                ),
              ],
            ),
            const SizedBox(height: 14),
            ConstrainedBox(
              constraints: const BoxConstraints(maxHeight: 320),
              child: _loading
                  ? const Center(
                      child: Padding(
                        padding: EdgeInsets.all(24),
                        child: CircularProgressIndicator(),
                      ),
                    )
                  : (_feed == null || (_feed!.notes.isEmpty && _feed!.auditTrail.isEmpty))
                      ? EmptyStateView(
                          icon: Icons.chat_bubble_outline_rounded,
                          message: app.isKm
                              ? 'មិនទាន់មានសារសន្ទនាលើឯកសារនេះទេ។'
                              : 'No chatter messages or audit activity yet.',
                        )
                      : ListView(
                          shrinkWrap: true,
                          children: [
                            ..._feed!.notes.map(
                              (n) => Padding(
                                padding: const EdgeInsets.only(bottom: 8),
                                child: ErpCard(
                                  padding: const EdgeInsets.all(12),
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Row(
                                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                        children: [
                                          Text(
                                            n.authorName,
                                            style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12.5),
                                          ),
                                          StatusBadge(status: n.messageType, showDot: false),
                                        ],
                                      ),
                                      const SizedBox(height: 4),
                                      Text(n.body, style: const TextStyle(fontSize: 13)),
                                      if (n.createdAt != null) ...[
                                        const SizedBox(height: 4),
                                        Text(
                                          n.createdAt!.replaceFirst('T', ' ').split('.').first,
                                          style: TextStyle(fontSize: 10.5, color: p.mutedForeground),
                                        ),
                                      ],
                                    ],
                                  ),
                                ),
                              ),
                            ),
                            ..._feed!.auditTrail.map(
                              (a) => Container(
                                margin: const EdgeInsets.only(bottom: 6),
                                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
                                decoration: BoxDecoration(
                                  color: p.muted.withValues(alpha: 0.55),
                                  borderRadius: BorderRadius.circular(8),
                                  border: Border(left: BorderSide(color: p.primary, width: 3)),
                                ),
                                child: Row(
                                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                  children: [
                                    Text(
                                      a.action,
                                      style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w600),
                                    ),
                                    Text(
                                      (a.createdAt ?? '').replaceFirst('T', ' ').split('.').first,
                                      style: TextStyle(fontSize: 10.5, color: p.mutedForeground),
                                    ),
                                  ],
                                ),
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
