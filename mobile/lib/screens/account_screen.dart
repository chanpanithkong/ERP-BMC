import 'package:material_ui/material_ui.dart';

import '../core/state/app_controller.dart';
import '../core/theme/erp_theme.dart';
import '../widgets/erp_primitives.dart';
import '../widgets/khqr_payment_sheet.dart';

/// Customer Profile, Cambodia Addresses & Security/MFA Screen
/// matching `frontend/src/app/[locale]/account/security/page.tsx`.
class AccountScreen extends StatefulWidget {
  const AccountScreen({super.key});

  @override
  State<AccountScreen> createState() => _AccountScreenState();
}

class _AccountScreenState extends State<AccountScreen> {
  int _tab = 0; // 0: Profile, 1: Addresses, 2: Security & MFA

  final _nameEnCtrl = TextEditingController();
  final _nameKmCtrl = TextEditingController();
  final _phoneCtrl = TextEditingController();
  final _telegramCtrl = TextEditingController();
  final _tinCtrl = TextEditingController();
  final _addrCtrl = TextEditingController();
  bool _seededControllers = false;
  String? _profileMsg;
  String? _profileErr;

  // Security / MFA state
  final _curPwCtrl = TextEditingController();
  final _newPwCtrl = TextEditingController();
  final _totpVerifyCtrl = TextEditingController();
  String? _mfaUri;
  List<String> _backupCodes = const [];
  String? _secMsg;
  String? _secErr;

  @override
  void dispose() {
    _nameEnCtrl.dispose();
    _nameKmCtrl.dispose();
    _phoneCtrl.dispose();
    _telegramCtrl.dispose();
    _tinCtrl.dispose();
    _addrCtrl.dispose();
    _curPwCtrl.dispose();
    _newPwCtrl.dispose();
    _totpVerifyCtrl.dispose();
    super.dispose();
  }

  void _syncProfileFields(AppController app) {
    final prof = app.profile;
    if (prof == null || _seededControllers) return;
    _nameEnCtrl.text = prof.nameEn;
    _nameKmCtrl.text = prof.nameKm;
    _phoneCtrl.text = prof.phone ?? '';
    _telegramCtrl.text = prof.telegramId ?? '';
    _tinCtrl.text = prof.vatTin ?? '';
    _addrCtrl.text = prof.address ?? '';
    _seededControllers = true;
  }

  Future<void> _saveProfile() async {
    final app = AppScope.of(context);
    setState(() {
      _profileMsg = null;
      _profileErr = null;
    });
    try {
      await app.updateProfile(
        nameEn: _nameEnCtrl.text.trim(),
        nameKm: _nameKmCtrl.text.trim(),
        phone: _phoneCtrl.text.trim(),
        telegramId: _telegramCtrl.text.trim(),
        vatTin: _tinCtrl.text.trim(),
        address: _addrCtrl.text.trim(),
      );
      if (mounted) {
        setState(() => _profileMsg = app.isKm ? 'ព័ត៌មានអតិថិជនត្រូវបានរក្សាទុក។' : 'Customer profile saved.');
      }
    } catch (e) {
      if (mounted) setState(() => _profileErr = e.toString());
    }
  }

