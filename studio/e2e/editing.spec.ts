import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { openExampleCopy } from "./helpers.js";

/** The parsed file of a definition, as it is on disk now. */
function onDisk(directory: string, file: string): Record<string, unknown> {
  return JSON.parse(readFileSync(join(directory, file), "utf8"));
}

/** Opens a definition from the library, in a tab with its editor. */
async function openDefinition(page: Page, name: string): Promise<void> {
  await page.getByRole("treeitem", { name }).dblclick();
  await expect(page.getByRole("heading", { level: 2, name })).toBeVisible();
}

const FIREBALL = "content/skills/fireball.json";

test("a designer edits a skill, sees the error, undoes it", async ({
  page,
}) => {
  const directory = await openExampleCopy(page, "edit-undo");
  await openDefinition(page, "Fireball");
  const properties = page.getByRole("complementary", { name: "Properties" });
  const distance = properties.getByLabel("Max distance");
  await expect(distance).toHaveValue("10");

  await distance.fill("-1");
  await expect(
    properties.locator("[data-path='max_distance']").getByRole("listitem"),
  ).toHaveCount(1);
  // The file keeps what was typed, problem or not.
  await expect.poll(() => onDisk(directory, FIREBALL).max_distance).toBe(-1);
  await expect(
    page.getByRole("status").filter({ hasText: "Saved" }),
  ).toBeVisible();
  // Problems lists it, and the scenarios that now cannot use the skill.
  await page.getByRole("tab", { name: /^Problems/ }).click();
  await expect(page.getByRole("row", { name: /fireball\.json/ })).toContainText(
    "greater than or equal to 0",
  );

  // Ctrl+Z works from the field itself.
  await distance.press("Control+z");
  await expect(distance).toHaveValue("10");
  await expect(
    properties.locator("[data-path='max_distance']").getByRole("listitem"),
  ).toHaveCount(0);
  await expect.poll(() => onDisk(directory, FIREBALL).max_distance).toBe(10);
  await expect(page.getByRole("tab", { name: "Problems (0)" })).toBeVisible();
});

test("an edit survives an immediate reload", async ({ page }) => {
  const directory = await openExampleCopy(page, "edit-reload");
  await openDefinition(page, "Fireball");
  const properties = page.getByRole("complementary", { name: "Properties" });
  await properties.getByLabel("Name").fill("Comet");
  // Reload at once: the page leaving must not drop the pending save.
  await page.reload();
  await expect(page.getByRole("treeitem", { name: "Comet" })).toBeVisible();
  await expect(page.getByRole("treeitem", { name: "Fireball" })).toHaveCount(0);
  expect(onDisk(directory, FIREBALL).name).toBe("Comet");
});

test("rename a status and its users follow", async ({ page }) => {
  const directory = await openExampleCopy(page, "edit-rename");
  await openDefinition(page, "Burning Mark");
  const reactions = page.getByRole("region", { name: "Reactions" });
  await expect(reactions).toContainText("Burn");

  const burn = page.getByRole("treeitem", { name: "Burn", exact: true });
  await burn.focus();
  await page.keyboard.press("F2");
  const renaming = page.getByRole("dialog", { name: /^Rename/ });
  await renaming.getByLabel("New id").fill("scorch");
  await renaming.getByRole("button", { name: "Check" }).click();
  for (const file of [
    "content/passives/burning_mark.json",
    "content/passives/healing_fire.json",
  ]) {
    await expect(renaming).toContainText(file);
  }
  await renaming.getByRole("button", { name: "Rename", exact: true }).click();
  await expect(page.getByText("Renamed Burn to scorch.")).toBeVisible();

  // The library has caught up with the rename before anything is checked.
  await expect(page.getByTitle("content/statuses/scorch.json")).toBeVisible();

  // The users now name the new id, and their sentences still read "Burn".
  const mark = JSON.stringify(
    onDisk(directory, "content/passives/burning_mark.json"),
  );
  expect(mark).toContain('"status":"scorch"');
  expect(mark).not.toContain('"burn"');
  await expect(reactions).toContainText("Burn");

  // The other user of Burn follows too: its sentence names Burn by its name
  // (a dangling id would read "scorch" or be a problem).
  await openDefinition(page, "Healing Fire");
  await expect(page.getByRole("region", { name: "Reactions" })).toContainText(
    "Burn",
  );
  await expect(page.getByRole("tab", { name: "Problems (0)" })).toBeVisible();
});

test("a new skill from the library", async ({ page }) => {
  const directory = await openExampleCopy(page, "edit-new");
  await page.getByRole("button", { name: "New skill" }).click();
  const creating = page.getByRole("dialog", { name: "New skill" });
  await creating.getByLabel("Name").fill("Spark");
  await creating.getByRole("button", { name: "Create" }).click();

  await expect(
    page.getByRole("heading", { level: 2, name: "Spark" }),
  ).toBeVisible();
  await expect(page.getByRole("tab", { name: /Spark/ })).toBeVisible();
  // The summary sentence reads, and nothing is wrong.
  await expect(page.locator(".summary")).not.toHaveClass(/quiet/);
  await expect(page.locator(".summary")).not.toContainText("incomplete");
  // The library has the new file before the count of problems means anything.
  await expect(page.getByRole("treeitem", { name: "Spark" })).toBeVisible();
  await expect(page.getByRole("tab", { name: "Problems (0)" })).toBeVisible();
  expect(onDisk(directory, "content/skills/spark.json").name).toBe("Spark");
});

test("a change on disk while editing is not overwritten", async ({ page }) => {
  const directory = await openExampleCopy(page, "edit-conflict");
  await openDefinition(page, "Fireball");
  const properties = page.getByRole("complementary", { name: "Properties" });
  await expect(properties.getByLabel("Max distance")).toHaveValue("10");

  // Another program writes the file; then the designer edits. The change
  // watcher polls every 2 s, and if it saw the file before the edit the editor
  // would reload it quietly instead of raising the banner: the window is the
  // few milliseconds between the next two statements, which is negligible.
  const other = { ...onDisk(directory, FIREBALL), max_distance: 4 };
  writeFileSync(join(directory, FIREBALL), JSON.stringify(other, null, 2));
  await properties.getByLabel("Name").fill("Comet");

  const banner = page.getByText(/changed on disk while you were editing it/);
  await expect(banner).toBeVisible();
  expect(onDisk(directory, FIREBALL).name).toBe("Fireball");

  await page.getByRole("button", { name: "Load the file" }).click();
  await expect(banner).toHaveCount(0);
  await expect(properties.getByLabel("Max distance")).toHaveValue("4");
  await expect(properties.getByLabel("Name")).toHaveValue("Fireball");
  expect(onDisk(directory, FIREBALL).name).toBe("Fireball");
});
