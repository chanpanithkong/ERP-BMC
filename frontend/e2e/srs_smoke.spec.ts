import { expect, test } from '@playwright/test';

test.describe('ICT BMC SME-ERP — GMS-BMC UI, NFR & SRS E2E Workflows', () => {
  test('login, Command Palette, Quick Create CRM Lead, RBAC Matrix, Dark Mode NFR, and KM locale', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/en/login');
    await expect(page.getByRole('heading', { name: /Welcome back/i })).toBeVisible();
    await expect(page.getByRole('link', { name: /Forgot password/i })).toBeVisible();

    await page.fill('input[name="username_or_email"]', 'admin');
    await page.fill('input[name="password"]', 'Admin@2026!');
    await page.locator('button[type="submit"]').click();

    await page.waitForURL(/\/en\/dashboard/, { timeout: 15000 });
    await expect(page.locator('body')).toContainText(/Dashboard|KPI|Revenue/i);

    // 1. Test Ctrl+K Modal Command Palette
    await page.getByRole('button', { name: /Open command search/i }).click();
    await expect(page.getByRole('dialog')).toContainText(/Command Palette/i);
    await page.keyboard.press('Escape');
    await expect(page.getByRole('dialog')).toHaveCount(0);

    // 2. Test Rich BranchSwitcher Popover (non-native custom control)
    const branchBtn = page.getByRole('button', { name: /Branch/i });
    if (await branchBtn.isVisible()) {
      await branchBtn.click();
      await expect(page.getByRole('listbox')).toContainText(/All Branches/i);
      await page.keyboard.press('Escape');
    }

    // 3. Test + Quick Create Header Menu -> New CRM Lead + DataTable + Detail /[id]
    await page.getByRole('button', { name: /Quick Create/i }).click();
    await page.getByRole('link', { name: /New CRM Lead/i }).click();
    await page.waitForURL(/\/en\/crm\/leads\/new/, { timeout: 10000 });
    await expect(page.locator('body')).toContainText(/CRM Leads/i);

    const leadCompany = `E2E Angkor Tech ${Date.now()}`;
    const textInputs = page.locator('form input[type="text"]');
    await textInputs.nth(0).fill(leadCompany);
    await textInputs.nth(1).fill('Sokha Tester');
    await page.locator('form button[type="submit"]').click();
    await expect(page.locator('body')).toContainText(/created successfully/i, { timeout: 10000 });
    await page.locator('main input').first().fill(leadCompany);
    await expect(page.locator('body')).toContainText(leadCompany, { timeout: 10000 });

    await page.getByRole('link', { name: /Detail/i }).first().click();
    await page.waitForURL(/\/en\/crm\/leads\/[0-9a-f-]+/i, { timeout: 10000 });
    await expect(page.locator('body')).toContainText(/Detail View/i);
    await expect(page.getByTestId('document-chatter')).toContainText(/Document Chatter/i);
    await page.getByTestId('document-chatter').locator('textarea').fill('E2E Chatter check @admin');
    await page.getByTestId('document-chatter').getByRole('button', { name: /Post/i }).click();
    await expect(page.getByTestId('document-chatter')).toContainText(/E2E Chatter check @admin/i, { timeout: 10000 });

    // 3b. Verify CRM Kanban, Projects Gantt + Task Kanban, & Peachtree Importer
    await page.goto('/en/crm/opportunities');
    await expect(page.locator('main')).toContainText(/Sales Pipeline/i);
    await expect(page.locator('[data-kanban-col="QUALIFIED"]')).toBeVisible();

    await page.goto('/en/projects');
    await expect(page.getByTestId('gantt-timeline')).toBeVisible();
    await page.getByRole('button', { name: /Task Kanban/i }).click();
    await expect(page.locator('[data-kanban-col="todo"]')).toBeVisible();

    await page.goto('/en/admin/imports');
    await expect(page.locator('main')).toContainText(/Peachtree \.ptb Backup Unpacker/i);

    // 4. Test Interactive Cross-Role RBAC Matrix (/en/admin/roles) across all 3 modes
    await page.goto('/en/admin/roles');
    await expect(page.locator('body')).toContainText(/Enterprise RBAC Capability Matrix/i);
    await expect(page.locator('body')).toContainText(/24\/24/i);
    await page.getByRole('button', { name: /Role Editor/i }).click();
    await expect(page.locator('body')).toContainText(/SUPER_ADMIN/i);
    await page.getByRole('button', { name: /Directory/i }).click();
    await expect(page.locator('body')).toContainText(/Module Coverage/i);

    // 5. Verify left sidebar menu keeps its exact scroll position when clicking bottom items (e.g. Settings /admin)
    await page.setViewportSize({ width: 1366, height: 640 });
    const leftNav = page.locator('aside[data-slot="sidebar"] nav[aria-label="Main"]');
    await leftNav.evaluate((el) => {
      el.scrollTop = el.scrollHeight;
    });
    const beforeScrollTop = await leftNav.evaluate((el) => el.scrollTop);
    expect(beforeScrollTop).toBeGreaterThan(50);

    await leftNav.locator('a[href$="/admin"]').click();
    await page.waitForURL(/\/en\/admin$/, { timeout: 10000 });
    const afterScrollTop = await leftNav.evaluate((el) => el.scrollTop);
    expect(afterScrollTop).toBe(beforeScrollTop);
    await expect(page.locator('main')).toContainText(/MINIO: UP/i);
    await expect(page.locator('main')).toContainText(/PG_BACKUP: UP/i);

    // 6. Verify page-level dropdown buttons (<NativeSelect>, <Select>, <DropdownButton>) use custom popover menus (zero raw <select>)
    await page.setViewportSize({ width: 1440, height: 900 });
    await expect(page.locator('select')).toHaveCount(0);
    await page.goto('/en/approvals');
    await expect(page.locator('select')).toHaveCount(0);
    await page.getByRole('button', { name: /Add Rule/i }).click();
    await expect(page.getByRole('dialog')).toBeVisible();
    await expect(page.locator('select')).toHaveCount(0);
    const docTypeDropdown = page.getByRole('dialog').locator('button[aria-haspopup="listbox"]').first();
    await docTypeDropdown.click();
    await expect(page.getByRole('listbox')).toContainText(/SALES_ORDER/i);
    await page.getByRole('option', { name: 'SALES_ORDER' }).click();
    await expect(docTypeDropdown).toContainText(/SALES_ORDER/i);
    await page.keyboard.press('Escape');
    await expect(page.getByRole('dialog')).toHaveCount(0);

    await page.goto('/en/reports');
    await expect(page.getByRole('button', { name: /Report Explorer/i })).toBeVisible();
    await page.getByRole('button', { name: /Double-Entry Journal/i }).click();
    await expect(page.locator('main')).toContainText(/BALANCED/i);
    await page.getByRole('button', { name: /Report Explorer/i }).click();
    const exportDropdown = page.getByRole('button', { name: /Export/i }).first();
    await exportDropdown.click();
    await expect(page.getByRole('menu')).toContainText(/Export PDF Document/i);
    await page.keyboard.press('Escape');

    // Verify Account Security Active Sessions & Login History UI
    await page.goto('/en/account/security');
    await expect(page.locator('main')).toContainText(/Active & Recent Refresh Sessions/i);
    await expect(page.locator('main')).toContainText(/Recent Login & Security Activity/i);

    // 7. Test User Profile Display Menu -> Dark Mode Toggle & Zero-FOUC Persistence
    await page.getByRole('button', { name: /User profile and display preferences/i }).click();
    await page.getByRole('button', { name: /Dark/i }).click();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');

    // 8. Test SRS Enterprise Modules & Khmer (KM) Locale Typography
    await page.goto('/en/purchasing/requests');
    await expect(page.locator('body')).toContainText(/Purchase Requests/i);

    await page.goto('/km/admin/roles');
    await expect(page.locator('html')).toHaveAttribute('lang', 'km');
    await expect(page.locator('main')).toContainText(/តារាងម៉ាទ្រីស/i);

    await page.goto('/km/warehouse');
    await expect(page.locator('main')).toContainText(/បង្កើតការរាប់ស្តុកថ្មី/i);

    await page.goto('/km/hr-payroll');
    await expect(page.locator('main')).toContainText(/ប័ណ្ណបើកប្រាក់ខែបុគ្គលិក/i);

    await page.goto('/km/accounting');
    await expect(page.locator('main')).toContainText(/គណនេយ្យ|អត្រាប្តូរប្រាក់បិទបញ្ជី/i);

    await page.goto('/km/notifications');
    await expect(page.locator('main')).toContainText(/ការជូនដំណឹងថ្មីៗ/i);
  });

  test('RBAC sidebar hides restricted modules for cashier role', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/en/login');
    await page.fill('input[name="username_or_email"]', 'cashier');
    await page.fill('input[name="password"]', 'Cashier@2026!');
    await page.locator('button[type="submit"]').click();
    await page.waitForURL(/\/en\/dashboard/, { timeout: 15000 });

    const sidebar = page.locator('aside[data-slot="sidebar"] nav[aria-label="Main"]');
    await expect(sidebar.locator('a[href$="/pos"]')).toBeVisible();
    await expect(sidebar.locator('a[href$="/crm"]')).toBeVisible();
    await expect(sidebar.locator('a[href$="/platform/tenants"]')).toHaveCount(0);
    await expect(sidebar.locator('a[href$="/admin"]')).toHaveCount(0);
  });

  test('accountant computes Cambodia GDT tax form and runs Open-Banking live sync', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/en/login');
    await page.fill('input[name="username_or_email"]', 'accountant');
    await page.fill('input[name="password"]', 'Acct@2026!');
    await page.locator('button[type="submit"]').click();
    await page.waitForURL(/\/en\/dashboard/, { timeout: 15000 });

    await page.goto('/en/accounting/tax');
    await expect(page.locator('main')).toContainText(/Cambodia GDT Tax Forms/i);
    await page.getByRole('button', { name: /Compute GDT Form/i }).click();
    await expect(page.locator('main')).toContainText(/Output VAT|Net VAT Payable/i, { timeout: 10000 });

    await page.goto('/en/cash/reconciliation');
    await expect(page.locator('main')).toContainText(/Live Open-Banking Statement Sync/i);
    await page.getByRole('button', { name: /\+ Connect Feed/i }).click();
    await expect(page.locator('main')).toContainText(/ABA_OPEN_API/i, { timeout: 10000 });
    await page.getByRole('button', { name: /Sync Live Feed/i }).first().click();
    await expect(page.locator('main')).toContainText(/auto-matched/i, { timeout: 10000 });
  });

  test('admin creates user & role assignment and verifies multi-line SO, JE, Opening Balances & HR screens', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/en/login');
    await page.fill('input[name="username_or_email"]', 'admin');
    await page.fill('input[name="password"]', 'Admin@2026!');
    await page.locator('button[type="submit"]').click();
    await page.waitForURL(/\/en\/dashboard/, { timeout: 15000 });

    // 1. IAM Users UI (/en/admin/users)
    await page.goto('/en/admin/users');
    await expect(page.locator('main')).toContainText(/Users & Access Control/i);
    await page.getByRole('button', { name: /New User/i }).click();
    const uname = `e2euser_${Date.now().toString().slice(-6)}`;
    const inputs = page.locator('main form input');
    await inputs.nth(0).fill(uname);
    await inputs.nth(1).fill(`${uname}@ictbmc.com`);
    await inputs.nth(2).fill('StrongE2E!2026');
    await inputs.nth(3).fill('E2E Test User');
    await page.locator('main form button[type="submit"]').click();
    await expect(page.locator('main')).toContainText(/User created and roles assigned/i, { timeout: 10000 });
    await page.locator('main input').first().fill(uname);
    await expect(page.locator('main')).toContainText(uname, { timeout: 10000 });

    // 2. IAM User Roles (/en/admin/user-roles)
    await page.goto('/en/admin/user-roles');
    await expect(page.locator('main')).toContainText(/User Role Assignments/i);

    // 3. Multi-Line Sales Order /new, Journal /new, Opening Balances Wizard, Employee /new, Fiscal Calendar
    await page.goto('/en/sales/orders/new');
    await expect(page.locator('main')).toContainText(/Line Items/i);

    await page.goto('/en/accounting/journals/new');
    await expect(page.locator('main')).toContainText(/Post Multi-Line Journal Entry/i);
    await expect(page.locator('main')).toContainText(/Balanced \(Dr = Cr\)/i);

    await page.goto('/en/accounting/opening');
    await expect(page.locator('main')).toContainText(/Opening Balances Wizard/i);
    await expect(page.locator('main')).toContainText(/Trial Balance Tied/i);

    await page.goto('/en/hr/employees/new');
    await expect(page.locator('main')).toContainText(/Register New Employee/i);

    await page.goto('/en/org/fiscal-calendar');
    await expect(page.locator('main')).toContainText(/Fiscal Calendar & Periods/i);

    await page.goto('/en/purchasing/rfqs');
    await expect(page.locator('main')).toContainText(/Vendor Quotation Comparison Matrix/i);

    await page.goto('/en/admin/audit-log');
    await expect(page.locator('main')).toContainText(/Audit Log & Integrity Chain/i);

    await page.goto('/en/assets/depreciation');
    await expect(page.locator('main')).toContainText(/Fixed Asset Depreciation/i);

    await page.goto('/en/admin/operations');
    await expect(page.locator('main')).toContainText(/System Operations & Backups/i);

    await page.goto('/en/sales');
    await expect(page.locator('main form')).toHaveCount(0);
    await page.getByRole('button', { name: /New Sales Order/i }).click();
    await expect(page.getByRole('dialog')).toBeVisible();
    await expect(page.getByRole('dialog').locator('form')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(page.getByRole('dialog')).toHaveCount(0);

    await page.goto('/en/pos');
    await expect(page.locator('main')).toContainText(/POS Shifts/i);
  });
});
