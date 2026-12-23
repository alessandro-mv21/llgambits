/// <reference lib="dom" />
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { openExampleCopy } from "./helpers.js";

const SIZES = [
  { width: 1024, height: 768 },
  { width: 1280, height: 800 },
];

/**
 * The regions whose controls must all be reachable: the top bar, an editor's
 * header, the command bar, the playback bar, the bottom panel and any open
 * dialog.
 */
const REGIONS = [
  "body header",
  ".head",
  "[role='toolbar']",
  "section[aria-label='Playback']",
  "[role='tabpanel']",
  "dialog[open], [role='dialog']",
];

/** The controls a region is made of. */
const CONTROLS = "button, a[href], input, select, [role='radio']";

/**
 * Checks the page as it stands: it does not scroll sideways, and every button,
 * link or field of the regions is inside the window, is not cut off by a box
 * that clips it, and is the thing found under the middle of it, so that
 * nothing lies over it. While a dialog is open only its own controls are
 * hit-tested: the rest of the page is meant to be out of reach.
 *
 * Returns how many controls each region had, by its selector, so that a
 * region that no screen shows is noticed.
 */
async function expectFits(
  page: Page,
  screen: string,
): Promise<Record<string, number>> {
  const { problems, counts } = await page.evaluate(
    ({ regions, controlsSelector }) => {
      const found: string[] = [];
      const counts: Record<string, number> = {};
      const root = document.documentElement;
      if (root.scrollWidth > window.innerWidth) {
        found.push(
          `the page is ${root.scrollWidth} px wide in a window of ${window.innerWidth}`,
        );
      }
      const modal = document.querySelector("dialog[open]");
      for (const selector of regions) {
        counts[selector] = 0;
        for (const region of Array.from(document.querySelectorAll(selector))) {
          const controls = Array.from(
            region.querySelectorAll(controlsSelector),
          );
          for (const control of controls) {
            const box = control.getBoundingClientRect();
            if (box.width === 0 || box.height === 0) continue;
            counts[selector]++;
            const name =
              control.getAttribute("aria-label") ??
              control.textContent?.trim().slice(0, 30) ??
              control.tagName;
            if (box.left < -0.5 || box.right > window.innerWidth + 0.5) {
              found.push(`"${name}" lies outside the window`);
              continue;
            }
            const centre = {
              x: box.left + box.width / 2,
              y: box.top + box.height / 2,
            };
            let scrolledAway = false;
            let cutOff = false;
            for (
              let parent = control.parentElement;
              parent !== null && parent !== document.body;
              parent = parent.parentElement
            ) {
              const style = getComputedStyle(parent);
              const clip = parent.getBoundingClientRect();
              if (
                style.overflowX !== "visible" &&
                (box.left < clip.left - 0.5 || box.right > clip.right + 0.5)
              ) {
                found.push(
                  `"${name}" is cut off by <${parent.tagName.toLowerCase()}>`,
                );
                cutOff = true;
                break;
              }
              if (
                style.overflowY !== "visible" &&
                (centre.y < clip.top || centre.y > clip.bottom)
              ) {
                scrolledAway = true;
              }
            }
            if (cutOff || scrolledAway) continue;
            if (modal !== null && !modal.contains(control)) continue;
            const top = document.elementFromPoint(centre.x, centre.y);
            if (top === null || !(control === top || control.contains(top))) {
              const over = top
                ? `<${top.tagName.toLowerCase()}> "${top.textContent?.trim().slice(0, 40)}"`
                : "nothing";
              found.push(`"${name}" is covered by ${over}`);
            }
          }
        }
      }
      return { problems: found, counts };
    },
    { regions: REGIONS, controlsSelector: CONTROLS },
  );
  expect(problems, screen).toEqual([]);
  return counts;
}

/**
 * A scenario whose heroes each carry three statuses from the start, written
 * into the project: the cards of the Play screen are at their tallest.
 */
