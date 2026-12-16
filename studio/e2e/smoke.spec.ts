import { expect, test } from "@playwright/test";

test("the app loads and shows its title", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle("llgambits studio");
  await expect(
    page.getByRole("heading", { level: 1, name: "llgambits studio" }),
  ).toBeVisible();
  await expect(page.getByText("Server answered")).toBeVisible();
});
