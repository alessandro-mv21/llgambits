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
