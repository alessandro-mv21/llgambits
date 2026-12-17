// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import { kindSchemas } from "../../content/schemas";
import Form from "../Form.svelte";
import AreaPreview from "./AreaPreview.svelte";

function cells(kind: string): number {
  return document.querySelectorAll(`svg .cell.${kind}`).length;
}

describe("AreaPreview", () => {
  it("draws the reach and the area on a 9 by 9 grid", () => {
    render(AreaPreview, { maxDistance: 2, shape: "ball", radius: 1 });
    expect(document.querySelectorAll("svg .cell")).toHaveLength(81);
    expect(cells("user")).toBe(1);
    expect(cells("reach")).toBe(13);
    expect(cells("target")).toBe(1);
    expect(cells("area")).toBe(5);
  });

  it("has a text alternative that counts the cells", () => {
    render(AreaPreview, { maxDistance: 2, shape: "ball", radius: 1 });
    expect(
      screen.getByRole("img", {
        name: /can aim at 13 cells.*covers 5 cells/s,
      }),
    ).toBeTruthy();
  });

  it("reaches only the user's own cell at distance 0", () => {
    render(AreaPreview, { maxDistance: 0, shape: "point", radius: 0 });
    expect(
      screen.getByRole("img", {
        name: /can aim at 1 cell\b.*covers 1 cell\b/s,
      }),
    ).toBeTruthy();
  });

  it("covers the whole grid with the `all` area", () => {
    render(AreaPreview, { maxDistance: 3, shape: "all", radius: 0 });
    expect(screen.getByRole("img", { name: /covers 81 cells/ })).toBeTruthy();
  });
});

describe("the reach and the area of a skill in a form", () => {
  it("follows what is typed", async () => {
    const onchange = vi.fn();
    render(Form, {
      schema: kindSchemas.skills,
      value: {
        format: 2,
        id: "bolt",
        name: "Bolt",
        max_distance: 1,
        area: { shape: "cross", radius: 1 },
        effects: [
          { effect: { type: "heal", amount: { base: 1 } }, sides: ["ally"] },
        ],
      },
      onchange,
      hidden: ["format", "id"],
    });
    expect(
      screen.getByRole("img", { name: /can aim at 5 cells.*covers 4 cells/s }),
    ).toBeTruthy();
    await fireEvent.input(screen.getByLabelText("Max distance"), {
      target: { value: "3" },
    });
    expect(onchange.mock.calls[0][0]).toMatchObject({ max_distance: 3 });
    expect(screen.getByLabelText("Vertical range")).toBeTruthy();
    expect(screen.getByLabelText("Shape")).toBeTruthy();
    expect(document.querySelector('[data-path="area.radius"]')).not.toBeNull();
  });
});
