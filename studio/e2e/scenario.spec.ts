import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { openExampleCopy } from "./helpers.js";

const CLOSE_QUARTERS = "content/scenarios/two_vs_two.json";

interface Placed {
  id: string;
  position?: [number, number];
  facing?: string;
  stats?: Record<string, number>;
}
interface Scenario {
  board?: {
    width: number;
    height: number;
    elevation?: number[][];
    obstacles?: [number, number][];
    zones?: { zone: string; cell: [number, number]; turns?: number | null }[];
  };
  units: Placed[];
}

/** The scenario file Close quarters is, as it is on disk now. */
function scenarioOf(directory: string): Scenario {
  return JSON.parse(readFileSync(join(directory, CLOSE_QUARTERS), "utf8"));
}

/** The position and the facing of a unit of Close quarters, from its file. */
function unitOf(directory: string, id: string): Placed | undefined {
  return scenarioOf(directory).units.find((unit) => unit.id === id);
}

function projectFileOf(directory: string): {
  team_colours: Record<string, string>;
} {
  return JSON.parse(readFileSync(join(directory, "project.json"), "utf8"));
}

/** The look of the unit models on disk; none while the file has not been written yet. */
function lookedUp(directory: string): unknown {
  try {
    return JSON.parse(
      readFileSync(join(directory, "presentation.json"), "utf8"),
    ).units;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return undefined;
    throw error;
  }
}

/** Opens a definition from the library, in a tab with its editor. */
async function openDefinition(page: Page, name: string): Promise<void> {
  await page.getByRole("treeitem", { name }).dblclick();
  await expect(page.getByRole("heading", { level: 2, name })).toBeVisible();
}

