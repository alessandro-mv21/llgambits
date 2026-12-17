// The check `fetch-icons.mjs` applies to every downloaded SVG.
//
// An SVG is untrusted text, parsed here without being evaluated. The whole
// document must have exactly this shape, and anything else throws:
//
//   <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"> (the root:
//   only the attributes `xmlns` and `viewBox`, each in double quotes, with
//   these values)
//   one or more <path d="..."/> or <path d="..." fill="..."/> or
//   <path fill="..." d="..."/> (double quotes, single spaces, nothing else,
//   the closing slash optional)
//   </svg>
//
// with nothing but white space between the tags. Tags are found quote-aware,
// so a `>` inside an attribute value does not end one. A `<path>` with another
// attribute, a root with a `transform` or a `style`, a comment, a `<g>`, a
// second root or a stray `<` all fail, rather than being skipped. Of the
// result only the `d` of the paths is kept, and only when it holds path data
// (commands, numbers, separators and signs).

/** The full-size square every game-icons SVG starts with. */
const BACKGROUND = "M0 0h512v512H0z";
const PATH_DATA = /^[MmLlHhVvCcSsQqTtAaZz0-9.,eE+\-\s]+$/;

/** A tag, with quoted values that may hold `>`. */
const TAG = /<(?:[^>"']|"[^"]*"|'[^']*')*>/g;
const ROOT = /^<svg((?: [A-Za-z:]+="[^"]*")*)>$/;
const ROOT_ATTRIBUTES = {
  xmlns: "http://www.w3.org/2000/svg",
  viewBox: "0 0 512 512",
};
const PATH =
  /^<path (?:d="([^"]*)"(?: fill="[^"]*")?|fill="[^"]*" d="([^"]*)")\/?>$/;

/**
 * The path data of the icon in an SVG text, background dropped, joined with
 * single spaces.
 *
 * @param {string} svg The text of the SVG file.
 * @param {string} source Names the icon in the error messages.
 * @returns {string} The `d` of every path but the background square.
 * @throws {Error} When the SVG is not of the shape above.
 */
export function iconPath(svg, source) {
  const fail = (why) => {
    throw new Error(`${source}: ${why}`);
  };
  const tags = [];
  let end = 0;
  for (const match of svg.matchAll(TAG)) {
    if (svg.slice(end, match.index).trim() !== "") fail("text outside a tag");
    tags.push(match[0]);
    end = match.index + match[0].length;
  }
  if (svg.slice(end).trim() !== "") fail("text outside a tag");

  const root = tags.shift()?.match(ROOT);
  if (!root) fail("the document does not start with a plain <svg>");
  const seen = new Set();
  for (const [, name, value] of root[1].matchAll(/ ([A-Za-z:]+)="([^"]*)"/g)) {
    if (ROOT_ATTRIBUTES[name] !== value || seen.has(name)) {
      fail(`the <svg> has a disallowed attribute: ${name}`);
    }
    seen.add(name);
  }
  if (seen.size !== Object.keys(ROOT_ATTRIBUTES).length) {
    fail("the <svg> lacks xmlns or viewBox");
  }
  if (tags.pop() !== "</svg>") fail("the document does not end with </svg>");

  const paths = [];
  for (const tag of tags) {
    const match = tag.match(PATH);
    if (!match) fail(`unexpected markup: ${tag.slice(0, 40)}`);
    const d = (match[1] ?? match[2]).trim();
    if (d === BACKGROUND) continue;
    if (!PATH_DATA.test(d)) fail("a path holds more than path data");
    paths.push(d);
  }
  if (paths.length === 0) fail("no icon path");
  return paths.join(" ");
}
