import 'package:intl/intl.dart';

/// Bilingual EN/KM localization dictionary & currency formatters aligned with `frontend/messages/{en,km}.json`.
class ErpStrings {
  const ErpStrings(this.localeCode);

  final String localeCode;
  bool get isKm => localeCode == 'km';

  String tr(String key) {
    final table = isKm ? _km : _en;
    return table[key] ?? _en[key] ?? key;
  }

  String statusLabel(String rawStatus) {
    final up = rawStatus.trim().toUpperCase();
    final key = 'status.$up';
    final table = isKm ? _km : _en;
    return table[key] ?? _en[key] ?? up.replaceAll('_', ' ');
  }

  static final NumberFormat _usdFmt = NumberFormat('#,##0.00', 'en_US');
  static final NumberFormat _khrFmt = NumberFormat('#,##0', 'en_US');

  static String formatUsd(num? value) {
    return '\$${_usdFmt.format(value ?? 0)}';
  }

  static String formatKhr(num? value) {
    return '${_khrFmt.format((value ?? 0).round())} ៛';
  }

  static double parseNum(dynamic raw) {
    if (raw == null) return 0;
    if (raw is num) return raw.toDouble();
    return double.tryParse(raw.toString()) ?? 0;
  }

  static String formatDual(dynamic usdRaw, double khrRate) {
    final usd = parseNum(usdRaw);
    final khr = (usd * khrRate / 100).round() * 100;
    return '${formatUsd(usd)} · ${formatKhr(khr)}';
  }

  String greetingForHour(int hour) {
    if (hour < 12) return tr('dashboard.morning');
    if (hour < 18) return tr('dashboard.afternoon');
    return tr('dashboard.evening');
  }

