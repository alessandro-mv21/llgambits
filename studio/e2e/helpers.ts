import { join } from "node:path";
import { expect, type Page } from "@playwright/test";

/**
 * Opens the studio on its project picker. The server keeps the project that
 * an earlier test opened, so the page may show that workspace first.
 */
export async function openPicker(page: Page): Promise<void> {
  await page.goto("/");
  const picker = page.getByRole("heading", { name: "New project" });
  const close = page.getByRole("button", { name: "Close project" });
  await expect(picker.or(close)).toBeVisible();
  if (await close.isVisible()) await close.click();
  await expect(picker).toBeVisible();
}

/** The folder the studio under test keeps its projects in (see `playwright.config.ts`). */
export function projectsDir(): string {
  const dir = process.env.STUDIO_E2E_PROJECTS_DIR;
  if (!dir) throw new Error("STUDIO_E2E_PROJECTS_DIR is not set");
  return dir;
}

/**
 * Starts from a pristine copy of the example: a project named after `prefix`
 * (lowercase, no spaces, with a suffix that keeps repeated runs apart), open
 * in the workspace. Returns the project's folder.
 */
export async function openExampleCopy(
  page: Page,
  prefix: string,
): Promise<string> {
  const name = `${prefix}-${Date.now().toString(36)}`;
  await openPicker(page);
  const copyForm = page.locator("form", {
    has: page.getByRole("heading", { name: "Copy the example" }),
  });
  await copyForm.getByLabel("Name").fill(name);
  await copyForm.getByRole("button", { name: "Copy", exact: true }).click();
  await expect(page.getByRole("tree", { name: "Library" })).toBeVisible();
  return join(projectsDir(), name);
}
