import { expect, test, type Browser, type Page } from "@playwright/test";
import ar from "../messages/ar.json";
import { BACKEND_DIR, lastSmsCode, makeXlsx, manage, uniquePhone, openRecord } from "./helpers";

/**
 * Phase 6 "done when": a doctor prescribes from a saved template, the patient sees pharmacies
 * that have the medicines, the pharmacist uploads stock from Excel, finds the prescription by code
 * and phone, dispenses part of it, then the rest; a third attempt is refused.
 * Needs the real backend (E2E_BACKEND_DIR) with seed_demo data and FileSMSProvider.
 */
test.skip(!BACKEND_DIR, "full-stack test: set E2E_BACKEND_DIR");
test.describe.configure({ mode: "serial" });
test.use({ viewport: { width: 1280, height: 900 } });

const DOCTOR = { local: "700000023", e164: "+967700000023", name: "د. أنور ناجي الأغبري" };
const PHARMACIST = { local: "700000041", e164: "+967700000041" };
const CLINIC = "مجمع الأمل الطبي";
const PHARMACY = "صيدلية الشفاء";
const patient = uniquePhone();
const patientName = `مريض وصفات ${Date.now() % 100000}`;
const templateName = `التهاب لوزتين ${Date.now() % 100000}`;
const STATE = {
  patient: "test-results/phase6-patient.json",
  pharmacist: "test-results/phase6-pharmacist.json",
};
let rxCode = "";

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
  await expect(page).toHaveURL(/\/dashboard/);
}

async function as(browser: Browser, state: string) {
  const context = await browser.newContext({ storageState: state });
  return { context, page: await context.newPage() };
}

async function openPharmacy(page: Page) {
  await page.goto("/dashboard");
  await page.getByTestId("facility-card").filter({ hasText: PHARMACY }).click();
  await page.getByTestId("open-pharmacy").click();
}

test("patient joins the doctor's queue today", async ({ page }) => {
  await login(page, patient.local, patient.e164, patientName);
  await page.goto("/profile");
  await page.getByLabel(ar.profile.fullName).first().fill(patientName);
  await page.getByLabel(ar.profile.dob).first().fill("1985-02-02");
  await page.getByLabel(ar.profile.sex).first().selectOption("male");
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
});

test("doctor saves a template and prescribes from it", async ({ page }) => {
  await login(page, DOCTOR.local, DOCTOR.e164);
  await page.getByTestId("facility-card").filter({ hasText: CLINIC }).click();
  await page.getByTestId("open-clinic").click();
  await page.getByTestId("clinic-patient").filter({ hasText: patientName }).first().click();
  await expect(page.getByTestId("patient-name")).toHaveText(patientName);
  const form = page.getByTestId("rx-form");
  for (const [q, form_] of [
    ["اموكسيسيلين", "كبسولات"],
    ["بنادول", "أقراص"],
  ] as const) {
    await form.getByTestId("drug-search").fill(q);
    await page.getByTestId("drug-option").filter({ hasText: form_ }).first().click();
  }
  const rows = form.getByTestId("rx-row");
  await expect(rows).toHaveCount(2);
  await rows.nth(0).getByTestId("rx-dose").fill("كبسولة واحدة");
  await rows.nth(0).getByTestId("rx-frequency").fill("3 مرات يوميًا");
  await rows.nth(1).getByTestId("rx-dose").fill("قرص واحد");
  await rows.nth(1).getByTestId("rx-frequency").fill("عند الحاجة");
  await form.getByTestId("rx-template-name").fill(templateName);
  await form.getByTestId("rx-save-template").click();
  await expect(page.getByTestId("rx-message")).toHaveText(ar.rx.templateSaved);

  await page.reload();
  const fresh = page.getByTestId("rx-form");
  await fresh.getByTestId("rx-template-select").selectOption({ label: templateName });
  await expect(fresh.getByTestId("rx-row")).toHaveCount(2);
  await fresh.getByTestId("rx-row").nth(0).getByTestId("rx-quantity").fill("2");
  await fresh.getByLabel(ar.rx.note).fill("التهاب لوزتين، لا حساسية معروفة");
  await page.getByTestId("send-rx").click();
  await expect(page.getByTestId("rx-message")).toBeVisible();
  rxCode = ((await page.getByTestId("rx-message").textContent()) ?? "").match(/[A-Z0-9]{8}/)![0];
  await expect(page.getByTestId("patient-prescriptions")).toContainText(ar.rx.status.active);
  await page.screenshot({ path: "test-results/phase6-doctor-rx.png", fullPage: true });
});

