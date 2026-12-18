import { expect, test } from "@playwright/test";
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

  // Back to Design: the library is there, and Play starts from the setup.
  await page.getByRole("button", { name: "Design", exact: true }).click();
  await expect(page.getByRole("tree", { name: "Library" })).toBeVisible();
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(page.getByRole("heading", { name: "New battle" })).toBeVisible();
});
