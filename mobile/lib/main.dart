import 'package:material_ui/material_ui.dart';

import 'core/state/app_controller.dart';
import 'core/theme/erp_theme.dart';
import 'screens/account_screen.dart';
import 'screens/catalog_screen.dart';
import 'screens/dashboard_screen.dart';
import 'screens/invoices_screen.dart';
import 'screens/login_screen.dart';
import 'screens/orders_screen.dart';
import 'widgets/customer_shell.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final controller = AppController();
  await controller.bootstrap();
  runApp(IctBmcCustomerApp(controller: controller));
}

class IctBmcCustomerApp extends StatelessWidget {
  const IctBmcCustomerApp({super.key, required this.controller});

  final AppController controller;

  @override
  Widget build(BuildContext context) {
    return AppScope(
      controller: controller,
      child: AnimatedBuilder(
        animation: controller,
        builder: (context, _) {
          return MaterialApp(
            title: 'ICT BMC SME-ERP · Customer Portal',
            debugShowCheckedModeBanner: false,
            themeMode: controller.themeMode,
            theme: ErpTheme.build(
              brightness: Brightness.light,
              accent: controller.accent,
              isKm: controller.isKm,
            ),
            darkTheme: ErpTheme.build(
              brightness: Brightness.dark,
              accent: controller.accent,
              isKm: controller.isKm,
            ),
            locale: Locale(controller.localeCode),
            supportedLocales: const [Locale('en'), Locale('km')],
            localizationsDelegates: GlobalMaterialLocalizations.delegates,
            builder: (context, child) {
              final mq = MediaQuery.of(context);
              return MediaQuery(
                data: mq.copyWith(
                  textScaler: TextScaler.linear(controller.textSize.scale * (controller.isKm ? 1.03 : 1.0)),
                ),
                child: child ?? const SizedBox.shrink(),
              );
            },
            home: controller.isAuthenticated
                ? const _AuthenticatedCustomerHome()
                : const LoginScreen(),
          );
        },
      ),
    );
  }
}

class _AuthenticatedCustomerHome extends StatelessWidget {
  const _AuthenticatedCustomerHome();

  void _openCart(BuildContext context) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const CartCheckoutSheet(),
    );
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    late Widget page;
    switch (app.selectedTab) {
      case 1:
        page = CatalogScreen(onOpenCart: () => _openCart(context));
        break;
      case 2:
        page = const OrdersScreen();
        break;
      case 3:
        page = const InvoicesScreen();
        break;
      case 4:
        page = const AccountScreen();
        break;
      case 0:
      default:
        page = const DashboardScreen();
    }
    return CustomerShell(
      body: page,
      onOpenCart: () => _openCart(context),
    );
  }
}
