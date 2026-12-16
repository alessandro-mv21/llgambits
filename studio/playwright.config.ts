import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig, devices } from "@playwright/test";

const port = 8766;
const url = `http://127.0.0.1:${port}`;

// A fresh, empty projects folder for every run. The config is loaded again in
// every worker, which must keep the folder the main process made (it passes
// it on in the environment); the specs write files into its projects.
const isWorker = process.env.TEST_WORKER_INDEX !== undefined;
const projectsDir =
  isWorker && process.env.STUDIO_E2E_PROJECTS_DIR
    ? process.env.STUDIO_E2E_PROJECTS_DIR
    : mkdtempSync(join(tmpdir(), "studio-e2e-"));
process.env.STUDIO_E2E_PROJECTS_DIR = projectsDir;

export default defineConfig({
  testDir: "e2e",
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  use: { baseURL: url },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  // Serves the build in dist/ (run `npm run build` first; `npm run e2e` does).
  webServer: {
    command: `uv run python -m src.studio --no-browser --port ${port} --projects-dir ${projectsDir}`,
    cwd: "..",
    url: `${url}/api/health`,
    reuseExistingServer: false,
  },
});
