import { readFileSync } from "node:fs";
import { expect, test, type Browser, type Page } from "@playwright/test";
import ar from "../messages/ar.json";
import { BACKEND_DIR, lastSmsCode, manage, totp, uniquePhone } from "./helpers";

/**
 * Phase 7 "done when": the receptionist bills a finished visit, records part of it in cash and
 * prints the receipt; the patient pays the rest with the mock wallet; the owner sees the money in
 * the report and downloads it as Excel; the platform admin sees plans and the platform report.
 * Needs the real backend (E2E_BACKEND_DIR) with seed_demo data and FileSMSProvider.
 */
test.skip(!BACKEND_DIR, "full-stack test: set E2E_BACKEND_DIR");
test.describe.configure({ mode: "serial" });
test.use({ viewport: { width: 1280, height: 900 } });

const DOCTOR = { name: "د. أنور ناجي الأغبري" };
const RECEPTIONIST = { local: "700000030", e164: "+967700000030" };
const OWNER = { local: "700000010", e164: "+967700000010" };
const CLINIC = "مجمع الأمل الطبي";
const patient = uniquePhone();
const admin = uniquePhone();
const patientName = `مريض فواتير ${Date.now() % 100000}`;
const STATE = { patient: "test-results/phase7-patient.json" };

test.beforeAll(() => {
  manage("seed_demo");
});

async function login(page: Page, local: string, e164: string, name?: string) {
  await page.goto("/login");
  await page.getByLabel(ar.login.phoneLabel).fill(local);
  await page.getByRole("button", { name: ar.login.sendCode }).click();
  await expect(page.getByLabel(ar.login.codeLabel)).toBeVisible();
  await expect.poll(() => lastSmsCode(e164)).not.toBeNull();
  await page.getByLabel(ar.login.codeLabel).fill(lastSmsCode(e164)!);
  if (name) await page.getByLabel(ar.login.nameLabel).fill(name);
  await page.getByRole("button", { name: ar.login.verify, exact: true }).click();
}

async function enrollTotp(page: Page) {
  const secret = (await page.getByTestId("totp-secret").textContent())!.trim();
  await page.getByLabel(ar.twofa.confirmLabel).fill(totp(secret));
  await page.getByRole("button", { name: ar.twofa.enable }).click();
  await page.getByRole("button", { name: ar.twofa.recoveryDone }).click();
}

async function as(browser: Browser, state: string) {
  const context = await browser.newContext({ storageState: state });
  return { context, page: await context.newPage() };
}

test("patient joins the queue and the visit ends", async ({ page }) => {
  await login(page, patient.local, patient.e164, patientName);
  await expect(page).toHaveURL(/\/dashboard/);
  await page.goto("/profile");
  await page.getByLabel(ar.profile.fullName).first().fill(patientName);
  await page.getByLabel(ar.profile.dob).first().fill("1988-05-05");
  await page.getByLabel(ar.profile.sex).first().selectOption("female");
  await page.getByTestId("my-profile").getByRole("button", { name: ar.common.save }).click();
  await expect(page.getByText(ar.profile.saved)).toBeVisible();
  await page.goto("/search");
  await page.getByLabel(ar.search.q).fill("انور الاغبري");
  await page.getByRole("button", { name: ar.common.search }).click();
  await page.getByTestId("doctor-card").filter({ hasText: DOCTOR.name }).click();
  await page.getByRole("tab", { name: ar.doctor.joinQueue }).click();
  await page.getByRole("button", { name: ar.doctor.confirmJoin }).click();
  await expect(page).toHaveURL(/\/appointments\/\d+/);
  await page.context().storageState({ path: STATE.patient });
  // The consultation itself is Phase 2-4 work; end it directly.
  manage(
    "shell",
    "-c",
    "from apps.booking.models import Appointment as A; " +
      `A.objects.filter(patient__user__phone='${patient.e164}').update(status='done')`,
  );
});

