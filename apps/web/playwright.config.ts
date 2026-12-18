import { defineConfig, devices } from "@playwright/test";
import { join } from "node:path";
import { tmpdir } from "node:os";

const API_PORT = 8001;
const WEB_PORT = 3001;
const dir = join(tmpdir(), "dukaan-e2e").replace(/\\/g, "/");
export const API = `http://127.0.0.1:${API_PORT}`;

export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: `http://localhost:${WEB_PORT}`, ...devices["Pixel 7"], trace: "retain-on-failure" },
  webServer: [
    {
      command: `node ../../scripts/py.mjs -m app.devserver --port ${API_PORT} --fresh --seed`,
      url: `${API}/health`,
      timeout: 120_000,
      reuseExistingServer: false,
      env: {
        MOCK_MODE: "true",
        DATABASE_URL: `sqlite:///${dir}/e2e.db`,
        STORAGE_DIR: `${dir}/storage`,
        API_URL: API,
        APP_URL: `http://localhost:${WEB_PORT}`,
        RUN_WORKER: "true",
        RUN_SCHEDULER: "false",
      },
    },
    {
      command: `pnpm exec next dev -p ${WEB_PORT}`,
      url: `http://localhost:${WEB_PORT}`,
      timeout: 240_000,
      reuseExistingServer: false,
      env: { NEXT_PUBLIC_API_URL: API, API_URL: API, NEXT_DIST_DIR: ".next-e2e" },
    },
  ],
});
