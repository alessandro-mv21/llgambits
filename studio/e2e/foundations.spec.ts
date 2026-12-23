import { readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";
import { openPicker } from "./helpers.js";

// The folder the studio under test keeps its projects in (see
// `playwright.config.ts`).
const projectsDir = process.env.STUDIO_E2E_PROJECTS_DIR;

/** How many files of a kind the example project holds in its content folder. */
function exampleCount(kind: string): number {
  const folder = fileURLToPath(
    new URL(`../../examples/sampler/content/${kind}`, import.meta.url),
  );
  return readdirSync(folder).filter((name) => name.endsWith(".json")).length;
}

/** Writes invalid JSON into a file of a project, as another program would. */
function breakFile(relative: string): void {
  if (!projectsDir) throw new Error("STUDIO_E2E_PROJECTS_DIR is not set");
  writeFileSync(join(projectsDir, relative), "{ this is not json");
}

test("a designer opens the example and follows a problem", async ({ page }) => {
  await openPicker(page);
  const copyForm = page.locator("form", {
    has: page.getByRole("heading", { name: "Copy the example" }),
  });
  await copyForm.getByLabel("Name").fill("My sampler");
  await copyForm.getByRole("button", { name: "Copy", exact: true }).click();

  const tree = page.getByRole("tree", { name: "Library" });
  await expect(tree).toContainText(
    new RegExp(`Scenarios\\s*${exampleCount("scenarios")}\\b`),
  );
  await expect(tree).toContainText(
    new RegExp(`Statuses\\s*${exampleCount("statuses")}\\b`),
  );

  // Single click selects: the Properties panel shows what it uses.
  const properties = page.getByRole("complementary", { name: "Properties" });
  await page.getByRole("treeitem", { name: "Healing Fire" }).click();
  await expect(properties.getByRole("button", { name: /burn/ })).toBeVisible();

  // Double click opens the editor, and Properties shows its form.
  await page.getByRole("treeitem", { name: "Healing Fire" }).dblclick();
  await expect(page.getByRole("tab", { name: /Healing Fire/ })).toBeVisible();
  await expect(
    page.getByRole("heading", { level: 2, name: "Healing Fire" }),
  ).toBeVisible();
  await expect(properties.getByLabel("Name")).toHaveValue("Healing Fire");

  // Break a file on disk, as another program would.
  breakFile("my-sampler/content/statuses/burn.json");
  await expect(page.getByRole("tab", { name: /Problems \([1-9]/ })).toBeVisible(
    { timeout: 5000 },
  );
  await expect(page.getByText("Files changed on disk: reloaded")).toBeVisible();

  // Follow the problem to its definition.
  await page.getByRole("tab", { name: /Problems/ }).click();
  await page.getByRole("row", { name: /burn\.json/ }).click();
  await expect(page.getByRole("tab", { name: /burn/i })).toBeVisible();
  await expect(
    page.getByRole("heading", { level: 2, name: "burn" }),
  ).toBeVisible();
  await expect(page.getByRole("region", { name: "File text" })).toContainText(
    "this is not json",
  );
});