  void _openAddAddressSheet() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const _AddCambodiaAddressSheet(),
    );
  }

  Future<void> _enrollMfa() async {
    final app = AppScope.of(context);
    setState(() {
      _secErr = null;
      _secMsg = null;
    });
    try {
      final res = await app.api.requestJson('POST', '/auth/mfa/enroll') as Map<String, dynamic>;
      if (mounted) {
        setState(() {
          _mfaUri = res['provisioning_uri']?.toString();
          _backupCodes = (res['backup_codes'] as List<dynamic>? ?? const []).map((e) => e.toString()).toList();
        });
      }
    } catch (e) {
      if (mounted) setState(() => _secErr = e.toString());
    }
  }

  Future<void> _verifyMfa() async {
    final app = AppScope.of(context);
    setState(() {
      _secErr = null;
      _secMsg = null;
    });
    try {
      await app.api.requestJson(
        'POST',
        '/auth/mfa/verify',
        body: <String, dynamic>{'code': _totpVerifyCtrl.text.trim()},
      );
      if (mounted) {
        setState(() {
          _secMsg = app.isKm ? 'ការផ្ទៀងផ្ទាត់ 2FA ត្រូវបានបើកដំណើរការ។' : 'TOTP 2FA is now active on your account.';
          _totpVerifyCtrl.clear();
        });
      }
    } catch (e) {
      if (mounted) setState(() => _secErr = e.toString());
    }
  }

  Future<void> _changePassword() async {
    final app = AppScope.of(context);
    setState(() {
      _secErr = null;
      _secMsg = null;
    });
    try {
      await app.api.requestJson(
        'POST',
        '/auth/password-change',
        body: <String, dynamic>{
          'current_password': _curPwCtrl.text,
          'new_password': _newPwCtrl.text,
        },
      );
      _curPwCtrl.clear();
      _newPwCtrl.clear();
      await app.loadSecurityAudit();
      if (mounted) {
        setState(() => _secMsg = app.isKm ? 'ពាក្យសម្ងាត់ត្រូវបានផ្លាស់ប្តូរ។' : 'Password updated successfully.');
      }
    } catch (e) {
      if (mounted) setState(() => _secErr = e.toString());
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    _syncProfileFields(app);
    final p = ErpPalette.of(context, accent: app.accent);
    final s = app.strings;

    return ListView(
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
              child: Icon(Icons.person_rounded, color: p.primary, size: 20),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                s.tr('account.title'),
                style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
              ),
            ),
            OutlinedButton.icon(
              style: OutlinedButton.styleFrom(foregroundColor: p.danger),
              onPressed: app.signOut,
              icon: const Icon(Icons.logout_rounded, size: 16),
              label: Text(s.tr('app.logout')),
            ),
          ],
        ),
        const SizedBox(height: 14),

        SegmentedButton<int>(
          segments: [
            ButtonSegment(value: 0, label: Text(s.tr('account.tabProfile'))),
            ButtonSegment(value: 1, label: Text('${s.tr('account.tabAddresses')} (${app.addresses.length})')),
            ButtonSegment(value: 2, label: Text(s.tr('account.tabSecurity'))),
          ],
          selected: {_tab},
          onSelectionChanged: (set) {
            setState(() => _tab = set.first);
            if (set.first == 2) app.loadSecurityAudit();
          },
        ),
        const SizedBox(height: 16),

        if (_tab == 0) ...[
          if (_profileMsg != null) ...[
            ErpAlert(message: _profileMsg!, tone: 'success'),
            const SizedBox(height: 12),
          ],
          if (_profileErr != null) ...[
            ErpAlert(message: _profileErr!),
            const SizedBox(height: 12),
          ],
          ErpSectionCard(
            title: app.profile?.customerCode ?? 'CUSTOMER',
            description: '${app.user?.email ?? ''} · Tier: ${app.profile?.customerTier ?? 'STANDARD'} · Loyalty: ${(app.profile?.loyaltyPoints ?? 0).toStringAsFixed(0)} pts',
            child: Column(
              children: [
                TextField(
                  controller: _nameEnCtrl,
                  decoration: InputDecoration(labelText: s.tr('auth.fullNameEn')),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: _nameKmCtrl,
                  decoration: InputDecoration(labelText: s.tr('auth.fullNameKm')),
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: _phoneCtrl,
                        decoration: InputDecoration(labelText: s.tr('auth.phone')),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: TextField(
                        controller: _telegramCtrl,
                        decoration: const InputDecoration(labelText: 'Telegram (@handle)'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: _tinCtrl,
                  decoration: InputDecoration(labelText: s.tr('auth.vatTin')),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: _addrCtrl,
                  maxLines: 2,
                  decoration: InputDecoration(labelText: s.tr('auth.address')),
                ),
                const SizedBox(height: 14),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    onPressed: _saveProfile,
                    icon: const Icon(Icons.save_outlined, size: 17),
                    label: Text(s.tr('app.save')),
                  ),
                ),
              ],
            ),
          ),
        ] else if (_tab == 1) ...[
          Align(
            alignment: Alignment.centerRight,
            child: FilledButton.icon(
              onPressed: _openAddAddressSheet,
              icon: const Icon(Icons.add_location_alt_outlined, size: 17),
              label: Text(s.tr('account.addAddress')),
            ),
          ),
          const SizedBox(height: 12),
          if (app.addresses.isEmpty)
            EmptyStateView(
              icon: Icons.location_on_outlined,
              message: s.tr('app.noRecords'),
            )
          else
            ...app.addresses.map((addr) {
              return Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: ErpCard(
                  padding: const EdgeInsets.all(14),
                  child: Row(
                    children: [
                      Icon(Icons.place_outlined, color: p.primary),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                StatusBadge(status: addr.addressKind, showDot: false),
                                if (addr.isDefault) ...[
                                  const SizedBox(width: 6),
                                  const StatusBadge(status: 'ACTIVE', customLabel: 'DEFAULT'),
                                ],
                              ],
                            ),
                            const SizedBox(height: 5),
                            Text(addr.formattedLine, style: const TextStyle(fontWeight: FontWeight.w600)),
                            if (addr.phoneE164 != null && addr.phoneE164!.isNotEmpty)
                              Text(addr.phoneE164!, style: TextStyle(fontSize: 12, color: p.mutedForeground)),
                          ],
                        ),
                      ),
                      IconButton(
                        onPressed: () => app.deleteAddress(addr.id),
                        icon: Icon(Icons.delete_outline_rounded, color: p.danger),
                      ),
                    ],
                  ),
                ),
              );
            }),
        ] else ...[
          if (_secMsg != null) ...[
            ErpAlert(message: _secMsg!, tone: 'success'),
            const SizedBox(height: 12),
          ],
          if (_secErr != null) ...[
            ErpAlert(message: _secErr!),
            const SizedBox(height: 12),
          ],

          // Change Password Section
          ErpSectionCard(
            title: s.tr('account.changePw'),
            description: s.tr('auth.pwPolicyHint'),
            child: Column(
              children: [
                TextField(
                  controller: _curPwCtrl,
                  obscureText: true,
                  decoration: InputDecoration(labelText: s.tr('account.currentPw')),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: _newPwCtrl,
                  obscureText: true,
                  decoration: InputDecoration(labelText: s.tr('account.newPw')),
                ),
                const SizedBox(height: 12),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton(
                    onPressed: _changePassword,
                    child: Text(s.tr('account.changePw')),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),

          // TOTP 2FA Section matching AccountSecurityPage in frontend-web
          ErpSectionCard(
            title: s.tr('account.mfaTitle'),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                OutlinedButton.icon(
                  onPressed: _enrollMfa,
                  icon: const Icon(Icons.qr_code_rounded, size: 17),
                  label: Text(s.tr('account.enrollMfa')),
                ),
                if (_mfaUri != null) ...[
                  const SizedBox(height: 12),
                  Center(child: KhqrMatrixView(data: _mfaUri!, size: 172)),
                  const SizedBox(height: 8),
                  if (_backupCodes.isNotEmpty)
                    Text(
                      'Backup Codes: ${_backupCodes.join('  ·  ')}',
                      style: TextStyle(fontSize: 11.5, fontFamily: 'monospace', color: p.mutedForeground),
                    ),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _totpVerifyCtrl,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(hintText: '6-digit TOTP code'),
                        ),
                      ),
                      const SizedBox(width: 10),
                      FilledButton(
                        onPressed: _verifyMfa,
                        child: Text(s.tr('account.verifyMfa')),
                      ),
                    ],
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(height: 14),

          // Active Sessions
          ErpSectionCard(
            title: s.tr('account.sessionsTitle'),
            child: app.sessions.isEmpty
                ? Text(s.tr('app.noRecords'), style: TextStyle(color: p.mutedForeground))
                : Column(
                    children: app.sessions.take(5).map((sess) {
                      return ListTile(
                        dense: true,
                        contentPadding: EdgeInsets.zero,
                        leading: const Icon(Icons.devices_rounded),
                        title: Text(sess.ipAddress, style: const TextStyle(fontFamily: 'monospace', fontWeight: FontWeight.w700)),
                        subtitle: Text(sess.userAgent, maxLines: 1, overflow: TextOverflow.ellipsis),
                        trailing: sess.revokedAt != null
                            ? const StatusBadge(status: 'CANCELLED', customLabel: 'REVOKED')
                            : TextButton(
                                onPressed: () async {
                                  await app.api.requestJson('DELETE', '/auth/sessions/${sess.id}');
                                  await app.loadSecurityAudit();
                                },
                                child: Text(s.tr('account.revoke')),
                              ),
                      );
                    }).toList(),
                  ),
          ),
          const SizedBox(height: 14),

          // Login Audit Trail
          ErpSectionCard(
            title: s.tr('account.loginHistory'),
            child: app.loginHistory.isEmpty
                ? Text(s.tr('app.noRecords'), style: TextStyle(color: p.mutedForeground))
                : Column(
                    children: app.loginHistory.take(8).map((ev) {
                      return Padding(
                        padding: const EdgeInsets.only(bottom: 6),
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            StatusBadge(
                              status: ev.action == 'LOGIN_FAILED' ? 'BLOCKED' : 'ACTIVE',
                              customLabel: ev.action,
                            ),
                            Text(
                              '${ev.ipAddress} · ${ev.createdAt.replaceFirst('T', ' ').split('.').first}',
                              style: TextStyle(fontSize: 11.5, fontFamily: 'monospace', color: p.mutedForeground),
                            ),
                          ],
                        ),
                      );
                    }).toList(),
                  ),
          ),
        ],
      ],
    );
  }
}

