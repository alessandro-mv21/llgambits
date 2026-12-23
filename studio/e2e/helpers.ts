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

/** The cell of the board, which is one `gridcell` named by its coordinates. */
export const cellAt = (page: Page, x: number, y: number) =>
  page.getByRole("gridcell", { name: new RegExp(`^${x}, ${y}(,|$)`) });

/** The middle of a cell on the screen, once the board has been scrolled into view. */
async function middleOf(page: Page, x: number, y: number) {
  const box = await cellAt(page, x, y).boundingBox();
  if (box === null) throw new Error(`The cell ${x}, ${y} is not on the screen`);
  return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
}

/**
 * Presses on a cell, moves the pointer over the cells on the way to another,
 * and lets go: a paint stroke, or a unit dragged to its new cell. A cell given
 * twice is a click.
 */
export async function drag(
  page: Page,
  from: [number, number],
  to: [number, number],
): Promise<void> {
  await page.getByRole("grid", { name: "Board" }).scrollIntoViewIfNeeded();
  const start = await middleOf(page, ...from);
  const end = await middleOf(page, ...to);
  await page.mouse.move(start.x, start.y);
  await page.mouse.down();
  await page.mouse.move(end.x, end.y, { steps: 10 });
  await page.mouse.up();
}
