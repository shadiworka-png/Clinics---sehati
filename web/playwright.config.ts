import { defineConfig, devices } from "@playwright/test";

const port = Number(process.env.PORT ?? 3000);
const baseURL = process.env.E2E_BASE_URL ?? `http://localhost:${port}`;

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["list"]] : "list",
  use: { baseURL, trace: "off", locale: "ar-YE" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    // Low-end Android profile: small screen, the spec's main target.
    // The full-stack flow already runs at a phone-sized viewport in the desktop project.
    { name: "mobile", use: { ...devices["Galaxy S9+"] }, testIgnore: /phase[1245678]-flow/ },
  ],
  webServer: process.env.E2E_BASE_URL
    ? undefined
    : {
        command: `npm run start -- -p ${port}`,
        url: baseURL,
        reuseExistingServer: !process.env.CI,
        timeout: 60_000,
      },
});
