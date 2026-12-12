import { expect, test, type Browser, type Page } from "@playwright/test";
import ar from "../messages/ar.json";
import { BACKEND_DIR, lastSmsCode, manage, openRecord, totp, uniquePhone } from "./helpers";

/**
 * Phase 4 "done when": a doctor at clinic A records a visit with a diagnosis and a file; a doctor
 * at clinic B is refused, asks the patient for consent by SMS code and then sees the visit; the
 * patient revokes and B is refused again; B uses emergency access, an admin reviews it; the
 * patient sees all of it in "who viewed my record".
 * Needs the real backend (E2E_BACKEND_DIR) with seed_demo data and FileSMSProvider.
 */
test.skip(!BACKEND_DIR, "full-stack test: set E2E_BACKEND_DIR");
test.describe.configure({ mode: "serial" });
test.use({ viewport: { width: 1280, height: 900 } });

const DOCTOR_A = { local: "700000023", e164: "+967700000023", name: "د. أنور ناجي الأغبري" };
const DOCTOR_B = { local: "700000024", e164: "+967700000024", name: "د. هشام علي الصلوي" };
const CLINIC_A = "مجمع الأمل الطبي";
const CLINIC_B = "مستوصف السلام";
const patient = uniquePhone();
const admin = uniquePhone();
const patientName = `مريض سجل ${Date.now() % 100000}`;
const complaint = "ألم في الحلق وحرارة منذ يومين";
const STATE = {
  patient: "test-results/phase4-patient.json",
  a: "test-results/phase4-doctor-a.json",
  b: "test-results/phase4-doctor-b.json",
};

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

async function joinQueue(page: Page, doctorName: string, search: string) {
  await page.goto("/search");
  await page.getByLabel(ar.search.q).fill(search);
  await page.getByRole("button", { name: ar.common.search }).click();
  await page.getByTestId("doctor-card").filter({ hasText: doctorName }).click();
  await page.getByRole("tab", { name: ar.doctor.joinQueue }).click();
  await page.getByRole("button", { name: ar.doctor.confirmJoin }).click();
}

/** A doctor's context, signed in once and reused (login codes are rate limited). */
async function doctorPage(
  browser: Browser,
  who: typeof DOCTOR_A,
  state: string,
  signedIn: boolean,
) {
  const context = await browser.newContext({ storageState: signedIn ? state : undefined });
  const page = await context.newPage();
  if (!signedIn) {
    await login(page, who.local, who.e164);
    await context.storageState({ path: state });
  }
  return { context, page };
}

async function openPatient(page: Page, clinic: string) {
  await page.goto("/dashboard");
  await page.getByTestId("facility-card").filter({ hasText: clinic }).click();
  await page.getByTestId("open-clinic").click();
  await page.getByTestId("clinic-patient").filter({ hasText: patientName }).first().click();
  await expect(page.getByTestId("patient-name")).toHaveText(patientName);
}

test("patient joins today's queue at both clinics", async ({ page }) => {
  await login(page, patient.local, patient.e164, patientName);
  await page.goto("/profile");
  await page.getByLabel(ar.profile.fullName).first().fill(patientName);
  await page.getByLabel(ar.profile.dob).first().fill("1990-03-03");
  await page.getByLabel(ar.profile.sex).first().selectOption("female");
  await page.getByTestId("my-profile").getByRole("button", { name: ar.common.save }).click();
  await expect(page.getByText(ar.profile.saved)).toBeVisible();

  await joinQueue(page, DOCTOR_A.name, "انور الاغبري");
  await expect(page).toHaveURL(/\/appointments\/\d+/);
  await joinQueue(page, DOCTOR_B.name, "هشام الصلوي");
  await expect(page).toHaveURL(/\/appointments\/\d+/);
  await page.context().storageState({ path: STATE.patient });
});

test("doctor A records a visit with a diagnosis and a file", async ({ browser }) => {
  const { context, page } = await doctorPage(browser, DOCTOR_A, STATE.a, false);
  await openPatient(page, CLINIC_A);
  const form = page.getByTestId("visit-form");
  await form.getByLabel(ar.record.complaint).fill(complaint);
  await form.getByLabel(ar.record.plan).fill("باراسيتامول وسوائل دافئة");
  await form.getByLabel(ar.visit.icdSearch).fill("التهاب البلعوم");
  await page.getByTestId("icd-option").first().click();
  await expect(page.getByTestId("picked-diagnoses")).toContainText(ar.record.primary);
  await page.getByTestId("save-visit").click();
  await expect(page.getByText(ar.visit.visitSaved)).toBeVisible();
  await expect(page.getByTestId("previous-visits")).toContainText(complaint);

  await page.getByTestId("upload-form").getByLabel(ar.record.uploadTitle).fill("مسحة حلق");
  await page
    .getByTestId("upload-form")
    .getByLabel(ar.record.uploadFile)
    .setInputFiles({
      name: "swab.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.from("%PDF-1.4\n% e2e\n"),
    });
  await page.getByRole("button", { name: ar.record.upload }).click();
  await expect(page.getByTestId("attachment").filter({ hasText: "مسحة حلق" })).toBeVisible();
  await context.close();
});

