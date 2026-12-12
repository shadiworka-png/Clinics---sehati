import { readFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";
import ar from "../messages/ar.json";
import { BACKEND_DIR, lastSmsCode, manage, totp, uniquePhone } from "./helpers";

/**
 * Platform commission: the admin sees the default rates in force, adds a rate for one facility,
 * sees the worked example, removes the rate before it starts, and reads the earnings report.
 * Needs the real backend (E2E_BACKEND_DIR) with seed_demo data and FileSMSProvider.
 */
test.skip(!BACKEND_DIR, "full-stack test: set E2E_BACKEND_DIR");
test.use({ viewport: { width: 1280, height: 900 } });

const admin = uniquePhone();
const CLINIC_B = "مستوصف السلام";
const t = ar.billing.admin;

test.beforeAll(() => {
  manage("seed_demo");
});

async function login(page: Page, local: string, e164: string) {
  await page.goto("/login");
  await page.getByLabel(ar.login.phoneLabel).fill(local);
  await page.getByRole("button", { name: ar.login.sendCode }).click();
  await expect(page.getByLabel(ar.login.codeLabel)).toBeVisible();
  await expect.poll(() => lastSmsCode(e164)).not.toBeNull();
  await page.getByLabel(ar.login.codeLabel).fill(lastSmsCode(e164)!);
  await page.getByRole("button", { name: ar.login.verify, exact: true }).click();
}

async function enrollTotp(page: Page) {
  const secret = (await page.getByTestId("totp-secret").textContent())!.trim();
  await page.getByLabel(ar.twofa.confirmLabel).fill(totp(secret));
  await page.getByRole("button", { name: ar.twofa.enable }).click();
  await page.getByRole("button", { name: ar.twofa.recoveryDone }).click();
}

test("admin sets the platform commission and reads the earnings", async ({ page }) => {
  manage("create_platform_admin", "--phone", admin.local, "--name", "مدير العمولات");
  await login(page, admin.local, admin.e164);
  await enrollTotp(page);
  await page.goto("/admin/billing");
  await page.getByRole("tab", { name: t.commissions }).click();
  await expect(page.getByTestId("in-force-booking")).toContainText("5%");
  await expect(page.getByTestId("in-force-pharmacy")).toContainText("2%");

  const form = page.getByTestId("commission-form");
  await form.getByLabel(t.scope).selectOption("one");
  await form.getByLabel(ar.common.search).fill(CLINIC_B);
  await form.getByTestId("commission-facility").selectOption({ label: CLINIC_B });
  await form.getByLabel(t.percent).fill("3");
  await form.getByLabel(t.fixedFee).fill("200");
  await form.getByLabel(t.borneBy).selectOption("patient");
  const later = new Date(Date.now() + 3 * 86_400_000).toISOString().slice(0, 10);
  await form.getByLabel(t.effectiveFrom).fill(later);
  // 3% of 10,000 + 200 = 500; the patient pays 10,500.
  const yer = (n: number) => new Intl.NumberFormat("ar-YE", { numberingSystem: "latn" }).format(n);
  await expect(page.getByTestId("commission-example")).toContainText(yer(500));
  await expect(page.getByTestId("commission-example")).toContainText(yer(10_500));
  await page.screenshot({ path: "test-results/commissions-form.png", fullPage: true });
  await form.getByRole("button", { name: t.saveRule }).click();
  const row = page.getByTestId("commission-rules").locator("li").filter({ hasText: CLINIC_B });
  await expect(row).toContainText(t.stateUpcoming);
  await page.screenshot({ path: "test-results/commissions-rules.png", fullPage: true });
  await row.getByRole("button", { name: t.deleteRule }).click();
  await expect(row).toHaveCount(0);

  await page.getByRole("tab", { name: t.earnings }).click();
  const totals = page.getByTestId("commission-totals");
  await expect(totals).toBeVisible();
  const earned = await totals.locator("p.text-xl").first().textContent();
  expect(Number(earned!.replace(/[^\d]/g, ""))).toBeGreaterThan(0);
  await page.screenshot({ path: "test-results/commissions-earnings.png", fullPage: true });
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByTestId("report-excel").click(),
  ]);
  expect(download.suggestedFilename()).toBe("sehati-commissions.xlsx");
  expect(
    readFileSync(await download.path())
      .subarray(0, 2)
      .toString(),
  ).toBe("PK");
});

test("admin agrees terms with a facility, bills it and records its payment", async ({ page }) => {
  const s = ar.billing.settle;
  const other = uniquePhone();
  manage("create_platform_admin", "--phone", other.local, "--name", "مدير التسويات");
  await login(page, other.local, other.e164);
  await enrollTotp(page);
  await page.goto("/admin/billing");
  await page.getByRole("tab", { name: t.settlements }).click();
  const row = page.getByTestId("settlement-row").filter({ hasText: "مجمع الأمل الطبي" });
  await row.getByRole("button", { name: s.editTerms }).click();
  const terms = row.getByTestId("settlement-terms");
  await terms.getByLabel(s.period).selectOption("manual");
  await terms.getByLabel(s.method).selectOption("remittance");
  await terms.getByLabel(s.dueDays).fill("10");
  await terms.getByLabel(s.paymentDetails).fill("صرافة تجريبية - تعز");
  await terms.getByRole("button", { name: s.saveTerms }).click();
  await expect(row).toContainText("حوالة عبر صرافة");
  await row.getByRole("button", { name: s.makeStatement }).click();
  const statement = page
    .getByTestId("settlement-statement")
    .filter({ hasText: "مجمع الأمل الطبي" })
    .first();
  await expect(statement).toContainText("غير مسدد");
  await page.screenshot({ path: "test-results/settlements-admin.png", fullPage: true });
  await statement.getByRole("button", { name: s.recordPayment }).click();
  await statement.getByLabel(s.reference).fill("H-100");
  await statement
    .getByTestId("settlement-pay")
    .getByRole("button", { name: s.recordPayment })
    .click();
  await page.getByTestId("settlement-filter").selectOption("paid");
  await expect(page.getByTestId("settlement-statement").filter({ hasText: "H-100" })).toContainText(
    "مسدد",
  );
});
