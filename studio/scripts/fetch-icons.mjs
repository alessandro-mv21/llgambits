// Builds src/lib/presentation/icons.json from scripts/icons.list: downloads each
// listed icon of game-icons.net (CC BY 3.0) from its GitHub repository at one
// pinned commit and keeps only the path data. Run by hand with
// `npm run fetch:icons`; the output is committed.
//
// A downloaded SVG is untrusted text: it is parsed with regular expressions,
// never evaluated, and only the `d` of its paths is kept, and only when it is
// path data (commands, numbers, separators and signs). A `<path>` with any
// attribute but `d` and `fill`, or a `transform` on the root, would move the
// icon and fails the run. Anything else unexpected fails it too; nothing is
// skipped silently.
import { readFileSync, writeFileSync } from "node:fs";

/** The commit of https://github.com/game-icons/icons the icons come from. */
const COMMIT = "82d948812bfe3f269ef8f731dcdb07b08160edc4";
const BASE = `https://raw.githubusercontent.com/game-icons/icons/${COMMIT}`;
const LIST = new URL("./icons.list", import.meta.url);
const OUTPUT = new URL("../src/lib/presentation/icons.json", import.meta.url);

/** The full-size square every game-icons SVG starts with. */
const BACKGROUND = "M0 0h512v512H0z";
const PATH_DATA = /^[MmLlHhVvCcSsQqTtAaZz0-9.,eE+\-\s]+$/;
const AUTHOR_NAME = /^[a-z0-9-]+\/[a-z0-9-]+$/;

/** The `author/name` lines of the list, without comments and blank lines. */
function readList() {
  return readFileSync(LIST, "utf8")
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "" && !line.startsWith("#"));
}

/** The path data of the icon in an SVG text, background dropped, joined. */
function iconPath(svg, source) {
  const tags = new Set(
    [...svg.matchAll(/<\/?([A-Za-z][\w:-]*)/g)].map((m) => m[1]),
  );
  for (const tag of tags) {
    if (tag !== "svg" && tag !== "path") {
      throw new Error(`${source}: unexpected <${tag}> element`);
    }
  }
  if (!/viewBox="0 0 512 512"/.test(svg)) {
    throw new Error(`${source}: the viewBox is not 0 0 512 512`);
  }
  // A transform would move the icon out of its box; only `d` is kept.
  const root = svg.match(/<svg\b[^>]*>/)?.[0] ?? "";
  if (/\stransform=/.test(root)) {
    throw new Error(`${source}: the <svg> has a transform`);
  }
  const paths = [];
  for (const [element] of svg.matchAll(/<path\b[^>]*>/g)) {
    for (const [, attribute] of element.matchAll(/\s([\w:-]+)=/g)) {
      if (attribute !== "d" && attribute !== "fill") {
        throw new Error(`${source}: a <path> has the attribute ${attribute}`);
      }
    }
    const d = element.match(/\sd="([^"]*)"/)?.[1];
    if (d === undefined) throw new Error(`${source}: a <path> without d`);
    if (d.trim() === BACKGROUND) continue;
    if (!PATH_DATA.test(d)) {
      throw new Error(`${source}: a path holds more than path data`);
    }
    paths.push(d.trim());
  }
  if (paths.length === 0) throw new Error(`${source}: no icon path`);
  return paths.join(" ");
}

const icons = {};
for (const entry of readList()) {
  if (!AUTHOR_NAME.test(entry)) {
    throw new Error(`icons.list: "${entry}" is not author/name`);
  }
  const [author, name] = entry.split("/");
  if (name in icons) {
    throw new Error(`icons.list: the name "${name}" is used twice`);
  }
  const url = `${BASE}/${entry}.svg`;
  const response = await fetch(url, {
    headers: { "User-Agent": "fetch-icons" },
  });
  if (!response.ok) throw new Error(`${entry}: ${response.status} for ${url}`);
  icons[name] = { path: iconPath(await response.text(), entry), author };
}

const sorted = Object.fromEntries(
  Object.entries(icons).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)),
);
writeFileSync(OUTPUT, `${JSON.stringify(sorted, null, 2)}\n`);
console.log(`${Object.keys(sorted).length} icons written.`);
