import { expect, test } from "@playwright/test";
import { openPicker } from "./helpers.js";

test("a designer creates, renames, deletes and restores a definition", async ({
  page,
}) => {
  await openPicker(page);
  const copyForm = page.locator("form", {
    has: page.getByRole("heading", { name: "Copy the example" }),
  });
  await copyForm.getByLabel("Name").fill("Ops sampler");
  await copyForm.getByRole("button", { name: "Copy", exact: true }).click();

  // New: the dialog opens on the name, shows the id as it will be, and the
  // new definition opens in a tab.
  await page.getByRole("button", { name: "New skill" }).click();
  const creating = page.getByRole("dialog", { name: "New skill" });
  await expect(creating.getByLabel("Name")).toBeFocused();
  await creating.getByLabel("Name").fill("Spark Bolt!");
  await expect(creating.getByLabel("Id")).toHaveValue("spark_bolt");
  await creating.getByRole("button", { name: "Create" }).click();
  await expect(page.getByRole("tab", { name: /Spark Bolt!/ })).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);

  // Rename, from the editor: the dry run first, then the tab follows the id.
  await page.getByRole("button", { name: "Rename", exact: true }).click();
  const renaming = page.getByRole("dialog", { name: /^Rename/ });
  await expect(renaming.getByLabel("New id")).toBeFocused();
  await renaming.getByLabel("New id").fill("flash");
  await renaming.getByRole("button", { name: "Check" }).click();
  await expect(renaming).toContainText("No other file refers to it.");
  await renaming.getByRole("button", { name: "Rename", exact: true }).click();
  await expect(page.getByText("Renamed Spark Bolt! to flash.")).toBeVisible();
  await expect(page.getByRole("tab", { name: /Spark Bolt!/ })).toBeVisible();
  await expect(
    page.getByRole("treeitem", { name: "Spark Bolt!" }),
  ).toBeVisible();
  await expect(
    page.getByRole("tabpanel").getByText("content/skills/flash.json"),
  ).toBeVisible();

  // Delete, from the keyboard: the tab closes and Undo brings the file back.
  await page.getByRole("treeitem", { name: "Spark Bolt!" }).focus();
  await page.keyboard.press("Delete");
  const deleting = page.getByRole("dialog", { name: /^Delete/ });
  await deleting.getByRole("button", { name: "Delete", exact: true }).click();
  await expect(page.getByRole("tab", { name: /Spark Bolt!/ })).toHaveCount(0);
  await expect(page.getByText(/to the trash\./)).toBeVisible();
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByText("Restored skill Spark Bolt!.")).toBeVisible();
  await expect(
    page.getByRole("treeitem", { name: "Spark Bolt!" }),
  ).toBeVisible();

  // The trash lists it once it is deleted again.
  await page.getByRole("treeitem", { name: "Spark Bolt!" }).focus();
  await page.keyboard.press("Delete");
  await page
    .getByRole("dialog", { name: /^Delete/ })
    .getByRole("button", { name: "Delete", exact: true })
    .click();
  await page.getByRole("tab", { name: "Trash" }).click();
  await expect(page.getByRole("row", { name: /Spark Bolt!/ })).toBeVisible();
  await page.getByRole("button", { name: "Restore Spark Bolt!" }).click();
  await expect(page.getByText("The trash is empty.")).toBeVisible();
});
