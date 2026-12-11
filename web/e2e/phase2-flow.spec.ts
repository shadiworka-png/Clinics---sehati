import { expect, test, type Browser, type Page } from "@playwright/test";
import { readFileSync, existsSync } from "node:fs";
import ar from "../messages/ar.json";
import { BACKEND_DIR, lastSmsCode, manage, SMS_OUTBOX, uniquePhone } from "./helpers";

/**
 * Phase 2 "done when": a patient finds a doctor, joins the queue and watches it move live; the
 * receptionist runs the line (also offline) and the server ends up in the same state.
 * Needs the real backend (E2E_BACKEND_DIR) with seed_demo data and FileSMSProvider.
 */
test.skip(!BACKEND_DIR, "full-stack test: set E2E_BACKEND_DIR");
test.describe.configure({ mode: "serial" });
test.use({ viewport: { width: 412, height: 915 } });

const ER_DOCTOR = "د. أنور ناجي الأغبري"; // seed_demo: on duty around the clock
const RECEPTIONIST = { local: "700000030", e164: "+967700000030" };
const patient = uniquePhone();
const patientName = `مريضة اختبار ${Date.now() % 100000}`;
let appointmentUrl = "";
const PATIENT_STATE = "test-results/phase2-patient.json";

test.beforeAll(() => {
  manage("seed_demo");
});

async function login(page: Page, local: string, e164: string, name?: string) {
  await page.getByLabel(ar.login.phoneLabel).fill(local);
  await page.getByRole("button", { name: ar.login.sendCode }).click();
  await expect(page.getByLabel(ar.login.codeLabel)).toBeVisible();
  await expect.poll(() => lastSmsCode(e164)).not.toBeNull();
  await page.getByLabel(ar.login.codeLabel).fill(lastSmsCode(e164)!);
  if (name) await page.getByLabel(ar.login.nameLabel).fill(name);
  await page.getByRole("button", { name: ar.login.verify, exact: true }).click();
}

const DESK_STATE = "test-results/phase2-desk.json";
let deskSignedIn = false;

/** The receptionist signs in once (SMS codes are rate limited), later runs reuse the session. */
async function openDesk(browser: Browser) {
  const context = await browser.newContext({
    viewport: { width: 1024, height: 900 },
    storageState: deskSignedIn ? DESK_STATE : undefined,
  });
  const page = await context.newPage();
  if (deskSignedIn) {
    await page.goto("/dashboard");
  } else {
    await page.goto("/login");
    await login(page, RECEPTIONIST.local, RECEPTIONIST.e164);
    await expect(page).toHaveURL(/\/dashboard/);
    await context.storageState({ path: DESK_STATE });
    deskSignedIn = true;
  }
  await page.getByTestId("facility-card").first().click();
  await page.getByTestId("open-desk").click();
  await page.getByRole("tab", { name: ER_DOCTOR }).click();
  return { context, page };
}

function smsTo(phone: string): string[] {
  if (!existsSync(SMS_OUTBOX)) return [];
  return readFileSync(SMS_OUTBOX, "utf8")
    .trim()
    .split("\n")
    .filter(Boolean)
    .map((line) => JSON.parse(line) as { phone: string; message: string })
    .filter((m) => m.phone === phone)
    .map((m) => m.message);
}