test("receptionist bills the visit, takes cash and prints the receipt", async ({ page }) => {
  await login(page, RECEPTIONIST.local, RECEPTIONIST.e164);
  await expect(page).toHaveURL(/\/dashboard/);
  await page.getByTestId("facility-card").filter({ hasText: CLINIC }).click();
  await page.getByTestId("open-desk").click();
  await page.getByRole("tab", { name: DOCTOR.name }).click();
  await page.getByText(ar.desk.finished).click();
  await page
    .getByTestId("desk-entry")
    .filter({ hasText: patientName })
    .getByTestId("desk-bill")
    .click();

  const form = page.getByTestId("invoice-form");
  await expect(form).toContainText(patientName);
  const lines = form.getByTestId("invoice-line");
  await lines.first().getByLabel(ar.billing.service).selectOption({ label: "كشف عام" });
  await form.getByTestId("invoice-add-line").click();
  await lines.nth(1).getByLabel(ar.billing.description).fill("قياس ضغط");
  await lines.nth(1).getByLabel(ar.billing.unitPrice).fill("500");
  await expect(form.getByTestId("invoice-form-total")).toContainText("3,500");
  await form.getByTestId("invoice-issue").click();

  const view = page.getByTestId("invoice-view");
  await expect(view.getByTestId("invoice-status")).toHaveText(ar.billing.status.issued);
  await view.getByTestId("cash-form").getByLabel(ar.billing.amount).fill("1500");
  await view.getByTestId("cash-form").getByRole("button", { name: ar.billing.record }).click();
  await expect(view.getByTestId("invoice-status")).toHaveText(ar.billing.status.partly_paid);
  await expect(view.getByTestId("invoice-balance")).toContainText("2,000");

  const [receipt] = await Promise.all([
    page.context().waitForEvent("page"),
    view.getByTestId("receipt-print").click(),
  ]);
  await expect(receipt.getByTestId("print-receipt")).toContainText(patientName);
  await expect(receipt.getByTestId("print-receipt")).toContainText("-R1");
  await expect(receipt.getByTestId("receipt-line")).toContainText("1,500");
  await receipt.screenshot({ path: "test-results/phase7-receipt.png" });
  await page.screenshot({ path: "test-results/phase7-desk-invoice.png", fullPage: true });
});

test("patient pays the rest with the mock wallet", async ({ browser }) => {
  const { context, page } = await as(browser, STATE.patient);
  await page.goto("/invoices");
  const card = page.getByTestId("my-invoice").filter({ hasText: CLINIC }).first();
  await card.getByRole("button").first().click();
  await card.getByTestId("my-invoice-pay").click();
  await card.getByTestId("wallet-start").click();
  await expect(card.getByTestId("mock-wallet")).toContainText("2,000");
  await page.screenshot({ path: "test-results/phase7-mock-wallet.png", fullPage: true });
  await card.getByTestId("mock-confirm").click();
  await expect(card.getByText(ar.billing.my.succeeded)).toBeVisible();
  await expect(card.getByTestId("invoice-status")).toHaveText(ar.billing.status.paid);
  await context.close();
});

test("owner sees the money in the report and downloads Excel", async ({ page }) => {
  // The demo owner may have enrolled an authenticator in an earlier run; start fresh.
  manage(
    "shell",
    "-c",
    "from apps.accounts.models import User; " +
      `User.objects.filter(phone='${OWNER.e164}').update(totp_secret='', totp_confirmed_at=None)`,
  );
  await login(page, OWNER.local, OWNER.e164);
  await enrollTotp(page);
  await page.goto("/dashboard");
  await page.getByTestId("facility-card").filter({ hasText: CLINIC }).click();
  await page.getByTestId("open-billing").click();
  await expect(page.getByTestId("invoice-row").filter({ hasText: patientName })).toContainText(
    ar.billing.status.paid,
  );
  await page.getByRole("tab", { name: ar.billing.tabs.report }).click();
  const income = page.getByTestId("report-income");
  await expect(income).toBeVisible();
  const total = await income.locator("p.text-xl").first().textContent();
  expect(Number(total!.replace(/[^\d]/g, ""))).toBeGreaterThanOrEqual(3500);
  await page.screenshot({ path: "test-results/phase7-owner-report.png", fullPage: true });
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByTestId("report-excel").click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/^report-\d+\.xlsx$/);
  const file = await download.path();
  expect(readFileSync(file).subarray(0, 2).toString()).toBe("PK"); // an xlsx is a zip
  await page.getByRole("tab", { name: ar.billing.tabs.subscription }).click();
  await expect(page.getByTestId("subscription-card")).toContainText("متوسطة");
});

test("admin sees plans, the platform report and health statistics", async ({ page }) => {
  manage("create_platform_admin", "--phone", admin.local, "--name", "مدير الفوترة");
  await login(page, admin.local, admin.e164);
  await enrollTotp(page);
  await page.goto("/admin/billing");
  await expect(page.getByTestId("admin-report")).toBeVisible();
  await page.getByRole("tab", { name: ar.billing.admin.plans }).click();
  await expect(page.getByTestId("plan-list")).toContainText("أساسية");
  await page.getByRole("tab", { name: ar.billing.admin.stats }).click();
  await expect(page.getByTestId("health-stats")).toContainText("5");
  await page.screenshot({ path: "test-results/phase7-admin-stats.png", fullPage: true });
});