  static const Map<String, String> _en = <String, String>{
    'app.name': 'ICT BMC SME-ERP',
    'app.portalSub': 'Customer Portal · Cambodia',
    'app.tagline': 'B2B & Retail Customer Self-Service Portal',
    'app.searchHint': 'Search SKUs, SO-, INV-, QT-...',
    'app.logout': 'Sign Out',
    'app.refresh': 'Refresh',
    'app.cancel': 'Cancel',
    'app.close': 'Close',
    'app.save': 'Save Changes',
    'app.submit': 'Submit',
    'app.noRecords': 'No records found',

    // Navigation
    'nav.overview': 'Overview',
    'nav.catalog': 'Catalog',
    'nav.orders': 'Orders',
    'nav.invoices': 'Invoices',
    'nav.account': 'Account',

    // Auth & Customer Role Gate
    'auth.signInTab': 'Customer Sign In',
    'auth.registerTab': 'New Customer',
    'auth.welcome': 'Customer Portal',
    'auth.subtitle': 'Sign in with your Customer account to browse products, place orders, and pay via Bakong KHQR.',
    'auth.heroTitle': 'Order products, track deliveries, and pay Tax Invoices in USD or KHR.',
    'auth.heroFooter': 'ICTBMC-ERP-SRS-2026-001 · Customer Role Only · Bilingual EN / ខ្មែរ',
    'auth.feat1Title': 'Live Catalog & Dual USD / KHR Pricing',
    'auth.feat1Text': 'Real-time warehouse stock status, UoM pricing, and instant Sales Order or Quotation checkout.',
    'auth.feat2Title': 'Cambodia Bakong KHQR Settlement',
    'auth.feat2Text': 'Scan or pay open Tax Invoices directly in USD or KHR with automated Official Receipts.',
    'auth.feat3Title': 'Bilingual GDT Tax Invoices & Statements',
    'auth.feat3Text': 'Inspect line-by-line VAT invoices, credit utilization, loyalty points, and Document Chatter.',
    'auth.username': 'Username or Email',
    'auth.password': 'Password',
    'auth.totp': 'TOTP 2FA Code (optional)',
    'auth.signInBtn': 'Sign In as Customer',
    'auth.registerBtn': 'Create Customer Account',
    'auth.quickDemo': 'Quick Demo Customer',
    'auth.demoDesc': 'Tap to fill seeded Mekong Distribution customer credentials:',
    'auth.customerOnlyBadge': 'CUSTOMER ROLE ONLY',
    'auth.customerOnlyNotice': 'Staff accounts (Admin, Finance, Cashier, HR) use the ERP Web Portal. Only CUSTOMER role accounts are permitted in this mobile app.',
    'auth.roleDenied': 'Access Denied: This mobile app is strictly for CUSTOMER role accounts only. Please sign in to the Web ERP for staff operations.',
    'auth.serverUrl': 'API Server URL',
    'auth.fullNameEn': 'Full Name / Contact (English)',
    'auth.fullNameKm': 'Full Name (ខ្មែរ - optional)',
    'auth.companyName': 'Company / Shop Name',
    'auth.phone': 'Phone (+855)',
    'auth.vatTin': 'Cambodia VAT TIN (optional)',
    'auth.address': 'Street / Delivery Address',
    'auth.pwPolicyHint': 'Min 12 chars with uppercase, lowercase, number & symbol (e.g. Customer@2026!).',

    // Shell Display Preferences
    'shell.display': 'Display & Appearance',
    'shell.theme': 'Theme',
    'shell.light': 'Light',
    'shell.dark': 'Dark',
    'shell.accent': 'Accent Palette',
    'shell.textSize': 'Text Scale',
    'shell.notifications': 'Notifications',
    'shell.noNotifications': 'You are all caught up.',

    // Dashboard
    'dashboard.title': 'Customer Overview',
    'dashboard.morning': 'Good morning',
    'dashboard.afternoon': 'Good afternoon',
    'dashboard.evening': 'Good evening',
    'dashboard.openBalance': 'Open Balance (AR)',
    'dashboard.openBalanceHint': 'Unpaid posted Tax Invoices',
    'dashboard.availCredit': 'Available Credit',
    'dashboard.creditLimit': 'Credit Limit',
    'dashboard.activeOrders': 'Active Orders',
    'dashboard.totalOrders': 'Total Orders',
    'dashboard.loyaltyPoints': 'Loyalty Rewards',
    'dashboard.tier': 'Customer Tier',
    'dashboard.quickShop': 'Browse Catalog',
    'dashboard.quickOrders': 'My Orders',
    'dashboard.quickPay': 'Pay Invoices',
    'dashboard.quickStatement': 'Statement',
    'dashboard.needsAttention': 'Needs Attention',
    'dashboard.unpaidInvoices': 'open invoices awaiting payment',
    'dashboard.spendTitle': 'Purchase & Payment Activity',
    'dashboard.spendDesc': 'Monthly ordered, invoiced & settled totals (USD)',
    'dashboard.agingTitle': 'Account Aging Breakdown',
    'dashboard.agingDesc': 'Open receivable buckets by due date',
    'dashboard.recentOrders': 'Recent Sales Orders',
    'dashboard.openInvoicesList': 'Open Tax Invoices',

    // Catalog & Cart
    'catalog.title': 'Product Catalog',
    'catalog.desc': 'Live ICT BMC merchandise catalog with 10% Cambodia VAT & dual currency pricing',
    'catalog.allCategories': 'All Categories',
    'catalog.addToCart': 'Add to Cart',
    'catalog.inCart': 'in cart',
    'catalog.cartTitle': 'Shopping Cart & Checkout',
    'catalog.emptyCart': 'Your cart is empty. Add products from the catalog.',
    'catalog.fulfillmentWh': 'Fulfillment Warehouse',
    'catalog.currency': 'Order Currency',
    'catalog.subtotal': 'Subtotal (excl. VAT)',
    'catalog.vat10': 'Cambodia VAT (10%)',
    'catalog.grandTotal': 'Grand Total',
    'catalog.placeOrder': 'Place Sales Order',
    'catalog.requestQuote': 'Request Quotation',
    'catalog.orderPlaced': 'Sales Order submitted successfully!',
    'catalog.quoteRequested': 'Quotation created successfully!',

    // Orders, Quotations & Returns
    'orders.title': 'Orders, Quotes & Returns',
    'orders.tabOrders': 'Sales Orders',
    'orders.tabQuotes': 'Quotations',
    'orders.tabReturns': 'Returns',
    'orders.acceptQuote': 'Accept → Create Order',
    'orders.cancelOrder': 'Cancel Order',
    'orders.chatter': 'Chatter & Notes',
    'orders.requestReturn': 'Request Return',
    'orders.deliveries': 'Delivery Shipments',
    'orders.lineItems': 'Document Line Items',

    // Invoices, KHQR & Statement
    'invoices.title': 'Tax Invoices & Statement',
    'invoices.tabInvoices': 'Tax Invoices',
    'invoices.tabStatement': 'Account Statement',
    'invoices.payKhqr': 'Pay KHQR',
    'invoices.viewPdf': 'Tax Invoice',
    'invoices.balanceDue': 'Balance Due',
    'invoices.paidAmount': 'Paid',
    'invoices.dueDate': 'Due Date',
    'invoices.khqrTitle': 'Bakong KHQR Payment',
    'invoices.khqrScanHint': 'Scan with Bakong App, ABA Mobile, ACLEDA, or any KHQR member bank.',
    'invoices.confirmKhqrBtn': 'Confirm Bakong KHQR Settlement',
    'invoices.paymentSuccess': 'KHQR payment confirmed & Official Receipt posted!',
    'invoices.runningBal': 'Running Balance',

    // Account, Addresses & Security
    'account.title': 'Customer Profile & Security',
    'account.tabProfile': 'Profile',
    'account.tabAddresses': 'Addresses',
    'account.tabSecurity': 'Security & MFA',
    'account.addAddress': 'Add Cambodia Address',
    'account.phum': 'Phum / Village',
    'account.sangkat': 'Sangkat / Commune',
    'account.khan': 'Khan / District',
    'account.province': 'Province / City',
    'account.changePw': 'Change Password',
    'account.currentPw': 'Current Password',
    'account.newPw': 'New Password (12+ chars)',
    'account.mfaTitle': 'Two-Factor Authentication (TOTP 2FA)',
    'account.enrollMfa': 'Generate TOTP Secret',
    'account.verifyMfa': 'Activate 2FA',
    'account.sessionsTitle': 'Active Sign-In Sessions',
    'account.loginHistory': 'Recent Authentication Audit',
    'account.revoke': 'Revoke',

    // Statuses
    'status.ACTIVE': 'Active',
    'status.DRAFT': 'Draft',
    'status.CONFIRMED': 'Confirmed',
    'status.PARTIALLY_DELIVERED': 'Partially Delivered',
    'status.DELIVERED': 'Delivered',
    'status.COMPLETED': 'Completed',
    'status.POSTED': 'Posted',
    'status.PARTIALLY_PAID': 'Partially Paid',
    'status.PAID': 'Paid',
    'status.CREDIT_HOLD': 'Credit Hold',
    'status.CANCELLED': 'Cancelled',
    'status.CONVERTED': 'Converted',
    'status.IN_STOCK': 'In Stock',
    'status.LOW_STOCK': 'Low Stock',
    'status.AVAILABLE_TO_ORDER': 'Available to Order',
    'status.SERVICE': 'Service',
    'status.OVERDUE': 'Overdue',
  };

