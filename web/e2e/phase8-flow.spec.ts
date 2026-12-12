import { expect, test } from "@playwright/test";
import ar from "../messages/ar.json";
import { BACKEND_DIR, lastSmsCode, manage, openRecord, uniquePhone } from "./helpers";

/**
 * Phase 8: terms and privacy pages, accepting them at sign-in, asking again after a new
 * version, and the record-sharing explainer before the first look at the record.
 */

test.skip(!BACKEND_DIR, "full-stack test: set E2E_BACKEND_DIR");

const user = uniquePhone();

test("terms and privacy pages are public and linked from every page", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("contentinfo").getByRole("link", { name: ar.footer.terms }).click();
  await expect(page).toHaveURL(/\/terms$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("شروط الاستخدام");
  await expect(page.getByText("ليست خدمة طوارئ")).toBeVisible();
  await page.goto("/privacy");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("سياسة الخصوصية");
  await expect(page.getByText("من يرى سجلك الطبي")).toBeVisible();
});

test("signing in accepts the terms; a new version asks again; record explainer once", async ({
  page,
}) => {
  await page.goto("/login");
  await page.getByLabel(ar.login.phoneLabel).fill(user.local);
  await page.getByRole("button", { name: ar.login.sendCode }).click();
  await expect(page.getByTestId("login-agree")).toBeVisible();
  await expect.poll(() => lastSmsCode(user.e164)).not.toBeNull();
  await page.getByLabel(ar.login.codeLabel).fill(lastSmsCode(user.e164)!);
  await page.getByLabel(ar.login.nameLabel).fill("مستخدم الشروط");
  await page.getByRole("button", { name: ar.login.verify, exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByTestId("terms-gate")).toHaveCount(0);

  // As if a new version had been published since.
  manage(
    "shell",
    "-c",
    `from apps.accounts.models import User; User.objects.filter(phone="${user.e164}").update(terms_version="old")`,
  );
  await page.reload();
  const gate = page.getByTestId("terms-gate");
  await expect(gate).toBeVisible();
  await page.screenshot({ path: "test-results/phase8-terms-gate.png" });
  await gate.getByRole("button", { name: ar.legal.accept }).click();
  await expect(gate).toHaveCount(0);

  await page.goto("/record");
  await expect(page.getByTestId("record-consent")).toContainText("قبل أن تفتح سجلك الطبي");
  await page.screenshot({ path: "test-results/phase8-record-consent.png" });
  await openRecord(page);
  await openRecord(page); // only once
  await expect(page.getByTestId("record-consent")).toHaveCount(0);
});
