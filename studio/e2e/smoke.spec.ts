import { expect, test } from "@playwright/test";
import { openPicker } from "./helpers.js";

test("a new project opens in the workspace, which the palette and the dividers drive", async ({
  page,
}) => {
  await openPicker(page);
  await expect(page).toHaveTitle("llgambits studio");
  await expect(
    page.getByRole("heading", { level: 1, name: "llgambits studio" }),
  ).toBeVisible();

  // An error from the server shows in words next to the action.
  await page.getByLabel("Folder path").fill("/definitely/not/a/project");
  await page.getByRole("button", { name: "Open", exact: true }).click();
  await expect(page.getByRole("alert")).toBeVisible();

  await page.getByLabel("Name", { exact: true }).first().fill("E2E project");
  await page.getByRole("button", { name: "Create" }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "E2E project" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Play" })).toHaveAttribute(
    "aria-disabled",
    "true",
  );

  // The command palette opens with Ctrl+K and closes with Escape.
  await page.keyboard.press("Control+k");
  await expect(page.getByRole("combobox")).toBeFocused();
  await page.keyboard.type("close");
  await expect(page.getByRole("option")).toHaveText("Close project");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("combobox")).toBeHidden();

  // A divider moves with the arrow keys and collapses with Enter.
  const divider = page.getByRole("separator", {
    name: "Resize the left panel",
  });
  await divider.focus();
  await expect(divider).toHaveAttribute("aria-valuenow", "260");
  await page.keyboard.press("ArrowRight");
  await expect(divider).toHaveAttribute("aria-valuenow", "276");
  await page.keyboard.press("Enter");
  await expect(divider).toHaveAttribute("aria-valuenow", "0");

  // Closing the project goes back to the picker.
  await page.getByRole("button", { name: "Close project" }).click();
  await expect(
    page.getByRole("heading", { name: "New project" }),
  ).toBeVisible();
});
