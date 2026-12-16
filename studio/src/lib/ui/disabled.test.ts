// @vitest-environment jsdom
import { render, screen } from "@testing-library/svelte";
import { createRawSnippet } from "svelte";
import { describe, expect, it, vi } from "vitest";
import X from "@lucide/svelte/icons/x";
import Button from "./Button.svelte";
import IconButton from "./IconButton.svelte";

const label = createRawSnippet(() => ({ render: () => "<span>Save</span>" }));

function reasonOf(button: HTMLElement): string | undefined {
  const id = button.getAttribute("aria-describedby");
  return id ? document.getElementById(id)?.textContent : undefined;
}

describe("a button disabled with a reason", () => {
  it("stays focusable, explains itself and ignores clicks", async () => {
    const onclick = vi.fn();
    render(Button, {
      children: label,
      disabled: true,
      disabledReason: "Nothing to save.",
      onclick,
    });
    const button = screen.getByRole("button", { name: "Save" });
    expect(button.getAttribute("aria-disabled")).toBe("true");
    expect(button.hasAttribute("disabled")).toBe(false);
    expect(button.getAttribute("title")).toBe("Nothing to save.");
    expect(reasonOf(button)).toBe("Nothing to save.");
    button.focus();
    expect(document.activeElement).toBe(button);
    button.click();
    expect(onclick).not.toHaveBeenCalled();
  });

  it("does not submit a form", () => {
    const onsubmit = vi.fn((event: Event) => event.preventDefault());
    document.body.addEventListener("submit", onsubmit);
    render(Button, {
      children: label,
      type: "submit",
      disabled: true,
      disabledReason: "Nothing to save.",
    });
    screen.getByRole("button").click();
    expect(onsubmit).not.toHaveBeenCalled();
    document.body.removeEventListener("submit", onsubmit);
  });

  it("works for icon buttons too", () => {
    const onclick = vi.fn();
    render(IconButton, {
      icon: X,
      label: "Close",
      disabled: true,
      disabledReason: "Busy.",
      onclick,
    });
    const button = screen.getByRole("button", { name: "Close" });
    expect(button.getAttribute("aria-disabled")).toBe("true");
    expect(button.hasAttribute("disabled")).toBe(false);
    expect(reasonOf(button)).toBe("Busy.");
    button.click();
    expect(onclick).not.toHaveBeenCalled();
  });
});

describe("other buttons", () => {
  it("clicks when enabled", () => {
    const onclick = vi.fn();
    render(Button, { children: label, onclick });
    screen.getByRole("button").click();
    expect(onclick).toHaveBeenCalledOnce();
  });

  it("uses the native disabled state without a reason", () => {
    const onclick = vi.fn();
    render(Button, { children: label, disabled: true, onclick });
    const button = screen.getByRole("button");
    expect(button.hasAttribute("disabled")).toBe(true);
    expect(button.hasAttribute("aria-disabled")).toBe(false);
  });
});
