import 'dart:convert';

import 'package:material_ui/material_ui.dart';

import '../l10n/app_strings.dart';
import '../models/portal_models.dart';
import '../network/api_client.dart';
import '../storage/local_store.dart';
import '../theme/erp_theme.dart';

class AppScope extends InheritedNotifier<AppController> {
  const AppScope({
    super.key,
    required AppController controller,
    required super.child,
  }) : super(notifier: controller);

  static AppController of(BuildContext context) {
    final scope = context.dependOnInheritedWidgetOfExactType<AppScope>();
    assert(scope != null && scope.notifier != null, 'AppScope not found in widget tree');
    return scope!.notifier!;
  }
}

class AppController extends ChangeNotifier {
  AppController({
    LocalStore? store,
    CustomerApiClient? apiClient,
  })  : _store = store ?? LocalStore(),
        api = apiClient ?? CustomerApiClient();

  final LocalStore _store;
  final CustomerApiClient api;

  bool initialized = false;
  ThemeMode themeMode = ThemeMode.light;
  ErpAccent accent = ErpAccent.emerald;
  ErpTextSize textSize = ErpTextSize.md;
  String localeCode = 'en';

  AuthUserSession? user;
  String? token;
  int selectedTab = 0;

  // Live Portal State
  bool loadingSummary = false;
  String? globalError;
  DashboardSummaryData? summary;

  bool loadingCatalog = false;
  List<CatalogProduct> catalog = const [];
  List<CatalogCategory> categories = const [];
  double khrRate = 4050.0;

  final List<CartItem> _cart = <CartItem>[];
  List<CartItem> get cart => List.unmodifiable(_cart);

  bool loadingOrders = false;
  List<PortalOrder> orders = const [];
  List<PortalQuotation> quotations = const [];
  List<PortalReturn> returns = const [];

  bool loadingInvoices = false;
  List<PortalInvoice> invoices = const [];
  StatementData? statement;

  bool loadingProfile = false;
  CustomerProfile? profile;
  Map<String, dynamic>? companyInfo;
  List<CustomerAddress> addresses = const [];
  List<NotificationItem> notifications = const [];
  List<ActiveSessionItem> sessions = const [];
  List<LoginHistoryItem> loginHistory = const [];

  bool get isAuthenticated => token != null && user != null && user!.isCustomerRole;
  bool get isKm => localeCode == 'km';
  ErpStrings get strings => ErpStrings(localeCode);

  int get cartUnitsCount => _cart.fold<int>(0, (sum, it) => sum + it.qty);
  double get cartSubtotalUsd => _cart.fold<double>(0, (sum, it) => sum + it.subtotalUsd);
  double get cartVatUsd => _cart.fold<double>(0, (sum, it) => sum + it.vatUsd);
  double get cartGrandTotalUsd => cartSubtotalUsd + cartVatUsd;
  int get unreadNotificationsCount => notifications.where((n) => !n.isRead).length;

  Future<void> bootstrap() async {
    await _store.init();

    final savedUrl = _store.getString('sme_cust_api_url');
    if (savedUrl != null && savedUrl.trim().isNotEmpty) {
      api.setBaseUrl(savedUrl);
    }

    themeMode = _store.getString('sme_cust_theme') == 'dark' ? ThemeMode.dark : ThemeMode.light;
    accent = ErpAccent.fromKey(_store.getString('sme_cust_accent'));
    textSize = ErpTextSize.fromKey(_store.getString('sme_cust_text_size'));
    localeCode = _store.getString('sme_cust_locale') == 'km' ? 'km' : 'en';
    api.isKm = isKm;

    final rawCart = _store.getString('sme_cust_cart');
    if (rawCart != null && rawCart.isNotEmpty) {
      try {
        final decoded = jsonDecode(rawCart) as List<dynamic>;
        _cart
          ..clear()
          ..addAll(decoded.map((e) => CartItem.fromJson(e as Map<String, dynamic>)));
      } catch (_) {}
    }

    final savedToken = _store.getString('sme_cust_token');
    final savedUserJson = _store.getString('sme_cust_user');
    if (savedToken != null && savedUserJson != null) {
      try {
        final restoredUser = AuthUserSession.fromJson(jsonDecode(savedUserJson) as Map<String, dynamic>);
        if (restoredUser.isCustomerRole) {
          token = savedToken;
          user = restoredUser;
          api.setAuthContext(
            token: savedToken,
            companyId: restoredUser.companyId,
            branchId: restoredUser.assignedBranchIds.isNotEmpty ? restoredUser.assignedBranchIds.first : null,
          );
          // Kick off initial portal refresh asynchronously
          refreshAllPortalData();
        } else {
          await clearSession();
        }
      } catch (_) {
        await clearSession();
      }
    }

    initialized = true;
    notifyListeners();
  }

