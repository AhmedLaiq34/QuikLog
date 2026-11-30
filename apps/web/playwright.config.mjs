// Browser tests. They need PostgreSQL running and its DSNs in the environment: use
// "make -C ops e2e". Two servers start here: the API with recorded model replies, and a
// production build of the dashboard pointed at it.
import { defineConfig, devices } from "@playwright/test";

const api = "http://127.0.0.1:8765";
const web = "http://127.0.0.1:3765";

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  forbidOnly: !!process.env.CI,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { baseURL: web, trace: "retain-on-failure" },
  projects: [{
    name: "chromium",
    use: {
      ...devices["Desktop Chrome"],
      // CHROME_BIN picks an installed browser instead of Playwright's download.
      launchOptions: { executablePath: process.env.CHROME_BIN || undefined },
    },
  }],
  webServer: [
    {
      command: `${process.env.E2E_PYTHON || ".venv/bin/python"} -m tests.e2e.serve`,
      cwd: "../..",
      url: `${api}/api/health`,
      gracefulShutdown: { signal: "SIGTERM", timeout: 10_000 },
    },
    {
      // The API address is fixed into the build, so the build happens here.
      command: "npx next build && npx next start --hostname 127.0.0.1 --port 3765",
      env: { QWIKLOG_API_URL: api },
      url: web,
      timeout: 240_000,
    },
  ],
});
