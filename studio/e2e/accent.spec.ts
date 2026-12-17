import { expect, test } from "@playwright/test";

// The remembered accent applies in every theme mode, "system" included.
for (const [scheme, accent] of [
  ["dark", "#4fb3a9"],
  ["light", "#0f6b6b"],
] as const) {
  test(`the accent follows the ${scheme} system theme`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme });
    await page.addInitScript(() => {
      localStorage.setItem("studio.accent", "teal");
      localStorage.setItem("studio.theme", "system");
    });
    await page.goto("/");
    const root = page.locator("html");
    await expect(root).toHaveAttribute("data-theme", scheme);
    await expect(root).toHaveAttribute("data-accent", "teal");
    // The script runs in the page; this config has no DOM types.
    const value = await page.evaluate(
      `getComputedStyle(document.documentElement).getPropertyValue("--accent").trim()`,
    );
    expect(value).toBe(accent);
  });
}
