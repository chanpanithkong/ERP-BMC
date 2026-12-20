class AuthUserSession {
  const AuthUserSession({
    required this.id,
    required this.username,
    required this.email,
    required this.fullNameEn,
    required this.fullNameKm,
    required this.companyId,
    required this.assignedBranchIds,
    required this.roles,
    required this.permissions,
    this.mfaEnabled = false,
  });

  factory AuthUserSession.fromJson(Map<String, dynamic> json) {
    return AuthUserSession(
      id: (json['id'] ?? '').toString(),
      username: (json['username'] ?? '').toString(),
      email: (json['email'] ?? '').toString(),
      fullNameEn: (json['full_name_en'] ?? '').toString(),
      fullNameKm: (json['full_name_km'] ?? '').toString(),
      companyId: (json['company_id'] ?? '').toString(),
      assignedBranchIds: ((json['assigned_branch_ids'] ?? json['branch_ids']) as List<dynamic>? ?? const [])
          .map((e) => e.toString())
          .toList(),
      roles: (json['roles'] as List<dynamic>? ?? const []).map((e) => e.toString()).toList(),
      permissions: (json['permissions'] as List<dynamic>? ?? const []).map((e) => e.toString()).toList(),
      mfaEnabled: json['mfa_enabled'] == true,
    );
  }

  final String id;
  final String username;
  final String email;
  final String fullNameEn;
  final String fullNameKm;
  final String companyId;
  final List<String> assignedBranchIds;
  final List<String> roles;
  final List<String> permissions;
  final bool mfaEnabled;

  bool get isCustomerRole => roles.any((r) => r.toUpperCase() == 'CUSTOMER');

  String displayName(bool isKm) => (isKm && fullNameKm.trim().isNotEmpty) ? fullNameKm : fullNameEn;

  Map<String, dynamic> toJson() => <String, dynamic>{
        'id': id,
        'username': username,
        'email': email,
        'full_name_en': fullNameEn,
        'full_name_km': fullNameKm,
        'company_id': companyId,
        'assigned_branch_ids': assignedBranchIds,
        'roles': roles,
        'permissions': permissions,
        'mfa_enabled': mfaEnabled,
      };
}

class CustomerProfile {
  const CustomerProfile({
    required this.id,
    required this.customerCode,
    required this.customerType,
    required this.nameEn,
    required this.nameKm,
    required this.paymentTerms,
    required this.creditLimitBase,
    required this.creditStatus,
    required this.customerTier,
    required this.loyaltyPoints,
    this.phone,
    this.email,
    this.telegramId,
    this.vatTin,
    this.address,
  });

  factory CustomerProfile.fromJson(Map<String, dynamic> json) {
    return CustomerProfile(
      id: (json['id'] ?? '').toString(),
      customerCode: (json['customer_code'] ?? '').toString(),
      customerType: (json['customer_type'] ?? 'CORPORATE').toString(),
      nameEn: (json['name_en'] ?? '').toString(),
      nameKm: (json['name_km'] ?? '').toString(),
      phone: json['phone']?.toString(),
      email: json['email']?.toString(),
      telegramId: json['telegram_id']?.toString(),
      vatTin: json['vat_tin']?.toString(),
      address: json['address']?.toString(),
      paymentTerms: (json['payment_terms'] ?? 'NET_30').toString(),
      creditLimitBase: double.tryParse((json['credit_limit_base'] ?? '0').toString()) ?? 0,
      creditStatus: (json['credit_status'] ?? 'ACTIVE').toString(),
      customerTier: (json['customer_tier'] ?? 'STANDARD').toString(),
      loyaltyPoints: double.tryParse((json['loyalty_points'] ?? '0').toString()) ?? 0,
    );
  }

