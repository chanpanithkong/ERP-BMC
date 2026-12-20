import 'dart:convert';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:ict_bmc_customer/core/network/api_client.dart';
import 'package:ict_bmc_customer/core/state/app_controller.dart';
import 'package:ict_bmc_customer/core/storage/local_store.dart';
import 'package:ict_bmc_customer/main.dart';

void main() {
  MockClient buildMockBackend() {
    return MockClient((http.Request req) async {
      final path = req.url.path;

      if (path.endsWith('/auth/login') && req.method == 'POST') {
        final body = jsonDecode(req.body) as Map<String, dynamic>;
        final u = body['username_or_email'];
        if (u == 'admin') {
          return http.Response(
            jsonEncode({
              'access_token': 'staff-token',
              'user': {
                'id': 'u-admin',
                'username': 'admin',
                'email': 'admin@ictbmc.com',
                'full_name_en': 'System Owner',
                'full_name_km': 'ម្ចាស់ប្រព័ន្ធ',
                'company_id': 'c-1',
                'assigned_branch_ids': ['b-1'],
                'roles': ['COMPANY_ADMIN', 'BUSINESS_OWNER'],
                'permissions': ['*'],
              },
            }),
            200,
            headers: {'content-type': 'application/json; charset=utf-8'},
          );
        }
        if (u == 'customer') {
          return http.Response(
            jsonEncode({
              'access_token': 'cust-token',
              'user': {
                'id': 'u-cust',
                'username': 'customer',
                'email': 'customer@mekongdist.com',
                'full_name_en': 'Mekong Distribution Co., Ltd.',
                'full_name_km': 'ក្រុមហ៊ុន មេគង្គ ចែកចាយ',
                'company_id': 'c-1',
                'assigned_branch_ids': ['b-1'],
                'roles': ['CUSTOMER'],
                'permissions': ['customer_portal.*'],
              },
            }),
            200,
            headers: {'content-type': 'application/json; charset=utf-8'},
          );
        }
      }

      if (path.endsWith('/auth/logout')) {
        return http.Response(jsonEncode({'status': 'logged_out'}), 200);
      }

      if (path.endsWith('/customer-portal/summary')) {
        return http.Response(
          jsonEncode({
            'customer': {
              'id': 'cust-1',
              'customer_code': 'CUST-00001',
              'customer_type': 'CORPORATE',
              'name_en': 'Mekong Distribution Co., Ltd.',
              'name_km': 'ក្រុមហ៊ុន មេគង្គ ចែកចាយ',
              'payment_terms': 'NET_30',
              'credit_limit_base': '10000.0000',
              'credit_status': 'ACTIVE',
              'customer_tier': 'GOLD',
              'loyalty_points': '1250.00',
            },
            'khr_rate': 4050.0,
            'kpis': {
              'open_ar_usd': '1100.0000',
              'open_ar_khr': '4455000',
              'credit_limit_usd': '10000.0000',
              'available_credit_usd': '8900.0000',
              'total_spent_usd': '2200.0000',
              'active_orders_count': 1,
              'total_orders_count': 2,
              'unpaid_invoices_count': 1,
              'quotations_count': 1,
              'loyalty_points': '1250.00',
            },
            'ar_aging': {'current': '1100.0000', 'total': '1100.0000'},
            'monthly_spend': [
              {'month': '2026-12', 'ordered_usd': 2200.0, 'invoiced_usd': 1100.0, 'paid_usd': 1100.0},
            ],
            'recent_orders': [
              {
                'id': 'so-1',
                'doc_no': 'SO-2026-00001',
                'order_date': '2026-12-18',
                'currency': 'USD',
                'total_txn': '1100.0000',
                'total_base': '1100.0000',
                'status': 'CONFIRMED',
              }
            ],
            'open_invoices': [
              {
                'id': 'inv-1',
                'doc_no': 'INV-2026-00001',
                'invoice_date': '2026-12-18',
                'due_date': '2027-01-17',
                'currency': 'USD',
                'total_amount_txn': '1100.0000',
                'balance_due_txn': '1100.0000',
                'status': 'POSTED',
                'is_overdue': false,
              }
            ],
            'warehouses': [
              {'id': 'wh-1', 'code': 'WH-MAIN', 'name_en': 'Phnom Penh Main Warehouse', 'name_km': 'ឃ្លាំងកណ្តាលភ្នំពេញ'}
            ],
          }),
          200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      }

      if (path.contains('/customer-portal/catalog')) {
        return http.Response(
          jsonEncode({
            'khr_rate': 4050.0,
            'categories': [],
            'items': [
              {
                'id': 'p-1',
                'sku': 'LAP-001',
                'name_en': 'Enterprise Laptop Pro 14',
                'name_km': 'កុំព្យូទ័រយួរដៃ Pro 14',
                'uom_code': 'PCS',
                'sales_price_usd': '1000.0000',
                'sales_price_khr': '4050000',
                'tax_rate_pct': '10.000',
                'qty_available': '15.000000',
                'stock_status': 'IN_STOCK',
              }
            ],
          }),
          200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      }

      if (path.endsWith('/customer-portal/orders') ||
          path.endsWith('/customer-portal/quotations') ||
          path.endsWith('/customer-portal/returns') ||
          path.endsWith('/customer-portal/invoices') ||
          path.endsWith('/customer-portal/addresses') ||
          path.endsWith('/notifications')) {
        return http.Response(jsonEncode([]), 200);
      }

      if (path.endsWith('/customer-portal/statement')) {
        return http.Response(
          jsonEncode({
            'customer': {'id': 'cust-1', 'customer_code': 'CUST-00001', 'name_en': 'Mekong Distribution Co., Ltd.'},
            'khr_rate': 4050.0,
            'open_ar_balance_usd': '1100.0000',
            'open_ar_balance_khr': '4455000',
            'entries': [],
          }),
          200,
        );
      }

      if (path.endsWith('/customer-portal/profile')) {
        return http.Response(
          jsonEncode({
            'customer': {
              'id': 'cust-1',
              'customer_code': 'CUST-00001',
              'name_en': 'Mekong Distribution Co., Ltd.',
              'name_km': 'ក្រុមហ៊ុន មេគង្គ ចែកចាយ',
              'customer_tier': 'GOLD',
              'loyalty_points': '1250.00',
            },
            'company': {'code': 'ICT-BMC', 'legal_name_en': 'ICT BMC Enterprise Trading Co., Ltd.'},
            'loyalty_history': [],
          }),
          200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      }

      return http.Response(jsonEncode({}), 200);
    });
  }

  testWidgets('Blocks staff roles and allows CUSTOMER role into Customer Portal Shell', (WidgetTester tester) async {
    final controller = AppController(
      store: LocalStore.memory(),
      apiClient: CustomerApiClient(
        baseUrl: 'http://testserver/api/v1',
        httpClient: buildMockBackend(),
      ),
    );
    await controller.bootstrap();

    await tester.pumpWidget(IctBmcCustomerApp(controller: controller));
    await tester.pumpAndSettle();

    expect(find.text('CUSTOMER ROLE ONLY'), findsOneWidget);

    // 1. Attempting to sign in with staff `admin` account is strictly blocked
    await tester.ensureVisible(find.byKey(const Key('login_username_field')));
    await tester.enterText(find.byKey(const Key('login_username_field')), 'admin');
    await tester.enterText(find.byKey(const Key('login_password_field')), 'Admin@2026!');
    await tester.ensureVisible(find.byKey(const Key('login_submit_btn')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('login_submit_btn')));
    await tester.pumpAndSettle();

    expect(controller.isAuthenticated, isFalse);
    expect(find.textContaining('Access Denied'), findsOneWidget);

    // 2. Tap Quick Demo Customer card -> Sign in with `customer` role succeeds
    await tester.ensureVisible(find.byKey(const Key('demo_customer_fill_btn')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('demo_customer_fill_btn')));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.byKey(const Key('login_submit_btn')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('login_submit_btn')));
    await tester.pumpAndSettle();

    expect(controller.isAuthenticated, isTrue);
    expect(find.textContaining('Mekong Distribution Co., Ltd.'), findsWidgets);
    expect(find.textContaining('\$1,100.00'), findsWidgets);

    // 3. Switch to Khmer locale and verify bilingual UI rendering
    await controller.setLocale('km');
    await tester.pumpAndSettle();
    expect(find.textContaining('ក្រុមហ៊ុន មេគង្គ ចែកចាយ'), findsWidgets);

    // 4. Navigate to Catalog tab and add product to Cart
    controller.setTab(1);
    await tester.pumpAndSettle();
    expect(find.textContaining('LAP-001'), findsOneWidget);
  });
}
