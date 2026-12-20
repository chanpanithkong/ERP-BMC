import 'package:material_ui/material_ui.dart';

import '../core/state/app_controller.dart';
import '../core/theme/erp_theme.dart';
import '../widgets/erp_primitives.dart';

/// Customer Login & Self-Registration Screen matching `frontend/src/app/[locale]/login/page.tsx`.
class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  bool _isRegisterMode = false;
  bool _submitting = false;
  String? _error;

  final _userCtrl = TextEditingController();
  final _passCtrl = TextEditingController();
  final _totpCtrl = TextEditingController();

  // Registration controllers
  final _regUserCtrl = TextEditingController();
  final _regEmailCtrl = TextEditingController();
  final _regPassCtrl = TextEditingController();
  final _regNameEnCtrl = TextEditingController();
  final _regNameKmCtrl = TextEditingController();
  final _regCompanyCtrl = TextEditingController();
  final _regPhoneCtrl = TextEditingController();
  final _regTinCtrl = TextEditingController();
  final _regAddrCtrl = TextEditingController();
  String _regProvince = 'Phnom Penh';

  static const List<String> _cambodiaProvinces = <String>[
    'Phnom Penh',
    'Siem Reap',
    'Preah Sihanouk',
    'Battambang',
    'Kampong Cham',
    'Kandal',
    'Kampot',
    'Banteay Meanchey',
    'Svay Rieng',
  ];

  @override
  void dispose() {
    _userCtrl.dispose();
    _passCtrl.dispose();
    _totpCtrl.dispose();
    _regUserCtrl.dispose();
    _regEmailCtrl.dispose();
    _regPassCtrl.dispose();
    _regNameEnCtrl.dispose();
    _regNameKmCtrl.dispose();
    _regCompanyCtrl.dispose();
    _regPhoneCtrl.dispose();
    _regTinCtrl.dispose();
    _regAddrCtrl.dispose();
    super.dispose();
  }

  Future<void> _submitLogin() async {
    final app = AppScope.of(context);
    if (_userCtrl.text.trim().isEmpty || _passCtrl.text.isEmpty) {
      setState(() => _error = app.isKm ? 'សូមបញ្ចូលឈ្មោះអ្នកប្រើ និងពាក្យសម្ងាត់។' : 'Please enter username/email and password.');
      return;
    }
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      await app.signIn(
        usernameOrEmail: _userCtrl.text,
        password: _passCtrl.text,
        totpCode: _totpCtrl.text,
      );
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  Future<void> _submitRegister() async {
    final app = AppScope.of(context);
    if (_regUserCtrl.text.trim().isEmpty ||
        _regEmailCtrl.text.trim().isEmpty ||
        _regPassCtrl.text.isEmpty ||
        _regNameEnCtrl.text.trim().isEmpty) {
      setState(() => _error = app.isKm
          ? 'សូមបំពេញឈ្មោះអ្នកប្រើ អ៊ីមែល ឈ្មោះពេញ និងពាក្យសម្ងាត់។'
          : 'Username, email, full name, and password are required.');
      return;
    }
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      await app.registerNewCustomer(
        username: _regUserCtrl.text,
        email: _regEmailCtrl.text,
        password: _regPassCtrl.text,
        fullNameEn: _regNameEnCtrl.text,
        fullNameKm: _regNameKmCtrl.text,
        companyNameEn: _regCompanyCtrl.text,
        phone: _regPhoneCtrl.text,
        vatTin: _regTinCtrl.text,
        address: _regAddrCtrl.text,
        province: _regProvince,
      );
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  void _openServerUrlDialog() {
    final app = AppScope.of(context);
    final urlCtrl = TextEditingController(text: app.api.baseUrl);
    showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(app.strings.tr('auth.serverUrl')),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            TextField(
              controller: urlCtrl,
              decoration: const InputDecoration(
                hintText: 'http://127.0.0.1:8000/api/v1',
              ),
            ),
            const SizedBox(height: 8),
            const Text(
              'Android Emulator: http://10.0.2.2:8000/api/v1\nWeb / Desktop / iOS Sim: http://127.0.0.1:8000/api/v1',
              style: TextStyle(fontSize: 11.5),
            ),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: Text(app.strings.tr('app.cancel'))),
          FilledButton(
            onPressed: () {
              app.setApiServerUrl(urlCtrl.text);
              Navigator.pop(ctx);
            },
            child: Text(app.strings.tr('app.save')),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final p = ErpPalette.of(context, accent: app.accent);
    final s = app.strings;
    final width = MediaQuery.of(context).size.width;
    final isSplit = width >= 920;

    return Scaffold(
      backgroundColor: p.background,
      body: SafeArea(
        child: isSplit
            ? Row(
                children: [
                  Expanded(flex: 11, child: _HeroSidePanel()),
                  Expanded(
                    flex: 10,
                    child: Center(
                      child: SingleChildScrollView(
                        padding: const EdgeInsets.all(36),
                        child: ConstrainedBox(
                          constraints: const BoxConstraints(maxWidth: 420),
                          child: _buildFormCard(context, p, isMobileCompact: false),
                        ),
                      ),
                    ),
                  ),
                ],
              )
            : SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(18, 16, 18, 28),
                child: Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 440),
                    child: Column(
                      children: [
                        // Mobile Branded Hero Header matching web aside palette
                        Container(
                          width: double.infinity,
                          padding: const EdgeInsets.all(18),
                          decoration: BoxDecoration(
                            borderRadius: BorderRadius.circular(14),
                            gradient: const LinearGradient(
                              begin: Alignment.topLeft,
                              end: Alignment.bottomRight,
                              colors: [Color(0xFF14473E), Color(0xFF0E2B31)],
                            ),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: [
                                  const ErpBrandEmblem(size: 38, onDarkBanner: true),
                                  const SizedBox(width: 12),
                                  Expanded(
                                    child: Column(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      children: [
                                        Text(
                                          s.tr('app.name'),
                                          style: const TextStyle(
                                            color: Colors.white,
                                            fontSize: 15.5,
                                            fontWeight: FontWeight.w700,
                                          ),
                                        ),
                                        Text(
                                          s.tr('app.portalSub'),
                                          style: TextStyle(
                                            color: Colors.white.withValues(alpha: 0.72),
                                            fontSize: 12,
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 12),
                              Text(
                                s.tr('auth.heroTitle'),
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontSize: 15,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 16),
                        _buildFormCard(context, p, isMobileCompact: true),
                      ],
                    ),
                  ),
                ),
              ),
      ),
    );
  }

  Widget _buildFormCard(BuildContext context, ErpPalette p, {required bool isMobileCompact}) {
    final app = AppScope.of(context);
    final s = app.strings;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Top Controls: Language switcher (English / ខ្មែរ) & API URL gear (Wrap prevents Khmer overflow on narrow phones)
        Wrap(
          spacing: 6,
          runSpacing: 6,
          alignment: WrapAlignment.spaceBetween,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
              decoration: BoxDecoration(
                color: p.goldSoft,
                borderRadius: BorderRadius.circular(999),
                border: Border.all(color: p.gold.withValues(alpha: 0.45)),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(Icons.verified_user_outlined, size: 13, color: p.isDark ? p.gold : const Color(0xFF7A5908)),
                  const SizedBox(width: 5),
                  Text(
                    s.tr('auth.customerOnlyBadge'),
                    style: TextStyle(
                      fontSize: 10.5,
                      fontWeight: FontWeight.w800,
                      color: p.isDark ? p.gold : const Color(0xFF7A5908),
                    ),
                  ),
                ],
              ),
            ),
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                for (final lang in const [('en', 'English'), ('km', 'ខ្មែរ')])
                  Padding(
                    padding: const EdgeInsets.only(right: 6),
                    child: InkWell(
                      borderRadius: BorderRadius.circular(999),
                      onTap: () => app.setLocale(lang.$1),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                        decoration: BoxDecoration(
                          color: app.localeCode == lang.$1 ? p.accentSoft : p.card,
                          borderRadius: BorderRadius.circular(999),
                          border: Border.all(
                            color: app.localeCode == lang.$1 ? p.primary : p.border,
                          ),
                        ),
                        child: Text(
                          lang.$2,
                          style: TextStyle(
                            fontSize: 11.5,
                            fontWeight: app.localeCode == lang.$1 ? FontWeight.w700 : FontWeight.w500,
                            color: app.localeCode == lang.$1 ? p.primary : p.mutedForeground,
                          ),
                        ),
                      ),
                    ),
                  ),
                IconButton(
                  visualDensity: VisualDensity.compact,
                  tooltip: s.tr('auth.serverUrl'),
                  onPressed: _openServerUrlDialog,
                  icon: Icon(Icons.dns_outlined, size: 18, color: p.mutedForeground),
                ),
              ],
            ),
          ],
        ),
        const SizedBox(height: 16),

        Text(
          s.tr('auth.welcome'),
          style: TextStyle(fontSize: 23, fontWeight: FontWeight.w700, color: p.foreground),
        ),
        const SizedBox(height: 4),
        Text(
          s.tr('auth.subtitle'),
          style: TextStyle(fontSize: 13, color: p.mutedForeground),
        ),
        const SizedBox(height: 16),

        // Sign In vs Register segmented control
        SizedBox(
          width: double.infinity,
          child: SegmentedButton<bool>(
            segments: [
              ButtonSegment(
                value: false,
                icon: const Icon(Icons.login_rounded, size: 16),
                label: Text(s.tr('auth.signInTab')),
              ),
              ButtonSegment(
                value: true,
                icon: const Icon(Icons.person_add_alt_1_rounded, size: 16),
                label: Text(s.tr('auth.registerTab')),
              ),
            ],
            selected: {_isRegisterMode},
            onSelectionChanged: (val) {
              setState(() {
                _isRegisterMode = val.first;
                _error = null;
              });
            },
          ),
        ),
        const SizedBox(height: 16),

        if (_error != null) ...[
          ErpAlert(message: _error!),
          const SizedBox(height: 14),
        ],

        if (!_isRegisterMode) ...[
          _FieldLabel(s.tr('auth.username')),
          TextField(
            key: const Key('login_username_field'),
            controller: _userCtrl,
            textInputAction: TextInputAction.next,
            decoration: const InputDecoration(hintText: 'customer'),
          ),
          const SizedBox(height: 12),
          _FieldLabel(s.tr('auth.password')),
          TextField(
            key: const Key('login_password_field'),
            controller: _passCtrl,
            obscureText: true,
            onSubmitted: (_) => _submitLogin(),
            decoration: const InputDecoration(hintText: '••••••••••••'),
          ),
          const SizedBox(height: 12),
          _FieldLabel(s.tr('auth.totp')),
          TextField(
            controller: _totpCtrl,
            keyboardType: TextInputType.number,
            decoration: const InputDecoration(hintText: '123456'),
          ),
          const SizedBox(height: 16),
          SizedBox(
            width: double.infinity,
            child: FilledButton.icon(
              key: const Key('login_submit_btn'),
              onPressed: _submitting ? null : _submitLogin,
              icon: _submitting
                  ? const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                    )
                  : const Icon(Icons.lock_open_rounded, size: 17),
              label: Text(s.tr('auth.signInBtn')),
            ),
          ),
          const SizedBox(height: 18),

          // Quick Demo Customer Card (Customer role ONLY — unlike Web ERP's staff demo buttons)
          Container(
            padding: const EdgeInsets.all(13),
            decoration: BoxDecoration(
              color: p.card,
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: p.border),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  s.tr('auth.quickDemo').toUpperCase(),
                  style: TextStyle(
                    fontSize: 10.5,
                    fontWeight: FontWeight.w800,
                    letterSpacing: 0.7,
                    color: p.mutedForeground,
                  ),
                ),
                const SizedBox(height: 4),
                Text(s.tr('auth.demoDesc'), style: TextStyle(fontSize: 11.5, color: p.mutedForeground)),
                const SizedBox(height: 9),
                InkWell(
                  key: const Key('demo_customer_fill_btn'),
                  borderRadius: BorderRadius.circular(10),
                  onTap: () {
                    setState(() {
                      _userCtrl.text = 'customer';
                      _passCtrl.text = 'Customer@2026!';
                      _error = null;
                    });
                  },
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                    decoration: BoxDecoration(
                      color: _userCtrl.text == 'customer' ? p.accentSoft : p.muted.withValues(alpha: 0.45),
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(
                        color: _userCtrl.text == 'customer' ? p.primary : p.border,
                      ),
                    ),
                    child: Row(
                      children: [
                        Icon(Icons.store_mall_directory_outlined, size: 20, color: p.primary),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Text(
                                'Mekong Distribution Co., Ltd.',
                                style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700),
                              ),
                              Text(
                                'customer / Customer@2026! · CUST-00001 (GOLD)',
                                style: TextStyle(
                                  fontSize: 11,
                                  color: p.mutedForeground,
                                  fontFamily: 'monospace',
                                ),
                              ),
                            ],
                          ),
                        ),
                        const StatusBadge(status: 'GOLD', showDot: false, customLabel: 'CUSTOMER'),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
        ] else ...[
          // Self-Service Customer Registration Form
          _FieldLabel(s.tr('auth.fullNameEn')),
          TextField(
            controller: _regNameEnCtrl,
            decoration: const InputDecoration(hintText: 'Sokha Vann'),
          ),
          const SizedBox(height: 10),
          _FieldLabel(s.tr('auth.fullNameKm')),
          TextField(
            controller: _regNameKmCtrl,
            decoration: const InputDecoration(hintText: 'វ៉ាន់ សុខា'),
          ),
          const SizedBox(height: 10),
          _FieldLabel(s.tr('auth.companyName')),
          TextField(
            controller: _regCompanyCtrl,
            decoration: const InputDecoration(hintText: 'Angkor Retail Mart Co., Ltd.'),
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const _FieldLabel('Username'),
                    TextField(
                      controller: _regUserCtrl,
                      decoration: const InputDecoration(hintText: 'angkormart'),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _FieldLabel(s.tr('auth.phone')),
                    TextField(
                      controller: _regPhoneCtrl,
                      decoration: const InputDecoration(hintText: '+855 12 345 678'),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          const _FieldLabel('Email'),
          TextField(
            controller: _regEmailCtrl,
            keyboardType: TextInputType.emailAddress,
            decoration: const InputDecoration(hintText: 'buyer@angkormart.com.kh'),
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _FieldLabel(s.tr('auth.vatTin')),
                    TextField(
                      controller: _regTinCtrl,
                      decoration: const InputDecoration(hintText: 'K001-90112233'),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _FieldLabel(s.tr('account.province')),
                    DropdownButtonFormField<String>(
                      initialValue: _regProvince,
                      items: _cambodiaProvinces
                          .map((pr) => DropdownMenuItem(value: pr, child: Text(pr, style: const TextStyle(fontSize: 13))))
                          .toList(),
                      onChanged: (v) {
                        if (v != null) setState(() => _regProvince = v);
                      },
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          _FieldLabel(s.tr('auth.address')),
          TextField(
            controller: _regAddrCtrl,
            decoration: const InputDecoration(hintText: 'St. 271, Sangkat Tuol Tumpung'),
          ),
          const SizedBox(height: 10),
          _FieldLabel(s.tr('auth.password')),
          TextField(
            controller: _regPassCtrl,
            obscureText: true,
            decoration: const InputDecoration(hintText: 'Customer@2026!'),
          ),
          const SizedBox(height: 4),
          Text(s.tr('auth.pwPolicyHint'), style: TextStyle(fontSize: 11, color: p.mutedForeground)),
          const SizedBox(height: 14),
          SizedBox(
            width: double.infinity,
            child: FilledButton.icon(
              onPressed: _submitting ? null : _submitRegister,
              icon: const Icon(Icons.person_add_alt_1_rounded, size: 17),
              label: Text(s.tr('auth.registerBtn')),
            ),
          ),
        ],

        const SizedBox(height: 16),
        Divider(height: 1, color: p.border),
        const SizedBox(height: 12),
        Text(
          s.tr('auth.customerOnlyNotice'),
          style: TextStyle(fontSize: 11.5, color: p.mutedForeground),
        ),
      ],
    );
  }
}

class _FieldLabel extends StatelessWidget {
  const _FieldLabel(this.text);
  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 5),
      child: Text(
        text,
        style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600),
      ),
    );
  }
}

