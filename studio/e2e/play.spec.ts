import { expect, test, type Locator } from "@playwright/test";
import { openExampleCopy } from "./helpers.js";

test("a designer starts a battle on a board and on a scenario without a grid", async ({
  page,
}) => {
  await openExampleCopy(page, "fight");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(page.getByRole("heading", { name: "New battle" })).toBeVisible();
  // The editing panels are gone while Play is on.
  await expect(page.getByRole("tree", { name: "Library" })).toBeHidden();

  // The seed starts as the project's.
  await expect(page.getByLabel("Seed")).toHaveValue("1");
  await page.getByRole("radio", { name: "Close quarters" }).check();
  await page.getByRole("button", { name: "Start battle" }).click();

  const strip = page.getByRole("list", { name: "Turn order" });
  await expect(strip).toBeVisible();
  await expect(strip.getByRole("listitem").first()).toHaveAttribute(
    "aria-current",
    "true",
  );
  const board = page.getByRole("grid", { name: "Board" });
  await expect(board).toBeVisible();
  // Every unit is on the board, with its hit points.
  await expect(
    board.getByLabel("Pippo, player", { exact: true }),
  ).toBeVisible();
  await expect(board.locator("[data-part='hp-fill']").first()).toBeVisible();
  await expect(page.getByText(/Close quarters · Seed 1/)).toBeVisible();

  // Another battle starts from the setup, on a scenario without a grid, which
  // is a list of its units.
  await page.getByRole("button", { name: "New battle" }).click();
  await page.getByRole("radio", { name: "Duel without a grid" }).check();
  await page.getByRole("button", { name: "Start battle" }).click();
  await expect(page.getByRole("list", { name: "Player" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Opponent" })).toBeVisible();
  await expect(page.getByRole("grid", { name: "Board" })).toBeHidden();
  await expect(
    page.getByRole("meter", { name: "Hit points" }).first(),
  ).toBeVisible();

  // Back to Design: the library is there, and Play still has the battle.
  await page.getByRole("button", { name: "Design", exact: true }).click();
  await expect(page.getByRole("tree", { name: "Library" })).toBeVisible();
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(page.getByRole("list", { name: "Player" })).toBeVisible();
});

test("a designer commands both teams: moves, previews a skill, uses it and ends the turn", async ({
  page,
}) => {
  await openExampleCopy(page, "command");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("radio", { name: "Close quarters" }).check();
  await page.getByLabel("Opponent").selectOption("manual");
  await page.getByRole("button", { name: "Start battle" }).click();

  const bar = page.getByRole("toolbar", { name: "Unit commands" });
  await expect(bar).toBeVisible();
  const board = page.getByRole("grid", { name: "Board" });
  const reach = board.locator("[data-part='highlight'][data-kind='reach']");
  // A mark does not take the pointer, so the pointer goes to its middle.
  const pointAt = async (mark: Locator, press: boolean) => {
    const box = (await mark.boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    if (press) await page.mouse.down();
    if (press) await page.mouse.up();
  };

  // Move shows the reachable cells; a click on one walks there.
  await bar.getByRole("button", { name: /^Move/ }).click();
  await expect(reach.first()).toBeVisible();
  const walked = page.waitForResponse((r) => r.url().includes("/commands"));
  await pointAt(reach.first(), true);
  await walked;
  await expect(reach).toHaveCount(0);
  await expect(bar.getByRole("button", { name: /^Move/ })).toHaveAttribute(
    "aria-disabled",
    "true",
  );

  // Heal (4) is aimed at the unit itself, wherever it stands: hovering the aim
  // asks for a preview, and a click uses it.
  await page.keyboard.press("4");
  await expect(reach.first()).toBeVisible();
  await pointAt(reach.first(), false);
  const preview = page.getByRole("region", { name: "Preview" });
  await expect(
    preview.getByRole("heading", { name: "Hit points" }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(reach).toHaveCount(0);
  await page.keyboard.press("4");
  const used = page.waitForResponse((r) => r.url().includes("/commands"));
  await pointAt(reach.first(), true);
  await used;

  // Ending the turn asks for a facing; Enter keeps the current one.
  await page.keyboard.press("e");
  const facing = page.getByRole("group", { name: "Facing" });
  await expect(facing).toBeVisible();
  await expect(facing.getByRole("button").first()).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(facing).toBeHidden();
  // The turn went to the next unit: its commands are on the bar again.
  await expect(bar.getByRole("button", { name: /^Move/ })).toBeEnabled();
});

test("a designer lets the battle play, goes back in time, and restarts it on edited content", async ({
  page,
}) => {
  await openExampleCopy(page, "timeline");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("radio", { name: "Close quarters" }).check();
  await page.getByLabel("Player").selectOption("basic");
  await page.getByRole("button", { name: "Start battle" }).click();
  const log = page.getByRole("region", { name: "Log" });
  await expect(log.getByRole("button", { name: /^Start/ })).toBeVisible();

  // Step carries out one command (Space does the same); Run goes on to the end.
  await page.getByRole("button", { name: "Step", exact: true }).click();
  await expect(log.getByRole("heading", { level: 3 }).first()).toBeVisible();
  await page.keyboard.press("Space");
  await expect(page.getByRole("list", { name: "Commands" })).toBeVisible();
  const marks = page
    .getByRole("list", { name: "Commands" })
    .getByRole("button");
  await expect(marks).toHaveCount(2);
  await page.getByRole("button", { name: "Run to the end" }).click();
  const summary = page.getByRole("button", { name: "Restart battle" });
  await expect(summary).toBeVisible();

  // Back in time: Z goes back one command, a mark goes to its point.
  const total = await marks.count();
  await page.keyboard.press("z");
  await expect(marks.nth(total - 2)).toHaveAttribute("aria-current", "step");
  await expect(summary).toBeHidden();
  await marks.nth(0).click();
  await expect(marks.nth(0)).toHaveAttribute("aria-current", "step");

  // An edit in Design makes the battle stale, and Restart plays the new content.
  await page.getByRole("button", { name: "Design", exact: true }).click();
  await page.getByRole("treeitem", { name: "Fireball" }).dblclick();
  await page
    .getByRole("complementary", { name: "Properties" })
    .getByLabel("Name")
    .fill("Comet");
  await expect(
    page.getByRole("status").filter({ hasText: "Saved" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(
    page.getByText("The content changed since this battle started"),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Restart on the new content" })
    .click();
  await expect(
    page.getByText("The content changed since this battle started"),
  ).toBeHidden();
  await expect(log.getByRole("button", { name: /^Start/ })).toBeVisible();
});

test("a designer plays against a controller, takes a command back, and plays a gridless duel through", async ({
  page,
}) => {
  await openExampleCopy(page, "journey");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  const help = page.getByRole("dialog", { name: "Keyboard shortcuts" });

  // ? opens the list of shortcuts outside text fields, and Escape closes it.
  const seed = page.getByLabel("Seed");
  await seed.focus();
  await seed.press("?");
  await expect(help).toBeHidden();
  await seed.fill("3");
  await page.getByRole("heading", { name: "New battle" }).click();
  await page.keyboard.press("?");
  await expect(help).toBeVisible();
  await expect(
    help.getByRole("heading", { name: "Playing a battle" }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(help).toBeHidden();

  // The player commands, the first controller plays the opponent.
  await page.getByRole("radio", { name: "Close quarters" }).check();
  await page.getByRole("button", { name: "Start battle" }).click();
  const bar = page.getByRole("toolbar", { name: "Unit commands" });
  const attack = bar.getByRole("button", { name: /^Attack/ });
  await expect(attack).toBeEnabled();

  // Choose the skill, see what it would do, carry it out.
  await page.keyboard.press("1");
  const board = page.getByRole("grid", { name: "Board" });
  const reach = board.locator("[data-part='highlight'][data-kind='reach']");
  const box = (await reach.first().boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  const preview = page.getByRole("region", { name: "Preview" });
  await expect(
    preview.getByRole("heading", { name: "Hit points" }),
  ).toBeVisible();
  await page.mouse.down();
  await page.mouse.up();

  // The hit is shown on the target for a moment; any key ends it at once.
  const floating = board.locator("[data-part='float']");
  await expect(floating).toHaveText(/^(-\d+|Miss)$/);
  await page.keyboard.press("Shift");
  await expect(floating).toHaveCount(0);
  await expect(attack).toHaveAttribute("aria-disabled", "true");

  // Z takes the command back, and the skill can be used again.
  await page.keyboard.press("z");
  await expect(attack).toBeEnabled();

  // Another battle, on the scenario without a grid, played through.
  await page.getByRole("button", { name: "New battle" }).click();
  await page.getByRole("radio", { name: "Duel without a grid" }).check();
  await page.getByLabel("Player").selectOption("basic");
  await page.getByRole("button", { name: "Start battle" }).click();
  await expect(page.getByRole("grid", { name: "Board" })).toBeHidden();
  await page.getByRole("button", { name: "Run to the end" }).click();
  await expect(
    page.getByRole("button", { name: "Restart battle" }),
  ).toBeVisible();
  await expect(page.getByRole("grid", { name: "Board" })).toBeHidden();
});

test("a designer saves a battle as a replay, checks it, edits the content and replays it with the changes", async ({
  page,
}) => {
  await openExampleCopy(page, "replays");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("radio", { name: "Close quarters" }).check();
  await page.getByLabel("Player").selectOption("basic");
  await page.getByRole("button", { name: "Start battle" }).click();
  await page.getByRole("button", { name: "Run to the end" }).click();
  await expect(
    page.getByRole("button", { name: "Restart battle" }),
  ).toBeVisible();

  // The summary saves it; the name starts as the scenario and the seed.
  await page.getByRole("button", { name: "Save replay" }).first().click();
  const saving = page.getByRole("dialog", { name: "Save replay" });
  await expect(saving.getByLabel("Name")).toHaveValue("two_vs_two_1");
  await saving.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("Saved replay two_vs_two_1")).toBeVisible();

  // The same name again is refused, and Replace takes it.
  await page.getByRole("button", { name: "Save replay" }).first().click();
  await saving.getByRole("button", { name: "Save", exact: true }).click();
  await expect(saving.getByRole("alert")).toContainText("already exists");
  await saving.getByRole("button", { name: "Replace" }).click();
  await expect(saving).toBeHidden();

  // The Replays tab lists it, and the check finds it the same on both contents.
  await page.getByRole("tab", { name: "Replays" }).click();
  const row = page.getByRole("row", { name: /two_vs_two_1/ });
  await expect(row).toBeVisible();
  await page.getByRole("button", { name: "Check all" }).click();
  await expect(row.getByRole("cell", { name: "Same" })).toHaveCount(2);

  // Opening it makes it the battle, and says where it comes from.
  await page.getByRole("button", { name: "Open two_vs_two_1" }).click();
  await expect(page.getByText(/Replay two_vs_two_1/)).toBeVisible();

  // The battle goes stale after an edit; Replay with changes shows the
  // difference and Keep playing goes on from there.
  await page.getByRole("button", { name: "Design", exact: true }).click();
  await page.getByRole("treeitem", { name: "Fireball" }).dblclick();
  await page
    .getByRole("complementary", { name: "Properties" })
    .getByLabel("Name")
    .fill("Comet");
  await expect(
    page.getByRole("status").filter({ hasText: "Saved" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("button", { name: "Replay with changes" }).click();
  const changes = page.getByRole("dialog", { name: "Replay with changes" });
  await expect(
    changes
      .getByText("No differences")
      .or(changes.getByRole("list", { name: "Current content" })),
  ).toBeVisible();
  await changes.getByRole("button", { name: "Keep playing" }).click();
  await expect(changes).toBeHidden();
  await expect(
    page.getByText("The content changed since this battle started"),
  ).toBeHidden();

  // Delete takes it away after a confirmation.
  await page.getByRole("tab", { name: "Replays" }).click();
  await page.getByRole("button", { name: "Delete two_vs_two_1" }).click();
  await page
    .getByRole("dialog", { name: "Delete replay" })
    .getByRole("button", { name: "Delete", exact: true })
    .click();
  await expect(page.getByText(/No replays yet/)).toBeVisible();
});

test("a designer runs a batch, reads its results and opens one of its battles in Play", async ({
  page,
}) => {
  await openExampleCopy(page, "batch");
  await page.getByRole("tab", { name: "Batch" }).click();
  await page
    .getByRole("combobox", { name: "Scenario" })
    .selectOption({ label: "Close quarters" });
  await page.getByLabel("Battles").fill("4");
  await page.getByRole("button", { name: "Run batch" }).click();

  // The results come with the finished stream: percent, tables and battles.
  await expect(page.getByText(/Mean .* turns per battle/)).toBeVisible();
  await expect(
    page.getByRole("img", { name: "Results in percent of the battles" }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Battles" }).getByRole("row"),
  ).toHaveCount(5);
  await expect(page.getByRole("link", { name: "Export JSON" })).toBeVisible();

  // Opening a battle shows it in Play.
  await page.getByRole("button", { name: "Open seed 1" }).click();
  await expect(page.getByRole("grid", { name: "Board" })).toBeVisible();
  await expect(page.getByText(/Batch two_vs_two, seed 1/)).toBeVisible();
});

test("the log of a long battle scrolls on its own, to the newest command, under its filters", async ({
  page,
}) => {
  await openExampleCopy(page, "longlog");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("radio", { name: "Close quarters" }).check();
  await page.getByLabel("Player").selectOption("basic");
  await page.getByRole("button", { name: "Start battle" }).click();
  await page.getByRole("button", { name: "Run to the end" }).click();
  await expect(
    page.getByRole("button", { name: "Restart battle" }),
  ).toBeVisible();

  const panel = page.getByRole("tabpanel");
  const scroller = panel.locator(".scroll");
  await expect(scroller).toBeVisible();
  // The log is longer than the panel, so it scrolls within it, to the end.
  const metrics = () =>
    scroller.evaluate((el) => ({
      top: el.scrollTop,
      client: el.clientHeight,
      height: el.scrollHeight,
    }));
  await expect
    .poll(async () => {
      const { client, height } = await metrics();
      return height - client;
    })
    .toBeGreaterThan(0);
  await expect
    .poll(async () => {
      const { top, client, height } = await metrics();
      return height - (top + client);
    })
    .toBeLessThanOrEqual(2);
  // The filters stay in view, and the panel itself does not scroll.
  await expect(panel.getByLabel("Unit")).toBeInViewport();
  expect(
    await panel.evaluate((el) => el.scrollHeight - el.clientHeight),
  ).toBeLessThanOrEqual(1);
  await page.screenshot({
    path: "/tmp/claude-1000/s/600337078018/scratchpad/log.png",
  });
});
