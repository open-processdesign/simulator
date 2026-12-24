import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests of the built site with the real engine (T1017). See README.md.
 * E2E_CHROME: path of an installed Chrome, where Playwright's own browser cannot be downloaded.
 * E2E_BROWSER: chromium (default), firefox or webkit (T1018).
 */
const executablePath = process.env.E2E_CHROME;
const DEVICES = { chromium: devices["Desktop Chrome"], firefox: devices["Desktop Firefox"], webkit: devices["Desktop Safari"] };
const browser = (process.env.E2E_BROWSER || "chromium") as keyof typeof DEVICES;

export default defineConfig({
  testDir: "./e2e",
  // The engine downloads Python once per test page; a slow network must not look like a wrong result.
  timeout: 180_000,
  expect: { timeout: 15_000 },
  retries: process.env.CI ? 1 : 0,
  workers: 2,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    ...DEVICES[browser],
    baseURL: "http://localhost:4173/",
    viewport: { width: 1440, height: 900 },
    locale: "en-US",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    launchOptions: executablePath ? { executablePath, args: ["--no-proxy-server"] } : {},
  },
  webServer: { command: "npx vite preview --port 4173 --strictPort", url: "http://localhost:4173/", reuseExistingServer: !process.env.CI },
});
