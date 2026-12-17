// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest";
import { focusField } from "./focus";

let root: HTMLElement;

beforeEach(() => {
  document.body.innerHTML = `
    <div id="root" tabindex="-1">
      <div data-path="name"><label for="n">Name</label><input id="n" /></div>
      <div data-path="effect"><span>Effect</span>
        <div data-path="effect.power"><input id="p" /></div>
        <div data-path="effect.condition"><span>Condition</span>
          <div data-path="effect.condition.all[1]">
            <select id="row"></select>
          </div>
        </div>
      </div>
      <div data-path="empty"><span>No control</span></div>
    </div>`;
  root = document.getElementById("root")!;
});

describe("focusField", () => {
  it("focuses the control of the field", () => {
    expect(focusField(root, "effect.power")).toBe(true);
    expect(document.activeElement?.id).toBe("p");
  });

  it("focuses the first control inside a field that has none of its own", () => {
    expect(focusField(root, "effect.condition.all[1]")).toBe(true);
    expect(document.activeElement?.id).toBe("row");
  });

  it("falls back to the nearest field above when the path has no wrapper", () => {
    expect(focusField(root, "effect.condition.all[1].compare.left")).toBe(
      false,
    );
    expect(document.activeElement?.id).toBe("row");
    expect(focusField(root, "effect.nothing")).toBe(false);
    expect(document.activeElement?.id).toBe("p");
  });

  it("falls back to the form when nothing above matches, and for the whole form", () => {
    expect(focusField(root, "missing.deeper")).toBe(false);
    expect(document.activeElement).toBe(root);
    document.getElementById("n")!.focus();
    expect(focusField(root, "")).toBe(true);
    expect(document.activeElement).toBe(root);
  });

  it("focuses the wrapper of a field that has no control", () => {
    expect(focusField(root, "empty")).toBe(true);
    expect(document.activeElement).toBe(
      root.querySelector('[data-path="empty"]'),
    );
  });
});