class _HeroSidePanel extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context).strings;
    final features = <({IconData icon, String title, String text})>[
      (icon: Icons.storefront_rounded, title: s.tr('auth.feat1Title'), text: s.tr('auth.feat1Text')),
      (icon: Icons.qr_code_scanner_rounded, title: s.tr('auth.feat2Title'), text: s.tr('auth.feat2Text')),
      (icon: Icons.receipt_long_rounded, title: s.tr('auth.feat3Title'), text: s.tr('auth.feat3Text')),
    ];

    return Container(
      padding: const EdgeInsets.all(44),
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Color(0xFF14473E), Color(0xFF0E2930)],
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const ErpBrandEmblem(size: 42, onDarkBanner: true),
              const SizedBox(width: 12),
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    s.tr('app.name'),
                    style: const TextStyle(color: Colors.white, fontSize: 16, fontWeight: FontWeight.w700),
                  ),
                  Text(
                    s.tr('app.portalSub'),
                    style: TextStyle(color: Colors.white.withValues(alpha: 0.68), fontSize: 12),
                  ),
                ],
              ),
            ],
          ),
          const Spacer(),
          ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 460),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  s.tr('auth.heroTitle'),
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 28,
                    fontWeight: FontWeight.w700,
                    height: 1.28,
                  ),
                ),
                const SizedBox(height: 28),
                for (final f in features)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 18),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Container(
                          width: 38,
                          height: 38,
                          decoration: BoxDecoration(
                            color: Colors.white.withValues(alpha: 0.11),
                            borderRadius: BorderRadius.circular(10),
                            border: Border.all(color: Colors.white.withValues(alpha: 0.16)),
                          ),
                          child: Icon(f.icon, color: Colors.white, size: 18),
                        ),
                        const SizedBox(width: 13),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                f.title,
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontWeight: FontWeight.w600,
                                  fontSize: 14,
                                ),
                              ),
                              const SizedBox(height: 2),
                              Text(
                                f.text,
                                style: TextStyle(
                                  color: Colors.white.withValues(alpha: 0.68),
                                  fontSize: 13,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
              ],
            ),
          ),
          const SizedBox(height: 24),
          Text(
            s.tr('auth.heroFooter'),
            style: TextStyle(color: Colors.white.withValues(alpha: 0.50), fontSize: 11.5),
          ),
        ],
      ),
    );
  }
}