/** The cell of the board, which is one `gridcell` named by its coordinates. */
const cellAt = (page: Page, x: number, y: number) =>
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
async function drag(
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

/** Chooses a tool of the board by its button. */
async function useTool(page: Page, tool: string): Promise<void> {
  const button = page
    .getByRole("group", { name: "Tools" })
    .getByRole("button", { name: tool });
  await button.click();
  await expect(button).toHaveAttribute("aria-pressed", "true");
}

/** The unit of the board that is named so, whether it is drawn there or not. */
const tokenOf = (page: Page, name: string) =>
  page.getByRole("grid", { name: "Board" }).getByLabel(name);

test("a designer builds a board", async ({ page }) => {
  const directory = await openExampleCopy(page, "board");

  // The project has no zone yet: the designer makes one to place.
  await page.getByRole("button", { name: "New zone" }).click();
  const creating = page.getByRole("dialog", { name: "New zone" });
  await creating.getByLabel("Name").fill("Embers");
  await creating.getByRole("button", { name: "Create" }).click();
  await expect(
    page.getByRole("heading", { level: 2, name: "Embers" }),
  ).toBeVisible();
  await openDefinition(page, "Close quarters");

  // Elevation: a key chooses the value, a stroke paints the cells it crosses.
  await useTool(page, "Elevation");
  await page.keyboard.press("2");
  await expect(page.getByLabel("Elevation", { exact: true })).toHaveValue("2");
  await drag(page, [0, 0], [2, 0]);
  await expect
    .poll(() => scenarioOf(directory).board?.elevation?.[0])
    .toEqual([2, 2, 2, 0, 0]);
  await expect(cellAt(page, 1, 0)).toHaveAccessibleName("1, 0, elevation 2");

  // An obstacle, and a zone that lasts two turns.
  await useTool(page, "Obstacle");
  await drag(page, [4, 3], [4, 3]);
  await expect
    .poll(() => scenarioOf(directory).board?.obstacles)
    .toEqual([[4, 3]]);
  await useTool(page, "Zone");
  await page.getByLabel("Turns").fill("2");
  await page.getByLabel("Turns").press("Enter");
  await drag(page, [3, 3], [3, 3]);
  await expect
    .poll(() => scenarioOf(directory).board?.zones)
    .toEqual([{ zone: "embers", cell: [3, 3], turns: 2 }]);

  // Escape goes back to Select. A unit is dragged to a free cell.
  await page.keyboard.press("Escape");
  await expect(
    page
      .getByRole("group", { name: "Tools" })
      .getByRole("button", { name: "Select" }),
  ).toHaveAttribute("aria-pressed", "true");
  await drag(page, [1, 1], [0, 1]);
  await expect.poll(() => unitOf(directory, "pippo")?.position).toEqual([0, 1]);

  // Another is picked up with Enter, carried with the arrows and dropped with
  // Enter; Shift and an arrow turn it, and so does the Facing button.
  await page.getByRole("grid", { name: "Board" }).focus();
  for (const key of ["ArrowRight", "ArrowRight", "ArrowDown", "ArrowDown"]) {
    await page.keyboard.press(key);
  }
  await page.keyboard.press("Enter");
  await expect(page.getByText("Placing Pluto")).toBeVisible();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await expect.poll(() => unitOf(directory, "pluto")?.position).toEqual([1, 3]);
  await page.keyboard.press("Shift+ArrowLeft");
  await expect.poll(() => unitOf(directory, "pluto")?.facing).toBe("left");
  await page.getByRole("button", { name: /^Facing left/ }).click();
  await expect.poll(() => unitOf(directory, "pluto")?.facing).toBe("up");

  // One Ctrl+Z takes back the last stroke only.
  await useTool(page, "Elevation");
  await page.keyboard.press("3");
  await drag(page, [3, 0], [4, 0]);
  await expect
    .poll(() => scenarioOf(directory).board?.elevation?.[0])
    .toEqual([2, 2, 2, 3, 3]);
  await page.keyboard.press("Control+z");
  await expect
    .poll(() => scenarioOf(directory).board?.elevation?.[0])
    .toEqual([2, 2, 2, 0, 0]);
  const file = scenarioOf(directory);
  expect(file.board?.obstacles).toEqual([[4, 3]]);
  expect(file.board?.zones).toHaveLength(1);
  expect(unitOf(directory, "pippo")?.position).toEqual([0, 1]);
  expect(unitOf(directory, "pluto")).toMatchObject({
    position: [1, 3],
    facing: "up",
  });
});

test("a smaller board drops what it cannot hold and keeps the units", async ({
  page,
}) => {
  const directory = await openExampleCopy(page, "shrink");
  await openDefinition(page, "Close quarters");
  await useTool(page, "Obstacle");
  await drag(page, [4, 3], [4, 3]);
  await expect
    .poll(() => scenarioOf(directory).board?.obstacles)
    .toEqual([[4, 3]]);

  await page.getByLabel("Width").fill("2");
  await page.getByLabel("Width").press("Enter");
  await expect(page.getByText("Dropped 1 obstacle outside 2×4")).toBeVisible();
  await expect
    .poll(() => scenarioOf(directory).board)
    .toEqual({ width: 2, height: 4 });
  // The two units that stood outside wait where they can be picked up again.
  expect(unitOf(directory, "paperino")?.position).toEqual([2, 2]);
  const waiting = page.getByRole("region", { name: "Not on the board" });
  await expect(waiting.getByRole("button")).toHaveText([
    /Paperino\s+outside the board/,
    /Paperina\s+outside the board/,
  ]);

  // One undo gives the board back as it was.
  await page.keyboard.press("Control+z");
  await expect
    .poll(() => scenarioOf(directory).board)
    .toMatchObject({ width: 5, obstacles: [[4, 3]] });
});

test("a unit shows what it inherits", async ({ page }) => {
  const directory = await openExampleCopy(page, "inherit");
  await openDefinition(page, "Close quarters");
  await page
    .getByRole("navigation", { name: "Scenario outline" })
    .getByRole("button", { name: /^Pippo/ })
    .click();

  const properties = page.getByRole("complementary", { name: "Properties" });
  const attack = properties.getByRole("row", { name: /^Attack/ });
  await expect(attack).toContainText("20");
  await expect(attack).toContainText("from the model");

  // Replacing one value in the scenario says so, and only that value.
  await properties.getByRole("button", { name: "Set Stats" }).click();
  await properties.getByLabel("Attack", { exact: true }).fill("35");
  await expect(attack).toContainText("35");
  await expect(attack).toContainText("set here");
  await expect(properties.getByRole("row", { name: /^Defence/ })).toContainText(
    "from the model",
  );
  await expect
    .poll(() => unitOf(directory, "pippo")?.stats)
    .toMatchObject({ attack: 35 });

  // Use the model's value takes the replacement out of the file.
  await attack.getByRole("button", { name: "Use the model's" }).click();
  await expect(attack).toContainText("20");
  await expect(attack).toContainText("from the model");
  await expect
    .poll(() => unitOf(directory, "pippo")?.stats?.attack)
    .toBeUndefined();
});

test("a battle without a grid", async ({ page }) => {
  const directory = await openExampleCopy(page, "gridless");
  await openDefinition(page, "Close quarters");
  const board = page.getByRole("switch", { name: "Board" });
  await expect(board).toBeChecked();

  // Turning the board off asks first: no is the way out.
  await board.click();
  const asking = page.getByRole("dialog", { name: "Remove the board" });
  await asking.getByRole("button", { name: "Keep the board" }).click();
  await expect(board).toBeChecked();
  expect(scenarioOf(directory).board).toBeDefined();

  await board.click();
  await asking.getByRole("button", { name: "Remove the board" }).click();
  await expect(board).not.toBeChecked();
  await expect(page.getByRole("grid", { name: "Board" })).toHaveCount(0);
  // The units are two rows of cards, one for each team.
  const player = page.getByRole("region", { name: "Player" });
  const opponent = page.getByRole("region", { name: "Opponent" });
  await expect(player.getByRole("button")).toHaveText([/Pippo/, /Pluto/]);
  await expect(opponent.getByRole("button")).toHaveText([
    /Paperino/,
    /Paperina/,
  ]);
  await expect.poll(() => scenarioOf(directory).board).toBeUndefined();
  expect(scenarioOf(directory).units.map((unit) => unit.position)).toEqual([
    undefined,
    undefined,
    undefined,
    undefined,
  ]);

  // One undo brings the board back, with every unit where it was.
  await page.keyboard.press("Control+z");
  await expect(board).toBeChecked();
  await expect(cellAt(page, 1, 1)).toHaveAccessibleName(
    "1, 1, unit Pippo, player",
  );
  await expect(cellAt(page, 2, 2)).toHaveAccessibleName(
    "2, 2, unit Paperino, opponent",
  );
  await expect
    .poll(() => scenarioOf(directory).units.map((unit) => unit.position))
    .toEqual([
      [1, 1],
      [1, 2],
      [2, 2],
      [2, 1],
    ]);
  expect(scenarioOf(directory).board).toMatchObject({ width: 5, height: 4 });
});

test("the look of a unit model", async ({ page }) => {
  const directory = await openExampleCopy(page, "model-look");
  await page.keyboard.press("Control+K");
  await page
    .getByRole("combobox", { name: "Type a command or a name" })
    .fill("Edit presentation");
  await page.keyboard.press("Enter");
  const fighter = page.getByRole("group", { name: "Fighter" });
  await fighter.getByLabel("Shape", { exact: true }).selectOption("hexagon");
  await fighter.getByRole("button", { name: "Choose icon" }).click();
  await fighter
    .getByRole("button", { name: "broadsword", exact: true })
    .click();
  await expect
    .poll(() => lookedUp(directory))
    .toEqual({ fighter: { shape: "hexagon", icon: "broadsword" } });

  // The scenarios that use the model show it on their boards.
  await openDefinition(page, "Close quarters");
  const token = tokenOf(page, "Pippo, player");
  await expect(token.locator("[data-part=body]")).toHaveAttribute(
    "d",
    /^M[^L]+(?: L[^L]+){5}$/,
  );
  await expect(token.locator("[data-part=icon]")).toBeVisible();
});

test("team colours", async ({ page }) => {
  const directory = await openExampleCopy(page, "colours");
  await openDefinition(page, "Close quarters");
  const ring = tokenOf(page, "Paperino, opponent").locator("[data-part=ring]");
  await expect(ring).toHaveAttribute("stroke", "#d4552f");

  await page.getByRole("button", { name: /^Project settings/ }).click();
  const settings = page.getByRole("dialog", { name: "Project settings" });
  await settings.getByLabel("Opponent colour, as hex").fill("#2f9e44");
  await settings.getByRole("button", { name: "Save" }).click();
  await expect(settings).toHaveCount(0);

  await expect(ring).toHaveAttribute("stroke", "#2f9e44");
  expect(projectFileOf(directory).team_colours).toEqual({
    player: "#2f7fd0",
    opponent: "#2f9e44",
  });
});