class _AddCambodiaAddressSheet extends StatefulWidget {
  const _AddCambodiaAddressSheet();

  @override
  State<_AddCambodiaAddressSheet> createState() => _AddCambodiaAddressSheetState();
}

class _AddCambodiaAddressSheetState extends State<_AddCambodiaAddressSheet> {
  String _kind = 'SHIPPING';
  String _province = 'Phnom Penh';
  final _streetCtrl = TextEditingController();
  final _phumCtrl = TextEditingController();
  final _sangkatCtrl = TextEditingController();
  final _khanCtrl = TextEditingController();
  final _phoneCtrl = TextEditingController(text: '+855 ');
  bool _isDefault = true;
  bool _saving = false;

  @override
  void dispose() {
    _streetCtrl.dispose();
    _phumCtrl.dispose();
    _sangkatCtrl.dispose();
    _khanCtrl.dispose();
    _phoneCtrl.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final app = AppScope.of(context);
    setState(() => _saving = true);
    try {
      await app.addAddress(
        addressKind: _kind,
        street: _streetCtrl.text.trim(),
        phum: _phumCtrl.text.trim(),
        sangkat: _sangkatCtrl.text.trim(),
        khan: _khanCtrl.text.trim(),
        province: _province,
        phoneE164: _phoneCtrl.text.trim(),
        isDefault: _isDefault,
      );
      if (mounted) Navigator.pop(context);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final s = app.strings;
    return SafeArea(
      child: SingleChildScrollView(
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
            Text(s.tr('account.addAddress'), style: const TextStyle(fontSize: 16.5, fontWeight: FontWeight.w700)),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: DropdownButtonFormField<String>(
                    initialValue: _kind,
                    decoration: const InputDecoration(labelText: 'Type'),
                    items: const [
                      DropdownMenuItem(value: 'SHIPPING', child: Text('SHIPPING')),
                      DropdownMenuItem(value: 'BILLING', child: Text('BILLING')),
                    ],
                    onChanged: (v) {
                      if (v != null) setState(() => _kind = v);
                    },
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: DropdownButtonFormField<String>(
                    initialValue: _province,
                    decoration: InputDecoration(labelText: s.tr('account.province')),
                    items: const [
                      DropdownMenuItem(value: 'Phnom Penh', child: Text('Phnom Penh')),
                      DropdownMenuItem(value: 'Siem Reap', child: Text('Siem Reap')),
                      DropdownMenuItem(value: 'Preah Sihanouk', child: Text('Preah Sihanouk')),
                      DropdownMenuItem(value: 'Battambang', child: Text('Battambang')),
                      DropdownMenuItem(value: 'Kandal', child: Text('Kandal')),
                    ],
                    onChanged: (v) {
                      if (v != null) setState(() => _province = v);
                    },
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            TextField(controller: _streetCtrl, decoration: InputDecoration(labelText: s.tr('auth.address'))),
            const SizedBox(height: 10),
            Row(
              children: [
                Expanded(child: TextField(controller: _phumCtrl, decoration: InputDecoration(labelText: s.tr('account.phum')))),
                const SizedBox(width: 10),
                Expanded(child: TextField(controller: _sangkatCtrl, decoration: InputDecoration(labelText: s.tr('account.sangkat')))),
              ],
            ),
            const SizedBox(height: 10),
            Row(
              children: [
                Expanded(child: TextField(controller: _khanCtrl, decoration: InputDecoration(labelText: s.tr('account.khan')))),
                const SizedBox(width: 10),
                Expanded(child: TextField(controller: _phoneCtrl, decoration: InputDecoration(labelText: s.tr('auth.phone')))),
              ],
            ),
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('Set as default address', style: TextStyle(fontSize: 13)),
              value: _isDefault,
              onChanged: (v) => setState(() => _isDefault = v),
            ),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: _saving ? null : _save,
                child: Text(s.tr('app.save')),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
