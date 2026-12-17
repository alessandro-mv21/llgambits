import { describe, expect, it } from "vitest";
import { iconPath } from "../../../scripts/icon-svg.mjs";

const ROOT = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">';
const BACKGROUND = '<path d="M0 0h512v512H0z"/>';
const svg = (...inner: string[]) =>
  [ROOT, BACKGROUND, ...inner, "</svg>"].join("");
const rejects = (text: string) =>
  expect(() => iconPath(text, "lorc/x")).toThrow(/^lorc\/x: /);

describe("iconPath", () => {
  it("keeps the path data, in either attribute order, and drops the background", () => {
    const text = svg(
      '<path fill="#fff" d="M1 2l3 4z"/>',
      '<path d="M5 6h7z" fill="#fff"/>',
    );
    expect(iconPath(text, "lorc/x")).toBe("M1 2l3 4z M5 6h7z");
  });

  it("refuses an attribute after whitespace before the equals sign", () => {
    rejects(svg('<path d="M1 1z" transform ="translate(9)"/>'));
    rejects(svg('<path d="M1 1z" transform\n="translate(9)"/>'));
  });

  it("refuses attributes with no space between them", () => {
    rejects(svg('<path d="M1 1z"transform="translate(9)"/>'));
  });

  it("refuses an attribute that follows a quoted >", () => {
    rejects(svg('<path fill=">" transform="translate(9)" d="M1 1z"/>'));
    rejects(svg('<path d="M1 1z" fill=">" transform="translate(9)"/>'));
  });

  it("refuses a transform or a style on the root", () => {
    for (const attribute of [
      'transform="scale(2)"',
      'transform ="scale(2)"',
      'style="transform: scale(2)"',
    ]) {
      rejects(
        `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" ${attribute}>` +
          `${BACKGROUND}<path d="M1 1z"/></svg>`,
      );
    }
  });

  it("refuses any other element, a stray <, text or a wrong viewBox", () => {
    rejects(svg('<g><path d="M1 1z"/></g>'));
    rejects(svg('<path d="M1 1z"/>', "<!-- x -->"));
    rejects(svg('<path d="M1 1z"/>', "<"));
    rejects(svg('<path d="M1 1z"/>', "x"));
    rejects(svg('<path d="M1 1z"/>').replace("0 0 512 512", "0 0 24 24"));
  });

  it("refuses path data that holds more than commands and numbers", () => {
    rejects(svg('<path d="M1 1 url(#x)"/>'));
  });

  it("refuses an SVG with no icon path", () => {
    rejects(svg());
  });
});
