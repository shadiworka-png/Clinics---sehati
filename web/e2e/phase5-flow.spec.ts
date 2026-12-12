import { expect, test, type Browser, type Page } from "@playwright/test";
import ar from "../messages/ar.json";
import { BACKEND_DIR, lastSmsCode, manage, openRecord, uniquePhone } from "./helpers";

/**
 * Phase 5 "done when": a doctor orders tests, the patient picks a lab, the lab receives the order
 * by its code and the patient's phone, takes the sample, enters results and releases them; the
 * doctor sees "results ready" and the patient sees the flagged results in their record.
 * Needs the real backend (E2E_BACKEND_DIR) with seed_demo data and FileSMSProvider.
 */
test.skip(!BACKEND_DIR, "full-stack test: set E2E_BACKEND_DIR");
test.describe.configure({ mode: "serial" });
test.use({ viewport: { width: 1280, height: 900 } });

const DOCTOR = { local: "700000023", e164: "+967700000023", name: "د. أنور ناجي الأغبري" };
const LAB_STAFF = { local: "700000040", e164: "+967700000040" };
const CLINIC = "مجمع الأمل الطبي";
const LAB = "مختبر النور الطبي";
const patient = uniquePhone();
const patientName = `مريض تحاليل ${Date.now() % 100000}`;
const STATE = {
  patient: "test-results/phase5-patient.json",
  doctor: "test-results/phase5-doctor.json",
};
let orderCode = "";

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

async function asPatient(browser: Browser) {
  const context = await browser.newContext({ storageState: STATE.patient });
  return { context, page: await context.newPage() };
}

async function openPatientAsDoctor(page: Page) {
  await page.goto("/dashboard");
  await page.getByTestId("facility-card").filter({ hasText: CLINIC }).click();
  await page.getByTestId("open-clinic").click();
}

test("patient joins the doctor's queue today", async ({ page }) => {
  await login(page, patient.local, patient.e164, patientName);
  await page.goto("/profile");
  await page.getByLabel(ar.profile.fullName).first().fill(patientName);
  await page.getByLabel(ar.profile.dob).first().fill("1988-06-06");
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
});

test("doctor orders two tests", async ({ page }) => {
  await login(page, DOCTOR.local, DOCTOR.e164);
  await page.context().storageState({ path: STATE.doctor });
  await openPatientAsDoctor(page);
  await page.getByTestId("clinic-patient").filter({ hasText: patientName }).first().click();
  await expect(page.getByTestId("patient-name")).toHaveText(patientName);
  const form = page.getByTestId("lab-order-form");
  for (const q of ["هيموجلوبين", "سكر صائم"]) {
    await form.getByLabel(ar.labs.search).fill(q);
    await page.getByTestId("lab-test-option").first().click();
  }
  await expect(page.getByTestId("picked-tests").locator("li")).toHaveCount(2);
  await form.getByLabel(ar.labs.note).fill("تعب ودوخة، استبعاد فقر الدم");
  await page.getByTestId("send-lab-order").click();
  await expect(page.getByTestId("lab-order-message")).toBeVisible();
  orderCode = ((await page.getByTestId("lab-order-message").textContent()) ?? "").match(
    /[A-Z0-9]{8}/,
  )![0];
  await expect(page.getByTestId("patient-lab-orders")).toContainText(ar.labs.status.ordered);
});

test("patient sees the code and picks a lab", async ({ browser }) => {
  const { context, page } = await asPatient(browser);
  await openRecord(page);
  await page.getByRole("tab", { name: ar.record.tabs.labs }).click();
  await expect(page.getByTestId("lab-code").first()).toHaveText(orderCode);
  await page.getByTestId("choose-lab").first().click();
  const choice = page.getByTestId("lab-choice").filter({ hasText: LAB });
  await expect(choice).toBeVisible();
  await choice.getByRole("button", { name: ar.labs.choose }).click();
  await expect(page.getByText(ar.labs.chosen.replace("{lab}", LAB))).toBeVisible();
  await expect(page.getByTestId("lab-order").first()).toContainText(LAB);
  await page.screenshot({ path: "test-results/phase5-patient-choose.png", fullPage: true });
  await context.close();
});

test("lab receives by code, takes the sample and releases results", async ({ page }) => {
  await login(page, LAB_STAFF.local, LAB_STAFF.e164);
  await page.getByTestId("facility-card").filter({ hasText: LAB }).click();
  await page.getByTestId("open-lab").click();
  await page.getByTestId("lab-code-input").fill(orderCode);
  await page.getByTestId("lab-last4-input").fill(patient.local.slice(-4));
  await page.getByTestId("lab-find").click();
  await expect(page.getByTestId("lab-found")).toContainText(patientName);
  await page.getByTestId("lab-receive").click();
  const panel = page.getByTestId("lab-order-panel");
  await expect(panel).toContainText("تعب ودوخة");
  await panel.getByTestId("lab-sample").click();
  await expect(panel.getByTestId("lab-status")).toHaveText(ar.labs.status.sample_taken);
  await panel.getByTestId("result-CBC-HB").fill("9.5");
  await panel.getByTestId("result-FBS").fill("90");
  await panel.getByTestId("lab-save-results").click();
  await expect(panel.getByTestId("lab-status")).toHaveText(ar.labs.status.in_progress);
  await page.screenshot({ path: "test-results/phase5-lab-results.png", fullPage: true });
  await panel.getByTestId("lab-release").click();
  await expect(page.getByText(ar.labs.released)).toBeVisible();
  await expect(panel.getByTestId("lab-status")).toHaveText(ar.labs.status.ready);
});

test("doctor sees results ready, with the low value flagged", async ({ browser }) => {
  const context = await browser.newContext({ storageState: STATE.doctor });
  const page = await context.newPage();
  await openPatientAsDoctor(page);
  const ready = page.getByTestId("lab-ready-list").locator("li").filter({ hasText: patientName });
  await expect(ready).toContainText(ar.labs.abnormal);
  await ready.click();
  const orders = page.getByTestId("patient-lab-orders");
  await expect(orders.getByTestId("lab-status").first()).toHaveText(ar.labs.status.ready);
  await expect(orders.getByTestId("lab-flag").first()).toHaveText(ar.labs.flags.low);
  await context.close();
});

test("patient sees the results and the lab in the access log", async ({ browser }) => {
  const { context, page } = await asPatient(browser);
  await openRecord(page);
  await page.getByRole("tab", { name: ar.record.tabs.labs }).click();
  const order = page.getByTestId("lab-order").first();
  await expect(order.getByTestId("lab-status")).toHaveText(ar.labs.status.ready);
  await expect(order.getByTestId("lab-result").filter({ hasText: "9.5" })).toContainText(
    ar.labs.flags.low,
  );
  await page.screenshot({ path: "test-results/phase5-patient-results.png", fullPage: true });
  await page.getByRole("tab", { name: ar.record.tabs.log }).click();
  await expect(
    page.getByTestId("log-row").filter({ hasText: "أصدر نتائج التحاليل" }),
  ).toBeVisible();
  await context.close();
});