  // ─────────────────────── Display & Preferences ───────────────────────
  Future<void> setLocale(String code) async {
    localeCode = code == 'km' ? 'km' : 'en';
    api.isKm = isKm;
    await _store.setString('sme_cust_locale', localeCode);
    notifyListeners();
  }

  Future<void> setThemeMode(ThemeMode mode) async {
    themeMode = mode;
    await _store.setString('sme_cust_theme', mode == ThemeMode.dark ? 'dark' : 'light');
    notifyListeners();
  }

  Future<void> setAccent(ErpAccent next) async {
    accent = next;
    await _store.setString('sme_cust_accent', next.key);
    notifyListeners();
  }

  Future<void> setTextSize(ErpTextSize next) async {
    textSize = next;
    await _store.setString('sme_cust_text_size', next.key);
    notifyListeners();
  }

  Future<void> setApiServerUrl(String url) async {
    api.setBaseUrl(url);
    await _store.setString('sme_cust_api_url', api.baseUrl);
    notifyListeners();
  }

  void setTab(int index) {
    selectedTab = index;
    notifyListeners();
  }

  // ─────────────────────── Authentication (Customer Role Only) ───────────────────────
  Future<void> signIn({
    required String usernameOrEmail,
    required String password,
    String? totpCode,
  }) async {
    final res = await api.loginCustomer(
      usernameOrEmail: usernameOrEmail,
      password: password,
      totpCode: totpCode,
      roleDeniedMessage: strings.tr('auth.roleDenied'),
    );
    await _persistSession(res.token, res.user);
    await refreshAllPortalData();
  }

  Future<void> registerNewCustomer({
    required String username,
    required String email,
    required String password,
    required String fullNameEn,
    String fullNameKm = '',
    String? companyNameEn,
    String? phone,
    String? vatTin,
    String? address,
    String province = 'Phnom Penh',
  }) async {
    final res = await api.registerCustomer(
      username: username,
      email: email,
      password: password,
      fullNameEn: fullNameEn,
      fullNameKm: fullNameKm,
      companyNameEn: companyNameEn,
      phone: phone,
      vatTin: vatTin,
      address: address,
      province: province,
    );
    await _persistSession(res.token, res.user);
    await refreshAllPortalData();
  }

  Future<void> _persistSession(String accessToken, AuthUserSession sessionUser) async {
    token = accessToken;
    user = sessionUser;
    selectedTab = 0;
    await _store.setString('sme_cust_token', accessToken);
    await _store.setString('sme_cust_user', jsonEncode(sessionUser.toJson()));
    notifyListeners();
  }

  Future<void> signOut() async {
    try {
      await api.requestJson('POST', '/auth/logout');
    } catch (_) {}
    await clearSession();
  }

  Future<void> clearSession() async {
    token = null;
    user = null;
    summary = null;
    orders = const [];
    quotations = const [];
    invoices = const [];
    statement = null;
    returns = const [];
    profile = null;
    addresses = const [];
    notifications = const [];
    api.setAuthContext(token: null, companyId: null, branchId: null);
    await _store.remove('sme_cust_token');
    await _store.remove('sme_cust_user');
    notifyListeners();
  }