function writeCrowdedScenario(directory: string): void {
  const write = (path: string, document: object) =>
    writeFileSync(join(directory, path), JSON.stringify(document, null, 2));
  write("content/passives/crowded.json", {
    format: 2,
    id: "crowded",
    name: "Crowded",
    reactions: [
      {
        trigger: { event: "battle_started" },
        effects: ["rush", "guard", "focus"].map((status) => ({
          effect: { type: "apply_status", status, turns: null },
          to: "bearer",
        })),
      },
    ],
  });
  const hero = (id: string, name: string) => ({
    id,
    unit: "fighter",
    name,
    team: "player",
    passives: ["crowded"],
  });
  write("content/scenarios/crowded.json", {
    format: 2,
    id: "crowded",
    name: "Crowded cards",
    units: [
      hero("ada", "Ada"),
      hero("bruno", "Bruno"),
      hero("carla", "Carla"),
      { id: "boss", unit: "fighter", name: "Boss", team: "opponent" },
    ],
  });
}

/** Runs a short batch on Close quarters in the Batch tab and waits for its results. */
async function runBatch(page: Page): Promise<void> {
  await page
    .getByRole("combobox", { name: "Scenario" })
    .selectOption({ label: "Close quarters" });
  await page.getByRole("textbox", { name: "Battles" }).fill("5");
  await page.getByRole("button", { name: "Run batch" }).click();
  await expect(page.getByText(/Mean .* turns per battle/)).toBeVisible();
}