  final String id;
  final String customerCode;
  final String customerType;
  final String nameEn;
  final String nameKm;
  final String? phone;
  final String? email;
  final String? telegramId;
  final String? vatTin;
  final String? address;
  final String paymentTerms;
  final double creditLimitBase;
  final String creditStatus;
  final String customerTier;
  final double loyaltyPoints;

  String displayName(bool isKm) => (isKm && nameKm.trim().isNotEmpty) ? nameKm : nameEn;
}

class WarehouseOption {
  const WarehouseOption({
    required this.id,
    required this.code,
    required this.nameEn,
    required this.nameKm,
  });

  factory WarehouseOption.fromJson(Map<String, dynamic> json) {
    return WarehouseOption(
      id: (json['id'] ?? '').toString(),
      code: (json['code'] ?? '').toString(),
      nameEn: (json['name_en'] ?? '').toString(),
      nameKm: (json['name_km'] ?? '').toString(),
    );
  }

  final String id;
  final String code;
  final String nameEn;
  final String nameKm;

  String displayName(bool isKm) => (isKm && nameKm.trim().isNotEmpty) ? nameKm : nameEn;
}

class MonthlySpendPoint {
  const MonthlySpendPoint({
    required this.month,
    required this.orderedUsd,
    required this.invoicedUsd,
    required this.paidUsd,
  });

  factory MonthlySpendPoint.fromJson(Map<String, dynamic> json) {
    return MonthlySpendPoint(
      month: (json['month'] ?? '').toString(),
      orderedUsd: (json['ordered_usd'] as num?)?.toDouble() ?? 0,
      invoicedUsd: (json['invoiced_usd'] as num?)?.toDouble() ?? 0,
      paidUsd: (json['paid_usd'] as num?)?.toDouble() ?? 0,
    );
  }

  final String month;
  final double orderedUsd;
  final double invoicedUsd;
  final double paidUsd;
}

class DashboardSummaryData {
  const DashboardSummaryData({
    required this.customer,
    required this.khrRate,
    required this.openArUsd,
    required this.openArKhr,
    required this.creditLimitUsd,
    required this.availableCreditUsd,
    required this.totalSpentUsd,
    required this.activeOrdersCount,
    required this.totalOrdersCount,
    required this.unpaidInvoicesCount,
    required this.quotationsCount,
    required this.loyaltyPoints,
    required this.arAging,
    required this.monthlySpend,
    required this.recentOrders,
    required this.openInvoices,
    required this.warehouses,
  });