  // ─────────────────────── Portal Data Fetchers ───────────────────────
  Future<void> refreshAllPortalData() async {
    if (!isAuthenticated) return;
    await Future.wait(<Future<void>>[
      loadSummary(),
      loadCatalog(),
      loadOrdersAndQuotes(),
      loadInvoicesAndStatement(),
      loadProfileAndAddresses(),
      loadNotifications(),
    ]);
  }

  Future<void> loadSummary() async {
    if (!isAuthenticated) return;
    loadingSummary = true;
    globalError = null;
    notifyListeners();
    try {
      final data = await api.requestJson('GET', '/customer-portal/summary') as Map<String, dynamic>;
      summary = DashboardSummaryData.fromJson(data);
      khrRate = summary!.khrRate;
      profile = summary!.customer;
    } catch (e) {
      globalError = e.toString();
    } finally {
      loadingSummary = false;
      notifyListeners();
    }
  }

  Future<void> loadCatalog({String? search, String? categoryId}) async {
    if (!isAuthenticated) return;
    loadingCatalog = true;
    notifyListeners();
    try {
      final qp = <String, String>{'limit': '80'};
      if (search != null && search.trim().isNotEmpty) qp['search'] = search.trim();
      if (categoryId != null && categoryId.isNotEmpty) qp['category_id'] = categoryId;
      final query = Uri(queryParameters: qp).query;
      final data = await api.requestJson('GET', '/customer-portal/catalog?$query') as Map<String, dynamic>;
      catalog = (data['items'] as List<dynamic>? ?? const [])
          .map((e) => CatalogProduct.fromJson(e as Map<String, dynamic>))
          .toList();
      categories = (data['categories'] as List<dynamic>? ?? const [])
          .map((e) => CatalogCategory.fromJson(e as Map<String, dynamic>))
          .toList();
      khrRate = (data['khr_rate'] as num?)?.toDouble() ?? khrRate;
    } catch (_) {
    } finally {
      loadingCatalog = false;
      notifyListeners();
    }
  }

  Future<void> loadOrdersAndQuotes() async {
    if (!isAuthenticated) return;
    loadingOrders = true;
    notifyListeners();
    try {
      final results = await Future.wait<dynamic>(<Future<dynamic>>[
        api.requestJson('GET', '/customer-portal/orders'),
        api.requestJson('GET', '/customer-portal/quotations'),
        api.requestJson('GET', '/customer-portal/returns'),
      ]);
      orders = (results[0] as List<dynamic>)
          .map((e) => PortalOrder.fromJson(e as Map<String, dynamic>))
          .toList();
      quotations = (results[1] as List<dynamic>)
          .map((e) => PortalQuotation.fromJson(e as Map<String, dynamic>))
          .toList();
      returns = (results[2] as List<dynamic>)
          .map((e) => PortalReturn.fromJson(e as Map<String, dynamic>))
          .toList();
    } catch (_) {
    } finally {
      loadingOrders = false;
      notifyListeners();
    }
  }

  Future<void> loadInvoicesAndStatement() async {
    if (!isAuthenticated) return;
    loadingInvoices = true;
    notifyListeners();
    try {
      final results = await Future.wait<dynamic>(<Future<dynamic>>[
        api.requestJson('GET', '/customer-portal/invoices'),
        api.requestJson('GET', '/customer-portal/statement'),
      ]);
      invoices = (results[0] as List<dynamic>)
          .map((e) => PortalInvoice.fromJson(e as Map<String, dynamic>))
          .toList();
      statement = StatementData.fromJson(results[1] as Map<String, dynamic>);
    } catch (_) {
    } finally {
      loadingInvoices = false;
      notifyListeners();
    }
  }

