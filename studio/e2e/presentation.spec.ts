import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { openExampleCopy } from "./helpers.js";

/** The parsed `presentation.json` of a project, as it is on disk now. */
function presentationOf(directory: string): {
  units?: Record<string, unknown>;
  statuses?: Record<string, unknown>;
} {
  return JSON.parse(readFileSync(join(directory, "presentation.json"), "utf8"));
}

test("a designer edits how things look, and a rename takes the look along", async ({
  page,
}) => {
  const directory = await openExampleCopy(page, "look");
  await page.keyboard.press("Control+K");
  await page
    .getByRole("combobox", { name: "Type a command or a name" })
    .fill("Edit presentation");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("tab", { name: "Presentation" })).toBeVisible();

  // A look is written when it is set, in the project's own file.
  const fighter = page.getByRole("group", { name: "Fighter" });
  await fighter.getByLabel("Shape", { exact: true }).selectOption("hexagon");
  const burn = page.getByRole("group", { name: "Burn", exact: true });
  await burn.getByLabel("Label", { exact: true }).fill("BRN");
  await expect(
    page.getByRole("status").filter({ hasText: "Saved" }),
  ).toBeVisible();
  await expect
    .poll(() => presentationOf(directory).statuses?.burn)
    .toEqual({ label: "BRN" });
  expect(presentationOf(directory).units).toEqual({
    fighter: { shape: "hexagon" },
  });

  // The look survives a reload, and a field set can go back to the default.
  await page.reload();
  await expect(
    page
      .getByRole("group", { name: "Fighter" })
      .getByLabel("Shape", { exact: true }),
  ).toHaveValue("hexagon");
  await page
    .getByRole("group", { name: "Fighter" })
    .getByRole("button", { name: "Use the default shape" })
    .click();
  await expect.poll(() => presentationOf(directory).units ?? {}).toEqual({});

  // An image is added from a file, under a name made from the file's name,
  // and set as the unit model's image.
  const png = Buffer.from(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGD4DwABBAEAHcXzsgAAAABJRU5ErkJggg==",
    "base64",
  );
  const knight = page.getByRole("group", { name: "Fighter" });
  await knight.getByRole("button", { name: "Choose image" }).click();
  await knight.locator("input[type=file]").setInputFiles({
    name: "Iron Knight!.PNG",
    mimeType: "image/png",
    buffer: png,
  });
  await expect(knight.getByText("iron-knight.png")).toBeVisible();
  await expect
    .poll(() => presentationOf(directory).units?.fighter)
    .toEqual({ sprite: "iron-knight.png" });
  expect(readFileSync(join(directory, "assets", "iron-knight.png"))).toEqual(
    png,
  );

  // Renaming the status moves its look, and the open tab takes the new file
  // without asking which version to keep.
  const status = page.getByRole("treeitem", { name: "Burn", exact: true });
  await status.focus();
  await page.keyboard.press("F2");
  const renaming = page.getByRole("dialog", { name: /^Rename/ });
  await renaming.getByLabel("New id").fill("scorch");
  await renaming.getByRole("button", { name: "Check" }).click();
  await expect(renaming).toContainText("presentation.json");
  await renaming.getByRole("button", { name: "Rename", exact: true }).click();
  await expect(page.getByText("Renamed Burn to scorch.")).toBeVisible();
  await expect
    .poll(() => Object.keys(presentationOf(directory).statuses))
    .toEqual(["scorch"]);
  await expect(
    page
      .getByRole("group", { name: "Burn", exact: true })
      .getByLabel("Label", { exact: true }),
  ).toHaveValue("BRN");
  await expect(page.getByRole("alert")).toHaveCount(0);
});
