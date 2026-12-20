# ICT BMC SME-ERP — Customer Mobile App (`mobile/`)

Flutter mobile & web/desktop client built **exclusively for the `CUSTOMER` role**, matching the visual design system, bilingual English/Khmer (`en` / `km`) localization, dual currency (`USD` / `KHR`), and workflows of `frontend/` (Next.js Web ERP).

## Key Features
- **Customer-Role-Only Gate:** Authenticates against `/api/v1/auth/login` and `/api/v1/customer-portal/register`. Staff accounts (`admin`, `finance`, `accountant`, `cashier`, `payroll`) are blocked on the mobile client and cannot access `/api/v1/customer-portal/*`.
- **Web-Matched Design System:** Deep Emerald primary with Gold brand accent dot, **Light & Dark themes**, **6 switchable accent palettes** (`emerald`, `blue`, `violet`, `amber`, `rose`, `slate`), **4 text scale presets** (`SM`, `MD`, `LG`, `XL`), and Khmer Unicode anti-clipping line-height.
- **Executive Customer Dashboard:** Open AR Balance (`USD` & `KHR`), Available Credit & Limit, Active Orders, Loyalty Rewards, Monthly Purchase/Payment Chart, and AR Aging Donut Chart.
- **Catalog & Cart Checkout:** Live stock status (`IN_STOCK`, `LOW_STOCK`, `AVAILABLE_TO_ORDER`, `SERVICE`), category filters, 10% Cambodia VAT breakdown, and 1-tap **Sales Order** or **Quotation** submission (with confidential cost fields stripped).
- **Orders, Quotations & Returns:** Order line fulfillment tracking, self-service draft order cancellation, 1-tap Quotation acceptance → Sales Order conversion, `PR-03` Return requests, and interactive **Document Chatter**.
- **Tax Invoices, Bakong KHQR & Statement:** Generate EMVCo **Bakong KHQR** codes for open Tax Invoices, settle payments with automated balanced AR Receipts (`PAY-xxxx`), preview Bilingual GDT Tax Invoices, and inspect running-balance Account Statements.
- **Profile, Cambodia Addresses & MFA Security:** Manage structured Cambodia addresses (`Phum`, `Sangkat`, `Khan`, `Province`, `+855`), TOTP 2FA enrollment, password change, active refresh sessions, and login audit trail.

## Demo Customer Credentials
| Username | Password | Role | Linked Customer |
| --- | --- | --- | --- |
| `customer` | `Customer@2026!` | `CUSTOMER` | `CUST-00001` — Mekong Distribution Co., Ltd. (`GOLD`) |

## Quick Start
1. Ensure the FastAPI backend is running on port `8000`:
   ```powershell
   cd ..\backend
   .\.venv\Scripts\uvicorn app.main:app --reload --port 8000
   ```
2. Run the Flutter Customer App:
   ```powershell
   cd ..\mobile
   flutter pub get
   flutter run -d chrome      # or -d windows / -d android
   ```
   *(Android Emulator defaults to `http://10.0.2.2:8000/api/v1`; Desktop/Web/iOS defaults to `http://127.0.0.1:8000/api/v1`. Tap the server icon on the Sign-In screen to point to any LAN/cloud API URL.)*
