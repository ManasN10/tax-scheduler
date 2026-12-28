import { defineConfig } from "@playwright/test";

const port = process.env["E2E_PORT"] ?? "22110";

export default defineConfig({
  testDir: "e2e",
  outputDir: "test-results",
  // The tests share one clinic, so they take turns.
  workers: 1,
  timeout: 45_000,
  reporter: [["list"]],
  use: {
    baseURL: `http://localhost:${port}`,
    viewport: { width: 1360, height: 900 },
    trace: "retain-on-failure",
    launchOptions: { executablePath: process.env["CHROME_PATH"] || undefined },
  },
  webServer: {
    command: "uv run --no-sync python -m scripts.e2e_server",
    cwd: "..",
    url: `http://localhost:${port}/health`,
    env: { PYTHONPATH: "api:.", E2E_PORT: port },
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
