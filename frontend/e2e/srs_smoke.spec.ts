import { expect, test } from '@playwright/test';

test.describe('ICT BMC SME-ERP — GMS-BMC UI, NFR & SRS E2E Workflows', () => {
  test('login, Command Palette, Quick Create CRM Lead, RBAC Matrix, Dark Mode NFR, and KM locale', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/en/login');
    await expect(page.getByRole('heading', { name: /Welcome back/i })).toBeVisible();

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
    await expect(page.locator('body')).toContainText(leadCompany, { timeout: 10000 });

    await page.getByRole('link', { name: /Detail/i }).first().click();
    await page.waitForURL(/\/en\/crm\/leads\/[0-9a-f-]+/i, { timeout: 10000 });
    await expect(page.locator('body')).toContainText(/Detail View/i);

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

    // 6. Test User Profile Display Menu -> Dark Mode Toggle & Zero-FOUC Persistence
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.getByRole('button', { name: /User profile and display preferences/i }).click();
    await page.getByRole('button', { name: /Dark/i }).click();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');

    // 6. Test SRS Enterprise Modules & Khmer (KM) Locale Typography
    await page.goto('/en/purchasing/requests');
    await expect(page.locator('body')).toContainText(/Purchase Requests/i);

    await page.goto('/km/dashboard');
    await expect(page.locator('html')).toHaveAttribute('lang', 'km');
    await expect(page.locator('body')).toBeVisible();
  });
});
