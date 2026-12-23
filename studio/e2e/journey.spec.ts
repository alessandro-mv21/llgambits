import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { cellAt, drag, openPicker, projectsDir } from "./helpers.js";

/** Creates a definition from the library's "+" of its kind, and waits for its tab. */
async function createDefinition(
  page: Page,
  kind: string,
  name: string,
): Promise<void> {
  await page.getByRole("button", { name: `New ${kind}` }).click();
  const creating = page.getByRole("dialog", { name: `New ${kind}` });
  await creating.getByLabel("Name").fill(name);
  await creating.getByRole("button", { name: "Create" }).click();
  await expect(page.getByRole("heading", { level: 2, name })).toBeVisible();
}

test("a designer's journey from an empty project to a batch", async ({
  page,
}) => {
  // A new project has nothing in it.
  await openPicker(page);
  await page.getByLabel("Name", { exact: true }).first().fill("Journey");
  await page.getByRole("button", { name: "Create" }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Journey" }),
  ).toBeVisible();
  const directory = join(projectsDir(), "journey");
  const properties = page.getByRole("complementary", { name: "Properties" });
  const problems = (count: number) =>
    page.getByRole("tab", { name: `Problems (${count})` });
  await expect(problems(0)).toBeVisible();

  // A skill, whose damage needs a value: emptied, it is a problem in words,
  // and a value takes it away.
  await createDefinition(page, "skill", "Slash");
  await page
    .getByRole("button", { name: /^Deals physical damage at 100%/ })
    .click();
  await properties.getByRole("button", { name: "Clear" }).first().click();
  await expect(problems(1)).toBeVisible();
  await expect(page.getByRole("row", { name: /slash\.json/ })).toContainText(
    "damage needs exactly one of power and max_hp_percent",
  );
  await properties.getByRole("textbox", { name: "Power" }).fill("100");
  await expect(problems(0)).toBeVisible();

  // A unit model that knows the skill.
  await createDefinition(page, "unit model", "Soldier");
  await properties.getByLabel("Add to Skills").selectOption("slash");
  await expect(
    page.getByRole("region", { name: "Skills" }).getByRole("listitem"),
  ).toHaveText("Slash");

  // A scenario: the template's player unit is a Soldier; a second one is the
  // opponent, and both stand on the board.
  await createDefinition(page, "scenario", "Skirmish");
  await page
    .getByRole("region", { name: "Units" })
    .getByRole("button", { name: "Add unit" })
    .click();
  // The unit just added has no model yet: that is a problem, until it has one.
  await expect(problems(1)).toBeVisible();
  await properties.getByLabel("Id", { exact: true }).fill("enemy");
  await properties.getByLabel("Unit", { exact: true }).selectOption("soldier");
  await properties.getByLabel("Team", { exact: true }).selectOption("opponent");
  await page
    .getByRole("region", { name: "Not on the board" })
    .getByRole("button")
    .click();
  await cellAt(page, 2, 1).click();
  await drag(page, [0, 0], [1, 1]);
  await expect(
    page.getByText("Soldier is a unit of the opponent team, at (2, 1)."),
  ).toBeVisible();
  await expect(
    page.getByText("Soldier is a unit of the player team, at (1, 1)."),
  ).toBeVisible();
  await expect(problems(0)).toBeVisible();
  await expect
    .poll(
      () =>
        JSON.parse(
          readFileSync(
            join(directory, "content/scenarios/skirmish.json"),
            "utf8",
          ),
        ).units,
    )
    .toMatchObject([
      { id: "unit", team: "player", position: [1, 1] },
      { id: "enemy", team: "opponent", position: [2, 1] },
    ]);

  // Play by hand against `basic`: preview Slash, use it, take it back.
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("radio", { name: "Skirmish" }).check();
  await page.getByLabel("Opponent").selectOption("basic");
  await page.getByRole("button", { name: "Start battle" }).click();
  const bar = page.getByRole("toolbar", { name: "Unit commands" });
  const slash = bar.getByRole("button", { name: /^Slash/ });
  await expect(slash).toBeEnabled();
  await page.keyboard.press("1");
  const reach = page
    .getByRole("grid", { name: "Board" })
    .locator("[data-part='highlight'][data-kind='reach']");
  await expect(reach.first()).toBeVisible();
  const box = (await reach.first().boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await expect(
    page
      .getByRole("region", { name: "Preview" })
      .getByRole("heading", { name: "Hit points" }),
  ).toBeVisible();
  const used = page.waitForResponse((r) => r.url().includes("/commands"));
  await page.mouse.down();
  await page.mouse.up();
  await used;
  await expect(slash).toHaveAttribute("aria-disabled", "true");
  await page.keyboard.press("z");
  await expect(slash).toBeEnabled();

  // A new battle with `basic` on both teams, played to the end and saved.
  await page.getByRole("button", { name: "New battle" }).click();
  await page.getByRole("radio", { name: "Skirmish" }).check();
  await page.getByLabel("Player").selectOption("basic");
  await page.getByRole("button", { name: "Start battle" }).click();
  await page.getByRole("button", { name: "Run to the end" }).click();
  await expect(
    page.getByRole("button", { name: "Restart battle" }),
  ).toBeVisible();
  await page
    .getByRole("region", { name: "Playback" })
    .getByRole("button", { name: "Save replay" })
    .click();
  const saving = page.getByRole("dialog", { name: "Save replay" });
  await expect(saving.getByLabel("Name")).toHaveValue("skirmish_1");
  await saving.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("Saved replay skirmish_1")).toBeVisible();

  // Checked against the content it was recorded on and the current one, it is
  // the same in both.
  await page.getByRole("tab", { name: "Replays" }).click();
  const row = page.getByRole("row", { name: /skirmish_1/ });
  await expect(row).toContainText("Skirmish");
  await page.getByRole("button", { name: "Check all" }).click();
  await expect(row.getByRole("cell", { name: "Same" })).toHaveCount(2);

  // The skill hits harder: the current content no longer plays the replay out
  // as it was, and the recorded content still does.
  await page.getByRole("button", { name: "Design", exact: true }).click();
  await page.getByRole("treeitem", { name: "Slash" }).dblclick();
  await page
    .getByRole("button", { name: /^Deals physical damage at 100%/ })
    .click();
  await properties.getByRole("textbox", { name: "Power" }).fill("300");
  await expect(
    page.getByRole("status").filter({ hasText: "Saved" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("tab", { name: "Replays" }).click();
  await page.getByRole("button", { name: "Check all" }).click();
  await expect(row.getByRole("cell", { name: "Same" })).toHaveCount(1);
  await expect(row).toContainText(/Diverges at command \d+ \(events differ\)/);
  const diverges = /Diverges at command (\d+)/.exec(
    (await row.textContent()) ?? "",
  )![1];

  // Replay with changes shows the first command that goes differently, and
  // Keep playing goes on from there on the current content.
  await row.getByRole("button", { name: "Replay with changes" }).click();
  const changes = page.getByRole("dialog", { name: "Replay with changes" });
  await expect(
    changes.getByRole("heading", { level: 3, name: `Command ${diverges}` }),
  ).toBeVisible();
  await expect(
    changes.getByRole("list", { name: "Recorded content" }),
  ).toBeVisible();
  await expect(
    changes.getByRole("list", { name: "Current content" }),
  ).toBeVisible();
  await changes.getByRole("button", { name: "Keep playing" }).click();
  await expect(changes).toBeHidden();
  await expect(
    page.locator("header").getByText(/· Replay with changes$/),
  ).toBeVisible();

  // A batch of 5 on the new content, and one of its battles open in Play.
  await page.getByRole("tab", { name: "Batch" }).click();
  await page
    .getByRole("combobox", { name: "Scenario" })
    .selectOption({ label: "Skirmish" });
  await page.getByLabel("Battles").fill("5");
  await page.getByRole("button", { name: "Run batch" }).click();
  await expect(page.getByText(/Mean .* turns per battle/)).toBeVisible();
  const battles = page.getByRole("region", { name: "Battles" });
  await expect(battles.getByRole("row")).toHaveCount(6);
  await page.getByRole("button", { name: "Open seed 1" }).click();
  await expect(page.getByRole("grid", { name: "Board" })).toBeVisible();
  await expect(page.getByText(/Batch skirmish, seed 1/)).toBeVisible();
});