  factory DashboardSummaryData.fromJson(Map<String, dynamic> json) {
    final kpis = (json['kpis'] as Map<String, dynamic>? ?? const {});
    final agingRaw = (json['ar_aging'] as Map<String, dynamic>? ?? const {});
    double p(dynamic v) => double.tryParse((v ?? '0').toString()) ?? 0;

    return DashboardSummaryData(
      customer: CustomerProfile.fromJson(json['customer'] as Map<String, dynamic>? ?? const {}),
      khrRate: (json['khr_rate'] as num?)?.toDouble() ?? 4050.0,
      openArUsd: p(kpis['open_ar_usd']),
      openArKhr: p(kpis['open_ar_khr']),
      creditLimitUsd: p(kpis['credit_limit_usd']),
      availableCreditUsd: p(kpis['available_credit_usd']),
      totalSpentUsd: p(kpis['total_spent_usd']),
      activeOrdersCount: (kpis['active_orders_count'] as num?)?.toInt() ?? 0,
      totalOrdersCount: (kpis['total_orders_count'] as num?)?.toInt() ?? 0,
      unpaidInvoicesCount: (kpis['unpaid_invoices_count'] as num?)?.toInt() ?? 0,
      quotationsCount: (kpis['quotations_count'] as num?)?.toInt() ?? 0,
      loyaltyPoints: p(kpis['loyalty_points']),
      arAging: agingRaw.map((k, v) => MapEntry(k, p(v))),
      monthlySpend: (json['monthly_spend'] as List<dynamic>? ?? const [])
          .map((e) => MonthlySpendPoint.fromJson(e as Map<String, dynamic>))
          .toList(),
      recentOrders: (json['recent_orders'] as List<dynamic>? ?? const [])
          .map((e) => PortalOrder.fromJson(e as Map<String, dynamic>))
          .toList(),
      openInvoices: (json['open_invoices'] as List<dynamic>? ?? const [])
          .map((e) => PortalInvoice.fromJson(e as Map<String, dynamic>))
          .toList(),
      warehouses: (json['warehouses'] as List<dynamic>? ?? const [])
          .map((e) => WarehouseOption.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }

  final CustomerProfile customer;
  final double khrRate;
  final double openArUsd;
  final double openArKhr;
  final double creditLimitUsd;
  final double availableCreditUsd;
  final double totalSpentUsd;
  final int activeOrdersCount;
  final int totalOrdersCount;
  final int unpaidInvoicesCount;
  final int quotationsCount;
  final double loyaltyPoints;
  final Map<String, double> arAging;
  final List<MonthlySpendPoint> monthlySpend;
  final List<PortalOrder> recentOrders;
  final List<PortalInvoice> openInvoices;
  final List<WarehouseOption> warehouses;
}

class CatalogCategory {
  const CatalogCategory({
    required this.id,
    required this.code,
    required this.nameEn,
    required this.nameKm,
  });

  factory CatalogCategory.fromJson(Map<String, dynamic> json) {
    return CatalogCategory(
      id: (json['id'] ?? '').toString(),
      code: (json['code'] ?? '').toString(),
      nameEn: (json['name_en'] ?? '').toString(),
      nameKm: (json['name_km'] ?? '').toString(),
    );
  }

  final String id;
  final String code;
  final String nameEn;
  final String nameKm;

  String displayName(bool isKm) => (isKm && nameKm.trim().isNotEmpty) ? nameKm : nameEn;
}

class CatalogProduct {
  const CatalogProduct({
    required this.id,
    required this.sku,
    required this.nameEn,
    required this.nameKm,
    required this.categoryNameEn,
    required this.categoryNameKm,
    required this.uomCode,
    required this.salesPriceUsd,
    required this.salesPriceKhr,
    required this.taxRatePct,
    required this.qtyAvailable,
    required this.stockStatus,
    this.barcode,
    this.categoryId,
    this.itemType = 'STOCKABLE',
  });

  factory CatalogProduct.fromJson(Map<String, dynamic> json) {
    double p(dynamic v) => double.tryParse((v ?? '0').toString()) ?? 0;
    return CatalogProduct(
      id: (json['id'] ?? '').toString(),
      sku: (json['sku'] ?? '').toString(),
      barcode: json['barcode']?.toString(),
      itemType: (json['item_type'] ?? 'STOCKABLE').toString(),
      nameEn: (json['name_en'] ?? '').toString(),
      nameKm: (json['name_km'] ?? '').toString(),
      categoryId: json['category_id']?.toString(),
      categoryNameEn: (json['category_name_en'] ?? 'General').toString(),
      categoryNameKm: (json['category_name_km'] ?? 'ទូទៅ').toString(),
      uomCode: (json['uom_code'] ?? 'PCS').toString(),
      salesPriceUsd: p(json['sales_price_usd'] ?? json['sales_price']),
      salesPriceKhr: p(json['sales_price_khr']),
      taxRatePct: p(json['tax_rate_pct'] ?? '10'),
      qtyAvailable: p(json['qty_available']),
      stockStatus: (json['stock_status'] ?? 'IN_STOCK').toString(),
    );
  }

  final String id;
  final String sku;
  final String? barcode;
  final String itemType;
  final String nameEn;
  final String nameKm;
  final String? categoryId;
  final String categoryNameEn;
  final String categoryNameKm;
  final String uomCode;
  final double salesPriceUsd;
  final double salesPriceKhr;
  final double taxRatePct;
  final double qtyAvailable;
  final String stockStatus;

  String displayName(bool isKm) => (isKm && nameKm.trim().isNotEmpty) ? nameKm : nameEn;
  String categoryDisplay(bool isKm) => (isKm && categoryNameKm.trim().isNotEmpty) ? categoryNameKm : categoryNameEn;

  Map<String, dynamic> toJson() => <String, dynamic>{
        'id': id,
        'sku': sku,
        'barcode': barcode,
        'item_type': itemType,
        'name_en': nameEn,
        'name_km': nameKm,
        'category_id': categoryId,
        'category_name_en': categoryNameEn,
        'category_name_km': categoryNameKm,
        'uom_code': uomCode,
        'sales_price_usd': salesPriceUsd,
        'sales_price_khr': salesPriceKhr,
        'tax_rate_pct': taxRatePct,
        'qty_available': qtyAvailable,
        'stock_status': stockStatus,
      };
}

class CartItem {
  const CartItem({required this.product, required this.qty});

  factory CartItem.fromJson(Map<String, dynamic> json) {
    return CartItem(
      product: CatalogProduct.fromJson(json['product'] as Map<String, dynamic>),
      qty: (json['qty'] as num?)?.toInt() ?? 1,
    );
  }

  final CatalogProduct product;
  final int qty;

  double get subtotalUsd => product.salesPriceUsd * qty;
  double get vatUsd => subtotalUsd * (product.taxRatePct / 100.0);
  double get totalUsd => subtotalUsd + vatUsd;

  CartItem copyWith({int? qty}) => CartItem(product: product, qty: qty ?? this.qty);

  Map<String, dynamic> toJson() => <String, dynamic>{
        'product': product.toJson(),
        'qty': qty,
      };
}

class PortalOrderLine {
  const PortalOrderLine({
    required this.id,
    required this.productId,
    required this.sku,
    required this.nameEn,
    required this.nameKm,
    required this.qtyOrdered,
    required this.qtyDelivered,
    required this.unitPriceTxn,
    required this.lineTotalTxn,
  });

  factory PortalOrderLine.fromJson(Map<String, dynamic> json) {
    double p(dynamic v) => double.tryParse((v ?? '0').toString()) ?? 0;
    return PortalOrderLine(
      id: (json['id'] ?? '').toString(),
      productId: (json['product_id'] ?? '').toString(),
      sku: (json['sku'] ?? 'SKU').toString(),
      nameEn: (json['name_en'] ?? '').toString(),
      nameKm: (json['name_km'] ?? '').toString(),
      qtyOrdered: p(json['qty_ordered'] ?? json['qty']),
      qtyDelivered: p(json['qty_delivered']),
      unitPriceTxn: p(json['unit_price_txn']),
      lineTotalTxn: p(json['line_total_txn']),
    );
  }

  final String id;
  final String productId;
  final String sku;
  final String nameEn;
  final String nameKm;
  final double qtyOrdered;
  final double qtyDelivered;
  final double unitPriceTxn;
  final double lineTotalTxn;

  String displayName(bool isKm) => (isKm && nameKm.trim().isNotEmpty) ? nameKm : nameEn;
}

class PortalDelivery {
  const PortalDelivery({
    required this.id,
    required this.docNo,
    required this.deliveryDate,
    required this.status,
  });

  factory PortalDelivery.fromJson(Map<String, dynamic> json) {
    return PortalDelivery(
      id: (json['id'] ?? '').toString(),
      docNo: (json['doc_no'] ?? '').toString(),
      deliveryDate: (json['delivery_date'] ?? '').toString(),
      status: (json['status'] ?? '').toString(),
    );
  }

  final String id;
  final String docNo;
  final String deliveryDate;
  final String status;
}

class PortalOrder {
  const PortalOrder({
    required this.id,
    required this.docNo,
    required this.orderDate,
    required this.currency,
    required this.subtotalTxn,
    required this.taxTxn,
    required this.totalTxn,
    required this.totalBase,
    required this.status,
    this.warehouseNameEn = '',
    this.warehouseNameKm = '',
    this.cancelReason,
    this.lines = const [],
    this.deliveries = const [],
  });

  factory PortalOrder.fromJson(Map<String, dynamic> json) {
    double p(dynamic v) => double.tryParse((v ?? '0').toString()) ?? 0;
    return PortalOrder(
      id: (json['id'] ?? '').toString(),
      docNo: (json['doc_no'] ?? '').toString(),
      orderDate: (json['order_date'] ?? '').toString(),
      currency: (json['currency'] ?? 'USD').toString(),
      subtotalTxn: p(json['subtotal_txn']),
      taxTxn: p(json['tax_txn']),
      totalTxn: p(json['total_txn']),
      totalBase: p(json['total_base'] ?? json['total_txn']),
      status: (json['status'] ?? 'DRAFT').toString(),
      warehouseNameEn: (json['warehouse_name_en'] ?? '').toString(),
      warehouseNameKm: (json['warehouse_name_km'] ?? '').toString(),
      cancelReason: json['cancel_reason']?.toString(),
      lines: (json['lines'] as List<dynamic>? ?? const [])
          .map((e) => PortalOrderLine.fromJson(e as Map<String, dynamic>))
          .toList(),
      deliveries: (json['deliveries'] as List<dynamic>? ?? const [])
          .map((e) => PortalDelivery.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }

  final String id;
  final String docNo;
  final String orderDate;
  final String currency;
  final double subtotalTxn;
  final double taxTxn;
  final double totalTxn;
  final double totalBase;
  final String status;
  final String warehouseNameEn;
  final String warehouseNameKm;
  final String? cancelReason;
  final List<PortalOrderLine> lines;
  final List<PortalDelivery> deliveries;

  bool get canCancel => status == 'DRAFT' || status == 'CREDIT_HOLD';
}

class PortalQuotation {
  const PortalQuotation({
    required this.id,
    required this.docNo,
    required this.quoteDate,
    required this.validUntil,
    required this.currency,
    required this.subtotalTxn,
    required this.taxTxn,
    required this.totalTxn,
    required this.status,
    this.lines = const [],
  });

  factory PortalQuotation.fromJson(Map<String, dynamic> json) {
    double p(dynamic v) => double.tryParse((v ?? '0').toString()) ?? 0;
    return PortalQuotation(
      id: (json['id'] ?? '').toString(),
      docNo: (json['doc_no'] ?? '').toString(),
      quoteDate: (json['quote_date'] ?? '').toString(),
      validUntil: (json['valid_until'] ?? '').toString(),
      currency: (json['currency'] ?? 'USD').toString(),
      subtotalTxn: p(json['subtotal_txn']),
      taxTxn: p(json['tax_txn']),
      totalTxn: p(json['total_txn']),
      status: (json['status'] ?? 'DRAFT').toString(),
      lines: (json['lines'] as List<dynamic>? ?? const [])
          .map((e) => PortalOrderLine.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }

  final String id;
  final String docNo;
  final String quoteDate;
  final String validUntil;
  final String currency;
  final double subtotalTxn;
  final double taxTxn;
  final double totalTxn;
  final String status;
  final List<PortalOrderLine> lines;

  bool get canAccept => status != 'CONVERTED' && status != 'CANCELLED' && status != 'EXPIRED';
}

class PortalInvoice {
  const PortalInvoice({
    required this.id,
    required this.docNo,
    required this.invoiceType,
    required this.invoiceDate,
    required this.dueDate,
    required this.currency,
    required this.subtotalTxn,
    required this.taxAmountTxn,
    required this.totalAmountTxn,
    required this.paidAmountTxn,
    required this.balanceDueTxn,
    required this.balanceDueKhr,
    required this.status,
    this.isOverdue = false,
    this.lines = const [],
  });

  factory PortalInvoice.fromJson(Map<String, dynamic> json) {
    double p(dynamic v) => double.tryParse((v ?? '0').toString()) ?? 0;
    return PortalInvoice(
      id: (json['id'] ?? '').toString(),
      docNo: (json['doc_no'] ?? '').toString(),
      invoiceType: (json['invoice_type'] ?? 'TAX_INVOICE').toString(),
      invoiceDate: (json['invoice_date'] ?? '').toString(),
      dueDate: (json['due_date'] ?? '').toString(),
      currency: (json['currency'] ?? 'USD').toString(),
      subtotalTxn: p(json['subtotal_txn']),
      taxAmountTxn: p(json['tax_amount_txn']),
      totalAmountTxn: p(json['total_amount_txn']),
      paidAmountTxn: p(json['paid_amount_txn']),
      balanceDueTxn: p(json['balance_due_txn']),
      balanceDueKhr: p(json['balance_due_khr']),
      status: (json['status'] ?? 'POSTED').toString(),
      isOverdue: json['is_overdue'] == true,
      lines: (json['lines'] as List<dynamic>? ?? const [])
          .map((e) => PortalOrderLine.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }

  final String id;
  final String docNo;
  final String invoiceType;
  final String invoiceDate;
  final String dueDate;
  final String currency;
  final double subtotalTxn;
  final double taxAmountTxn;
  final double totalAmountTxn;
  final double paidAmountTxn;
  final double balanceDueTxn;
  final double balanceDueKhr;
  final String status;
  final bool isOverdue;
  final List<PortalOrderLine> lines;

  bool get canPay => invoiceType == 'TAX_INVOICE' && balanceDueTxn > 0.001 && (status == 'POSTED' || status == 'PARTIALLY_PAID');
}

class KhqrPayloadData {
  const KhqrPayloadData({
    required this.khqrId,
    required this.invoiceId,
    required this.invoiceDocNo,
    required this.billNumber,
    required this.currencyCode,
    required this.amountTxn,
    required this.amountKhr,
    required this.qrPayload,
    required this.md5Hash,
    required this.status,
  });

  factory KhqrPayloadData.fromJson(Map<String, dynamic> json) {
    double p(dynamic v) => double.tryParse((v ?? '0').toString()) ?? 0;
    return KhqrPayloadData(
      khqrId: (json['khqr_id'] ?? '').toString(),
      invoiceId: (json['invoice_id'] ?? '').toString(),
      invoiceDocNo: (json['invoice_doc_no'] ?? '').toString(),
      billNumber: (json['bill_number'] ?? '').toString(),
      currencyCode: (json['currency_code'] ?? 'USD').toString(),
      amountTxn: p(json['amount_txn']),
      amountKhr: p(json['amount_khr']),
      qrPayload: (json['qr_payload'] ?? '').toString(),
      md5Hash: (json['md5_hash'] ?? '').toString(),
      status: (json['status'] ?? 'pending').toString(),
    );
  }

  final String khqrId;
  final String invoiceId;
  final String invoiceDocNo;
  final String billNumber;
  final String currencyCode;
  final double amountTxn;
  final double amountKhr;
  final String qrPayload;
  final String md5Hash;
  final String status;
}

class StatementEntry {
  const StatementEntry({
    required this.date,
    required this.docNo,
    required this.entryType,
    required this.debitUsd,
    required this.creditUsd,
    required this.runningBalanceUsd,
    required this.status,
    this.referenceNo,
  });

  factory StatementEntry.fromJson(Map<String, dynamic> json) {
    double p(dynamic v) => double.tryParse((v ?? '0').toString()) ?? 0;
    return StatementEntry(
      date: (json['date'] ?? '').toString(),
      docNo: (json['doc_no'] ?? '').toString(),
      entryType: (json['entry_type'] ?? 'TAX_INVOICE').toString(),
      debitUsd: p(json['debit_usd']),
      creditUsd: p(json['credit_usd']),
      runningBalanceUsd: p(json['running_balance_usd']),
      status: (json['status'] ?? 'POSTED').toString(),
      referenceNo: json['reference_no']?.toString(),
    );
  }

  final String date;
  final String docNo;
  final String entryType;
  final double debitUsd;
  final double creditUsd;
  final double runningBalanceUsd;
  final String status;
  final String? referenceNo;
}

class StatementData {
  const StatementData({
    required this.customer,
    required this.khrRate,
    required this.openArBalanceUsd,
    required this.openArBalanceKhr,
    required this.entries,
  });

  factory StatementData.fromJson(Map<String, dynamic> json) {
    double p(dynamic v) => double.tryParse((v ?? '0').toString()) ?? 0;
    return StatementData(
      customer: CustomerProfile.fromJson(json['customer'] as Map<String, dynamic>? ?? const {}),
      khrRate: (json['khr_rate'] as num?)?.toDouble() ?? 4050.0,
      openArBalanceUsd: p(json['open_ar_balance_usd']),
      openArBalanceKhr: p(json['open_ar_balance_khr']),
      entries: (json['entries'] as List<dynamic>? ?? const [])
          .map((e) => StatementEntry.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }

  final CustomerProfile customer;
  final double khrRate;
  final double openArBalanceUsd;
  final double openArBalanceKhr;
  final List<StatementEntry> entries;
}

class PortalReturn {
  const PortalReturn({
    required this.id,
    required this.docNo,
    required this.returnDate,
    required this.reason,
    required this.totalRefundTxn,
    required this.status,
  });

  factory PortalReturn.fromJson(Map<String, dynamic> json) {
    return PortalReturn(
      id: (json['id'] ?? '').toString(),
      docNo: (json['doc_no'] ?? '').toString(),
      returnDate: (json['return_date'] ?? '').toString(),
      reason: (json['reason'] ?? '').toString(),
      totalRefundTxn: double.tryParse((json['total_refund_txn'] ?? '0').toString()) ?? 0,
      status: (json['status'] ?? 'DRAFT').toString(),
    );
  }

  final String id;
  final String docNo;
  final String returnDate;
  final String reason;
  final double totalRefundTxn;
  final String status;
}

class CustomerAddress {
  const CustomerAddress({
    required this.id,
    required this.addressKind,
    required this.province,
    required this.isDefault,
    this.street,
    this.phum,
    this.sangkat,
    this.khan,
    this.phoneE164,
  });

  factory CustomerAddress.fromJson(Map<String, dynamic> json) {
    return CustomerAddress(
      id: (json['id'] ?? '').toString(),
      addressKind: (json['address_kind'] ?? 'SHIPPING').toString(),
      street: json['street']?.toString(),
      phum: json['phum']?.toString(),
      sangkat: json['sangkat']?.toString(),
      khan: json['khan']?.toString(),
      province: (json['province'] ?? 'Phnom Penh').toString(),
      phoneE164: json['phone_e164']?.toString(),
      isDefault: json['is_default'] == true,
    );
  }

  final String id;
  final String addressKind;
  final String? street;
  final String? phum;
  final String? sangkat;
  final String? khan;
  final String province;
  final String? phoneE164;
  final bool isDefault;

  String get formattedLine {
    final parts = <String>[
      if (street != null && street!.trim().isNotEmpty) street!.trim(),
      if (phum != null && phum!.trim().isNotEmpty) 'Phum ${phum!.trim()}',
      if (sangkat != null && sangkat!.trim().isNotEmpty) 'Sangkat ${sangkat!.trim()}',
      if (khan != null && khan!.trim().isNotEmpty) 'Khan ${khan!.trim()}',
      province,
    ];
    return parts.join(', ');
  }
}

class NotificationItem {
  const NotificationItem({
    required this.id,
    required this.title,
    required this.body,
    required this.isRead,
  });

  factory NotificationItem.fromJson(Map<String, dynamic> json) {
    return NotificationItem(
      id: (json['id'] ?? '').toString(),
      title: (json['title'] ?? 'Notification').toString(),
      body: (json['body'] ?? json['message'] ?? '').toString(),
      isRead: json['is_read'] == true,
    );
  }

  final String id;
  final String title;
  final String body;
  final bool isRead;
}

class ChatterNote {
  const ChatterNote({
    required this.id,
    required this.authorName,
    required this.messageType,
    required this.body,
    this.createdAt,
  });

  factory ChatterNote.fromJson(Map<String, dynamic> json) {
    return ChatterNote(
      id: (json['id'] ?? '').toString(),
      authorName: (json['author_name'] ?? '').toString(),
      messageType: (json['message_type'] ?? 'NOTE').toString(),
      body: (json['body'] ?? '').toString(),
      createdAt: json['created_at']?.toString(),
    );
  }

  final String id;
  final String authorName;
  final String messageType;
  final String body;
  final String? createdAt;
}

class ChatterAuditEntry {
  const ChatterAuditEntry({
    required this.id,
    required this.action,
    required this.entityType,
    this.createdAt,
  });

  factory ChatterAuditEntry.fromJson(Map<String, dynamic> json) {
    return ChatterAuditEntry(
      id: (json['id'] ?? '').toString(),
      action: (json['action'] ?? '').toString(),
      entityType: (json['entity_type'] ?? '').toString(),
      createdAt: json['created_at']?.toString(),
    );
  }

  final String id;
  final String action;
  final String entityType;
  final String? createdAt;
}

class ChatterFeed {
  const ChatterFeed({required this.notes, required this.auditTrail});

  factory ChatterFeed.fromJson(Map<String, dynamic> json) {
    return ChatterFeed(
      notes: (json['notes'] as List<dynamic>? ?? const [])
          .map((e) => ChatterNote.fromJson(e as Map<String, dynamic>))
          .toList(),
      auditTrail: (json['audit_trail'] as List<dynamic>? ?? const [])
          .map((e) => ChatterAuditEntry.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }

  final List<ChatterNote> notes;
  final List<ChatterAuditEntry> auditTrail;
}

class ActiveSessionItem {
  const ActiveSessionItem({
    required this.id,
    required this.ipAddress,
    required this.userAgent,
    required this.createdAt,
    required this.isCurrent,
    this.revokedAt,
  });

  factory ActiveSessionItem.fromJson(Map<String, dynamic> json) {
    return ActiveSessionItem(
      id: (json['id'] ?? '').toString(),
      ipAddress: (json['ip_address'] ?? '—').toString(),
      userAgent: (json['user_agent'] ?? '—').toString(),
      createdAt: (json['created_at'] ?? '').toString(),
      revokedAt: json['revoked_at']?.toString(),
      isCurrent: json['is_current'] == true,
    );
  }

  final String id;
  final String ipAddress;
  final String userAgent;
  final String createdAt;
  final String? revokedAt;
  final bool isCurrent;
}

class LoginHistoryItem {
  const LoginHistoryItem({
    required this.id,
    required this.action,
    required this.ipAddress,
    required this.userAgent,
    required this.createdAt,
  });

  factory LoginHistoryItem.fromJson(Map<String, dynamic> json) {
    return LoginHistoryItem(
      id: (json['id'] ?? '').toString(),
      action: (json['action'] ?? '').toString(),
      ipAddress: (json['ip_address'] ?? '—').toString(),
      userAgent: (json['user_agent'] ?? '—').toString(),
      createdAt: (json['created_at'] ?? '').toString(),
    );
  }

  final String id;
  final String action;
  final String ipAddress;
  final String userAgent;
  final String createdAt;
}
