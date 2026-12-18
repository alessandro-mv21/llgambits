import { expect, test } from "@playwright/test";
import { openExampleCopy } from "./helpers.js";

test("a designer runs a batch, reads its results and opens one of its battles in Play", async ({
  page,
}) => {
  await openExampleCopy(page, "batch");
  await page.getByRole("tab", { name: "Batch" }).click();

  // Only registered controllers are offered, and the form says why that matters.
  await expect(page.getByLabel("Player")).not.toContainText("manual");
  await expect(page.getByText(/only as good as the controllers/)).toBeVisible();
  await page
    .getByRole("combobox", { name: "Scenario" })
    .selectOption({ label: "Close quarters" });
  await page.getByLabel("Battles").fill("0");
  await expect(
    page
      .locator("p.error")
      .filter({ hasText: "The number of battles must be from 1 to 1000" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Run batch" })).toBeDisabled();
  await page.getByLabel("Battles").fill("5");
  await page.getByRole("button", { name: "Run batch" }).click();

  // The results come with the finished stream: percent, tables and battles.
  await expect(page.getByText(/Mean .* turns per battle/)).toBeVisible();
  await expect(
    page.getByRole("img", { name: "Results in percent of the battles" }),
  ).toBeVisible();
  const units = page.getByRole("region", { name: "Units" });
  await expect(units.getByRole("row", { name: /^Pippo/ })).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Skills" }).getByRole("row"),
  ).not.toHaveCount(1);
  const battles = page.getByRole("region", { name: "Battles" });
  await expect(battles.getByRole("row")).toHaveCount(6);
  await expect(page.getByRole("link", { name: "Export JSON" })).toBeVisible();

  // The results are a snapshot of the run: they stay when the tab does.
  await page.getByRole("tab", { name: "Problems" }).click();
  await page.getByRole("tab", { name: "Batch" }).click();
  await expect(battles.getByRole("row")).toHaveCount(6);

  // Opening a battle shows it in Play.
  await page.getByRole("button", { name: "Open seed 1" }).click();
  await expect(page.getByRole("grid", { name: "Board" })).toBeVisible();
  await expect(page.getByText(/Batch two_vs_two, seed 1/)).toBeVisible();
});