test("pharmacist uploads stock from Excel", async ({ page }) => {
  await login(page, PHARMACIST.local, PHARMACIST.e164);
  await page.context().storageState({ path: STATE.pharmacist });
  await openPharmacy(page);
  await page.getByRole("tab", { name: ar.rx.stock }).click();
  const file = "test-results/phase6-stock.xlsx";
  makeXlsx(file, [
    ["drug_code", "status"],
    ["AMOX-500", "متوفر"],
    ["PARA-500", "كمية محدودة"],
    ["NOPE-1", "متوفر"],
  ]);
  await page.getByTestId("stock-upload").setInputFiles(file);
  await expect(page.getByTestId("stock-upload-result")).toHaveText(
    ar.rx.uploaded.replace("{count}", "2"),
  );
  await expect(page.getByTestId("stock-upload-errors")).toContainText("NOPE-1");
  await expect(page.getByTestId("stock-row").filter({ hasText: "أموكسيسيلين" })).toContainText(
    ar.rx.stockStatus.available,
  );
});

test("patient sees the code and pharmacies with the medicines", async ({ browser }) => {
  const { context, page } = await as(browser, STATE.patient);
  await openRecord(page);
  await page.getByRole("tab", { name: ar.record.tabs.rx }).click();
  await expect(page.getByTestId("rx-code").first()).toHaveText(rxCode);
  await page.getByTestId("find-pharmacy").first().click();
  const pharmacy = page.getByTestId("rx-pharmacy").filter({ hasText: PHARMACY });
  await expect(pharmacy).toContainText(ar.rx.hasAll);
  await expect(page.getByTestId("rx-pharmacy").first()).toContainText(PHARMACY);
  await page.screenshot({ path: "test-results/phase6-patient-pharmacies.png", fullPage: true });
  await context.close();
});

test("pharmacist dispenses part, then the rest; a third time is refused", async ({ browser }) => {
  const { context, page } = await as(browser, STATE.pharmacist);
  await openPharmacy(page);
  await page.getByTestId("rx-code-input").fill(rxCode);
  await page.getByTestId("rx-last4-input").fill(patient.local.slice(-4));
  const lookup = page.waitForResponse((r) => r.url().includes("/prescriptions/lookup"));
  await page.getByTestId("rx-find").click();
  const rx = (await (await lookup).json()) as { id: number; items: { id: number }[] };
  const panel = page.getByTestId("rx-dispense-panel");
  await expect(panel).toContainText(patientName);
  await expect(panel).toContainText("لا حساسية معروفة");
  await panel.getByTestId("dispense-AMOX-500").fill("1");
  await panel.getByTestId("dispense-PARA-500").fill("0");
  await panel.getByTestId("rx-dispense").click();
  await expect(panel.getByTestId("rx-status")).toHaveText(ar.rx.status.partly_dispensed);
  await page.screenshot({ path: "test-results/phase6-pharmacy-partial.png", fullPage: true });
  await panel.getByTestId("rx-dispense").click();
  await expect(panel.getByTestId("rx-status")).toHaveText(ar.rx.status.dispensed);
  await expect(panel).toContainText(ar.rx.nothingDue);
  await expect(panel.getByTestId("rx-dispense")).toHaveCount(0);

  const pharmacyId = page.url().match(/\/pharmacy\/(\d+)/)![1];
  const third = await page.request.post(
    `/api/backend/facilities/${pharmacyId}/prescriptions/${rx.id}/dispense/`,
    {
      data: { lines: [{ item: rx.items[0]!.id, quantity: 1 }] },
      headers: { "x-sehati-csrf": "1", origin: new URL(page.url()).origin },
    },
  );
  expect(third.status()).toBe(409);
  await page.getByRole("tab", { name: ar.rx.history }).click();
  await expect(page.getByTestId("prescription").filter({ hasText: patientName })).toContainText(
    ar.rx.status.dispensed,
  );
  await context.close();
});

test("patient sees it dispensed and the pharmacy in the access log", async ({ browser }) => {
  const { context, page } = await as(browser, STATE.patient);
  await openRecord(page);
  await page.getByRole("tab", { name: ar.record.tabs.rx }).click();
  const rx = page.getByTestId("prescription").first();
  await expect(rx.getByTestId("rx-status")).toHaveText(ar.rx.status.dispensed);
  await expect(rx.getByTestId("rx-dispenses")).toContainText(PHARMACY);
  await page.getByRole("tab", { name: ar.record.tabs.log }).click();
  await expect(page.getByTestId("log-row").filter({ hasText: "صرف الوصفة" }).first()).toBeVisible();
  await context.close();
});
