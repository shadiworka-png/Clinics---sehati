import { expect, test, type Page } from "@playwright/test";
import ar from "../messages/ar.json";
import { BACKEND_DIR, lastSmsCode, manage, totp, uniquePhone } from "./helpers";

/**
 * Phase 1 "done when": owner registers a facility, admin approves it, owner adds a doctor and a
 * receptionist, and the receptionist can sign in to the facility.
 * Needs the real backend (E2E_BACKEND_DIR) with SMS_PROVIDER=FileSMSProvider.
 */
test.skip(!BACKEND_DIR, "full-stack test: set E2E_BACKEND_DIR");
test.describe.configure({ mode: "serial" });
test.use({ viewport: { width: 412, height: 915 } }); // small Android screen

async function requestAndEnterCode(page: Page, local: string, e164: string, name?: string) {
  await page.goto("/login");
  await page.getByLabel(ar.login.phoneLabel).fill(local);
  await page.getByRole("button", { name: ar.login.sendCode }).click();
  await expect(page.getByLabel(ar.login.codeLabel)).toBeVisible();
  await expect.poll(() => lastSmsCode(e164)).not.toBeNull();
  await page.getByLabel(ar.login.codeLabel).fill(lastSmsCode(e164)!);
  if (name) await page.getByLabel(ar.login.nameLabel).fill(name);
  await page.getByRole("button", { name: ar.login.verify, exact: true }).click();
}

/** Finish authenticator enrollment shown on screen; returns the secret. */
async function enrollTotp(page: Page): Promise<string> {
  const secret = (await page.getByTestId("totp-secret").textContent())!.trim();
  await page.getByLabel(ar.twofa.confirmLabel).fill(totp(secret));
  await page.getByRole("button", { name: ar.twofa.enable }).click();
  await expect(page.getByTestId("recovery-codes")).toBeVisible();
  await page.getByRole("button", { name: ar.twofa.recoveryDone }).click();
  return secret;
}

const owner = uniquePhone();
const admin = uniquePhone();
const doctor = uniquePhone();
const receptionist = uniquePhone();
const facilityName = `عيادة اختبار ${Date.now() % 100000}`;
let ownerSecret = "";

test("owner signs up, enables 2FA and registers a facility with a license", async ({ page }) => {
  await requestAndEnterCode(page, owner.local, owner.e164, "مالك تجريبي");
  await expect(page).toHaveURL(/\/dashboard/);

  await page.getByRole("link", { name: ar.dashboard.registerFacility }).click();
  await expect(page).toHaveURL(/\/security/); // 2FA step-up before becoming an owner
  ownerSecret = await enrollTotp(page);
  await expect(page).toHaveURL(/\/facilities\/new/);

  await page.getByLabel(ar.facility.name).fill(facilityName);
  await page.getByLabel(ar.facility.district).selectOption({ label: "صالة" });
  await page.getByLabel(ar.facility.address).fill("شارع التحرير");
  await page.getByLabel(ar.facility.phone).fill("04234567");
  await page.getByRole("button", { name: ar.facility.register }).click();
  await expect(page.getByText(ar.facility.pendingNote)).toBeVisible();

  await page.getByTestId("license-input").setInputFiles({
    name: "license.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4\n% e2e test license\n"),
  });
  await expect(page.getByText(ar.facility.uploaded)).toBeVisible();
  await expect(page.getByText("license.pdf")).toBeVisible();
});

test("admin enrolls 2FA and approves the facility", async ({ page }) => {
  manage("create_platform_admin", "--phone", admin.local, "--name", "مدير تجريبي");
  await requestAndEnterCode(page, admin.local, admin.e164);
  await enrollTotp(page);
  await page.goto("/admin");
  await page.getByTestId("pending-list").getByText(facilityName).click();
  await expect(page.getByRole("heading", { name: facilityName })).toBeVisible();
  await page.getByRole("button", { name: ar.admin.approve }).click();
  await expect(page.getByText(ar.admin.decisionDone)).toBeVisible();
  await expect(page.getByText(ar.facilityStatus.approved)).toBeVisible();
});

test("owner logs in with 2FA and adds a doctor and a receptionist", async ({ page }) => {
  // Fresh login: owners must pass the authenticator step every time.
  await requestAndEnterCode(page, owner.local, owner.e164);
  await expect(page.getByText(ar.login.totpTitle)).toBeVisible();
  await page.getByLabel(ar.login.totpLabel).fill(totp(ownerSecret));
  await page.getByRole("button", { name: ar.login.verify, exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard/);

  await page.getByTestId("facility-card").filter({ hasText: facilityName }).click();
  await page.getByRole("tab", { name: ar.facility.tabs.staff }).click();

  const addStaff = async (phone: string, name: string, role: string) => {
    await page.getByLabel(ar.staff.phone).fill(phone);
    await page.getByLabel(ar.staff.name).fill(name);
    await page.getByLabel(ar.staff.role).selectOption({ label: role });
    await page.getByRole("button", { name: ar.common.add }).click();
    await expect(page.getByTestId("staff-list").getByText(name)).toBeVisible();
  };
  await addStaff(doctor.local, "د. اختبار الطبيب", ar.roles.doctor);
  await addStaff(receptionist.local, "موظفة الاستقبال", ar.roles.receptionist);

  await page.getByRole("tab", { name: ar.facility.tabs.services }).click();
  await page.getByLabel(ar.services.name).fill("كشف عام");
  await page.getByLabel(ar.services.price).fill("3000");
  await page.getByRole("button", { name: ar.common.add }).click();
  await expect(page.getByTestId("services-list").getByText("كشف عام")).toBeVisible();
});

test("receptionist signs in without 2FA and sees the facility", async ({ page }) => {
  await requestAndEnterCode(page, receptionist.local, receptionist.e164);
  await expect(page).toHaveURL(/\/dashboard/);
  const card = page.getByTestId("facility-card").filter({ hasText: facilityName });
  await expect(card).toContainText(ar.roles.receptionist);
  await card.click();
  await expect(page.getByRole("tab", { name: ar.facility.tabs.staff })).toHaveCount(0);
  await page.getByRole("tab", { name: ar.facility.tabs.doctors }).click();
  await expect(page.getByText("د. اختبار الطبيب")).toBeVisible();
});
