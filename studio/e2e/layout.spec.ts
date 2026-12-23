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
 * Checks the page as it stands: it does not scroll sideways, and no button,
 * link or field of the top bar, of an editor's header, of the command bar, of
 * the playback bar and of the bottom panel is cut off by the window or by a box that clips it.
 */
async function expectFits(page: Page, screen: string): Promise<void> {
  const problems = await page.evaluate(() => {
    const found: string[] = [];
    const root = document.documentElement;
    if (root.scrollWidth > window.innerWidth) {
      found.push(
        `the page is ${root.scrollWidth} px wide in a window of ${window.innerWidth}`,
      );
    }
    const regions = [
      "body header",
      ".head",
      "[role='toolbar']",
      "section[aria-label='Playback']",
      "[role='tabpanel']",
    ];
    for (const region of Array.from(
      document.querySelectorAll(regions.join(", ")),
    )) {
      const controls = Array.from(
        region.querySelectorAll(
          "button, a[href], input, select, [role='radio']",
        ),
      );
      for (const control of controls) {
        const box = control.getBoundingClientRect();
        if (box.width === 0 || box.height === 0) continue;
        const name =
          control.getAttribute("aria-label") ??
          control.textContent?.trim().slice(0, 30) ??
          control.tagName;
        if (box.left < -0.5 || box.right > window.innerWidth + 0.5) {
          found.push(`"${name}" lies outside the window`);
          continue;
        }
        for (
          let parent = control.parentElement;
          parent !== null && parent !== document.body;
          parent = parent.parentElement
        ) {
          const style = getComputedStyle(parent);
          if (style.overflowX === "visible") continue;
          const clip = parent.getBoundingClientRect();
          if (box.left < clip.left - 0.5 || box.right > clip.right + 0.5) {
            found.push(
              `"${name}" is cut off by <${parent.tagName.toLowerCase()}>`,
            );
            break;
          }
        }
      }
    }
    return found;
  });
  expect(problems, screen).toEqual([]);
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
    await expectFits(page, "design-library");

    await page.getByRole("treeitem", { name: "Fireball" }).dblclick();
    await expect(
      page.getByRole("heading", { level: 2, name: "Fireball" }),
    ).toBeVisible();
    await expectFits(page, "design-skill");

    await page.getByRole("treeitem", { name: "Close quarters" }).dblclick();
    await expect(page.getByRole("grid", { name: "Board" })).toBeVisible();
    await expectFits(page, "design-scenario");

    await page.getByRole("button", { name: /^Project settings/ }).click();
    await expect(
      page.getByRole("dialog", { name: "Project settings" }),
    ).toBeVisible();
    await expectFits(page, "settings");
    await page.keyboard.press("Escape");

    // A battle with a skill chosen, saved as a replay and run as a batch, so
    // that both tabs have their results.
    await page.getByRole("button", { name: "Play", exact: true }).click();
    await page.getByRole("radio", { name: "Close quarters" }).check();
    await page.getByLabel("Opponent").selectOption("manual");
    await expectFits(page, "play-setup");
    await page.getByRole("button", { name: "Start battle" }).click();
    await page.getByRole("toolbar", { name: "Unit commands" }).waitFor();
    await page.keyboard.press("1");
    await expect(
      page.getByRole("grid", { name: "Board" }).locator("[data-kind='reach']"),
    ).not.toHaveCount(0);
    await expectFits(page, "play-battle");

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
    await page.getByRole("tab", { name: "Replays" }).click();
    await page.getByRole("button", { name: "Check all" }).click();
    await expect(
      page.getByRole("cell", { name: "Same" }).first(),
    ).toBeVisible();
    await expectFits(page, "play-replays");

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
    await expectFits(page, "play-replays-diverged");

    await page.getByRole("tab", { name: "Batch" }).click();
    await runBatch(page);
    await expectFits(page, "play-batch");

    await page.getByRole("button", { name: "Design", exact: true }).click();
    await expect(page.getByRole("tree", { name: "Library" })).toBeVisible();
    await page.getByRole("tab", { name: "Batch" }).click();
    await expect(page.getByText(/Mean .* turns per battle/)).toBeVisible();
    await expectFits(page, "design-batch");
  });
}