  static const Map<String, String> _km = <String, String>{
    'app.name': 'ប្រព័ន្ធ ICT BMC SME-ERP',
    'app.portalSub': 'ផតថលអតិថិជន · កម្ពុជា',
    'app.tagline': 'កម្មវិធីសេវាខ្លួនឯងសម្រាប់អតិថិជន',
    'app.searchHint': 'ស្វែងរកកូដទំនិញ SO-, INV-, QT-...',
    'app.logout': 'ចាកចេញ',
    'app.refresh': 'ផ្ទុកឡើងវិញ',
    'app.cancel': 'បោះបង់',
    'app.close': 'បិទ',
    'app.save': 'រក្សាទុក',
    'app.submit': 'បញ្ជូន',
    'app.noRecords': 'មិនមានទិន្នន័យទេ',

    // Navigation
    'nav.overview': 'ទិដ្ឋភាពទូទៅ',
    'nav.catalog': 'ទំនិញ',
    'nav.orders': 'ការបញ្ជាទិញ',
    'nav.invoices': 'វិក្កយបត្រ',
    'nav.account': 'គណនី',

    // Auth & Customer Role Gate
    'auth.signInTab': 'ចូលគណនីអតិថិជន',
    'auth.registerTab': 'ចុះឈ្មោះអតិថិជនថ្មី',
    'auth.welcome': 'ផតថលអតិថិជន',
    'auth.subtitle': 'ចូលប្រើដោយគណនីអតិថិជន ដើម្បីមើលទំនិញ បញ្ជាទិញ និងទូទាត់តាម Bakong KHQR។',
    'auth.heroTitle': 'បញ្ជាទិញទំនិញ តាមដានការដឹកជញ្ជូន និងទូទាត់វិក្កយបត្រអាករជា USD ឬ KHR។',
    'auth.heroFooter': 'ICTBMC-ERP-SRS-2026-001 · សម្រាប់តួនាទីអតិថិជនប៉ុណ្ណោះ · អង់គ្លេស / ខ្មែរ',
    'auth.feat1Title': 'បញ្ជីទំនិញផ្ទាល់ និងតម្លៃពីររូបិយប័ណ្ណ USD / KHR',
    'auth.feat1Text': 'ពិនិត្យស្តុកក្នុងឃ្លាំងផ្ទាល់ និងបញ្ជាទិញ ឬស្នើសុំសម្រង់តម្លៃភ្លាមៗ។',
    'auth.feat2Title': 'ការទូទាត់ប្រាក់តាម Bakong KHQR កម្ពុជា',
    'auth.feat2Text': 'ស្កេនទូទាត់វិក្កយបត្រអាករជាដុល្លារ ឬរៀល ជាមួយបង្កាន់ដៃទទួលប្រាក់ស្វ័យប្រវត្តិ។',
    'auth.feat3Title': 'វិក្កយបត្រអាករពីរភាសា និងរបាយការណ៍គណនី',
    'auth.feat3Text': 'ពិនិត្យវិក្កយបត្រ VAT ឥណទានអតិថិជន ពិន្ទុសន្សំ និងកំណត់ត្រាឯកសារ។',
    'auth.username': 'ឈ្មោះអ្នកប្រើ ឬ អ៊ីមែល',
    'auth.password': 'ពាក្យសម្ងាត់',
    'auth.totp': 'លេខកូដ MFA 2FA (ប្រសិនបើបើក)',
    'auth.signInBtn': 'ចូលប្រព័ន្ធជាអតិថិជន',
    'auth.registerBtn': 'បង្កើតគណនីអតិថិជន',
    'auth.quickDemo': 'គណនីអតិថិជនសាកល្បងរហ័ស',
    'auth.demoDesc': 'ចុចដើម្បីបំពេញគណនីអតិថិជនសាកល្បង (ក្រុមហ៊ុន មេគង្គ ចែកចាយ)៖',
    'auth.customerOnlyBadge': 'សម្រាប់អតិថិជនប៉ុណ្ណោះ',
    'auth.customerOnlyNotice': 'គណនីបុគ្គលិក (Admin, Finance, Cashier, HR) ត្រូវប្រើប្រាស់ប្រព័ន្ធ Web ERP។ កម្មវិធីទូរស័ព្ទនេះអនុញ្ញាតតែតួនាទី CUSTOMER ប៉ុណ្ណោះ។',
    'auth.roleDenied': 'បដិសេធការចូលប្រើ៖ កម្មវិធីទូរស័ព្ទនេះសម្រាប់តែគណនីតួនាទីអតិថិជន (CUSTOMER) ប៉ុណ្ណោះ។ សូមប្រើ Web ERP សម្រាប់បុគ្គលិក។',
    'auth.serverUrl': 'អាសយដ្ឋានម៉ាស៊ីនមេ API',
    'auth.fullNameEn': 'ឈ្មោះពេញ (អង់គ្លេស)',
    'auth.fullNameKm': 'ឈ្មោះពេញ (ភាសាខ្មែរ)',
    'auth.companyName': 'ឈ្មោះក្រុមហ៊ុន / ហាង',
    'auth.phone': 'លេខទូរស័ព្ទ (+855)',
    'auth.vatTin': 'លេខអត្តសញ្ញាណកម្មសារពើពន្ធ VAT TIN',
    'auth.address': 'អាសយដ្ឋានដឹកជញ្ជូន',
    'auth.pwPolicyHint': 'យ៉ាងតិច ១២ តួអក្សរ មានអក្សរធំ អក្សរតូច លេខ និងនិមិត្តសញ្ញា។',

    // Shell Display Preferences
    'shell.display': 'ការបង្ហាញ និងរូបរាង',
    'shell.theme': 'ផ្ទៃពណ៌',
    'shell.light': 'ភ្លឺ',
    'shell.dark': 'ងងឹត',
    'shell.accent': 'ពណ៌សង្កត់',
    'shell.textSize': 'ទំហំអក្សរ',
    'shell.notifications': 'ការជូនដំណឹង',
    'shell.noNotifications': 'មិនមានការជូនដំណឹងថ្មីទេ។',

    // Dashboard
    'dashboard.title': 'ទិដ្ឋភាពទូទៅអតិថិជន',
    'dashboard.morning': 'អរុណសួស្តី',
    'dashboard.afternoon': 'ទិវាសួស្តី',
    'dashboard.evening': 'សាយ័ណ្ហសួស្តី',
    'dashboard.openBalance': 'សមតុល្យនៅជំពាក់ (AR)',
    'dashboard.openBalanceHint': 'វិក្កយបត្រអាករដែលមិនទាន់ទូទាត់',
    'dashboard.availCredit': 'ឥណទានអាចប្រើបាន',
    'dashboard.creditLimit': 'ពិដានឥណទាន',
    'dashboard.activeOrders': 'ការបញ្ជាទិញកំពុងដំណើរការ',
    'dashboard.totalOrders': 'ការបញ្ជាទិញសរុប',
    'dashboard.loyaltyPoints': 'ពិន្ទុសន្សំអតិថិជន',
    'dashboard.tier': 'លំដាប់អតិថិជន',
    'dashboard.quickShop': 'មើលទំនិញ',
    'dashboard.quickOrders': 'ការបញ្ជាទិញ',
    'dashboard.quickPay': 'ទូទាត់វិក្កយបត្រ',
    'dashboard.quickStatement': 'របាយការណ៍គណនី',
    'dashboard.needsAttention': 'ត្រូវការពិនិត្យ',
    'dashboard.unpaidInvoices': 'វិក្កយបត្រមិនទាន់ទូទាត់',
    'dashboard.spendTitle': 'សកម្មភាពទិញ និងការទូទាត់ប្រាក់',
    'dashboard.spendDesc': 'សរុបប្រចាំខែនៃការបញ្ជាទិញ វិក្កយបត្រ និងការទូទាត់ (USD)',
    'dashboard.agingTitle': 'អាយុកាលបំណុលវិក្កយបត្រ',
    'dashboard.agingDesc': 'បែងចែកតាមថ្ងៃផុតកំណត់ទូទាត់',
    'dashboard.recentOrders': 'ការបញ្ជាទិញថ្មីៗ',
    'dashboard.openInvoicesList': 'វិក្កយបត្រមិនទាន់ទូទាត់',

    // Catalog & Cart
    'catalog.title': 'បញ្ជីផលិតផល និងទំនិញ',
    'catalog.desc': 'បញ្ជីទំនិញផ្លូវការ ICT BMC រួមបញ្ចូលអាករ VAT ១០% និងតម្លៃ USD / KHR',
    'catalog.allCategories': 'គ្រប់ប្រភេទទំនិញ',
    'catalog.addToCart': 'ដាក់ចូលកន្ត្រក',
    'catalog.inCart': 'ក្នុងកន្ត្រក',
    'catalog.cartTitle': 'កន្ត្រកទំនិញ និងការបញ្ជាទិញ',
    'catalog.emptyCart': 'កន្ត្រកទំនិញទទេ។ សូមជ្រើសរើសទំនិញពីបញ្ជី។',
    'catalog.fulfillmentWh': 'ឃ្លាំងផ្គត់ផ្គង់ទំនិញ',
    'catalog.currency': 'រូបិយប័ណ្ណបញ្ជាទិញ',
    'catalog.subtotal': 'សរុបមុនអាករ',
    'catalog.vat10': 'អាករលើតម្លៃបន្ថែម VAT (១០%)',
    'catalog.grandTotal': 'សរុបរួមទាំងអស់',
    'catalog.placeOrder': 'បញ្ជូនការបញ្ជាទិញ',
    'catalog.requestQuote': 'ស្នើសុំសម្រង់តម្លៃ',
    'catalog.orderPlaced': 'ការបញ្ជាទិញត្រូវបានបញ្ជូនដោយជោគជ័យ!',
    'catalog.quoteRequested': 'សម្រង់តម្លៃត្រូវបានបង្កើតដោយជោគជ័យ!',

    // Orders, Quotations & Returns
    'orders.title': 'ការបញ្ជាទិញ សម្រង់តម្លៃ និងបង្វិលទំនិញ',
    'orders.tabOrders': 'ការបញ្ជាទិញ',
    'orders.tabQuotes': 'សម្រង់តម្លៃ',
    'orders.tabReturns': 'បង្វិលទំនិញ',
    'orders.acceptQuote': 'យល់ព្រម → បង្កើតការបញ្ជាទិញ',
    'orders.cancelOrder': 'បោះបង់ការបញ្ជាទិញ',
    'orders.chatter': 'សន្ទនាឯកសារ',
    'orders.requestReturn': 'ស្នើសុំបង្វិលទំនិញ',
    'orders.deliveries': 'ការដឹកជញ្ជូន',
    'orders.lineItems': 'បញ្ជីមុខទំនិញ',

    // Invoices, KHQR & Statement
    'invoices.title': 'វិក្កយបត្រអាករ និងរបាយការណ៍គណនី',
    'invoices.tabInvoices': 'វិក្កយបត្រអាករ',
    'invoices.tabStatement': 'របាយការណ៍គណនី',
    'invoices.payKhqr': 'ទូទាត់ KHQR',
    'invoices.viewPdf': 'វិក្កយបត្រ',
    'invoices.balanceDue': 'សមតុល្យត្រូវបង់',
    'invoices.paidAmount': 'បានបង់',
    'invoices.dueDate': 'ថ្ងៃផុតកំណត់',
    'invoices.khqrTitle': 'ការទូទាត់តាម Bakong KHQR',
    'invoices.khqrScanHint': 'ស្កេនជាមួយកម្មវិធី Bakong, ABA Mobile, ACLEDA ឬធនាគារសមាជិក KHQR។',
    'invoices.confirmKhqrBtn': 'បញ្ជាក់ការទូទាត់ Bakong KHQR',
    'invoices.paymentSuccess': 'ការទូទាត់ KHQR បានជោគជ័យ និងចេញបង្កាន់ដៃផ្លូវការ!',
    'invoices.runningBal': 'សមតុល្យយោង',

    // Account, Addresses & Security
    'account.title': 'ព័ត៌មានអតិថិជន និងសុវត្ថិភាព',
    'account.tabProfile': 'ព័ត៌មានគណនី',
    'account.tabAddresses': 'អាសយដ្ឋាន',
    'account.tabSecurity': 'សុវត្ថិភាព & MFA',
    'account.addAddress': 'បន្ថែមអាសយដ្ឋាននៅកម្ពុជា',
    'account.phum': 'ភូមិ',
    'account.sangkat': 'ឃុំ / សង្កាត់',
    'account.khan': 'ស្រុក / ខណ្ឌ',
    'account.province': 'រាជធានី / ខេត្ត',
    'account.changePw': 'ផ្លាស់ប្តូរពាក្យសម្ងាត់',
    'account.currentPw': 'ពាក្យសម្ងាត់បច្ចុប្បន្ន',
    'account.newPw': 'ពាក្យសម្ងាត់ថ្មី (១២+ តួអក្សរ)',
    'account.mfaTitle': 'ការផ្ទៀងផ្ទាត់ពីរជាន់ (TOTP 2FA)',
    'account.enrollMfa': 'បង្កើតលេខសម្ងាត់ 2FA',
    'account.verifyMfa': 'បើកដំណើរការ 2FA',
    'account.sessionsTitle': 'ឧបករណ៍ដែលកំពុងចូលប្រើ',
    'account.loginHistory': 'ប្រវត្តិសវនកម្មនៃការចូលប្រព័ន្ធ',
    'account.revoke': 'បិទសិទ្ធិ',

    // Statuses
    'status.ACTIVE': 'សកម្ម',
    'status.DRAFT': 'ព្រាង',
    'status.CONFIRMED': 'បានបញ្ជាក់',
    'status.PARTIALLY_DELIVERED': 'ដឹកជញ្ជូនខ្លះ',
    'status.DELIVERED': 'បានដឹកជញ្ជូន',
    'status.COMPLETED': 'បានបញ្ចប់',
    'status.POSTED': 'បានកត់ត្រា',
    'status.PARTIALLY_PAID': 'ទូទាត់ខ្លះ',
    'status.PAID': 'បានទូទាត់',
    'status.CREDIT_HOLD': 'ផ្អាកឥណទាន',
    'status.CANCELLED': 'បានបោះបង់',
    'status.CONVERTED': 'បានបម្លែង',
    'status.IN_STOCK': 'មានក្នុងស្តុក',
    'status.LOW_STOCK': 'ស្តុកជិតអស់',
    'status.AVAILABLE_TO_ORDER': 'អាចកម្ម៉ង់បាន',
    'status.SERVICE': 'សេវាកម្ម',
    'status.OVERDUE': 'ហួសកំណត់',
  };
}