test("doctor B is refused, asks by SMS code and then sees the visit", async ({ browser }) => {
  const { context, page } = await doctorPage(browser, DOCTOR_B, STATE.b, false);
  await openPatient(page, CLINIC_B);
  await expect(page.getByTestId("access-level")).toHaveText(ar.visit.levels.facility);
  await expect(page.getByTestId("previous-visits")).not.toContainText(complaint);

  await page.getByTestId("request-access").click();
  await expect(page.getByText(ar.visit.requestSent)).toBeVisible();
  await expect.poll(() => lastSmsCode(patient.e164)).not.toBeNull();
  // The newest SMS to the patient is the consent code (its text names the doctor).
  await page.getByLabel(ar.visit.code).fill(lastSmsCode(patient.e164)!);
  await page.getByRole("button", { name: ar.visit.verify }).click();
  await expect(page.getByTestId("access-level")).toHaveText(ar.visit.levels.full);
  await expect(page.getByTestId("previous-visits")).toContainText(complaint);
  await expect(page.getByTestId("attachment").filter({ hasText: "مسحة حلق" })).toBeVisible();
  await context.close();
});

test("patient revokes and doctor B is refused again", async ({ browser }) => {
  const context = await browser.newContext({ storageState: STATE.patient });
  const page = await context.newPage();
  await openRecord(page);
  await expect(page.getByTestId("visit-card").filter({ hasText: complaint })).toBeVisible();
  await page.getByRole("tab", { name: ar.record.tabs.consents }).click();
  const row = page.getByTestId("consent-row").filter({ hasText: CLINIC_B });
  await expect(row).toContainText(ar.record.method.sms);
  await row.getByRole("button", { name: ar.record.revoke }).click();
  await expect(page.getByText(ar.record.revokedDone)).toBeVisible();
  await context.close();

  const doctor = await doctorPage(browser, DOCTOR_B, STATE.b, true);
  await openPatient(doctor.page, CLINIC_B);
  await expect(doctor.page.getByTestId("access-level")).toHaveText(ar.visit.levels.facility);
  await expect(doctor.page.getByTestId("previous-visits")).not.toContainText(complaint);
  await doctor.context.close();
});

test("doctor B opens the record in an emergency", async ({ browser }) => {
  const { context, page } = await doctorPage(browser, DOCTOR_B, STATE.b, true);
  await openPatient(page, CLINIC_B);
  await page
    .getByLabel(ar.visit.emergencyReason)
    .fill("فقدت الوعي في العيادة ونحتاج معرفة تاريخها");
  await page.getByRole("button", { name: ar.visit.emergencyOpen }).click();
  await expect(page.getByTestId("access-level")).toHaveText(ar.visit.levels.emergency);
  await expect(page.getByTestId("previous-visits")).toContainText(complaint);
  await context.close();
});

test("admin reviews the emergency access", async ({ page }) => {
  manage("create_platform_admin", "--phone", admin.local, "--name", "مدير تجريبي");
  await page.goto("/login");
  await page.getByLabel(ar.login.phoneLabel).fill(admin.local);
  await page.getByRole("button", { name: ar.login.sendCode }).click();
  await expect.poll(() => lastSmsCode(admin.e164)).not.toBeNull();
  await page.getByLabel(ar.login.codeLabel).fill(lastSmsCode(admin.e164)!);
  await page.getByRole("button", { name: ar.login.verify, exact: true }).click();
  const secret = (await page.getByTestId("totp-secret").textContent())!.trim();
  await page.getByLabel(ar.twofa.confirmLabel).fill(totp(secret));
  await page.getByRole("button", { name: ar.twofa.enable }).click();
  await page.getByRole("button", { name: ar.twofa.recoveryDone }).click();

  await page.goto("/admin/emergency");
  // Newest first; earlier local runs may have left older pending rows.
  const rows = page.getByTestId("emergency-row").filter({ hasText: "فقدت الوعي في العيادة" });
  await expect(rows.first()).toContainText(DOCTOR_B.name);
  const before = await rows.count();
  await rows
    .first()
    .getByRole("button", { name: ar.emergencyReview.justified, exact: true })
    .click();
  await expect(rows).toHaveCount(before - 1);
});

test("patient sees every access in the log", async ({ browser }) => {
  const context = await browser.newContext({ storageState: STATE.patient });
  const page = await context.newPage();
  await openRecord(page);
  await page.getByRole("tab", { name: ar.record.tabs.log }).click();
  const rows = page.getByTestId("log-row");
  await expect(rows.filter({ hasText: ar.record.emergencyMark }).first()).toContainText(
    DOCTOR_B.name,
  );
  await expect(rows.filter({ hasText: ar.record.smsMark })).toContainText(DOCTOR_B.name);
  await expect(rows.filter({ hasText: DOCTOR_A.name }).first()).toBeVisible();
  await context.close();
});