  Future<void> loadProfileAndAddresses() async {
    if (!isAuthenticated) return;
    loadingProfile = true;
    notifyListeners();
    try {
      final results = await Future.wait<dynamic>(<Future<dynamic>>[
        api.requestJson('GET', '/customer-portal/profile'),
        api.requestJson('GET', '/customer-portal/addresses'),
      ]);
      final profMap = results[0] as Map<String, dynamic>;
      profile = CustomerProfile.fromJson(profMap['customer'] as Map<String, dynamic>? ?? const {});
      companyInfo = profMap['company'] as Map<String, dynamic>?;
      addresses = (results[1] as List<dynamic>)
          .map((e) => CustomerAddress.fromJson(e as Map<String, dynamic>))
          .toList();
    } catch (_) {
    } finally {
      loadingProfile = false;
      notifyListeners();
    }
  }

  Future<void> loadNotifications() async {
    if (!isAuthenticated) return;
    try {
      final rows = await api.requestJson('GET', '/notifications') as List<dynamic>;
      notifications = rows
          .map((e) => NotificationItem.fromJson(e as Map<String, dynamic>))
          .toList();
      notifyListeners();
    } catch (_) {}
  }

  Future<void> loadSecurityAudit() async {
    if (!isAuthenticated) return;
    try {
      final results = await Future.wait<dynamic>(<Future<dynamic>>[
        api.requestJson('GET', '/auth/sessions'),
        api.requestJson('GET', '/auth/login-history'),
      ]);
      sessions = (results[0] as List<dynamic>)
          .map((e) => ActiveSessionItem.fromJson(e as Map<String, dynamic>))
          .toList();
      loginHistory = (results[1] as List<dynamic>)
          .map((e) => LoginHistoryItem.fromJson(e as Map<String, dynamic>))
          .toList();
      notifyListeners();
    } catch (_) {}
  }

  // ─────────────────────── Cart & Checkout Mutations ───────────────────────
  int qtyInCart(String productId) {
    final idx = _cart.indexWhere((c) => c.product.id == productId);
    return idx >= 0 ? _cart[idx].qty : 0;
  }

  Future<void> addToCart(CatalogProduct product, {int delta = 1}) async {
    final idx = _cart.indexWhere((c) => c.product.id == product.id);
    if (idx >= 0) {
      final nextQty = _cart[idx].qty + delta;
      if (nextQty <= 0) {
        _cart.removeAt(idx);
      } else {
        _cart[idx] = _cart[idx].copyWith(qty: nextQty);
      }
    } else if (delta > 0) {
      _cart.add(CartItem(product: product, qty: delta));
    }
    await _persistCart();
    notifyListeners();
  }

  Future<void> setCartQty(String productId, int qty) async {
    final idx = _cart.indexWhere((c) => c.product.id == productId);
    if (idx < 0) return;
    if (qty <= 0) {
      _cart.removeAt(idx);
    } else {
      _cart[idx] = _cart[idx].copyWith(qty: qty);
    }
    await _persistCart();
    notifyListeners();
  }

  Future<void> clearCart() async {
    _cart.clear();
    await _persistCart();
    notifyListeners();
  }

  Future<void> _persistCart() async {
    await _store.setString('sme_cust_cart', jsonEncode(_cart.map((e) => e.toJson()).toList()));
  }

  Future<PortalOrder> placeOrderFromCart({
    String? warehouseId,
    String currency = 'USD',
  }) async {
    final lines = _cart
        .map((c) => <String, dynamic>{
              'product_id': c.product.id,
              'qty': c.qty.toString(),
            })
        .toList();
    final resp = await api.requestJson(
      'POST',
      '/customer-portal/orders',
      body: <String, dynamic>{
        if (warehouseId != null && warehouseId.isNotEmpty) 'warehouse_id': warehouseId,
        'currency': currency,
        'lines': lines,
      },
    ) as Map<String, dynamic>;
    final created = PortalOrder.fromJson(resp);
    await clearCart();
    await Future.wait(<Future<void>>[loadSummary(), loadOrdersAndQuotes(), loadNotifications()]);
    return created;
  }

