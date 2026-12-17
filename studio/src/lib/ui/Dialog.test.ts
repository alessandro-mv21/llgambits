// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { createRawSnippet } from "svelte";
import { describe, expect, it, vi } from "vitest";
import Dialog from "./Dialog.svelte";

// jsdom does not implement the modal dialog.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.setAttribute("open", "");
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.removeAttribute("open");
  this.dispatchEvent(new Event("close"));
};

const fields = createRawSnippet(() => ({
  render: () =>
    `<div><input aria-label="First" /><input aria-label="Second" /><button>Inside</button></div>`,
}));

function setup(
  props: { open?: boolean; autofocus?: string; onclose?: () => void } = {},
) {
  return render(Dialog, {
    open: true,
    title: "Edit",
    children: fields,
    ...props,
  });
}

describe("Dialog", () => {
  it("focuses the first field, not Close", () => {
    setup();
    expect(document.activeElement).toBe(screen.getByLabelText("First"));
  });

  it("focuses the control the autofocus selector names", () => {
    setup({ autofocus: ".body button" });
    expect(document.activeElement).toBe(
      screen.getByRole("button", { name: "Inside" }),
    );
  });

  it("does not render its content while closed", () => {
    setup({ open: false });
    expect(screen.queryByLabelText("First", { selector: "input" })).toBeNull();
    expect(document.querySelector("dialog")?.children).toHaveLength(0);
  });

  it("tells when it has closed and gives the focus back", async () => {
    const opener = document.createElement("button");
    document.body.append(opener);
    opener.focus();
    const onclose = vi.fn();
    setup({ onclose });
    await fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(onclose).toHaveBeenCalledOnce();
    expect(document.activeElement).toBe(opener);
    opener.remove();
  });

  it("closes when a press starts and ends on the backdrop", async () => {
    setup();
    const dialog = document.querySelector("dialog")!;
    await fireEvent.mouseDown(dialog);
    await fireEvent.click(dialog);
    expect(dialog.hasAttribute("open")).toBe(false);
  });

  it("stays open when a press starts inside and ends on the backdrop", async () => {
    setup();
    const dialog = document.querySelector("dialog")!;
    await fireEvent.mouseDown(screen.getByLabelText("First"));
    await fireEvent.click(dialog);
    expect(dialog.hasAttribute("open")).toBe(true);
  });
});