for (const size of SIZES) {
  test(`the studio fits a window of ${size.width} px`, async ({ page }) => {
    await page.setViewportSize(size);
    const directory = await openExampleCopy(page, `layout${size.width}`);
    writeCrowdedScenario(directory);
    const seen = new Set<string>();
    const fits = async (screen: string) => {
      const counts = await expectFits(page, screen);
      for (const [region, count] of Object.entries(counts)) {
        if (count > 0) seen.add(region);
      }
    };
    // The note that a file changed on disk is up while the screens are
    // checked: it must cover no control.
    await expect(
      page.getByRole("status").filter({ hasText: "Files changed on disk" }),
    ).toBeVisible();
    await fits("design-library");

    await page.getByRole("treeitem", { name: "Fireball" }).dblclick();
    await expect(
      page.getByRole("heading", { level: 2, name: "Fireball" }),
    ).toBeVisible();
    await fits("design-skill");

    await page.getByRole("treeitem", { name: "Close quarters" }).dblclick();
    await expect(page.getByRole("grid", { name: "Board" })).toBeVisible();
    await fits("design-scenario");

    await page.getByRole("button", { name: /^Project settings/ }).click();
    await expect(
      page.getByRole("dialog", { name: "Project settings" }),
    ).toBeVisible();
    await fits("settings");
    await page.keyboard.press("Escape");

    // A battle with a skill chosen, saved as a replay and run as a batch, so
    // that both tabs have their results.
    await page.getByRole("button", { name: "Play", exact: true }).click();
    await page.getByRole("radio", { name: "Close quarters" }).check();
    await page.getByLabel("Opponent").selectOption("manual");
    await fits("play-setup");
    await page.getByRole("button", { name: "Start battle" }).click();
    await page.getByRole("toolbar", { name: "Unit commands" }).waitFor();
    await page.keyboard.press("1");
    await expect(
      page.getByRole("grid", { name: "Board" }).locator("[data-kind='reach']"),
    ).not.toHaveCount(0);
    await fits("play-battle");

    // Three heroes with three statuses each: the tallest cards.
    await page.getByRole("button", { name: "New battle" }).click();
    await page.getByRole("radio", { name: "Crowded cards" }).check();
    await page.getByLabel("Opponent").selectOption("manual");
    await page.getByRole("button", { name: "Start battle" }).click();
    await page.getByRole("toolbar", { name: "Unit commands" }).waitFor();
    const statuses = page
      .getByRole("list", { name: "Player", exact: true })
      .getByRole("list", { name: "Statuses" });
    await expect(statuses).toHaveCount(3);
    await expect(statuses.first().getByRole("listitem")).toHaveCount(3);
    await fits("play-crowded");

    // Another battle, played by controllers, saved as a replay and checked
    // before and after the skill it uses changes under the studio.
    await page.getByRole("button", { name: "New battle" }).click();
    await page.getByRole("radio", { name: "Close quarters" }).check();
    await page.getByLabel("Player").selectOption("basic");
    await page.getByLabel("Opponent").selectOption("basic");
    await page.getByRole("button", { name: "Start battle" }).click();
    const step = page.getByRole("button", { name: "Step", exact: true });
    await step.click();
    await step.click();
    await step.click();
    await page.getByRole("button", { name: "Save replay" }).click();
    await page
      .getByRole("dialog", { name: "Save replay" })
      .getByRole("button", { name: "Save", exact: true })
      .click();
    // Its confirmation is read and put away: with the notice about the
    // changed content and the one about the disk, the playback bar would sit
    // under a scrolling column in a window 768 px high.
    await page
      .getByRole("status")
      .filter({ hasText: "Saved replay" })
      .getByRole("button", { name: "Dismiss" })
      .click();
    await page.getByRole("tab", { name: "Replays" }).click();
    await page.getByRole("button", { name: "Check all" }).click();
    await expect(
      page.getByRole("cell", { name: "Same" }).first(),
    ).toBeVisible();
    await fits("play-replays");

    const attack = {
      format: 2,
      id: "attack",
      name: "Attack",
      max_distance: 1,
      effects: [{ effect: { type: "damage", power: 300 }, sides: ["enemy"] }],
    };
    writeFileSync(
      join(directory, "content/skills/attack.json"),
      JSON.stringify(attack, null, 2),
    );
    await expect(page.getByRole("cell", { name: "Same" })).toHaveCount(0);
    await page.getByRole("button", { name: "Check all" }).click();
    await expect(
      page.getByRole("row", { name: /Diverges/ }).first(),
    ).toBeVisible();
    await fits("play-replays-diverged");

    await page.getByRole("tab", { name: "Batch" }).click();
    await runBatch(page);
    await fits("play-batch");

    await page.getByRole("button", { name: "Design", exact: true }).click();
    await expect(page.getByRole("tree", { name: "Library" })).toBeVisible();
    await page.getByRole("tab", { name: "Batch" }).click();
    await expect(page.getByText(/Mean .* turns per battle/)).toBeVisible();
    await fits("design-batch");

    // No region of the list was empty on every screen.
    expect(REGIONS.filter((region) => !seen.has(region))).toEqual([]);
  });
}

test("the bottom panel opens tall enough for the batch form", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1024, height: 768 });
  await openExampleCopy(page, "bottomheight");
  await page.getByRole("tab", { name: "Batch" }).click();
  const panel = page.getByRole("tabpanel", { name: "Batch" });
  const run = page.getByRole("button", { name: "Run batch" });
  await expect(run).toBeVisible();
  // Not scrolled away: the form's last line is inside the panel's box.
  const note = panel.getByText(/Results are only as good/);
  const panelBox = await panel.boundingBox();
  const noteBox = await note.boundingBox();
  const runBox = await run.boundingBox();
  expect(panelBox).not.toBeNull();
  expect(noteBox).not.toBeNull();
  expect(runBox).not.toBeNull();
  expect(runBox!.y + runBox!.height).toBeLessThanOrEqual(
    panelBox!.y + panelBox!.height,
  );
  expect(noteBox!.y + noteBox!.height).toBeLessThanOrEqual(
    panelBox!.y + panelBox!.height,
  );
  // The editor keeps at least half of the window.
  const centre = await page.locator(".split .area.centre").boundingBox();
  expect(centre!.height).toBeGreaterThanOrEqual(768 / 2);
});