test("patient finds a doctor, signs in and joins today's queue", async ({ page }) => {
  await page.goto("/search");
  await page.getByLabel(ar.search.q).fill("انور الاغبري"); // no hamza: still found
  await page.getByRole("button", { name: ar.common.search }).click();
  await page.getByTestId("doctor-card").filter({ hasText: ER_DOCTOR }).click();
  await expect(page.getByRole("heading", { name: ER_DOCTOR })).toBeVisible();

  await page.getByRole("tab", { name: ar.doctor.joinQueue }).click();
  await page.getByRole("link", { name: ar.doctor.loginToBook }).click();
  await login(page, patient.local, patient.e164, patientName);
  await expect(page).toHaveURL(/\/doctors\/\d+/);

  // First booking: the patient profile is still missing.
  await page.getByRole("tab", { name: ar.doctor.joinQueue }).click();
  await page.getByRole("button", { name: ar.doctor.confirmJoin }).click();
  await page.getByRole("link", { name: ar.doctor.completeProfile }).click();
  await page.getByLabel(ar.profile.fullName).first().fill(patientName);
  await page.getByLabel(ar.profile.dob).first().fill("1992-05-05");
  await page.getByLabel(ar.profile.sex).first().selectOption("female");
  await page.getByTestId("my-profile").getByRole("button", { name: ar.common.save }).click();
  await expect(page).toHaveURL(/\/doctors\/\d+/);

  await page.getByRole("tab", { name: ar.doctor.joinQueue }).click();
  await page.getByRole("button", { name: ar.doctor.confirmJoin }).click();
  await expect(page).toHaveURL(/\/appointments\/\d+/);
  await expect(page.getByText(ar.appointments.booked)).toBeVisible();
  await expect(page.getByTestId("my-number")).not.toHaveText("–");
  appointmentUrl = page.url().split("?")[0]!;
  await page.context().storageState({ path: PATIENT_STATE });
});

test("receptionist calls patients with 'next' and the patient's page follows live", async ({
  browser,
}) => {
  const patientContext = await browser.newContext({ storageState: PATIENT_STATE });
  const page = await patientContext.newPage();
  await page.goto(appointmentUrl);
  await expect(page.getByTestId("live-position")).toBeVisible();
  const desk = await openDesk(browser);
  for (let i = 0; i < 15; i++) {
    const current = (await desk.page.getByTestId("desk-current").textContent()) ?? "";
    if (current.includes(patientName)) break;
    await desk.page.getByTestId("desk-next").click();
    await expect(desk.page.getByTestId("desk-sync-state")).toHaveText(new RegExp(ar.desk.synced));
    await expect(desk.page.getByTestId("desk-next")).toBeEnabled({ timeout: 5000 });
  }
  await expect(desk.page.getByTestId("desk-current")).toContainText(patientName);
  // The patient sees it without reloading (WebSocket, or polling within ~15 s).
  await expect(page.getByTestId("live-headline")).toHaveText(ar.live.yourTurn, { timeout: 20_000 });
  // No app installed: "your turn" went out by SMS.
  await expect.poll(() => smsTo(patient.e164).some((m) => m.includes("حان دورك"))).toBe(true);
  await desk.context.close();
  await patientContext.close();
});

test("receptionist keeps working offline and everything syncs when back online", async ({
  browser,
}) => {
  const desk = await openDesk(browser);
  const walkIn = `حضوري بلا اتصال ${Date.now() % 100000}`;

  await desk.context.setOffline(true);
  await desk.page.getByTestId("walk-in-form").getByLabel(ar.desk.name).fill(walkIn);
  await desk.page.getByTestId("walk-in-form").getByLabel(ar.desk.dob).fill("1980-01-01");
  await desk.page.getByRole("button", { name: ar.desk.add }).click();
  await expect(desk.page.getByTestId("desk-offline")).toBeVisible();
  const row = desk.page.getByTestId("desk-entry").filter({ hasText: walkIn });
  await expect(row).toContainText(ar.desk.provisional);
  await expect(desk.page.getByTestId("desk-sync-state")).not.toHaveText(ar.desk.synced);

  // A refresh while offline loses nothing: the device kept the queue and the pending action.
  await desk.page.reload();
  await desk.page.getByRole("tab", { name: ER_DOCTOR }).click();
  await expect(desk.page.getByTestId("desk-entry").filter({ hasText: walkIn })).toBeVisible();

  await desk.context.setOffline(false);
  await expect(desk.page.getByTestId("desk-sync-state")).toHaveText(new RegExp(ar.desk.synced), {
    timeout: 30_000,
  });
  // The server has it now: a fresh page shows the walk-in with a final number.
  await desk.page.reload();
  await desk.page.getByRole("tab", { name: ER_DOCTOR }).click();
  const synced = desk.page.getByTestId("desk-entry").filter({ hasText: walkIn });
  await expect(synced).toBeVisible();
  await expect(synced).not.toContainText(ar.desk.provisional);
  await desk.context.close();
});
