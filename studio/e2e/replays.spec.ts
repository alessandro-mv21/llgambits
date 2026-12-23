import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { openExampleCopy } from "./helpers.js";

const ATTACK = "content/skills/attack.json";

test("a designer saves a battle as a replay, checks it before and after an edit, replays it with the changes and deletes it", async ({
  page,
}) => {
  const directory = await openExampleCopy(page, "replays");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("radio", { name: "Close quarters" }).check();
  await page.getByLabel("Player").selectOption("basic");
  await page.getByRole("button", { name: "Start battle" }).click();
  const marks = page
    .getByRole("list", { name: "Commands" })
    .getByRole("button");

  // A few commands, then the battle is saved as it stands; the name starts as
  // the scenario and the seed.
  const step = page.getByRole("button", { name: "Step", exact: true });
  await step.click();
  await step.click();
  await step.click();
  await expect(marks).toHaveCount(3);
  await page.getByRole("button", { name: "Save replay" }).click();
  const saving = page.getByRole("dialog", { name: "Save replay" });
  await expect(saving.getByLabel("Name")).toHaveValue("two_vs_two_1");
  await saving.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("Saved replay two_vs_two_1")).toBeVisible();

  // The same name again is refused, and Replace takes it.
  await page.getByRole("button", { name: "Save replay" }).click();
  await saving.getByRole("button", { name: "Save", exact: true }).click();
  await expect(saving.getByRole("alert")).toContainText("already exists");
  await saving.getByRole("button", { name: "Replace" }).click();
  await expect(saving).toBeHidden();

  // The Replays tab lists it, and both checks find it the same.
  await page.getByRole("tab", { name: "Replays" }).click();
  const row = page.getByRole("row", { name: /two_vs_two_1/ });
  await expect(row).toContainText("Close quarters");
  await expect(row).toContainText("Not ended");
  await page.getByRole("button", { name: "Check all" }).click();
  await expect(row.getByRole("cell", { name: "Same" })).toHaveCount(2);

  // The skill Pippo and the others attack with hits harder: the file changes
  // under the studio, which picks it up and forgets the checks.
  const attack = {
    format: 2,
    id: "attack",
    name: "Attack",
    max_distance: 1,
    effects: [{ effect: { type: "damage", power: 300 }, sides: ["enemy"] }],
  };
  writeFileSync(join(directory, ATTACK), JSON.stringify(attack, null, 2));
  await expect(row.getByRole("cell", { name: "Same" })).toHaveCount(0);
  await page.getByRole("button", { name: "Check all" }).click();
  await expect(row.getByRole("cell", { name: "Same" })).toHaveCount(1);
  await expect(row).toContainText(/Diverges at command \d+ \(events differ\)/);

  // Replay with changes lays both versions of that command side by side.
  await row.getByRole("button", { name: "Replay with changes" }).click();
  const changes = page.getByRole("dialog", { name: "Replay with changes" });
  await expect(
    changes.getByRole("heading", { name: /^Command \d+$/ }),
  ).toBeVisible();
  await expect(
    changes.getByRole("list", { name: "Recorded content" }),
  ).toBeVisible();
  await expect(
    changes.getByRole("list", { name: "Current content" }),
  ).toBeVisible();

  // Keep playing goes on from there, on the current content.
  await changes.getByRole("button", { name: "Keep playing" }).click();
  await expect(changes).toBeHidden();
  await expect(
    page.locator("header").getByText(/· Replay with changes$/),
  ).toBeVisible();
  await expect(
    page.getByText("The content changed since this battle started"),
  ).toBeHidden();

  // Opening the replay makes it the battle, from the content it holds.
  await page.getByRole("button", { name: "Open two_vs_two_1" }).click();
  await expect(
    page.locator("header").getByText(/· Replay two_vs_two_1$/),
  ).toBeVisible();
  await expect(
    page.getByText("The content changed since this battle started"),
  ).toBeVisible();

  // Delete takes it away after a confirmation.
  await page.getByRole("button", { name: "Delete two_vs_two_1" }).click();
  await page
    .getByRole("dialog", { name: "Delete replay" })
    .getByRole("button", { name: "Delete", exact: true })
    .click();
  // The replay that ships with the example stays.
  await expect(page.getByRole("row", { name: /two_vs_two_1/ })).toHaveCount(0);
  await expect(page.getByRole("row", { name: /lampmaster/ })).toBeVisible();
});
