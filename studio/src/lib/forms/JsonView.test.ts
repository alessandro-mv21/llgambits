// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import JsonView from "./JsonView.svelte";

describe("JsonView", () => {
  it("shows the JSON of the value", () => {
    render(JsonView, { value: { a: 1 }, onchange: vi.fn() });
    expect((screen.getByLabelText("JSON") as HTMLTextAreaElement).value).toBe(
      '{\n  "a": 1\n}',
    );
  });

  it("applies what parses", async () => {
    const onchange = vi.fn();
    render(JsonView, { value: { a: 1 }, onchange });
    await fireEvent.input(screen.getByLabelText("JSON"), {
      target: { value: '{"a": 2}' },
    });
    expect(onchange).toHaveBeenCalledWith({ a: 2 });
  });

  it("refuses what does not parse, and says why in place", async () => {
    const onchange = vi.fn();
    render(JsonView, { value: { a: 1 }, onchange });
    const area = screen.getByLabelText("JSON") as HTMLTextAreaElement;
    await fireEvent.input(area, { target: { value: '{"a": ' } });
    expect(onchange).not.toHaveBeenCalled();
    expect(screen.getByRole("alert").textContent).toContain("Not valid JSON");
    expect(area.value).toBe('{"a": ');
    expect(area.getAttribute("aria-invalid")).toBe("true");
  });

  it("does not pass on a value that is refused, and says why in place", async () => {
    const onchange = vi.fn();
    const refuse = (value: unknown) =>
      Array.isArray(value) ? "Not a list here." : null;
    render(JsonView, { value: { a: 1 }, onchange, refuse });
    const area = screen.getByLabelText("JSON") as HTMLTextAreaElement;
    await fireEvent.input(area, { target: { value: "[1]" } });
    expect(onchange).not.toHaveBeenCalled();
    expect(screen.getByRole("alert").textContent).toBe("Not a list here.");
    expect(area.getAttribute("aria-invalid")).toBe("true");
    await fireEvent.input(area, { target: { value: '{"a": 3}' } });
    expect(onchange).toHaveBeenCalledWith({ a: 3 });
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("takes the text of a value that changed from outside", async () => {
    const { rerender } = render(JsonView, {
      value: { a: 1 },
      onchange: vi.fn(),
    });
    const area = screen.getByLabelText("JSON") as HTMLTextAreaElement;
    await fireEvent.input(area, { target: { value: '{"a": ' } });
    await rerender({ value: { a: 3 }, onchange: vi.fn() });
    expect(area.value).toBe('{\n  "a": 3\n}');
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("keeps the text typed when its own change comes back", async () => {
    const { rerender } = render(JsonView, {
      value: { a: 1 },
      onchange: vi.fn(),
    });
    const area = screen.getByLabelText("JSON") as HTMLTextAreaElement;
    await fireEvent.input(area, { target: { value: '{"a":   2}' } });
    await rerender({ value: { a: 2 }, onchange: vi.fn() });
    expect(area.value).toBe('{"a":   2}');
  });
});