  Future<String> requestQuotationFromCart({String currency = 'USD'}) async {
    final lines = _cart
        .map((c) => <String, dynamic>{
              'product_id': c.product.id,
              'qty': c.qty.toString(),
            })
        .toList();
    final resp = await api.requestJson(
      'POST',
      '/customer-portal/quotations',
      body: <String, dynamic>{
        'currency': currency,
        'valid_days': 15,
        'lines': lines,
      },
    ) as Map<String, dynamic>;
    await clearCart();
    await Future.wait(<Future<void>>[loadSummary(), loadOrdersAndQuotes()]);
    return (resp['doc_no'] ?? '').toString();
  }

  Future<void> cancelOrder(String orderId, {String reason = 'Cancelled via Customer Mobile App'}) async {
    await api.requestJson(
      'POST',
      '/customer-portal/orders/$orderId/cancel',
      body: <String, dynamic>{'reason': reason},
    );
    await Future.wait(<Future<void>>[loadSummary(), loadOrdersAndQuotes()]);
  }

  Future<String> acceptQuotation(String quotationId) async {
    final resp = await api.requestJson('POST', '/customer-portal/quotations/$quotationId/accept')
        as Map<String, dynamic>;
    await Future.wait(<Future<void>>[loadSummary(), loadOrdersAndQuotes()]);
    return (resp['doc_no'] ?? '').toString();
  }

  Future<void> submitReturnRequest({
    String? invoiceId,
    required String productId,
    required double qty,
    required String reason,
  }) async {
    await api.requestJson(
      'POST',
      '/customer-portal/returns',
      body: <String, dynamic>{
        if (invoiceId != null && invoiceId.isNotEmpty) 'invoice_id': invoiceId,
        'reason': reason,
        'lines': <Map<String, dynamic>>[
          <String, dynamic>{'product_id': productId, 'qty_returned': qty.toString()},
        ],
      },
    );
    await loadOrdersAndQuotes();
  }

  Future<KhqrPayloadData> generateInvoiceKhqr(String invoiceId) async {
    final resp = await api.requestJson('POST', '/customer-portal/invoices/$invoiceId/khqr')
        as Map<String, dynamic>;
    return KhqrPayloadData.fromJson(resp);
  }

  Future<Map<String, dynamic>> confirmInvoiceKhqrPayment({
    required String invoiceId,
    required String khqrId,
  }) async {
    final resp = await api.requestJson(
      'POST',
      '/customer-portal/invoices/$invoiceId/pay-khqr',
      body: <String, dynamic>{'khqr_id': khqrId},
    ) as Map<String, dynamic>;
    await Future.wait(<Future<void>>[
      loadSummary(),
      loadInvoicesAndStatement(),
      loadProfileAndAddresses(),
      loadNotifications(),
    ]);
    return resp;
  }

  Future<void> updateProfile({
    required String nameEn,
    required String nameKm,
    String? phone,
    String? telegramId,
    String? vatTin,
    String? address,
  }) async {
    await api.requestJson(
      'PATCH',
      '/customer-portal/profile',
      body: <String, dynamic>{
        'name_en': nameEn,
        'name_km': nameKm,
        'phone': phone,
        'telegram_id': telegramId,
        'vat_tin': vatTin,
        'address': address,
      },
    );
    await Future.wait(<Future<void>>[loadProfileAndAddresses(), loadSummary()]);
  }

  Future<void> addAddress({
    required String addressKind,
    String? street,
    String? phum,
    String? sangkat,
    String? khan,
    required String province,
    String? phoneE164,
    bool isDefault = true,
  }) async {
    await api.requestJson(
      'POST',
      '/customer-portal/addresses',
      body: <String, dynamic>{
        'address_kind': addressKind,
        'street': street,
        'phum': phum,
        'sangkat': sangkat,
        'khan': khan,
        'province': province,
        'phone_e164': phoneE164,
        'is_default': isDefault,
      },
    );
    await loadProfileAndAddresses();
  }

  Future<void> deleteAddress(String addressId) async {
    await api.requestJson('DELETE', '/customer-portal/addresses/$addressId');
    await loadProfileAndAddresses();
  }
}
